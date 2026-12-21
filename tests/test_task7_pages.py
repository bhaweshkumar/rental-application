from pathlib import Path
import json

from streamlit.testing.v1 import AppTest

from rental_platform.models import DealProfile
from rental_platform.services.api_client import AssessmentApiConflict, AssessmentApiError
from rental_platform.services.crm_service import save_deals
from tests.portfolio_test_support import PaginatedPortfolioClient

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
    class Client(PaginatedPortfolioClient):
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


def test_status_activity_opens_its_deal_not_analysis_history(tmp_path, monkeypatch):
    class Client(PaginatedPortfolioClient):
        def list_legacy_mappings(self, **kwargs):
            return {"items": [], "total": 0, "offset": 0, "snapshot": "v1",
                    "has_more": False, "complete": True, "next_offset": None}

        def list(self):
            return [{"id": "server-id", "address": "Backend Lane", "revision": 2,
                     "status": "closed", "deal_data": {}, "source": {"kind": "backend"}}]

        def list_activity(self, **kwargs):
            return {"items": [{"id": "event", "deal_id": "server-id",
                               "event_type": "status_changed", "new_status": "closed",
                               "created_at": "2026-12-20T12:00:00+00:00"}]}

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "rental_platform.services.api_client.AssessmentApiClient.from_local_environment",
        lambda: Client(),
    )
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    app.button(key="home_activity_0").click().run()
    assert app.session_state["crm_focus_id"] == "server-id"


def test_backend_status_retry_reuses_operation_and_preserves_draft(tmp_path, monkeypatch):
    class Client(PaginatedPortfolioClient):
        def __init__(self):
            self.calls = []
            self.status = "analysis"
            self.revision = 3

        def list_legacy_mappings(self, **kwargs):
            return {"items": [], "total": 0, "offset": 0, "snapshot": "v1",
                    "has_more": False, "complete": True, "next_offset": None}

        def list(self):
            return [{"id": "server-id", "address": "Backend Lane", "revision": self.revision,
                     "status": self.status, "deal_data": {}, "source": {"kind": "backend"}}]

        def update_status(self, deal_id, status, *, expected_revision, operation_id):
            self.calls.append((deal_id, status, expected_revision, operation_id))
            if len(self.calls) == 1:
                raise AssessmentApiError("Unavailable")
            if len(self.calls) == 2:
                return {"id": deal_id, "status": status}
            self.status = status
            self.revision += 1
            return {"id": deal_id, "status": status, "revision": self.revision}

    client = Client()
    monkeypatch.setattr(
        "rental_platform.services.api_client.AssessmentApiClient.from_local_environment",
        lambda: client,
    )
    app = AppTest.from_file(str(ROOT / "tests/test_crm_funnel_page.py"))
    app.session_state["deal_profile"] = DealProfile(id="draft")
    app.session_state["crm_file"] = str(tmp_path / "deals.json")
    app.run()
    app.selectbox(key="backend_status_server-id").select("Closed").run()
    app.button(key="backend_move_server-id").click().run()
    assert app.error and not app.success
    assert app.session_state["deal_profile"].id == "draft"
    app.button(key="backend_move_server-id").click().run()
    assert app.error and not app.success
    app.button(key="backend_move_server-id").click().run()
    assert client.calls[0] == client.calls[1] == client.calls[2]
    assert client.calls[0][2] == 3
    assert client.status == "closed"


