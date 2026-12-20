from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from rental_platform.models import DealProfile
from rental_platform.session.state_manager import WIZARD_STEP_KEY, draft_key


RUNNER = str(Path(__file__).parent / "market_wizard_runner.py")


def _setup():
    at = AppTest.from_file(RUNNER, default_timeout=30).run()
    assert not at.exception
    return at


def test_first_market_render_preserves_existing_verdict_vacancy():
    at = AppTest.from_file(RUNNER, default_timeout=30)
    deal = DealProfile()
    deal.verdict_inputs.vacancy_pct = 11.5
    at.session_state["deal_profile"] = deal
    at.run()
    assert not at.exception
    assert deal.verdict_inputs.vacancy_pct == 11.5


@pytest.mark.parametrize("override", [False, True])
def test_market_rerender_preserves_independent_verdict_vacancy(override):
    at = _setup()
    if override:
        at.checkbox(key="market_explicit_vacancy_override").check().run()
        at.number_input(key="market_vacancy_override").set_value(7.5).run()
    at.session_state["deal_profile"].verdict_inputs.vacancy_pct = 11.5

    at.run()
    assert not at.exception
    assert at.session_state["deal_profile"].verdict_inputs.vacancy_pct == 11.5
    at.text_input[0].set_value("123 Main Street").run()
    assert at.session_state["deal_profile"].verdict_inputs.vacancy_pct == 11.5


def test_market_changes_apply_defaults_and_explicit_overrides():
    at = _setup()
    at.selectbox[1].select("Recession").run()
    assert at.session_state["deal_profile"].verdict_inputs.vacancy_pct == 8
    at.checkbox(key="market_explicit_vacancy_override").check().run()
    at.number_input(key="market_vacancy_override").set_value(7.5).run()
    assert at.session_state["deal_profile"].verdict_inputs.vacancy_pct == 7.5
    at.selectbox[1].select("Recovery").run()
    assert at.session_state["deal_profile"].verdict_inputs.vacancy_pct == 7.5
    at.checkbox(key="market_explicit_vacancy_override").uncheck().run()
    assert at.session_state["deal_profile"].verdict_inputs.vacancy_pct == 5
    at.session_state["deal_profile"].verdict_inputs.vacancy_pct = 11.5
    at.selectbox[2].select("Texas").run()
    assert at.session_state["deal_profile"].verdict_inputs.vacancy_pct == 5


@pytest.mark.parametrize("vacancy", [7.5, 27.5])
def test_fractional_market_override_survives_wizard_navigation(vacancy):
    at = _setup()
    at.checkbox(key="market_explicit_vacancy_override").check().run()
    at.number_input(key="market_vacancy_override").set_value(vacancy).run()
    at.session_state["test_page"] = "wizard"
    at.session_state[WIZARD_STEP_KEY] = 1
    at.run()
    assert not at.exception
    assert at.slider(key=draft_key("vacancy_pct")).value == vacancy
    at.number_input(key=draft_key("monthly_rent")).set_value(2500.0).run()
    assert at.session_state["deal_profile"].verdict_inputs.vacancy_pct == vacancy
    at.slider(key=draft_key("vacancy_pct")).set_value(6.75).run()
    assert at.session_state["deal_profile"].verdict_inputs.vacancy_pct == 6.75
    at.session_state["test_page"] = "market"
    at.run()
    assert not at.exception
    assert at.session_state["deal_profile"].verdict_inputs.vacancy_pct == 6.75
