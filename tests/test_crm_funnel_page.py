from streamlit.testing.v1 import AppTest

from rental_platform.models import DealProfile
from rental_platform.services.crm_service import save_deals
from tests.portfolio_test_support import PaginatedPortfolioClient


def _metrics(app):
    return {metric.label: metric.value for metric in app.metric}


def _available_backend(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCAL_DEALS_PATH", str(tmp_path / "deals.json"))
    class Client(PaginatedPortfolioClient):
        def list(self):
            return []

        def list_legacy_mappings(self, **kwargs):
            return {"items": [], "total": 0, "offset": 0, "snapshot": "stable",
                    "has_more": False, "complete": True, "next_offset": None}

    monkeypatch.setattr(
        "rental_platform.services.api_client.AssessmentApiClient.from_local_environment",
        lambda: Client(),
    )


def test_pipeline_identifies_its_local_data_source(tmp_path):
    app = AppTest.from_file(__file__, default_timeout=30)
    app.session_state["deal_profile"] = DealProfile(id="current")
    app.session_state["crm_file"] = str(tmp_path / "deals.json")

    app.run()

    assert not app.exception
    assert any("local JSON" in item.value and "backend" in item.value
               for item in app.caption)


def test_crm_pipeline_counts_and_status_transition(tmp_path, monkeypatch):
    _available_backend(monkeypatch, tmp_path)
    deals = [
        DealProfile(id="analysis", status="Analysis"),
        DealProfile(id="contracted", status="Under Contract"),
        DealProfile(id="closed", status="Closed"),
        DealProfile(id="rejected", status="Rejected"),
    ]
    deals[0].property_details.address = "123 Analysis St"
    deals[1].property_details.address = "456 Contract St"
    deals[2].property_details.address = "789 Closed St"
    deals[3].property_details.address = "321 Rejected St"
    filepath = tmp_path / "deals.json"
    save_deals(deals, str(filepath))

    app = AppTest.from_file(__file__, default_timeout=30)
    app.session_state["deal_profile"] = DealProfile(id="current")
    app.session_state["crm_file"] = str(filepath)
    app.run()

    assert not app.exception
    assert _metrics(app) == {
        "Saved Deals": "4",
        "Analysis": "1",
        "Under Contract": "1",
        "Closed": "1",
        "Rejected": "1",
    }

    app.selectbox(key="crm_status_analysis").select("Closed").run()
    app.button(key="crm_move_analysis").click().run()
    assert not app.exception

    reloaded = __import__(
        "rental_platform.services.crm_service",
        fromlist=["load_deals"],
    ).load_deals(str(filepath))
    updated = next(deal for deal in reloaded if deal.id == "analysis")
    assert updated.status == "Closed"
    assert _metrics(app)["Closed"] == "2"


def test_crm_displays_damaged_file_as_error_without_overwriting(tmp_path):
    filepath = tmp_path / "deals.json"
    filepath.write_bytes(b'[{broken')
    app = AppTest.from_file(__file__, default_timeout=30)
    app.session_state["deal_profile"] = DealProfile(id="current")
    app.session_state["crm_file"] = str(filepath)
    app.run()

    assert app.error
    assert not any("No saved deals" in item.value for item in app.info)
    assert filepath.read_bytes() == b'[{broken'


def test_crm_reports_failed_status_write(tmp_path, monkeypatch):
    _available_backend(monkeypatch, tmp_path)
    filepath = tmp_path / "deals.json"
    save_deals([DealProfile(id="saved")], str(filepath))
    before = filepath.read_bytes()
    app = AppTest.from_file(__file__, default_timeout=30)
    app.session_state["deal_profile"] = DealProfile(id="current")
    app.session_state["crm_file"] = str(filepath)
    app.run()

    def fail_replace(*args):
        raise OSError("rename failed")

    monkeypatch.setattr("rental_platform.services.crm_service.os.replace", fail_replace)
    app.selectbox(key="crm_status_saved").select("Closed").run()
    app.button(key="crm_move_saved").click().run()

    assert app.error
    assert not app.success
    assert filepath.read_bytes() == before


if __name__ == "__main__":
    import streamlit as st

    from rental_platform.pages.crm_funnel import show_crm_funnel
    from rental_platform.pages import crm_funnel
    from rental_platform.session import initialize_session_state

    initialize_session_state()
    crm_funnel.DEALS_FILE = st.session_state["crm_file"]
    show_crm_funnel()