def test_decision_activity_selects_its_deal_history_without_replacing_draft(tmp_path, monkeypatch):
    class Client(PaginatedPortfolioClient):
        def list_legacy_mappings(self, **kwargs):
            return {"items": [], "total": 0, "offset": 0, "snapshot": "v1",
                    "has_more": False, "complete": True, "next_offset": None}

        def list(self):
            return [self.get("server-id")]

        def get(self, deal_id):
            return {"id": deal_id, "address": "Backend Lane", "revision": 3,
                    "status": "analysis", "deal_data": {}}

        def list_activity(self, **kwargs):
            return {"items": [{"id": "event", "deal_id": "server-id",
                               "event_type": "decision_recorded", "source_record_id": "decision-2",
                               "created_at": "2026-12-20T12:00:00+00:00"}]}

        def list_analyses(self, deal_id, **kwargs):
            return {"items": [], "has_more": False}

        def list_decisions(self, deal_id):
            return [{"id": "decision-2", "decision_type": "pass", "computed_at": "2026-12-20T12:00:00+00:00"}]

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "rental_platform.services.api_client.AssessmentApiClient.from_local_environment",
        lambda: Client(),
    )
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
    app.session_state["deal_profile"] = DealProfile(id="draft")
    app.run()
    app.button(key="home_activity_0").click().run()
    assert app.session_state["wizard_history_view"]["id"] == "server-id"
    assert app.session_state["wizard_history_focus_decision_id"] == "decision-2"
    assert app.session_state["deal_profile"].id == "draft"


def test_deleted_import_mapping_keeps_local_copy_readable_and_read_only(tmp_path, monkeypatch):
    class Client(PaginatedPortfolioClient):
        def list_legacy_mappings(self, **kwargs):
            return {"items": [{"legacy_id": "legacy", "deal_id": "hidden", "deleted": True, "archived": False}],
                    "total": 1, "offset": 0, "snapshot": "v1",
                    "has_more": False, "complete": True, "next_offset": None}

        def list(self):
            return []

    path = tmp_path / "deals.json"
    save_deals([DealProfile(id="legacy")], str(path))
    before = path.read_bytes()
    monkeypatch.setattr(
        "rental_platform.services.api_client.AssessmentApiClient.from_local_environment",
        lambda: Client(),
    )
    app = AppTest.from_file(str(ROOT / "tests/test_crm_funnel_page.py"))
    app.session_state["deal_profile"] = DealProfile(id="draft")
    app.session_state["crm_file"] = str(path)
    app.run()
    assert any("legacy" in caption.value and "deleted" in caption.value.lower()
               for caption in app.caption)
    assert not any(button.key == "crm_move_legacy" for button in app.button)
    assert path.read_bytes() == before


def test_focused_backend_deal_is_loaded_when_missing_from_list(tmp_path, monkeypatch):
    class Client(PaginatedPortfolioClient):
        def list_legacy_mappings(self, **kwargs):
            return {"items": [], "total": 0, "offset": 0, "snapshot": "v1",
                    "has_more": False, "complete": True, "next_offset": None}

        def list(self):
            return []

        def get(self, deal_id):
            return {"id": deal_id, "address": "Older Backend Deal", "revision": 2,
                    "status": "closed", "deal_data": {}}

    monkeypatch.setattr(
        "rental_platform.services.api_client.AssessmentApiClient.from_local_environment",
        lambda: Client(),
    )
    app = AppTest.from_file(str(ROOT / "tests/test_crm_funnel_page.py"))
    app.session_state["deal_profile"] = DealProfile(id="draft")
    app.session_state["crm_file"] = str(tmp_path / "deals.json")
    app.session_state["crm_focus_id"] = "older-id"
    app.run()
    assert any("Older Backend Deal" in item.value for item in app.markdown)
    assert any(button.key == "backend_history_older-id" for button in app.button)
    assert app.button(key="backend_move_older-id").disabled


