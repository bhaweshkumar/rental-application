import pytest

from rental_platform.models import RefinanceAssumptions, RefinanceOutputs
from rental_platform.services.refinance_service import calculate_refinance_outputs


def test_calculates_new_loan_cash_pulled_and_remaining_capital():
    result = calculate_refinance_outputs(
        RefinanceAssumptions(
            arv=300_000,
            refinance_ltv_pct=75,
            original_loan_payoff=150_000,
            closing_costs=5_000,
            initial_cash_invested=55_000,
        )
    )

    assert result == RefinanceOutputs(
        new_loan_amount=225_000,
        cash_pulled_out=70_000,
        capital_remaining=-15_000,
        new_loan_state="known",
        cash_pulled_out_state="known",
        capital_remaining_state="known",
        capital_remaining_status="No capital remaining",
        status="available",
    )


@pytest.mark.parametrize(
    ("missing_field", "expected_values"),
    [
        ("arv", (None, None, None)),
        ("refinance_ltv_pct", (None, None, None)),
        ("original_loan_payoff", (225_000, None, None)),
        ("closing_costs", (225_000, None, None)),
        ("initial_cash_invested", (225_000, 70_000, None)),
    ],
)
def test_unknown_inputs_remain_unavailable(missing_field, expected_values):
    values = {
        "arv": 300_000,
        "refinance_ltv_pct": 75,
        "original_loan_payoff": 150_000,
        "closing_costs": 5_000,
        "initial_cash_invested": 55_000,
    }
    values[missing_field] = None

    result = calculate_refinance_outputs(RefinanceAssumptions(**values))

    assert (
        result.new_loan_amount,
        result.cash_pulled_out,
        result.capital_remaining,
    ) == expected_values
    assert "unavailable" in {
        result.new_loan_state,
        result.cash_pulled_out_state,
        result.capital_remaining_state,
    }


def test_explicit_zero_inputs_are_known_values():
    result = calculate_refinance_outputs(
        RefinanceAssumptions(
            arv=0,
            refinance_ltv_pct=0,
            original_loan_payoff=0,
            closing_costs=0,
            initial_cash_invested=0,
        )
    )

    assert result.new_loan_amount == 0
    assert result.cash_pulled_out == 0
    assert result.capital_remaining == 0
    assert result.new_loan_state == "known"
    assert result.cash_pulled_out_state == "known"
    assert result.capital_remaining_state == "known"
    assert result.capital_remaining_status == "No capital remaining"


def test_cash_pulled_out_is_floored_at_zero():
    result = calculate_refinance_outputs(
        RefinanceAssumptions(
            arv=100_000,
            refinance_ltv_pct=50,
            original_loan_payoff=60_000,
            closing_costs=5_000,
            initial_cash_invested=25_000,
        )
    )

    assert result.cash_pulled_out == 0
    assert result.capital_remaining == 25_000
    assert result.capital_remaining_status == "Capital remains"
    assert any("floored at zero" in reason for reason in result.reasons)


@pytest.mark.parametrize(
    ("initial_cash", "expected_remaining", "expected_status"),
    [
        (100_000, 30_000, "Capital remains"),
        (70_000, 0, "No capital remaining"),
        (50_000, -20_000, "No capital remaining"),
    ],
)
def test_capital_remaining_status(initial_cash, expected_remaining, expected_status):
    result = calculate_refinance_outputs(
        RefinanceAssumptions(
            arv=300_000,
            refinance_ltv_pct=75,
            original_loan_payoff=150_000,
            closing_costs=5_000,
            initial_cash_invested=initial_cash,
        )
    )

    assert result.capital_remaining == expected_remaining
    assert result.capital_remaining_status == expected_status


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("arv", -1),
        ("refinance_ltv_pct", -1),
        ("refinance_ltv_pct", 101),
        ("original_loan_payoff", -1),
        ("closing_costs", -1),
        ("initial_cash_invested", -1),
    ],
)
def test_invalid_inputs_mark_dependent_outputs_invalid(field, value):
    values = {
        "arv": 300_000,
        "refinance_ltv_pct": 75,
        "original_loan_payoff": 150_000,
        "closing_costs": 5_000,
        "initial_cash_invested": 55_000,
    }
    values[field] = value

    result = calculate_refinance_outputs(RefinanceAssumptions(**values))

    assert result.status == "invalid"
    assert any(field in reason for reason in result.reasons)
    if field in {"arv", "refinance_ltv_pct"}:
        assert result.new_loan_amount is None
        assert result.new_loan_state == "invalid"
    if field in {"original_loan_payoff", "closing_costs"}:
        assert result.cash_pulled_out is None
        assert result.cash_pulled_out_state == "invalid"
    if field == "initial_cash_invested":
        assert result.capital_remaining is None
        assert result.capital_remaining_state == "invalid"
