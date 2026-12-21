"""CRM persistence service — deal save/load."""
import copy
import json
import os
import tempfile
import uuid
from pathlib import Path
from dataclasses import asdict, dataclass, is_dataclass
from datetime import datetime, timezone
from typing import Callable, Dict, Iterable, List

from backend.app.services.local_deal_source import source_lock

from rental_platform.models import (
    AcquisitionDetails,
    CapitalMarketsDetails,
    DealProfile,
    ExpenseLineItems,
    VerdictInputs,
    VerdictOutputs,
    MarketAssumptions,
    StateRiskAssumption,
    ProfitFirstInputs,
    ProfitFirstOutputs,
    ProformaAssumptions,
    PropertyDetails,
    TaxOptimizationInputs,
    TaxOptimizationOutputs,
    UnderwritingInputs,
    UnderwritingOutputs,
)


class DataclassJSONEncoder(json.JSONEncoder):
    """A custom JSON encoder for dataclasses."""
    def default(self, o):
        if is_dataclass(o):
            return asdict(o)
        return super().default(o)


@dataclass
class LegacyImportResult:
    deals: List[DealProfile]
    imported: int
    skipped: int
    failed: int


DEAL_STATUSES = (
    "Analysis",
    "Under Contract",
    "Closed",
    "Rejected",
)

def local_deals_file(default: str = "deals.json") -> str:
    return os.environ.get("LOCAL_DEALS_PATH") or default


def normalize_deal_status(status: str) -> str:
    return status if status in DEAL_STATUSES else "Analysis"


def group_deals_by_status(
    deals: Iterable[DealProfile],
) -> Dict[str, List[DealProfile]]:
    grouped = {status: [] for status in DEAL_STATUSES}
    for deal in deals:
        grouped[normalize_deal_status(deal.status)].append(deal)
    return grouped


def save_deal_profile(
    deal: DealProfile,
    filepath: str,
    *,
    before_write: Callable[[], None] | None = None,
) -> None:
    filepath = str(Path(filepath).resolve())
    with source_lock(Path(filepath)):
        if before_write is not None:
            before_write()
        existing = _load_records_strict(filepath)
        deal.status = normalize_deal_status(deal.status)
        matching = next((item for item in existing if item.get("id") == deal.id), None)
        if matching is None:
            existing.append(asdict(deal))
        else:
            updated = _merge_records(matching, asdict(deal))
            old_details = matching.get("other_details", {})
            if not isinstance(old_details, dict):
                raise ValueError("Deal other_details must be an object")
            old_activity = old_details.get("_rental_activity")
            if old_activity is not None:
                updated["other_details"]["_rental_activity"] = copy.deepcopy(old_activity)
            old_status = matching.get("status", "Analysis")
            if old_status != deal.status:
                _append_status_event(updated, old_status, deal.status)
            existing[existing.index(matching)] = updated
        _write_records(existing, filepath)


def _merge_records(old: dict, new: dict) -> dict:
    merged = copy.deepcopy(old)
    for key, value in new.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge_records(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def update_deal_status(
    filepath: str,
    deal_id: str,
    status: str,
    *,
    before_write: Callable[[], None] | None = None,
) -> None:
    if status not in DEAL_STATUSES:
        raise ValueError(f"Invalid deal status: {status}")

    filepath = str(Path(filepath).resolve())
    with source_lock(Path(filepath)):
        if before_write is not None:
            before_write()
        deals = _load_records_strict(filepath)
        matching = next((deal for deal in deals if deal.get("id") == deal_id), None)
        if matching is None:
            raise KeyError(f"Saved deal not found: {deal_id}")
        old_status = matching.get("status", "Analysis")
        if old_status == status:
            return
        _append_status_event(matching, old_status, status)
        matching["status"] = status
        _write_records(deals, filepath)


def _append_status_event(record: dict, old_status: str, new_status: str) -> None:
    details = record.setdefault("other_details", {})
    if not isinstance(details, dict):
        raise ValueError("Deal other_details must be an object")
    activity = details.setdefault("_rental_activity", {"version": 1, "events": []})
    if not isinstance(activity, dict) or activity.get("version") != 1 or not isinstance(activity.get("events"), list):
        raise ValueError("Invalid local activity data")
    activity["events"].append({
        "id": str(uuid.uuid4()),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "event_type": "status_changed",
        "old_status": old_status,
        "new_status": new_status,
    })


def save_deals(deals: List[DealProfile], filepath: str) -> None:
    """Saves a list of DealProfile objects to a JSON file."""
    filepath = str(Path(filepath).resolve())
    with source_lock(Path(filepath)):
        _write_records(deals, filepath)


def _write_records(records: list, filepath: str) -> None:
    directory = os.path.dirname(os.path.abspath(filepath))
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=directory,
            prefix=".deals.",
            suffix=".tmp",
            delete=False,
        ) as temp_file:
            temp_path = temp_file.name
            json.dump(records, temp_file, cls=DataclassJSONEncoder, indent=4)
            temp_file.flush()
            os.fsync(temp_file.fileno())
        os.replace(temp_path, filepath)
    except Exception:
        if temp_path is not None:
            try:
                os.unlink(temp_path)
            except FileNotFoundError:
                pass
        raise


