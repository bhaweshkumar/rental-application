"""Loan payoff estimation and DCF assumption validation."""
import math
from numbers import Real
from typing import List, Optional

from rental_platform.models import DcfAssumptions


def _validate_finite_nonnegative(field: str, value: object) -> None:
    if (
        isinstance(value, bool)
        or not isinstance(value, Real)
        or not math.isfinite(value)
        or value < 0
    ):
        raise ValueError(f"{field} must be a finite nonnegative number")


def _validate_holding_period(holding_period_years: object) -> None:
    if (
        isinstance(holding_period_years, bool)
        or not isinstance(holding_period_years, int)
        or not 1 <= holding_period_years <= 10
    ):
        raise ValueError("holding_period_years must be an integer from 1 to 10")


def estimate_outstanding_principal(
    loan_amount: Optional[float],
    annual_interest_rate_pct: Optional[float],
    loan_term_years: Optional[int],
    holding_period_years: int,
) -> Optional[float]:
    """Estimate remaining amortized principal after the holding period.

    Returns ``None`` if a financed purchase is missing a required loan input.
    Explicit cash purchases return zero principal.
    """
    _validate_holding_period(holding_period_years)

    if loan_amount is not None:
        _validate_finite_nonnegative("loan_amount", loan_amount)
    if annual_interest_rate_pct is not None:
        _validate_finite_nonnegative("annual_interest_rate_pct", annual_interest_rate_pct)
    if loan_term_years is not None and (
        isinstance(loan_term_years, bool)
        or not isinstance(loan_term_years, int)
        or loan_term_years <= 0
    ):
        raise ValueError("loan_term_years must be a positive integer")

    if loan_amount is None:
        return None
    if loan_amount == 0:
        return 0.0
    if annual_interest_rate_pct is None or loan_term_years is None:
        return None
    if holding_period_years >= loan_term_years:
        return 0.0

    total_payments = loan_term_years * 12
    elapsed_payments = holding_period_years * 12
    monthly_rate = annual_interest_rate_pct / 100.0 / 12.0

    if monthly_rate == 0:
        monthly_payment = loan_amount / total_payments
        balance = loan_amount - monthly_payment * elapsed_payments
    else:
        log_monthly_factor = math.log1p(monthly_rate)
        total_discount = -math.expm1(-total_payments * log_monthly_factor)
        remaining_discount = -math.expm1(
            -(total_payments - elapsed_payments) * log_monthly_factor
        )
        balance = loan_amount * remaining_discount / total_discount

    if not math.isfinite(balance):
        raise ValueError("loan inputs produce a non-finite outstanding principal")
    return max(0.0, balance)


def validate_dcf_assumptions(
    assumptions: DcfAssumptions,
    initial_cash_required: Optional[float],
) -> List[str]:
    """Return missing DCF inputs and reject explicitly invalid values."""
    if not isinstance(assumptions, DcfAssumptions):
        raise ValueError("assumptions must be provided")

    missing = []
    if assumptions.holding_period_years is None:
        missing.append("holding_period_years")
    else:
        _validate_holding_period(assumptions.holding_period_years)

    for field, value in (
        ("discount_rate_pct", assumptions.discount_rate_pct),
        ("exit_cap_rate_pct", assumptions.exit_cap_rate_pct),
        ("initial_cash_required", initial_cash_required),
    ):
        if value is None:
            missing.append(field)
            continue
        _validate_finite_nonnegative(field, value)
        if field == "exit_cap_rate_pct" and value > 100:
            raise ValueError("exit_cap_rate_pct must not exceed 100")
        if field == "exit_cap_rate_pct" and value == 0:
            raise ValueError("exit_cap_rate_pct must be greater than 0")

    return missing