def test_analysis_activity_selects_exact_saved_analysis(tmp_path, monkeypatch):
    class Client(PaginatedPortfolioClient):
        def list_legacy_mappings(self, **kwargs):
            return {"items": [], "total": 0, "offset": 0, "snapshot": "v1",
                    "has_more": False, "complete": True, "next_offset": None}

        def list(self):
            return [self.get("server-id")]

        def get(self, deal_id):
            return {"id": deal_id, "address": "Backend Lane", "revision": 3,
                    "status": "analysis", "deal_data": {}}

        def list_activity(self, **kwargs):
            return {"items": [{"id": "event", "deal_id": "server-id",
                               "event_type": "analysis_saved", "source_record_id": "second",
                               "created_at": "2026-12-20T12:00:00+00:00"}]}

        def list_analyses(self, deal_id, **kwargs):
            return {"items": [{"id": x, "deal_id": deal_id, "assessment_revision": 1,
                               "payload": {}} for x in ("first", "second")],
                    "has_more": False}

        def list_decisions(self, deal_id):
            return []

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "rental_platform.services.api_client.AssessmentApiClient.from_local_environment",
        lambda: Client(),
    )
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
    app.session_state["deal_profile"] = DealProfile(id="draft")
    app.run()
    app.button(key="home_activity_0").click().run()
    assert app.session_state["wizard_history_view"]["id"] == "server-id"
    assert app.session_state["wizard_history_analysis_choice"] == 1
    assert app.session_state["deal_profile"].id == "draft"


def test_dashboard_reports_malformed_local_activity(tmp_path, monkeypatch):
    class Client(PaginatedPortfolioClient):
        def list_legacy_mappings(self, **kwargs):
            return {"items": [], "total": 0, "offset": 0, "snapshot": "v1",
                    "has_more": False, "complete": True, "next_offset": None}

        def list(self):
            return []

        def list_activity(self, **kwargs):
            return {"items": [], "has_more": False, "next_offset": None}

    record = {"id": "local", "property_details": {}, "other_details": {"_rental_activity": "damaged"}}
    (tmp_path / "deals.json").write_text(json.dumps([record]))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "rental_platform.services.api_client.AssessmentApiClient.from_local_environment",
        lambda: Client(),
    )
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert any("activity" in item.value.lower() and "could not" in item.value.lower()
               for item in app.error)


def test_pipeline_imports_selected_mixed_records_and_retry_keeps_source(tmp_path, monkeypatch):
    class Client(PaginatedPortfolioClient):
        def __init__(self):
            self.calls = []

        def list_legacy_mappings(self, **kwargs):
            return {"items": [], "total": 0, "offset": 0, "snapshot": "v1",
                    "has_more": False, "complete": True, "next_offset": None}

        def list(self):
            return []

        def import_deals(self, selected, *, source_path=None):
            self.calls.append(selected)
            first = "imported" if len(self.calls) == 1 else "duplicate"
            return {"counts": {"imported": int(first == "imported"),
                               "duplicate": int(first == "duplicate"), "failed": 1, "conflicting": 0},
                    "results": [{"legacy_id": "good", "index": 0, "outcome": first,
                                 "deal_id": "server-id", "reason": None},
                                {"legacy_id": "bad", "index": 1, "outcome": "failed",
                                 "reason": "Invalid property"}]}

    client = Client()
    path = tmp_path / "deals.json"
    records = [{"id": "good", "property_details": {"address": "Good"}, "unknown": 0},
               {"id": "bad", "property_details": "invalid"}]
    original = json.dumps(records, indent=3).encode()
    path.write_bytes(original)
    monkeypatch.setattr(
        "rental_platform.services.api_client.AssessmentApiClient.from_local_environment",
        lambda: client,
    )
    app = AppTest.from_file(str(ROOT / "tests/test_crm_funnel_page.py"))
    app.session_state["deal_profile"] = DealProfile(id="draft")
    app.session_state["crm_file"] = str(path)
    app.run()
    app.multiselect[0].set_value(["good", "bad"]).run()
    next(button for button in app.button if button.label == "Import selected").click().run()
    assert any("good: imported" in item.value for item in app.markdown)
    assert any("bad: failed" in item.value for item in app.markdown)
    next(button for button in app.button if button.label == "Import selected").click().run()
    assert any("good: duplicate" in item.value for item in app.markdown)
    assert client.calls[0] == client.calls[1]
    assert path.read_bytes() == original


