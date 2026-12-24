import math

import pytest

from rental_platform.models import DcfAssumptions, DcfOutputs, DcfYear, ProformaYear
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
    ("holding_period", "expected"), [(4, None), (5, 0), (6, 0)]
)
def test_unknown_rate_payoff_depends_on_whether_loan_has_matured(
    holding_period, expected
):
    assert estimate_outstanding_principal(120_000, None, 5, holding_period) == expected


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


def projection(year, noi, cash_flow):
    return ProformaYear(year, 0, 0, 0, 0, noi, 0, cash_flow)


def calculate(years, *, initial_cash=100_000, loan=0, rate=None, term=None,
              discount=5, exit_cap=5):
    from rental_platform.services import calculate_dcf

    return calculate_dcf(
        years,
        DcfAssumptions(len(years), discount, exit_cap),
        initial_cash,
        loan,
        rate,
        term,
    )


def test_cash_sale_npv_and_annual_present_values():
    result = calculate([projection(1, 10_000, 10_000),
                        projection(2, 10_000, 10_000)])

    assert result.terminal_sale_value == pytest.approx(200_000)
    assert result.outstanding_loan_principal == 0
    assert result.terminal_proceeds == pytest.approx(200_000)
    assert [year.terminal_proceeds for year in result.years] == [0, 200_000]
    assert result.years[0].present_value == pytest.approx(10_000 / 1.05)
    assert result.years[1].present_value == pytest.approx(210_000 / 1.05**2)
    assert result.net_present_value == pytest.approx(
        -100_000 + 10_000 / 1.05 + 210_000 / 1.05**2
    )
    assert result.irr_pct == pytest.approx(50.0)
    assert result.status == "available"
    assert result.reasons == []


def test_financed_sale_subtracts_amortized_payoff():
    result = calculate([projection(1, 10_000, 8_000)],
                       loan=100_000, rate=0, term=10)

    assert result.terminal_sale_value == pytest.approx(200_000)
    assert result.outstanding_loan_principal == pytest.approx(90_000)
    assert result.terminal_proceeds == pytest.approx(110_000)
    assert result.net_present_value == pytest.approx(-100_000 + 118_000 / 1.05)
    assert result.irr_pct == pytest.approx(18)


@pytest.mark.parametrize(("initial_cash", "cash_flows", "noi"), [
    (100, [-10, -10], 0),
    (100, [230, -132], 0),
    (0, [-10, 20], 0),
])
def test_irr_unavailable_for_no_or_multiple_sign_changes_or_zero_investment(
    initial_cash, cash_flows, noi
):
    result = calculate([projection(i + 1, noi, cf) for i, cf in enumerate(cash_flows)],
                       initial_cash=initial_cash)
    assert result.net_present_value is not None
    assert result.irr_pct is None
    assert result.status == "unavailable"
    assert result.reasons


@pytest.mark.parametrize(("field", "value"), [
    ("exit_cap", None), ("discount", None), ("initial_cash", None),
    ("loan", None), ("rate", None), ("term", None),
])
def test_missing_assumptions_leave_dependent_outputs_unavailable(field, value):
    kwargs = dict(initial_cash=100_000, loan=100_000, rate=7.5, term=30,
                  discount=5, exit_cap=5)
    kwargs[field] = value
    result = calculate([projection(1, 10_000, 10_000)], **kwargs)
    if field != "discount":
        assert result.net_present_value is None
    else:
        assert result.irr_pct is not None
    if field in ("exit_cap", "loan", "rate", "term"):
        assert result.terminal_proceeds is None
    assert result.status == "unavailable"
    assert result.reasons


@pytest.mark.parametrize(("noi", "cash_flow"), [(None, 10), (100, None),
                                                (float("nan"), 10),
                                                (100, float("inf"))])
def test_missing_or_nonfinite_projection_values_are_unavailable(noi, cash_flow):
    result = calculate([projection(1, noi, cash_flow)])
    assert result.net_present_value is None
    assert result.irr_pct is None
    assert result.reasons


def test_missing_or_misaligned_projections_are_unavailable():
    from rental_platform.services import calculate_dcf

    assumptions = DcfAssumptions(2, 5, 5)
    for years in ([], [projection(2, 10, 10)],
                  [projection(2, 10, 10), projection(1, 10, 10)]):
        result = calculate_dcf(years, assumptions, 100, 0, None, None)
        assert result.net_present_value is None
        assert result.terminal_sale_value is None
        assert result.reasons


