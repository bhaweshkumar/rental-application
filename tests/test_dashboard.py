from pathlib import Path

from streamlit.testing.v1 import AppTest

from rental_platform.models import DealProfile
from rental_platform.services.crm_service import save_deals, update_deal_status


ROOT = Path(__file__).resolve().parents[1]


def test_empty_dashboard_offers_guided_start_and_distinguishes_history(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    test = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()

    assert not test.exception
    assert any("Your next step" in item.value for item in test.header)
    assert any(button.label == "Start an analysis" and button.proto.type == "primary"
               for button in test.button)
    assert any("history" in item.value.lower() and "unavailable" in item.value.lower()
               for item in test.warning)


def test_dashboard_labels_local_json_counts(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    save_deals([DealProfile(id="one", status="Closed")], "deals.json")
    test = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()

    assert not test.exception
    metrics = {item.label: item.value for item in test.metric}
    assert metrics["Local JSON records"] == "1"
    assert any("Closed: 1" in item.value for item in test.markdown)


def test_new_analysis_does_not_discard_current_deal_without_confirmation(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    test = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
    current = DealProfile(id="current")
    current.verdict_inputs.monthly_rent = 2100
    test.session_state["deal_profile"] = current
    test.run()

    assert any(item.proto.label == "Continue current deal" for item in test.get("page_link"))
    next(button for button in test.button if button.label == "Start a new analysis").click().run()
    assert test.session_state["deal_profile"].verdict_inputs.monthly_rent == 2100
    assert any("discard" in warning.value.lower() for warning in test.warning)
    next(button for button in test.button if button.label == "Keep current deal").click().run()
    assert test.session_state["deal_profile"].id == "current"


def test_dashboard_shows_recorded_local_activity(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    deal = DealProfile(id="one")
    deal.property_details.address = "123 Main St"
    save_deals([deal], "deals.json")
    update_deal_status("deals.json", deal.id, "Closed")

    test = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()

    assert any("123 Main St" in item.proto.label and "Closed" in item.proto.label
               for item in test.get("page_link"))
    assert any("Local JSON" in item.value for item in test.caption)


def test_tool_guide_explains_inputs_and_outputs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    test = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()

    assert len(test.expander) == 8
    for guide in test.expander:
        text = " ".join(item.value for item in guide.markdown)
        assert "Use when:" in text
        assert "Inputs:" in text
        assert "Output:" in text
        assert any(link.proto.label.startswith("Open ") for link in guide.get("page_link"))
