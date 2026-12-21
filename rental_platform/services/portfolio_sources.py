"""Source-aware reads and explicit legacy imports; never infer identity."""
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path

from rental_platform.services.api_client import AssessmentApiClient, AssessmentApiError


class _UnavailableClient:
    def __getattr__(self, _name):
        def unavailable(*_args, **_kwargs):
            raise AssessmentApiError("Backend unavailable; retry when it is running.")
        return unavailable


def local_client():
    try:
        return AssessmentApiClient.from_local_environment()
    except AssessmentApiError:
        return _UnavailableClient()


def read_records(path):
    try:
        with Path(path).open("r", encoding="utf-8") as source:
            records = json.load(source)
    except FileNotFoundError:
        return []
    except (OSError, UnicodeError, ValueError):
        raise ValueError("The local JSON file could not be read.") from None
    if not isinstance(records, list):
        raise ValueError("The local JSON file must contain a list.")
    return records


def complete_mappings(client):
    """Reject partial, inconsistent, repeated or malformed page responses."""
    offset = 0
    snapshot = None
    total = None
    result = {}
    seen_deals = set()
    while True:
        page = client.list_legacy_mappings(limit=100, offset=offset, snapshot=snapshot)
        if not isinstance(page, dict):
            raise AssessmentApiError("Import mapping is unavailable or incomplete.")
        token = page.get("snapshot")
        count = page.get("total")
        items = page.get("items")
        if (not isinstance(token, str) or not token or
            not isinstance(count, int) or isinstance(count, bool) or count < 0 or
            not isinstance(items, list) or len(items) > 100 or
            page.get("offset") != offset or
            (snapshot is not None and snapshot != token) or
            (total is not None and total != count)):
            raise AssessmentApiError("Import mapping is unavailable or incomplete.")
        snapshot, total = token, count
        for item in items:
            if (not isinstance(item, dict) or
                not isinstance(item.get("legacy_id"), str) or not item["legacy_id"] or
                not isinstance(item.get("deal_id"), str) or not item["deal_id"] or
                type(item.get("deleted")) is not bool or type(item.get("archived")) is not bool or
                item["legacy_id"] in result or item["deal_id"] in seen_deals):
                raise AssessmentApiError("Import mapping is invalid; retry.")
            result[item["legacy_id"]] = item
            seen_deals.add(item["deal_id"])
        offset += len(items)
        more = page.get("has_more")
        if more is False:
            if page.get("complete") is not True or page.get("next_offset") is not None or offset != total:
                raise AssessmentApiError("Import mapping is incomplete; retry.")
            return result
        if more is not True or page.get("complete") is not False or not items or page.get("next_offset") != offset or offset >= total:
            raise AssessmentApiError("Import mapping is incomplete; retry.")


def assert_local_write_safe(client, legacy_id):
    mapping = complete_mappings(client)
    if legacy_id in mapping:
        raise AssessmentApiError("This JSON deal was imported; use its backend record.")


@dataclass
class Portfolio:
    local_records: list
    local_only: list
    backend: list
    mappings: dict | None
    local_error: str | None = None
    mapping_error: str | None = None
    backend_error: str | None = None
    backend_partial: bool = False


def load_portfolio(client, path):
    local_error = mapping_error = backend_error = None
    try:
        local = read_records(path)
    except ValueError as exc:
        local, local_error = [], str(exc)
    try:
        mappings = complete_mappings(client)
    except (AssessmentApiError, OSError, TypeError, ValueError, KeyError):
        mappings, mapping_error = None, "Import status unavailable; local writes are disabled."
    try:
        backend = client.list()
        if not isinstance(backend, list) or any(
            not isinstance(d, dict) or not isinstance(d.get("id"), str)
            for d in backend
        ):
            raise ValueError
    except (AssessmentApiError, OSError, TypeError, ValueError, KeyError):
        backend, backend_error = [], "Backend deals unavailable; retry when the service is running."
    valid_local = [r for r in local if isinstance(r, dict) and isinstance(r.get("id"), str) and r["id"]]
    local_only = [r for r in valid_local if mappings is not None and r["id"] not in mappings]
    return Portfolio(local, local_only, backend, mappings, local_error, mapping_error, backend_error, len(backend) >= 100)


def import_selected(client, path, selected_ids):
    records = read_records(path)
    selections = []
    for selected in selected_ids:
        matches = [r for r in records if isinstance(r, dict) and r.get("id") == selected]
        if len(matches) != 1 or not isinstance(selected, str) or not selected:
            raise ValueError("Selected local record is missing or has a duplicate ID.")
        selections.append({"legacy_id": selected, "record": matches[0]})
    if not selections:
        raise ValueError("Select at least one local record.")
    response = client.import_deals(selections)
    if not isinstance(response, dict) or not isinstance(response.get("counts"), dict) or not isinstance(response.get("results"), list) or len(response["results"]) != len(selections):
        raise AssessmentApiError("Import response is incomplete; retry the same selection.")
    return response


def comparison_rows(portfolio):
    """Reuse the existing financial calculations without supplying missing inputs."""
    from rental_platform.services.comparison_service import (
        ComparisonRow, _calculate_metrics, _valid_record,
    )

    rows = []
    records = portfolio.local_only if portfolio.mappings is not None else [
        item for item in portfolio.local_records if isinstance(item, dict)
    ]
    for record in records:
        if not _valid_record(record):
            continue
        address = record["property_details"].get("address")
        rows.append(ComparisonRow(
            deal_id=record["id"],
            property_name=address if isinstance(address, str) and address else "Unknown address",
            status=record.get("status") or "Unknown",
            metrics=_calculate_metrics(record),
            source="Local JSON" if portfolio.mappings is not None else "Local JSON · import status unknown",
        ))
    # When provenance is unknown, do not mix the sources in one ranking.
    if portfolio.mappings is None:
        return rows
    for deal in portfolio.backend:
        data = deal.get("deal_data")
        if not isinstance(data, dict):
            continue
        record = {**data, "id": deal["id"]}
        if not _valid_record(record):
            continue
        rows.append(ComparisonRow(
            deal_id=deal["id"], property_name=deal.get("address") or "Unknown address",
            status=deal.get("status") or "Unknown", metrics=_calculate_metrics(record),
            source="Backend",
        ))
    return rows


def activity_preview(portfolio, backend_events):
    """Merge actual backend and unimported local events, newest first."""
    events = [{**event, "source": "Backend"} for event in backend_events]
    local = portfolio.local_only if portfolio.mappings is not None else []
    for record in local:
        details = record.get("other_details")
        history = details.get("_rental_activity") if isinstance(details, dict) else None
        if not isinstance(history, dict) or history.get("version") != 1 or not isinstance(history.get("events"), list):
            continue
        for event in history["events"]:
            if not isinstance(event, dict) or event.get("event_type") != "status_changed":
                continue
            prop = record.get("property_details")
            events.append({**event, "source": "Local JSON", "deal_id": record["id"],
                           "address": prop.get("address") if isinstance(prop, dict) else None})

    def time_key(event):
        try:
            parsed = datetime.fromisoformat(event.get("created_at", "").replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        except (TypeError, ValueError, AttributeError):
            event["created_at"] = None
            return datetime.min.replace(tzinfo=timezone.utc)

    return sorted(events, key=time_key, reverse=True)
