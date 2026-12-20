"""CRM persistence service — deal save/load."""
import json
from dataclasses import asdict, dataclass, is_dataclass
from typing import List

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


def save_deals(deals: List[DealProfile], filepath: str) -> None:
    """Saves a list of DealProfile objects to a JSON file."""
    with open(filepath, "w") as f:
        json.dump(deals, f, cls=DataclassJSONEncoder, indent=4)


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
        status=d.get("status", "Analysis"),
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
