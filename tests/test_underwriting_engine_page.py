import pytest
from streamlit.testing.v1 import AppTest

from rental_platform.models import DealProfile


@pytest.mark.parametrize("vacancy", [0.0, 7.25, 31.25, 100.0])
def test_underwriting_preserves_and_updates_fractional_vacancy(vacancy):
    at = AppTest.from_string(
        """
from rental_platform.pages.underwriting_engine import show_underwriting_engine
show_underwriting_engine()
"""
    )
    deal = DealProfile()
    deal.capital_markets_details.annual_debt_service = 12000
    deal.verdict_inputs.vacancy_pct = vacancy
    at.session_state["deal_profile"] = deal

    at.run()
    assert not at.exception
    assert at.slider[0].value == vacancy
    assert at.slider[0].min == 0.0
    assert at.slider[0].max == 100.0
    assert at.slider[0].step == 0.01
    assert deal.verdict_inputs.vacancy_pct == vacancy

    at.slider[0].set_value(8.25).run()
    assert not at.exception
    assert at.slider[0].value == 8.25
    assert deal.verdict_inputs.vacancy_pct == 8.25
    assert isinstance(deal.verdict_inputs.vacancy_pct, float)
    assert deal.property_details.vacancy_override == 8.25
    assert deal.property_details.vacancy_override_pct == 8.25
    assert deal.property_details.vacancy_is_override


@pytest.mark.parametrize(("expenses", "expected"), [(0, "$0/yr"), (1200, "$-1,200/yr")])
def test_scorecard_shows_nonpositive_noi_at_full_vacancy(expenses, expected):
    at = AppTest.from_string("""
from rental_platform.pages.underwriting_engine import show_underwriting_engine
show_underwriting_engine()
""")
    deal = DealProfile()
    deal.capital_markets_details.annual_debt_service = 12000
    deal.verdict_inputs.vacancy_pct = 100
    deal.expense_line_items.annual_insurance = expenses
    at.session_state["deal_profile"] = deal
    at.run()
    assert not at.exception
    assert {m.label: m.value for m in at.metric}["Net Operating Income (NOI)"] == expected


def test_invalid_expenses_make_underwriting_unavailable_on_repeated_renders():
    at = AppTest.from_string("""
from rental_platform.pages.underwriting_engine import show_underwriting_engine
show_underwriting_engine()
""")
    deal = DealProfile()
    deal.capital_markets_details.annual_debt_service = 12000
    deal.expense_line_items.monthly_hoa = -1
    at.session_state["deal_profile"] = deal

    at.run().run()

    assert not at.exception
    assert any("unavailable" in warning.value.lower() for warning in at.warning)
    assert not at.success
    assert not at.metric
