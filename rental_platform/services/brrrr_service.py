"""BRRRR strategy metrics service."""
import math
from numbers import Real
from typing import Optional

from rental_platform.models import BrrrrMetrics


def _validate_input(name: str, value: Optional[float], *, minimum: float) -> None:
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    if value < minimum:
        raise ValueError(f"{name} must be at least {minimum}")


def calculate_brrrr_metrics(
    purchase_price: Optional[float],
    total_rehab_budget: Optional[float],
    arv: Optional[float],
    refi_ltv_pct: Optional[float],
) -> BrrrrMetrics:
    """Calculates key metrics for a BRRRR strategy."""
    _validate_input("purchase_price", purchase_price, minimum=0)
    if purchase_price == 0:
        raise ValueError("purchase_price must be greater than zero")
    _validate_input("total_rehab_budget", total_rehab_budget, minimum=0)
    _validate_input("arv", arv, minimum=0)
    _validate_input("refi_ltv_pct", refi_ltv_pct, minimum=0)
    if refi_ltv_pct is not None and refi_ltv_pct > 100:
        raise ValueError("refi_ltv_pct must not exceed 100")

    all_in_cost = (
        purchase_price + total_rehab_budget
        if purchase_price is not None and total_rehab_budget is not None
        else None
    )
    equity_capture = (
        arv - all_in_cost if arv is not None and all_in_cost is not None else None
    )
    refi_loan_amount = (
        arv * (refi_ltv_pct / 100.0)
        if arv is not None and refi_ltv_pct is not None
        else None
    )
    cash_out_proceeds = (
        refi_loan_amount - all_in_cost
        if refi_loan_amount is not None and all_in_cost is not None
        else None
    )

    return BrrrrMetrics(
        all_in_cost=all_in_cost,
        equity_capture=equity_capture,
        refi_loan_amount=refi_loan_amount,
        cash_out_proceeds=cash_out_proceeds,
    )