def _market_assumptions(data):
    if data is None:
        return None
    return MarketAssumptions(
        **{**data, "state_risk": StateRiskAssumption(**data["state_risk"])}
    )


def _deal_from_record(d):
    prop = dict(d.get("property_details", {}))
    if "market_assumptions" in prop:
        prop["market_assumptions"] = _market_assumptions(prop["market_assumptions"])
    return DealProfile(
        id=d.get("id"),
        status=normalize_deal_status(d.get("status", "Analysis")),
        property_details=PropertyDetails(**prop),
        acquisition_details=AcquisitionDetails(**d.get("acquisition_details", {})),
        capital_markets_details=CapitalMarketsDetails(**d.get("capital_markets_details", {})),
        underwriting_inputs=UnderwritingInputs(**d.get("underwriting_inputs", {})),
        underwriting_outputs=UnderwritingOutputs(**d.get("underwriting_outputs", {})),
        expense_line_items=ExpenseLineItems(**d.get("expense_line_items", {})),
        verdict_inputs=VerdictInputs(**d.get("verdict_inputs", {})),
        verdict_outputs=VerdictOutputs(**d.get("verdict_outputs", {})),
        proforma_assumptions=ProformaAssumptions(**d.get("proforma_assumptions", {})),
        tax_optimization_inputs=TaxOptimizationInputs(**d.get("tax_optimization_inputs", {})),
        tax_optimization_outputs=TaxOptimizationOutputs(**d.get("tax_optimization_outputs", {})),
        profit_first_inputs=ProfitFirstInputs(**d.get("profit_first_inputs", {})),
        profit_first_outputs=ProfitFirstOutputs(**d.get("profit_first_outputs", {})),
        other_details=d.get("other_details", {}),
        market_assumptions=_market_assumptions(d.get("market_assumptions")),
    )


def load_deals(filepath: str) -> List[DealProfile]:
    """Loads a list of DealProfile objects from a JSON file."""
    try:
        with open(filepath, "r") as f:
            data = json.load(f)
        deals = []
        for d in data:
            deals.append(_deal_from_record(d))
        return deals
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _load_records_strict(filepath: str) -> list[dict]:
    try:
        with open(filepath, "r", encoding="utf-8") as source:
            data = json.load(source)
    except FileNotFoundError:
        return []
    if not isinstance(data, list) or any(not isinstance(item, dict) for item in data):
        raise ValueError("Deal file must contain a list of objects")
    ids = [record.get("id") for record in data]
    if any(not isinstance(deal_id, str) or not deal_id.strip() for deal_id in ids):
        raise ValueError("Every deal must have a non-empty ID")
    if len(set(ids)) != len(ids):
        raise ValueError("Deal IDs must be unique")
    return data


def load_deals_strict(filepath: str) -> List[DealProfile]:
    """Load deals without treating damaged data as an empty portfolio."""
    return [_deal_from_record(record) for record in _load_records_strict(filepath)]


def import_legacy_deals(
    filepath: str,
    *,
    existing_ids: set[str] | None = None,
) -> LegacyImportResult:
    """Import legacy CRM JSON without modifying or inferring from the source."""
    existing_ids = set(existing_ids or set())
    imported_deals: List[DealProfile] = []
    imported = 0
    skipped = 0
    failed = 0

    try:
        with open(filepath, "r", encoding="utf-8") as source:
            records = json.load(source)
    except (FileNotFoundError, json.JSONDecodeError):
        return LegacyImportResult([], 0, 0, 1)

    if not isinstance(records, list):
        return LegacyImportResult([], 0, 0, 1)

    known_record_keys = {
        "id",
        "status",
        "property_details",
        "acquisition_details",
        "capital_markets_details",
        "underwriting_inputs",
        "underwriting_outputs",
        "expense_line_items",
        "verdict_inputs",
        "verdict_outputs",
        "proforma_assumptions",
        "tax_optimization_inputs",
        "tax_optimization_outputs",
        "profit_first_inputs",
        "profit_first_outputs",
        "other_details",
        "market_assumptions",
    }

    for record in records:
        if not isinstance(record, dict):
            failed += 1
            continue

        record_id = record.get("id")
        property_details = record.get("property_details")
        if not isinstance(record_id, str) or not record_id:
            failed += 1
            continue
        if record_id in existing_ids:
            skipped += 1
            continue
        if not isinstance(property_details, dict):
            failed += 1
            continue

        unknown_fields = {
            key: value
            for key, value in record.items()
            if key not in known_record_keys
        }
        try:
            deal = _deal_from_record({
                **record,
                "other_details": {**record.get("other_details", {}), **unknown_fields},
            })
        except (TypeError, ValueError, KeyError):
            failed += 1
            continue

        imported_deals.append(deal)
        existing_ids.add(record_id)
        imported += 1

    return LegacyImportResult(imported_deals, imported, skipped, failed)
