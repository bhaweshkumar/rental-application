import math

import pytest

from rental_platform.models import DcfAssumptions, DcfOutputs, DcfYear
from rental_platform.services.dcf_service import (
    estimate_outstanding_principal,
    validate_dcf_assumptions,
)


def test_zero_rate_loan_balance_uses_linear_principal_amortization():
    balance = estimate_outstanding_principal(
        loan_amount=120_000,
        annual_interest_rate_pct=0,
        loan_term_years=10,
        holding_period_years=3,
    )

    assert balance == pytest.approx(84_000)


def test_positive_rate_loan_balance_uses_monthly_amortization():
    balance = estimate_outstanding_principal(
        loan_amount=200_000,
        annual_interest_rate_pct=7.5,
        loan_term_years=30,
        holding_period_years=5,
    )
    monthly_rate = 0.075 / 12
    monthly_payment = 200_000 * monthly_rate / (1 - (1 + monthly_rate) ** -360)
    expected = (
        200_000 * (1 + monthly_rate) ** 60
        - monthly_payment * ((1 + monthly_rate) ** 60 - 1) / monthly_rate
    )

    assert balance == pytest.approx(expected)


def test_high_but_finite_interest_rate_does_not_overflow_amortization():
    balance = estimate_outstanding_principal(
        loan_amount=100_000,
        annual_interest_rate_pct=10_000,
        loan_term_years=30,
        holding_period_years=1,
    )
    monthly_rate = 10_000 / 100 / 12
    expected = 100_000 * (
        1 - (1 + monthly_rate) ** -(360 - 12)
    ) / (1 - (1 + monthly_rate) ** -360)

    assert balance == pytest.approx(expected)


def test_cash_purchase_has_no_outstanding_principal_without_loan_terms():
    assert estimate_outstanding_principal(0, None, None, 5) == 0


def test_holding_after_loan_term_has_no_outstanding_principal():
    assert estimate_outstanding_principal(120_000, 0, 5, 10) == pytest.approx(0)


@pytest.mark.parametrize(
    ("loan_amount", "annual_interest_rate_pct", "loan_term_years"),
    [
        (None, 7.5, 30),
        (100_000, None, 30),
        (100_000, 7.5, None),
    ],
)
def test_unknown_financing_fields_make_payoff_unavailable(
    loan_amount, annual_interest_rate_pct, loan_term_years
):
    assert estimate_outstanding_principal(
        loan_amount, annual_interest_rate_pct, loan_term_years, 5
    ) is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("loan_amount", -1),
        ("annual_interest_rate_pct", -0.01),
        ("loan_term_years", 0),
        ("loan_term_years", 2.5),
        ("loan_amount", math.inf),
        ("annual_interest_rate_pct", math.nan),
    ],
)
def test_invalid_loan_fields_are_named_in_validation_error(field, value):
    loan = {
        "loan_amount": 100_000,
        "annual_interest_rate_pct": 7.5,
        "loan_term_years": 30,
        "holding_period_years": 5,
    }
    loan[field] = value

    with pytest.raises(ValueError, match=field):
        estimate_outstanding_principal(**loan)


def test_dcf_assumption_validation_reports_unknown_inputs():
    assert validate_dcf_assumptions(
        DcfAssumptions(
            holding_period_years=5,
            discount_rate_pct=None,
            exit_cap_rate_pct=None,
        ),
        initial_cash_required=None,
    ) == ["discount_rate_pct", "exit_cap_rate_pct", "initial_cash_required"]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("exit_cap_rate_pct", 0),
        ("exit_cap_rate_pct", -1),
        ("exit_cap_rate_pct", 100.01),
        ("discount_rate_pct", -0.01),
        ("initial_cash_required", -1),
    ],
)
def test_invalid_dcf_assumptions_are_named_in_validation_error(field, value):
    assumptions = DcfAssumptions()
    initial_cash_required = 10_000
    if field == "initial_cash_required":
        initial_cash_required = value
    else:
        setattr(assumptions, field, value)

    with pytest.raises(ValueError, match=field):
        validate_dcf_assumptions(assumptions, initial_cash_required)


def test_dcf_domain_models_are_exported_from_models_package():
    assumptions = DcfAssumptions()
    year = DcfYear(year=1, cash_flow_before_tax=1_000)
    outputs = DcfOutputs(years=[year])

    assert assumptions.discount_rate_pct == 5.0
    assert outputs.years == [year]
