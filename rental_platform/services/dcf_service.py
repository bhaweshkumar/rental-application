"""Loan payoff and discounted cash flow estimates."""
import math
from numbers import Real
from typing import List, Optional, Sequence

import numpy as np
import numpy_financial as npf

from rental_platform.models import (
    DcfAssumptions, DcfOutputs, DcfYear, ProformaYear,
)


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
    Cash purchases and loans held to maturity return zero principal.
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
    if loan_term_years is not None and holding_period_years >= loan_term_years:
        return 0.0
    if annual_interest_rate_pct is None or loan_term_years is None:
        return None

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


def estimate_outstanding_principal_months(
    loan_amount: Optional[float],
    annual_interest_rate_pct: Optional[float],
    loan_term_years: Optional[int],
    elapsed_months: int,
) -> Optional[float]:
    """Remaining amortized principal after exactly ``elapsed_months`` payments.

    Month-based sibling of ``estimate_outstanding_principal``: 0 months is the loan
    amount, a term shorter than the elapsed months is 0, unknown loan inputs are None.
    """
    if isinstance(elapsed_months, bool) or not isinstance(elapsed_months, int) or elapsed_months < 0:
        raise ValueError("elapsed_months must be a nonnegative integer")
    if loan_amount is not None:
        _validate_finite_nonnegative("loan_amount", loan_amount)
    if annual_interest_rate_pct is not None:
        _validate_finite_nonnegative("annual_interest_rate_pct", annual_interest_rate_pct)
    if loan_term_years is not None and (
        isinstance(loan_term_years, bool) or not isinstance(loan_term_years, int) or loan_term_years <= 0
    ):
        raise ValueError("loan_term_years must be a positive integer")

    if loan_amount is None:
        return None
    if loan_amount == 0:
        return 0.0
    if elapsed_months == 0:
        return float(loan_amount)
    if loan_term_years is not None and elapsed_months >= loan_term_years * 12:
        return 0.0
    if annual_interest_rate_pct is None or loan_term_years is None:
        return None

    total_payments = loan_term_years * 12
    monthly_rate = annual_interest_rate_pct / 100.0 / 12.0
    if monthly_rate == 0:
        balance = loan_amount - loan_amount / total_payments * elapsed_months
    else:
        factor = math.log1p(monthly_rate)
        balance = (
            loan_amount * -math.expm1(-(total_payments - elapsed_months) * factor)
            / -math.expm1(-total_payments * factor)
        )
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


def _is_finite_number(value: object) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, Real)
        and math.isfinite(value)
    )


def _irr_satisfies_cash_flows(irr_pct: float, cash_flows: Sequence[float]) -> bool:
    if not math.isfinite(irr_pct) or irr_pct <= -100:
        return False

    log_growth = math.log1p(irr_pct / 100)
    terms = [
        (math.log(abs(cf)) - year * log_growth, cf)
        for year, cf in enumerate(cash_flows) if cf != 0
    ]
    max_log = max(term[0] for term in terms)
    # Normalize discounted terms in log space to avoid overflow and underflow.
    scaled = [math.copysign(math.exp(log_value - max_log), cf)
              for log_value, cf in terms]
    return abs(math.fsum(scaled)) <= 1e-8 * math.fsum(map(abs, scaled))


