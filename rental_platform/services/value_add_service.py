"""Value-add (rehab + BRRRR) calculation. Unknown (None) and zero are distinct; unavailable is None."""
from dataclasses import dataclass, field
from typing import List, Optional

from rental_platform.services.brrrr_service import calculate_brrrr_metrics


@dataclass
class ValueAddResult:
    base_rehab: Optional[float] = None
    contingency: Optional[float] = None
    total_rehab: Optional[float] = None
    all_in_cost: Optional[float] = None
    equity_capture: Optional[float] = None
    refi_loan: Optional[float] = None
    cash_out: Optional[float] = None
    total_capital_needed: Optional[float] = None
    status: str = "unavailable"
    warnings: List[str] = field(default_factory=list)
    missing: List[str] = field(default_factory=list)


def calculate_value_add(
    sq_ft, purchase_price, rehab_rate_per_sqft, contingency_pct, arv,
    refinance_ltv_pct, purchase_mode, down_payment, closing_costs, rent_ready_repairs,
) -> ValueAddResult:
    for name, v, lo, hi in (
        ("sq_ft", sq_ft, 0, None), ("rehab_rate_per_sqft", rehab_rate_per_sqft, 0, None),
        ("contingency_pct", contingency_pct, 0, 100), ("arv", arv, 0, None),
        ("refinance_ltv_pct", refinance_ltv_pct, 0, 100),
    ):
        if v is not None and (v < lo or (hi is not None and v > hi)):
            raise ValueError(f"{name} must be between {lo} and {hi if hi is not None else 'unbounded'}")

    r = ValueAddResult()
    cash = purchase_mode == "cash"
    inputs = {"sq_ft": sq_ft, "purchase_price": purchase_price,
              "rehab_rate_per_sqft": rehab_rate_per_sqft, "contingency_pct": contingency_pct,
              "arv": arv, "refinance_ltv_pct": refinance_ltv_pct, "closing_costs": closing_costs,
              ("purchase_price" if cash else "down_payment"): down_payment if not cash else purchase_price}
    r.missing = [k for k, v in inputs.items() if v is None]

    if sq_ft is not None and rehab_rate_per_sqft is not None and contingency_pct is not None:
        r.base_rehab = sq_ft * rehab_rate_per_sqft
        r.contingency = r.base_rehab * contingency_pct / 100.0
        r.total_rehab = r.base_rehab + r.contingency

    # brrrr rejects a zero price; zero price is treated as unavailable
    m = calculate_brrrr_metrics(purchase_price or None, r.total_rehab, arv, refinance_ltv_pct)
    r.all_in_cost, r.equity_capture, r.refi_loan, r.cash_out = (
        m.all_in_cost, m.equity_capture, m.refi_loan_amount, m.cash_out_proceeds)
    if purchase_price is None or purchase_price == 0:
        # refi loan needs no purchase price
        r.refi_loan = arv * refinance_ltv_pct / 100.0 if arv is not None and refinance_ltv_pct is not None else None

    upfront = purchase_price if cash else down_payment
    if upfront is not None and closing_costs is not None and r.total_rehab is not None:
        r.total_capital_needed = upfront + closing_costs + r.total_rehab

    if arv == 0:
        r.warnings.append("ARV is explicitly zero; equity capture and cash out reflect a zero value.")
    if rent_ready_repairs and rent_ready_repairs > 0 and r.total_rehab and r.total_rehab > 0:
        r.warnings.append("Rent-ready repairs and rehab are both above zero; costs may overlap.")

    outs = [r.base_rehab, r.contingency, r.total_rehab, r.all_in_cost, r.equity_capture,
            r.refi_loan, r.cash_out, r.total_capital_needed]
    r.status = ("unavailable" if all(o is None for o in outs)
                else "available" if all(o is not None for o in outs) else "partial")
    return r
