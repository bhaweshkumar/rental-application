"""Pure service-level ports of the profit-first workflow behavior (no Streamlit)."""
import math

import pytest

from rental_platform.models import DealProfile, ProfitFirstInputs
from rental_platform.services.profit_first_service import calculate_profit_first_allocations
from rental_platform.services.verdict_service import (
    evaluate_deal_verdict,
    get_missing_fields_for_step,
)

TAP_FIELDS = ("profit_tap_pct", "owners_pay_tap_pct", "tax_tap_pct", "opex_tap_pct")


def taps(*values):
    inputs = ProfitFirstInputs()
    for field, value in zip(TAP_FIELDS, values):
        setattr(inputs, field, value)
    return inputs


def deal_with_income():
    deal = DealProfile()
    deal.verdict_inputs.monthly_rent = 5_000
    deal.expense_line_items.annual_property_taxes = 10_000
    deal.expense_line_items.annual_insurance = 9_000
    deal.expense_line_items.monthly_property_management = 1_000
    deal.expense_line_items.monthly_maintenance_reserve = 1_000
    deal.verdict_outputs.annual_operating_expenses = 43_000
    return deal


def test_four_taps_opex_limit_bloated_and_sweeps():
    out = calculate_profit_first_allocations(60_000, ProfitFirstInputs(), 43_000)
    assert out.opex_limit == 42_000
    assert out.opex_status == "Operationally Bloated"
    assert out.monthly_sweeps["opex"] == 3_500
    assert out.twice_monthly_sweeps["10th"]["opex"] == 1_750
    assert out.twice_monthly_sweeps["25th"]["opex"] == 1_750


def test_opex_at_or_below_limit_is_within_modeled_limit():
    out = calculate_profit_first_allocations(60_000, ProfitFirstInputs(), 42_000)
    assert out.opex_status == "Within modeled limit"


@pytest.mark.parametrize(
    ("monthly_rent", "values"),
    [
        (0.0025, (5, 15, 10, 70)),
        (0.001, (50, 50, 0, 0)),
        (0.0025, (25, 25, 25, 25)),
        (0.001, (0, 0, 0, 100)),
        (5_000.20, (5, 15, 10, 70)),
    ],
)
def test_annual_allocations_follow_taps_and_sum_to_gross(monthly_rent, values):
    gross = monthly_rent * 12
    out = calculate_profit_first_allocations(gross, taps(*values), 43_000)
    assert out.opex_allocation == pytest.approx(gross * values[3] / 100)
    assert out.profit_allocation == pytest.approx(gross * values[0] / 100)
    total = (out.profit_allocation + out.owners_pay_allocation
             + out.tax_allocation + out.opex_allocation)
    assert total == pytest.approx(gross)


def test_odd_cent_monthly_sweep_profit_value():
    out = calculate_profit_first_allocations(5_000.20 * 12, ProfitFirstInputs(), 43_000)
    assert out.monthly_sweeps["profit"] == pytest.approx(250.01)


def test_total_over_100_is_rejected_and_fixed_total_recomputes():
    with pytest.raises(ValueError, match="must total exactly 100%") as exc:
        calculate_profit_first_allocations(60_000, taps(6, 15, 10, 70))
    for field in TAP_FIELDS:
        assert field in str(exc.value)
    assert "101" in str(exc.value)
    out = calculate_profit_first_allocations(60_000, taps(6, 15, 10, 69), 43_000)
    assert out.opex_allocation == 41_400


@pytest.mark.parametrize("field", TAP_FIELDS)
@pytest.mark.parametrize("value", [True, -1, 101, float("nan"), float("inf"), "5", None])
def test_invalid_stored_tap_raises_with_field_name(field, value):
    inputs = ProfitFirstInputs()
    setattr(inputs, field, value)
    with pytest.raises(ValueError, match=field):
        calculate_profit_first_allocations(60_000, inputs)


@pytest.mark.parametrize("value", [-1, True, float("nan"), float("inf")])
def test_invalid_gross_is_rejected(value):
    with pytest.raises(ValueError, match="gross_income"):
        calculate_profit_first_allocations(value, ProfitFirstInputs())


def test_missing_gross_is_unavailable_with_no_allocations():
    out = calculate_profit_first_allocations(None, ProfitFirstInputs())
    assert out.profit_allocation is None
    assert out.opex_allocation is None
    assert out.opex_limit is None
    assert out.opex_status == "unavailable"
    assert out.monthly_sweeps is None


@pytest.mark.parametrize("value", [-1, True, float("nan"), float("inf")])
def test_invalid_true_opex_is_rejected(value):
    with pytest.raises(ValueError, match="true_opex"):
        calculate_profit_first_allocations(60_000, ProfitFirstInputs(), value)


def test_missing_true_opex_is_unavailable_status_but_allocations_present():
    out = calculate_profit_first_allocations(60_000, ProfitFirstInputs(), None)
    assert out.opex_status == "unavailable"
    assert out.opex_limit == 42_000


def test_income_change_recalculates_opex_limit():
    gross = (5_000 + 100) * 12
    out = calculate_profit_first_allocations(gross, ProfitFirstInputs(), 43_000)
    assert out.opex_limit == 42_840


@pytest.mark.parametrize("value", [None, True, "100", float("nan"), float("inf"), float("-inf")])
@pytest.mark.parametrize("field", [
    "annual_property_taxes", "annual_insurance", "monthly_hoa",
    "monthly_property_management", "monthly_maintenance_reserve",
    "monthly_owner_paid_utilities", "monthly_other_expenses",
])
def test_invalid_expense_line_item_reports_missing_expenses(field, value):
    deal = deal_with_income()
    setattr(deal.expense_line_items, field, value)
    assert field in get_missing_fields_for_step("expenses", deal)


def test_complete_expenses_have_nothing_missing():
    assert get_missing_fields_for_step("expenses", deal_with_income()) == []


def test_default_deal_expenses_are_entered_zeros_not_missing():
    assert get_missing_fields_for_step("expenses", DealProfile()) == []


@pytest.mark.parametrize("missing", ["annual_insurance", "monthly_hoa"])
def test_positive_partial_opex_reports_missing_expenses(missing):
    deal = deal_with_income()
    if missing == "monthly_hoa":
        deal.property_details.asset_type = "Condo"
        deal.expense_line_items.annual_property_taxes = 5_000
        deal.expense_line_items.monthly_hoa = None
    else:
        setattr(deal.expense_line_items, missing, None)
    deal.verdict_outputs = evaluate_deal_verdict(deal)
    assert deal.verdict_outputs.annual_operating_expenses is None
    assert missing in get_missing_fields_for_step("expenses", deal)
