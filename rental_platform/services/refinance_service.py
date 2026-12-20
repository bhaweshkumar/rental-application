"""Cash-out refinance estimates."""
import math
from numbers import Real

from rental_platform.models import RefinanceAssumptions, RefinanceOutputs


_VALUE_FIELDS = (
    "arv",
    "refinance_ltv_pct",
    "refinance_interest_rate_pct",
    "original_loan_payoff",
    "closing_costs",
    "initial_cash_invested",
)


def _is_valid_nonnegative(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, Real):
        return False
    try:
        return math.isfinite(value) and value >= 0
    except OverflowError:
        return False


def _record_invalid_fields(assumptions: RefinanceAssumptions) -> list[str]:
    invalid_fields = []
    for field in _VALUE_FIELDS:
        value = getattr(assumptions, field)
        if value is not None and not _is_valid_nonnegative(value):
            invalid_fields.append(field)
    if (
        assumptions.refinance_ltv_pct is not None
        and _is_valid_nonnegative(assumptions.refinance_ltv_pct)
        and assumptions.refinance_ltv_pct > 100
    ):
        invalid_fields.append("refinance_ltv_pct")
    months = assumptions.stabilization_months
    if months is not None and (
        isinstance(months, bool)
        or not isinstance(months, int)
        or months < 0
    ):
        invalid_fields.append("stabilization_months")
    return invalid_fields


def _calculate_new_loan(
    assumptions: RefinanceAssumptions, invalid_fields: set[str], result: RefinanceOutputs
) -> None:
    if invalid_fields.intersection({"arv", "refinance_ltv_pct"}):
        result.new_loan_state = "invalid"
        return
    if assumptions.arv is None or assumptions.refinance_ltv_pct is None:
        result.reasons.append("arv and refinance_ltv_pct are required for new loan amount")
        return
    try:
        amount = assumptions.arv * (assumptions.refinance_ltv_pct / 100.0)
    except OverflowError:
        amount = math.inf
    if not math.isfinite(amount):
        result.new_loan_state = "invalid"
        result.reasons.append("arv and refinance_ltv_pct produce a non-finite new loan amount")
        return
    result.new_loan_amount = amount
    result.new_loan_state = "known"


def _calculate_cash_pulled(
    assumptions: RefinanceAssumptions,
    invalid_fields: set[str],
    result: RefinanceOutputs,
) -> None:
    if result.new_loan_state == "invalid" or invalid_fields.intersection(
        {"original_loan_payoff", "closing_costs"}
    ):
        result.cash_pulled_out_state = "invalid"
        return
    if (
        result.new_loan_amount is None
        or assumptions.original_loan_payoff is None
        or assumptions.closing_costs is None
    ):
        result.reasons.append(
            "new loan amount, original_loan_payoff, and closing_costs "
            "are required for cash pulled out"
        )
        return
    try:
        amount = (
            result.new_loan_amount
            - assumptions.original_loan_payoff
            - assumptions.closing_costs
        )
    except OverflowError:
        amount = math.inf
    if not math.isfinite(amount):
        result.cash_pulled_out_state = "invalid"
        result.reasons.append("refinance inputs produce a non-finite cash pulled out")
        return
    if amount < 0:
        result.reasons.append("computed cash pulled out was negative and floored at zero")
        amount = 0.0
    result.cash_pulled_out = amount
    result.cash_pulled_out_state = "known"


def _calculate_capital_remaining(
    assumptions: RefinanceAssumptions,
    invalid_fields: set[str],
    result: RefinanceOutputs,
) -> None:
    if (
        result.cash_pulled_out_state == "invalid"
        or "initial_cash_invested" in invalid_fields
    ):
        result.capital_remaining_state = "invalid"
        return
    if result.cash_pulled_out is None or assumptions.initial_cash_invested is None:
        result.reasons.append(
            "cash pulled out and initial_cash_invested are required for capital remaining"
        )
        return
    try:
        amount = assumptions.initial_cash_invested - result.cash_pulled_out
    except OverflowError:
        amount = math.inf
    if not math.isfinite(amount):
        result.capital_remaining_state = "invalid"
        result.reasons.append("refinance inputs produce non-finite capital remaining")
        return
    result.capital_remaining = amount
    result.capital_remaining_state = "known"
    result.capital_remaining_status = (
        "No capital remaining" if amount <= 0 else "Capital remains"
    )


def calculate_refinance_outputs(
    assumptions: RefinanceAssumptions,
) -> RefinanceOutputs:
    """Calculate estimated new debt, cash-out proceeds, and remaining capital.

    Missing inputs keep dependent values unavailable. Explicit zero inputs are
    known values. Invalid finite/range assumptions mark affected outputs invalid.
    """
    if not isinstance(assumptions, RefinanceAssumptions):
        raise ValueError("assumptions must be a RefinanceAssumptions instance")

    result = RefinanceOutputs()
    invalid_fields = set(_record_invalid_fields(assumptions))
    result.reasons.extend(f"{field} is invalid" for field in sorted(invalid_fields))

    _calculate_new_loan(assumptions, invalid_fields, result)
    _calculate_cash_pulled(assumptions, invalid_fields, result)
    _calculate_capital_remaining(assumptions, invalid_fields, result)

    if invalid_fields or "invalid" in (
        result.new_loan_state,
        result.cash_pulled_out_state,
        result.capital_remaining_state,
    ):
        result.status = "invalid"
    elif (
        result.new_loan_state == "known"
        and result.cash_pulled_out_state == "known"
        and result.capital_remaining_state == "known"
    ):
        result.status = "available"
    return result