def test_damaged_local_json_does_not_hide_backend_deals(tmp_path, monkeypatch):
    class Client(PaginatedPortfolioClient):
        def list_legacy_mappings(self, **kwargs):
            return {"items": [], "total": 0, "offset": 0, "snapshot": "v1",
                    "has_more": False, "complete": True, "next_offset": None}

        def list(self):
            return [{"id": "backend", "revision": 1, "status": "analysis",
                     "address": "Backend Lane", "deal_data": {"id": "backend-model"}}]

    path = tmp_path / "deals.json"
    original = b"[broken"
    path.write_bytes(original)
    monkeypatch.setattr(
        "rental_platform.services.api_client.AssessmentApiClient.from_local_environment",
        lambda: Client(),
    )
    app = AppTest.from_file(str(ROOT / "tests/test_crm_funnel_page.py"))
    app.session_state["deal_profile"] = DealProfile(id="draft")
    app.session_state["crm_file"] = str(path)
    app.run()
    assert app.error
    assert any("Backend Lane" in item.value for item in app.markdown)
    assert path.read_bytes() == original


def test_dashboard_does_not_invent_pipeline_status_for_unknown_local_record(tmp_path, monkeypatch):
    class Client(PaginatedPortfolioClient):
        def list_legacy_mappings(self, **kwargs):
            return {"items": [], "total": 0, "offset": 0, "snapshot": "v1",
                    "has_more": False, "complete": True, "next_offset": None}

        def list(self):
            return []

        def list_activity(self, **kwargs):
            return {"items": [], "has_more": False}

    (tmp_path / "deals.json").write_text(json.dumps([
        {"id": "local", "status": "unrecognized", "property_details": {}}]))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "rental_platform.services.api_client.AssessmentApiClient.from_local_environment",
        lambda: Client(),
    )
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    text = " ".join(item.value for item in app.markdown)
    assert "Analysis: 0" in text and "Unknown: 1" in text


def test_pipeline_handles_malformed_backend_status(tmp_path, monkeypatch):
    class Client(PaginatedPortfolioClient):
        def list_legacy_mappings(self, **kwargs):
            return {"items": [], "total": 0, "offset": 0, "snapshot": "v1",
                    "has_more": False, "complete": True, "next_offset": None}

        def list(self):
            return [{"id": "backend", "revision": 1, "status": [],
                     "address": "Backend Lane", "deal_data": {"id": "backend-model"}}]

    monkeypatch.setattr(
        "rental_platform.services.api_client.AssessmentApiClient.from_local_environment",
        lambda: Client(),
    )
    app = AppTest.from_file(str(ROOT / "tests/test_crm_funnel_page.py"))
    app.session_state["deal_profile"] = DealProfile(id="draft")
    app.session_state["crm_file"] = str(tmp_path / "deals.json")
    app.run()
    assert not app.exception
    assert any("status or revision unavailable" in item.value for item in app.error)


def test_backend_status_conflict_offers_reload_without_losing_draft(tmp_path, monkeypatch):
    class Client(PaginatedPortfolioClient):
        def list_legacy_mappings(self, **kwargs):
            return {"items": [], "total": 0, "offset": 0, "snapshot": "v1",
                    "has_more": False, "complete": True, "next_offset": None}

        def list(self):
            return [{"id": "server-id", "revision": 3, "status": "analysis", "deal_data": {}}]

        def update_status(self, *args, **kwargs):
            raise AssessmentApiConflict("Revision changed")

        def get(self, deal_id):
            return {"id": deal_id, "revision": 4, "status": "under_contract"}

    monkeypatch.setattr(
        "rental_platform.services.api_client.AssessmentApiClient.from_local_environment",
        lambda: Client(),
    )
    app = AppTest.from_file(str(ROOT / "tests/test_crm_funnel_page.py"))
    app.session_state["deal_profile"] = DealProfile(id="draft")
    app.session_state["crm_file"] = str(tmp_path / "deals.json")
    app.run()
    app.selectbox(key="backend_status_server-id").select("Closed").run()
    app.button(key="backend_move_server-id").click().run()
    assert app.error
    app.button(key="backend_reload_server-id").click().run()
    assert "backend_status_pending_server-id" not in app.session_state
    assert app.session_state["deal_profile"].id == "draft"
