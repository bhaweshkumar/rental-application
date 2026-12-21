import importlib.util
from pathlib import Path
from unittest.mock import Mock

from streamlit.testing.v1 import AppTest

from rental_platform.models import DealProfile
from rental_platform.services.crm_service import save_deals
from rental_platform.session.state_manager import WIZARD_STEP_KEY, draft_key


ROOT = Path(__file__).resolve().parents[1]


def test_navigation_groups_keep_every_workflow_reachable(monkeypatch):
    spec = importlib.util.spec_from_file_location("streamlit_app", ROOT / "app.py")
    app = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(app)
    pages = {}
    monkeypatch.setattr(app.st, "set_page_config", lambda **kwargs: None)
    monkeypatch.setattr(app.st, "session_state", {})
    monkeypatch.setattr(app, "initialize_session_state", lambda: None)
    monkeypatch.setattr(app.st, "title", lambda *args: None)
    monkeypatch.setattr(app.st, "markdown", lambda *args: None)
    monkeypatch.setattr(
        app.st, "Page", lambda function, **kwargs: (function.__name__, kwargs)
    )
    monkeypatch.setattr(
        app.st, "navigation", lambda groups: pages.update(groups) or Mock()
    )

    app.main()

    assert list(pages) == [
        "Home", "Deals", "Analyze", "Advanced tools", "Reports", "Settings"
    ]
    assert pages["Home"][0][1]["default"] is True
    assert pages["Analyze"][0][0] == "show_deal_verdict_wizard"
    assert {page[0] for group in pages.values() for page in group} == {
        "show_dashboard", "show_crm_funnel", "show_property_comparison",
        "show_deal_verdict_wizard", "show_market_regulatory_intake",
        "show_acquisition_rehab_modeler", "show_capital_markets_simulator",
        "show_underwriting_engine", "show_proforma_generator",
        "show_tax_optimizer", "show_profit_first_allocator",
        "show_deal_summary_report", "show_settings_page",
    }


def test_start_over_requires_confirmation_and_preserves_draft():
    test = AppTest.from_file(str(ROOT / "tests/wizard_runner.py"))
    test.run()
    test.text_input(key=draft_key("address")).set_value("Unsaved address").run()
    test.session_state[WIZARD_STEP_KEY] = 4
    test.run()

    next(button for button in test.button if button.label == "Start Over").click().run()

    assert test.session_state["deal_profile"].property_details.address == "Unsaved address"
    assert any("discard" in warning.value.lower() for warning in test.warning)
    next(button for button in test.button if button.label == "Keep current deal").click().run()
    assert test.session_state["deal_profile"].property_details.address == "Unsaved address"
    next(button for button in test.button if button.label == "Start Over").click().run()
    next(button for button in test.button if button.label == "Discard and start over").click().run()
    assert test.session_state["deal_profile"].property_details.address == ""


def test_wizard_opens_without_streamlit_session_state_warning():
    test = AppTest.from_file(str(ROOT / "tests/wizard_runner.py")).run()

    assert not test.exception
    assert not any("created with a default value" in item.value for item in test.warning)


def test_loading_another_deal_requires_confirmation(tmp_path):
    saved = DealProfile(id="saved")
    saved.property_details.address = "Saved address"
    path = tmp_path / "deals.json"
    save_deals([saved], str(path))
    current = DealProfile(id="current")
    current.property_details.address = "Unsaved address"
    test = AppTest.from_file(str(ROOT / "tests/test_crm_funnel_page.py"))
    test.session_state["deal_profile"] = current
    test.session_state["crm_file"] = str(path)
    test.run()

    test.button(key="crm_load_saved").click().run()

    assert test.session_state["deal_profile"].id == "current"
    assert any("discard" in warning.value.lower() for warning in test.warning)
    next(button for button in test.button if button.label == "Keep current deal").click().run()
    assert test.session_state["deal_profile"].id == "current"
    test.button(key="crm_load_saved").click().run()
    next(button for button in test.button if button.label == "Discard and load deal").click().run()
    assert test.session_state["deal_profile"].id == "saved"
