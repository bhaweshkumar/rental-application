from pathlib import Path

from streamlit.testing.v1 import AppTest

from rental_platform.models import DealProfile
from rental_platform.services.api_client import AssessmentApiError
from rental_platform.services.crm_service import save_deals

ROOT = Path(__file__).resolve().parents[1]


def _unavailable():
    raise AssessmentApiError("Unavailable")


def test_offline_pipeline_never_writes_local_records(tmp_path, monkeypatch):
    path = tmp_path / "deals.json"
    save_deals([DealProfile(id="local")], str(path))
    before = path.read_bytes()
    monkeypatch.setattr(
        "rental_platform.services.api_client.AssessmentApiClient.from_local_environment",
        _unavailable,
    )
    app = AppTest.from_file(str(ROOT / "tests/test_crm_funnel_page.py"))
    app.session_state["deal_profile"] = DealProfile(id="local")
    app.session_state["crm_file"] = str(path)
    app.run()
    assert not app.exception
    assert any("unavailable" in item.value.lower() for item in app.error)
    assert all(button.disabled for button in app.button if button.label in {"Move", "Save Deal"})
    assert path.read_bytes() == before


def test_dashboard_displays_backend_activity_and_deal_identity(tmp_path, monkeypatch):
    class Client:
        def list_legacy_mappings(self, **kwargs):
            return {"items": [], "total": 0, "offset": 0, "snapshot": "v1",
                    "has_more": False, "complete": True, "next_offset": None}

        def list(self):
            return [{"id": "server-id", "address": "Backend Lane", "revision": 1,
                     "status": "analysis", "deal_data": {}, "source": {"kind": "backend"}}]

        def list_activity(self, **kwargs):
            return {"items": [{"id": "event", "deal_id": "server-id",
                               "event_type": "analysis_saved", "source_record_id": "snapshot-id",
                               "created_at": "2026-12-20T12:00:00+00:00"}],
                    "has_more": False, "next_offset": None}

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "rental_platform.services.api_client.AssessmentApiClient.from_local_environment",
        lambda: Client(),
    )
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert not app.exception
    text = " ".join(item.value for item in [*app.markdown, *app.caption])
    assert "Backend Lane" in text
    assert "2026-12-20" in text
    assert any("history" in button.label.lower() for button in app.button)
