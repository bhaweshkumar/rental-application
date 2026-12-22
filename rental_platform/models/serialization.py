"""Rebuild domain objects from stored dict records (JSON-compatible)."""
from rental_platform.models.domain import (
    AcquisitionDetails,
    CapitalMarketsDetails,
    DealProfile,
    ExpenseLineItems,
    MarketAssumptions,
    ProfitFirstInputs,
    ProfitFirstOutputs,
    ProformaAssumptions,
    PropertyDetails,
    StateRiskAssumption,
    TaxOptimizationInputs,
    TaxOptimizationOutputs,
    UnderwritingInputs,
    UnderwritingOutputs,
    VerdictInputs,
    VerdictOutputs,
)

DEAL_STATUSES = (
    "Analysis",
    "Under Contract",
    "Closed",
    "Rejected",
)


def normalize_deal_status(status: str) -> str:
    return status if status in DEAL_STATUSES else "Analysis"


def market_assumptions_from_record(data):
    if data is None:
        return None
    return MarketAssumptions(
        **{**data, "state_risk": StateRiskAssumption(**data["state_risk"])}
    )


def deal_from_record(d):
    prop = dict(d.get("property_details", {}))
    if "market_assumptions" in prop:
        prop["market_assumptions"] = market_assumptions_from_record(prop["market_assumptions"])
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
        market_assumptions=market_assumptions_from_record(d.get("market_assumptions")),
    )