def calculate_dcf(
    proforma_years: Sequence[ProformaYear],
    assumptions: DcfAssumptions,
    initial_cash_required: Optional[float],
    loan_amount: Optional[float],
    annual_interest_rate_pct: Optional[float],
    loan_term_years: Optional[int],
) -> DcfOutputs:
    """Estimate sale proceeds, discounted annual cash flows, NPV and IRR.

    Rates are annual percentages and cash flows occur at each year end.
    Missing inputs produce unavailable results; invalid assumptions raise
    ``ValueError`` as in :func:`validate_dcf_assumptions`.
    """
    missing = validate_dcf_assumptions(assumptions, initial_cash_required)
    result = DcfOutputs(reasons=[f"{field} is unavailable" for field in missing])
    holding_period = assumptions.holding_period_years
    if holding_period is None:
        return result

    result.outstanding_loan_principal = estimate_outstanding_principal(
        loan_amount, annual_interest_rate_pct, loan_term_years, holding_period
    )
    if result.outstanding_loan_principal is None:
        result.reasons.append("outstanding loan principal is unavailable")

    if len(proforma_years) != holding_period or any(
        row.year != year for year, row in enumerate(proforma_years, start=1)
    ):
        result.reasons.append("proforma years are unavailable or do not match holding_period_years")
        return result

    final_noi = proforma_years[-1].noi
    if not _is_finite_number(final_noi):
        result.reasons.append("final-year NOI is unavailable")
    elif assumptions.exit_cap_rate_pct is not None:
        exit_cap = assumptions.exit_cap_rate_pct / 100
        sale_value = (
            final_noi / exit_cap if exit_cap else
            (0.0 if final_noi == 0 else math.copysign(math.inf, final_noi))
        )
        if math.isfinite(sale_value):
            result.terminal_sale_value = sale_value
        else:
            result.reasons.append("terminal sale value is unavailable")

    if (
        result.terminal_sale_value is not None
        and result.outstanding_loan_principal is not None
    ):
        proceeds = result.terminal_sale_value - result.outstanding_loan_principal
        if math.isfinite(proceeds):
            result.terminal_proceeds = proceeds
        else:
            result.reasons.append("terminal proceeds are unavailable")

    annual_cash_flows = []
    discount_rate = (
        assumptions.discount_rate_pct / 100
        if assumptions.discount_rate_pct is not None else None
    )
    for row in proforma_years:
        terminal = result.terminal_proceeds if row.year == holding_period else 0.0
        cfbt = row.cash_flow_before_tax
        year = DcfYear(
            year=row.year,
            cash_flow_before_tax=cfbt if _is_finite_number(cfbt) else None,
            terminal_proceeds=terminal,
        )
        if year.cash_flow_before_tax is None:
            result.reasons.append(f"year {row.year} cash flow is unavailable")
        if year.cash_flow_before_tax is not None and terminal is not None:
            cash_flow = year.cash_flow_before_tax + terminal
            if not math.isfinite(cash_flow):
                result.reasons.append(f"year {row.year} total cash flow is unavailable")
                cash_flow = None
        else:
            cash_flow = None
        annual_cash_flows.append(cash_flow)
        if cash_flow is not None and discount_rate is not None:
            with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
                present_value = float(npf.npv(discount_rate, [0.0] * row.year + [cash_flow]))
            if math.isfinite(present_value):
                year.present_value = present_value
            else:
                result.reasons.append(f"year {row.year} present value is unavailable")
        result.years.append(year)

    if initial_cash_required is None or any(cf is None for cf in annual_cash_flows):
        return result

    cash_flows = [-initial_cash_required, *annual_cash_flows]
    if discount_rate is not None:
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            npv = float(npf.npv(discount_rate, cash_flows))
        if math.isfinite(npv):
            result.net_present_value = npv
        else:
            result.reasons.append("net present value is unavailable")

    signs = [1 if cf > 0 else -1 for cf in cash_flows if cf != 0]
    sign_changes = sum(a != b for a, b in zip(signs, signs[1:]))
    if initial_cash_required == 0 or sign_changes != 1:
        result.reasons.append("IRR is unavailable for zero investment or ambiguous cash flows")
    else:
        try:
            with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
                irr_pct = float(npf.irr(cash_flows)) * 100
        except np.linalg.LinAlgError:
            irr_pct = math.nan
        if _irr_satisfies_cash_flows(irr_pct, cash_flows):
            result.irr_pct = irr_pct
        else:
            result.reasons.append("IRR is unavailable")
    if result.net_present_value is not None and result.irr_pct is not None:
        result.status = "available"
    return result
