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


def complete_deals(client):
    """Read one consistent complete snapshot, including deleted identities."""
    offset = 0
    snapshot = total = None
    deals = []
    seen_deals = set()
    seen_legacy = set()
    while True:
        try:
            page = client.list_deals_page(limit=100, offset=offset, snapshot=snapshot)
        except AttributeError:
            raise AssessmentApiError("Complete backend listing is unavailable.") from None
        if not isinstance(page, dict):
            raise AssessmentApiError("Backend listing is unavailable or incomplete.")
        token, count, items = page.get("snapshot"), page.get("total"), page.get("items")
        if (not isinstance(token, str) or not token or type(count) is not int or count < 0
            or not isinstance(items, list) or len(items) > 100
            or type(page.get("offset")) is not int or page["offset"] != offset
            or (snapshot is not None and snapshot != token)
            or (total is not None and total != count)):
            raise AssessmentApiError("Backend listing is unavailable or incomplete.")
        snapshot, total = token, count
        for deal in items:
            if (not isinstance(deal, dict) or not isinstance(deal.get("id"), str)
                or not deal["id"] or deal["id"] in seen_deals
                or type(deal.get("deleted")) is not bool
                or type(deal.get("archived")) is not bool
                or (deal.get("status") == "deleted") != deal["deleted"]):
                raise AssessmentApiError("Backend listing contains invalid identities.")
            source = deal.get("source")
            if not isinstance(source, dict) or source.get("kind") not in ("backend", "legacy_json"):
                raise AssessmentApiError("Backend listing contains invalid provenance.")
            if source["kind"] == "legacy_json":
                legacy_id = source.get("legacy_id")
                if not isinstance(legacy_id, str) or not legacy_id or legacy_id in seen_legacy:
                    raise AssessmentApiError("Backend listing contains invalid provenance.")
                seen_legacy.add(legacy_id)
            seen_deals.add(deal["id"])
            deals.append(deal)
        offset += len(items)
        more = page.get("has_more")
        if more is False:
            if page.get("complete") is not True or page.get("next_offset") is not None or offset != total:
                raise AssessmentApiError("Backend listing is incomplete; retry.")
            return deals
        if (more is not True or page.get("complete") is not False or not items
            or type(page.get("next_offset")) is not int
            or page["next_offset"] != offset or offset >= total):
            raise AssessmentApiError("Backend listing is incomplete; retry.")


def assert_local_save_safe(client, profile_id, *, filepath=None):
    """Call from the persistence service's before_write callback, under its lock."""
    if filepath is not None:
        try:
            source = client.local_source()
        except AssessmentApiError as exc:
            raise AssessmentApiError(
                "Local source unavailable; check LOCAL_DEALS_PATH in both processes."
            ) from exc
        if (not isinstance(source, dict) or not isinstance(source.get("path"), str)
            or Path(source["path"]).resolve() != Path(filepath).resolve()):
            raise AssessmentApiError("LOCAL_DEALS_PATH must match in frontend and backend.")
    deals = complete_deals(client)
    for deal in deals:
        data = deal.get("deal_data")
        if not isinstance(data, dict) or not isinstance(data.get("id"), str) or not data["id"]:
            raise AssessmentApiError("Backend identities cannot be fully verified.")
        if (deal["id"] == profile_id or data["id"] == profile_id
            or deal["source"].get("legacy_id") == profile_id):
            raise AssessmentApiError("This draft may belong to a backend deal; use backend history.")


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
        all_deals = complete_deals(client)
        mappings = {
            deal["source"]["legacy_id"]: {
                "legacy_id": deal["source"]["legacy_id"], "deal_id": deal["id"],
                "deleted": deal["deleted"], "archived": deal["archived"],
            }
            for deal in all_deals if deal["source"]["kind"] == "legacy_json"
        }
        backend = [deal for deal in all_deals if not deal["deleted"]]
    except (AssessmentApiError, OSError, TypeError, ValueError, KeyError):
        backend, backend_error = [], "Backend deals unavailable; retry when the service is running."
        mappings, mapping_error = None, "Import status unavailable; local writes are disabled."
    valid_local = [r for r in local if isinstance(r, dict) and isinstance(r.get("id"), str) and r["id"]]
    local_only = [r for r in valid_local if mappings is not None and r["id"] not in mappings]
    return Portfolio(local, local_only, backend, mappings, local_error, mapping_error, backend_error)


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
    response = client.import_deals(selections, source_path=str(Path(path).resolve()))
    if not isinstance(response, dict) or not isinstance(response.get("counts"), dict) or not isinstance(response.get("results"), list) or len(response["results"]) != len(selections):
        raise AssessmentApiError("Import response is incomplete; retry the same selection.")
    counts = {name: 0 for name in ("imported", "duplicate", "conflicting", "failed")}
    for index, result in enumerate(response["results"]):
        if (not isinstance(result, dict) or result.get("index") != index or
            result.get("legacy_id") != selections[index]["legacy_id"] or
            result.get("outcome") not in counts):
            raise AssessmentApiError("Import response is incomplete; retry the same selection.")
        outcome = result["outcome"]
        if outcome in {"imported", "duplicate"} and (
            not isinstance(result.get("deal_id"), str) or not result["deal_id"]
        ):
            raise AssessmentApiError("Import response is incomplete; retry the same selection.")
        counts[outcome] += 1
    if any(type(response["counts"].get(key)) is not int or response["counts"][key] != value
           for key, value in counts.items()):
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
