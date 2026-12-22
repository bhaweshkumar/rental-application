from dataclasses import replace

import pytest

from rental_platform.models import RefinanceAssumptions, TaxOptimizationInputs
from rental_platform.services.dcf_service import estimate_outstanding_principal
from rental_platform.services.refinance_service import calculate_refinance_outputs
from rental_platform.services.tax_service import calculate_depreciation


def assumptions(**changes):
    base = RefinanceAssumptions(
        arv=300_000, refinance_ltv_pct=75, refinance_interest_rate_pct=7,
        stabilization_months=12, original_loan_payoff=150_000,
        closing_costs=5_000, initial_cash_invested=100_000,
    )
    return replace(base, **changes)


def test_baseline_outputs():
    out = calculate_refinance_outputs(assumptions())
    assert out.status == "available"
    assert out.new_loan_amount == pytest.approx(225_000)
    assert out.cash_pulled_out == pytest.approx(70_000)
    assert out.capital_remaining == pytest.approx(30_000)
    assert out.capital_remaining_status == "Capital remains"


def test_zero_closing_costs_increase_cash_out():
    out = calculate_refinance_outputs(assumptions(closing_costs=0))
    assert out.cash_pulled_out == pytest.approx(75_000)


@pytest.mark.parametrize(
    ("field", "unavailable"),
    [
        ("arv", ("new_loan", "cash_pulled_out", "capital_remaining")),
        ("original_loan_payoff", ("cash_pulled_out", "capital_remaining")),
        ("closing_costs", ("cash_pulled_out", "capital_remaining")),
        ("initial_cash_invested", ("capital_remaining",)),
    ],
)
def test_missing_inputs_leave_dependent_results_unavailable(field, unavailable):
    out = calculate_refinance_outputs(assumptions(**{field: None}))
    for name in unavailable:
        assert getattr(out, f"{name}_state") == "unavailable"
    assert out.status == "unavailable"
    assert out.reasons


def test_fresh_assumptions_are_unavailable():
    out = calculate_refinance_outputs(RefinanceAssumptions())
    assert out.capital_remaining_state == "unavailable"
    assert out.status == "unavailable"


def test_explicit_zeros_are_known():
    out = calculate_refinance_outputs(assumptions(
        arv=0, original_loan_payoff=0, closing_costs=0, initial_cash_invested=0
    ))
    assert out.new_loan_amount == 0
    assert out.cash_pulled_out == 0
    assert out.capital_remaining == 0
    assert out.status == "available"
    assert out.capital_remaining_status == "No capital remaining"


@pytest.mark.parametrize("cash", [70_000, 55_000])
def test_no_capital_remaining_for_zero_or_negative(cash):
    out = calculate_refinance_outputs(assumptions(initial_cash_invested=cash))
    assert out.capital_remaining == pytest.approx(cash - 70_000)
    assert out.capital_remaining_status == "No capital remaining"


def test_negative_cash_out_is_floored_with_reason():
    out = calculate_refinance_outputs(assumptions(original_loan_payoff=300_000))
    assert out.cash_pulled_out == 0
    assert out.cash_pulled_out_state == "known"
    assert any("floored at zero" in r for r in out.reasons)


def test_invalid_ltv_is_explained():
    out = calculate_refinance_outputs(assumptions(refinance_ltv_pct=101))
    assert out.new_loan_state == "invalid"
    assert out.status == "invalid"
    assert any("refinance_ltv_pct" in r for r in out.reasons)


def test_cost_seg_allocation_over_100_has_no_depreciation_values():
    inputs = TaxOptimizationInputs(
        enable_cost_segregation=True, cost_seg_5_year_pct=90, cost_seg_15_year_pct=20
    )
    out = calculate_depreciation(200_000, 27.5, inputs)
    assert out.status == "invalid"
    assert out.total_year_1_depreciation is None
    assert any("must sum to at most 100" in r for r in out.reasons)


def test_missing_purchase_basis_makes_depreciation_unavailable():
    out = calculate_depreciation(None, 27.5, TaxOptimizationInputs())
    assert out.status == "unavailable"
    assert out.total_year_1_depreciation is None


def test_original_payoff_estimate_after_one_year():
    assert estimate_outstanding_principal(120_000, 0, 10, 1) == pytest.approx(108_000)


def test_fractional_year_holding_period_is_rejected_not_rounded():
    # 18 months = 1.5 years; page disabled the estimate button instead of rounding.
    with pytest.raises(ValueError):
        estimate_outstanding_principal(120_000, 0, 10, 1.5)
