"""CRM persistence service — deal save/load."""
import json
import os
import tempfile
from dataclasses import asdict, dataclass, is_dataclass
from typing import Dict, Iterable, List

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
) -> None:
    existing = load_deals(filepath)
    deal.status = normalize_deal_status(deal.status)
    matching = next((item for item in existing if item.id == deal.id), None)
    if matching is None:
        existing.append(deal)
    else:
        existing[existing.index(matching)] = deal
    save_deals(existing, filepath)


def update_deal_status(
    filepath: str,
    deal_id: str,
    status: str,
) -> None:
    if status not in DEAL_STATUSES:
        raise ValueError(f"Invalid deal status: {status}")

    deals = load_deals(filepath)
    matching = next((deal for deal in deals if deal.id == deal_id), None)
    if matching is None:
        raise KeyError(f"Saved deal not found: {deal_id}")
    matching.status = status
    save_deals(deals, filepath)


def save_deals(deals: List[DealProfile], filepath: str) -> None:
    """Saves a list of DealProfile objects to a JSON file."""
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
            json.dump(deals, temp_file, cls=DataclassJSONEncoder, indent=4)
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
