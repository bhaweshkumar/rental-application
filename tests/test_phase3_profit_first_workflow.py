import pytest
from streamlit.testing.v1 import AppTest

from rental_platform.models import DealProfile


def page(deal):
    app = AppTest.from_file(__file__)
    app.session_state["deal_profile"] = deal
    return app.run()


def deal_with_income():
    deal = DealProfile()
    deal.verdict_inputs.monthly_rent = 5_000
    deal.verdict_outputs.annual_operating_expenses = 43_000
    return deal


def test_renders_four_taps_underwriting_opex_and_sweep_guide():
    deal = deal_with_income()
    app = page(deal)
    assert not app.exception
    assert {s.label for s in app.slider} == {
        "Profit (%)", "Owner Pay (%)", "Tax (%)", "OpEx (%)",
    }
    metrics = {m.label: m.value for m in app.metric}
    assert metrics["Annual OpEx Limit"] == "$42,000"
    assert metrics["True Annual OpEx"] == "$43,000"
    text = " ".join(x.value for xs in (app.markdown, app.warning, app.caption) for x in xs)
    assert "Operationally Bloated" in text
    assert not app.success
    assert "Monthly $3,500.00" in text and "10th $1,750.00" in text and "25th $1,750.00" in text
    assert deal.profit_first_outputs.monthly_sweeps["opex"] == 3_500
    assert deal.profit_first_outputs.twice_monthly_sweeps["10th"]["opex"] == 1_750


def test_invalid_total_blocks_results_and_displays_all_field_names():
    deal = deal_with_income()
    app = page(deal)
    next(s for s in app.slider if s.label == "Profit (%)").set_value(6).run()
    assert not app.exception
    assert not app.success
    assert not app.metric
    assert deal.profit_first_outputs.profit_allocation is None
    text = " ".join(e.value for e in app.error)
    for label in ("Profit", "Owner Pay", "Tax", "OpEx"):
        assert label in text
    assert "101%" in text
    next(s for s in app.slider if s.label == "OpEx (%)").set_value(69).run()
    assert not app.exception
    assert deal.profit_first_outputs.opex_allocation == 41_400


@pytest.mark.parametrize("field", [
    "profit_tap_pct", "owners_pay_tap_pct", "tax_tap_pct", "opex_tap_pct",
])
def test_invalid_stored_tap_displays_field_error_instead_of_crashing(field):
    deal = deal_with_income()
    setattr(deal.profit_first_inputs, field, True)
    app = page(deal)
    assert not app.exception
    assert any(field in e.value for e in app.error)
    assert not app.success


@pytest.mark.parametrize("field", ["monthly_rent", "monthly_other_income"])
@pytest.mark.parametrize("value", [None, -1, True, float("nan"), float("inf")])
def test_unavailable_or_invalid_gross_is_not_success(field, value):
    deal = deal_with_income()
    setattr(deal.verdict_inputs, field, value)
    app = page(deal)
    assert not app.exception
    assert not app.success
    assert deal.profit_first_outputs.profit_allocation is None
    assert app.warning or app.error


@pytest.mark.parametrize("value", [None, -1, True, float("nan"), float("inf")])
def test_unavailable_or_invalid_opex_is_not_success(value):
    deal = deal_with_income()
    deal.verdict_outputs.annual_operating_expenses = value
    app = page(deal)
    assert not app.exception
    assert not app.success
    assert deal.profit_first_outputs.opex_status == "unavailable"
    assert app.warning or app.error
    assert {m.label: m.value for m in app.metric}["True Annual OpEx"] == "Unavailable"


def test_fresh_deal_has_unavailable_gross_and_no_success():
    deal = DealProfile()
    app = page(deal)
    assert not app.exception
    assert not app.success
    assert not app.metric
    assert deal.profit_first_outputs.profit_allocation is None
    assert any("gross revenue unavailable" in warning.value for warning in app.warning)


def test_zero_gross_clears_previous_allocations():
    deal = deal_with_income()
    app = page(deal)
    deal.verdict_inputs.monthly_rent = 0
    app.run()
    assert not app.exception
    assert not app.success
    assert not app.metric
    assert deal.profit_first_outputs.profit_allocation is None
    assert any("gross revenue unavailable" in warning.value for warning in app.warning)


def test_default_zero_opex_is_unavailable_with_positive_income():
    deal = DealProfile()
    deal.verdict_inputs.monthly_rent = 5_000
    app = page(deal)
    assert not app.exception
    assert not app.success
    assert deal.profit_first_outputs.opex_status == "unavailable"
    assert {m.label: m.value for m in app.metric}["True Annual OpEx"] == "Unavailable"
    assert any("OpEx status unavailable" in warning.value for warning in app.warning)


def test_income_change_recalculates_and_unavailable_income_clears_previous_result():
    deal = deal_with_income()
    deal.verdict_inputs.monthly_other_income = 100
    app = page(deal)
    assert deal.profit_first_outputs.opex_limit == 42_840
    deal.verdict_inputs.monthly_rent = None
    app.run()
    assert not app.exception
    assert not app.success
    assert deal.profit_first_outputs.opex_allocation is None


if __name__ == "__main__":
    from rental_platform.pages.profit_first_allocator import show_profit_first_allocator

    show_profit_first_allocator()
