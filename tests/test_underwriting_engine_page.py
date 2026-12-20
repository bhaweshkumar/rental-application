import pytest
from streamlit.testing.v1 import AppTest

from rental_platform.models import DealProfile


@pytest.mark.parametrize("vacancy", [7.5, 27.5])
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
    assert at.slider[0].step == 0.5
    assert deal.verdict_inputs.vacancy_pct == vacancy

    at.slider[0].set_value(8.5).run()
    assert not at.exception
    assert at.slider[0].value == 8.5
    assert deal.verdict_inputs.vacancy_pct == 8.5
    assert isinstance(deal.verdict_inputs.vacancy_pct, float)