@pytest.mark.parametrize("final_noi", [0, -5_000])
def test_zero_and_negative_noi_remain_valid(final_noi):
    result = calculate([projection(1, final_noi, final_noi)])

    assert result.terminal_sale_value == pytest.approx(final_noi / 0.05)
    assert result.terminal_proceeds == pytest.approx(final_noi / 0.05)
    assert result.net_present_value is not None
    assert result.irr_pct is None


def test_tiny_exit_cap_with_unrepresentable_sale_is_unavailable():
    result = calculate([projection(1, 10_000, 10_000)], exit_cap=5e-324)
    assert result.terminal_sale_value is None
    assert result.terminal_proceeds is None
    assert result.net_present_value is None
    assert result.reasons


def test_intermediate_unknown_cash_flow_preserves_other_years():
    result = calculate([projection(1, 10_000, None),
                        projection(2, 10_000, 10_000)])
    assert result.terminal_sale_value == 200_000
    assert result.years[0].present_value is None
    assert result.years[1].present_value == pytest.approx(210_000 / 1.05**2)
    assert result.net_present_value is None
    assert result.irr_pct is None


def test_zero_discount_rate_does_not_discount_cash_flows():
    result = calculate([projection(1, 10_000, 10_000)], discount=0)
    assert result.years[0].present_value == 210_000
    assert result.net_present_value == 110_000


def test_unrepresentable_irr_is_unavailable_without_losing_npv():
    result = calculate([projection(1, 0, 1e308)], initial_cash=5e-324, discount=0)
    assert result.net_present_value == 1e308
    assert result.irr_pct is None
    assert result.reasons


@pytest.mark.parametrize(("initial_cash", "cash_flows"), [
    (1e308, [1]),
    (1e300, [1e-300, 1e-300]),
])
def test_irr_rounded_to_negative_one_is_unavailable(initial_cash, cash_flows):
    result = calculate(
        [projection(i + 1, 0, cf) for i, cf in enumerate(cash_flows)],
        initial_cash=initial_cash,
        discount=0,
    )

    assert result.net_present_value is not None
    assert result.irr_pct is None
    assert result.status == "unavailable"
    assert "IRR is unavailable" in result.reasons


def test_finite_irr_that_does_not_satisfy_cash_flow_equation_is_unavailable():
    cash_flows = [-1e204, -1e31, -1e-42, 1e56, 2e205]
    result = calculate(
        [projection(i + 1, 0, cf) for i, cf in enumerate(cash_flows)],
        initial_cash=1e64,
        discount=0,
    )

    assert result.net_present_value is not None
    assert result.irr_pct is None
    assert result.status == "unavailable"
    assert "IRR is unavailable" in result.reasons


def test_representable_extreme_irr_remains_available():
    result = calculate([projection(1, 0, 1e200)], initial_cash=1, discount=0)

    assert result.irr_pct == pytest.approx(1e202)
    assert result.status == "available"


def test_months_payoff_matches_known_amortization_and_year_function():
    from rental_platform.services.dcf_service import estimate_outstanding_principal_months as m

    assert m(100_000, 6, 30, 0) == 100_000
    assert m(100_000, 6, 30, 12) == pytest.approx(estimate_outstanding_principal(100_000, 6, 30, 1))
    assert m(100_000, 6, 30, 60) == pytest.approx(estimate_outstanding_principal(100_000, 6, 30, 5))
    # 100k, 6%, 30y: payment 599.55; balance after 6 payments is about 99,395.2
    assert m(100_000, 6, 30, 6) == pytest.approx(99_395.18, abs=0.01)


def test_months_payoff_edges():
    from rental_platform.services.dcf_service import estimate_outstanding_principal_months as m

    assert m(120_000, 0, 10, 60) == pytest.approx(60_000)
    assert m(100_000, 6, 10, 120) == 0 and m(100_000, 6, 10, 200) == 0
    assert m(0, None, None, 5) == 0
    assert m(None, 6, 30, 5) is None and m(100_000, None, 30, 5) is None and m(100_000, 6, None, 5) is None
    assert m(100_000, None, None, 0) == 100_000
    for bad in ((-1, 6, 30, 5), (100_000, -1, 30, 5), (100_000, 6, 0, 5), (100_000, 6, 30, -1), (100_000, 6, 30, 1.5), (100_000, 6, 30, True)):
        with pytest.raises(ValueError):
            m(*bad)
