"""Profit First cash allocation service."""
from decimal import Decimal
from math import isfinite
from typing import Optional

from rental_platform.models import ProfitFirstInputs, ProfitFirstOutputs


_TAP_FIELDS = (
    "profit_tap_pct",
    "owners_pay_tap_pct",
    "tax_tap_pct",
    "opex_tap_pct",
)


def _validate_taps(taps: ProfitFirstInputs) -> None:
    percentages = []
    for field in _TAP_FIELDS:
        value = getattr(taps, field)
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not 0 <= value <= 100
            or not isfinite(value)
        ):
            raise ValueError(f"{field} must be between 0 and 100 inclusive.")
        percentages.append(value)

    total = sum(Decimal(str(value)) for value in percentages)
    if total != 100:
        raise ValueError(
            f"{', '.join(_TAP_FIELDS)} must total exactly 100% "
            f"(current total: {total}%)."
        )


def _validate_nonnegative_amount(value: Optional[float], field: str) -> None:
    if value is None:
        return
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or (isinstance(value, float) and not isfinite(value))
        or value < 0
    ):
        raise ValueError(f"{field} must be a finite non-negative number.")


def calculate_profit_first_allocations(
    gross_income: Optional[float],
    taps: ProfitFirstInputs,
    true_opex: Optional[float] = None,
) -> ProfitFirstOutputs:
    """Calculate annual allocations and the 10th/25th sweep guide."""
    _validate_taps(taps)
    _validate_nonnegative_amount(gross_income, "gross_income")
    _validate_nonnegative_amount(true_opex, "true_opex")
    if gross_income is None:
        return ProfitFirstOutputs(
            profit_allocation=None,
            owners_pay_allocation=None,
            tax_allocation=None,
            opex_allocation=None,
            opex_limit=None,
            opex_status="unavailable",
        )

    annual_allocations = {
        "profit": gross_income * (taps.profit_tap_pct / 100.0),
        "owners_pay": gross_income * (taps.owners_pay_tap_pct / 100.0),
        "tax": gross_income * (taps.tax_tap_pct / 100.0),
        "opex": gross_income * (taps.opex_tap_pct / 100.0),
    }
    monthly_sweeps = {
        bucket: allocation / 12 for bucket, allocation in annual_allocations.items()
    }
    each_twice_monthly_sweep = {
        bucket: allocation / 24 for bucket, allocation in annual_allocations.items()
    }
    twice_monthly_sweeps = {
        date: each_twice_monthly_sweep.copy() for date in ("10th", "25th")
    }
    opex_limit = annual_allocations["opex"]

    if true_opex is None:
        opex_status = "unavailable"
    elif true_opex > opex_limit:
        opex_status = "Operationally Bloated"
    else:
        opex_status = "Within modeled limit"

    return ProfitFirstOutputs(
        profit_allocation=annual_allocations["profit"],
        owners_pay_allocation=annual_allocations["owners_pay"],
        tax_allocation=annual_allocations["tax"],
        opex_allocation=annual_allocations["opex"],
        opex_limit=opex_limit,
        opex_status=opex_status,
        monthly_sweeps=monthly_sweeps,
        twice_monthly_sweeps=twice_monthly_sweeps,
    )
