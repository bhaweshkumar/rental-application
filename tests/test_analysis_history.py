"""Regression coverage for explicit analysis persistence in the wizard."""
from pathlib import Path
import copy
from io import BytesIO
from urllib.error import HTTPError
from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from rental_platform.services.api_client import (
    AssessmentApiClient,
    AssessmentApiError,
)
from rental_platform.models import DealProfile


RUNNER = str(Path(__file__).parent / "wizard_runner.py")


def test_wizard_explicit_save_without_credential_preserves_draft(monkeypatch):
    monkeypatch.delenv("LOCAL_CREDENTIAL_PATH", raising=False)
    app = AppTest.from_file(RUNNER, default_timeout=30).run()
    app.session_state["deal_wizard_step"] = 4
    app.run()
    original_id = app.session_state["deal_profile"].id
    save = next(button for button in app.button if button.label == "Save analysis")
    save.click().run()
    assert app.session_state["deal_profile"].id == original_id
    assert app.error
    assert not any("saved" in item.value.lower() for item in app.success)


def test_wizard_checks_configured_local_source_before_creating_backend_deal(tmp_path, monkeypatch):
    from rental_platform.services.crm_service import save_deals
    source = tmp_path / "configured.json"
    monkeypatch.setenv("LOCAL_DEALS_PATH", str(source))
    profile = DealProfile(id="local-draft")
    save_deals([profile], str(source))
    app = AppTest.from_file(RUNNER, default_timeout=30).run()
    app.session_state["deal_profile"] = profile
    app.session_state["deal_wizard_step"] = 4
    app.run()
    next(button for button in app.button if button.label == "Save analysis").click().run()
    assert any("local JSON deal" in item.value for item in app.error)
    assert not app.success


def test_api_client_fails_closed_without_credential():
    client = AssessmentApiClient()
    with patch("rental_platform.services.api_client.urlopen") as send:
        with pytest.raises(AssessmentApiError):
            client.list()
    send.assert_not_called()


def test_api_client_rejects_nonlocal_destinations():
    with pytest.raises(AssessmentApiError):
        AssessmentApiClient("http://example.invalid", credential="secret")


@pytest.mark.parametrize("body", [b"not-json", b"[]", b'{"success": true}'])
def test_api_client_rejects_malformed_response_without_leaking_payload(body):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return body

    client = AssessmentApiClient(credential="secret")
    with patch("rental_platform.services.api_client.urlopen", return_value=Response()):
        with pytest.raises(AssessmentApiError) as error:
            client.create({"deal_data": {"rent": "private-financial-data"}})
    assert "private-financial-data" not in str(error.value)
    assert "secret" not in str(error.value)


def test_api_client_reads_only_explicit_private_credential_file(tmp_path, monkeypatch):
    credential = tmp_path / "credential"
    credential.write_text("test-local-secret", encoding="utf-8")
    credential.chmod(0o600)
    monkeypatch.setenv("LOCAL_CREDENTIAL_PATH", str(credential))
    client = AssessmentApiClient.from_local_environment()
    assert client.credential == "test-local-secret"
    credential.chmod(0o644)
    with pytest.raises(AssessmentApiError):
        AssessmentApiClient.from_local_environment()


def test_api_client_does_not_expose_http_response_body():
    client = AssessmentApiClient(credential="secret")
    response = BytesIO(b'{"error":{"detail":"private-financial-data secret"}}')
    error = HTTPError("http://127.0.0.1:8000", 409, "conflict", {}, response)
    with patch("rental_platform.services.api_client.urlopen", side_effect=error):
        with pytest.raises(AssessmentApiError) as result:
            client.list()
    assert "private-financial-data" not in str(result.value)
    assert "secret" not in str(result.value)


def test_api_client_never_follows_redirects():
    from rental_platform.services.api_client import _RejectRedirects

    assert _RejectRedirects().redirect_request(
        None, None, 302, "Found", {}, "http://example.invalid"
    ) is None


def test_snapshot_contains_unmodified_input_nulls_results_and_availability():
    from rental_platform.services.analysis_history import make_snapshot

    deal = DealProfile()
    deal.verdict_inputs.rent_ready_repairs = None
    deal.verdict_inputs.monthly_other_income = 0
    snapshot = make_snapshot(deal)
    assert snapshot["schema_version"] == 1
    assert snapshot["inputs"]["profile"]["verdict_inputs"]["rent_ready_repairs"] is None
    assert snapshot["inputs"]["profile"]["verdict_inputs"]["monthly_other_income"] == 0
    assert "verdict_outputs" in snapshot["results"]
    assert snapshot["availability"]
    deal.verdict_inputs.monthly_other_income = 500
    assert snapshot["inputs"]["profile"]["verdict_inputs"]["monthly_other_income"] == 0


def test_restore_requires_complete_stored_profile_and_returns_independent_copy():
    from rental_platform.services.analysis_history import make_snapshot, restore_snapshot

    deal = DealProfile()
    snapshot = make_snapshot(deal)
    restored = restore_snapshot(snapshot)
    restored.verdict_inputs.monthly_other_income = 500
    assert snapshot["inputs"]["profile"]["verdict_inputs"]["monthly_other_income"] == 0
    del snapshot["inputs"]["profile"]["verdict_inputs"]["rent_ready_repairs"]
    with pytest.raises(ValueError):
        restore_snapshot(snapshot)


def test_client_exposes_atomic_create_and_revision_save_routes():
    client = AssessmentApiClient(credential="secret")
    response = _ResponseForHistory({"success": True, "data": {"deal": {}, "analysis": {}}})
    with patch("rental_platform.services.api_client.urlopen", return_value=response) as send:
        client.create_with_analysis({"operation_id": "one"})
        client.save_revision_analysis("deal/1", {"operation_id": "two"})
        client.list_decisions("deal/1")
    paths = [call.args[0].full_url for call in send.call_args_list]
    assert paths[0].endswith("/deals/with-analysis")
    assert paths[1].endswith("/deals/deal%2F1/revision-analysis")
    assert paths[2].endswith("/deals/deal%2F1/verdicts")


class _ResponseForHistory:
    def __init__(self, value):
        self.value = value

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        import json
        return json.dumps(self.value).encode()


class _HistoryBackend:
    def __init__(self):
        self.deal = None
        self.analyses = []
        self.decisions = []

    def create_with_analysis(self, request):
        self.deal = {"id": "backend-1", "revision": 1, "address": request["address"]}
        return self._add(request)

    def save_revision_analysis(self, deal_id, request):
        assert deal_id == self.deal["id"]
        assert request["expected_revision"] == self.deal["revision"]
        self.deal["revision"] += 1
        return self._add(request)

    def _add(self, request):
        snapshot = {
            "id": request["operation_id"], "deal_id": self.deal["id"],
            "assessment_revision": self.deal["revision"],
            "created_at": "2026-12-20T00:00:00Z",
            "payload": copy.deepcopy(request["payload"]),
        }
        self.analyses.insert(0, snapshot)
        return {"deal": copy.deepcopy(self.deal), "analysis": snapshot}

    def list(self):
        return [copy.deepcopy(self.deal)] if self.deal else []

    def get(self, deal_id):
        return copy.deepcopy(self.deal)

    def list_analyses(self, deal_id, **kwargs):
        return {"items": copy.deepcopy(self.analyses), "has_more": False}

    def list_decisions(self, deal_id):
        return copy.deepcopy(self.decisions)

    def record_decision(self, deal_id, request):
        decision = {
            "id": request["operation_id"],
            "analysis_snapshot_id": request["analysis_snapshot_id"],
            "decision_type": request["decision_type"],
            "assessment_revision": self.deal["revision"],
            "computed_at": "2026-12-20T00:01:00Z",
            "snapshot_payload": request["snapshot_payload"],
            "missing_fields": request["missing_fields"],
        }
        self.decisions.insert(0, decision)
        return decision


def _button(app, label):
    return next(button for button in app.button if button.label == label)


def test_wizard_save_history_decision_and_guarded_restore(monkeypatch):
    backend = _HistoryBackend()
    monkeypatch.setattr(AssessmentApiClient, "from_local_environment", lambda: backend)
    app = AppTest.from_file(RUNNER, default_timeout=30).run()
    app.session_state["deal_wizard_step"] = 4
    app.run()
    _button(app, "Save analysis").click().run()
    assert len(backend.analyses) == 1
    original = copy.deepcopy(backend.analyses[0])

    app.session_state["deal_profile"].verdict_inputs.monthly_other_income = 300
    app.session_state["profile_version"] += 1
    app.run()
    _button(app, "Save analysis").click().run()
    assert len(backend.analyses) == 2
    assert backend.analyses[1] == original

    _button(app, "Refresh history").click().run()
    _button(app, "Record decision").click().run()
    assert backend.decisions[0]["analysis_snapshot_id"] in {
        item["id"] for item in backend.analyses
    }

    _button(app, "Refresh history").click().run()
    app.session_state["deal_profile"].verdict_inputs.monthly_other_income = 450
    app.session_state["profile_version"] += 1
    app.run()
    assert any("Outdated" in caption.value for caption in app.caption)
    app.selectbox(key="wizard_history_analysis_choice").set_value(1).run()
    before = app.session_state["deal_profile"].verdict_inputs.monthly_other_income
    _button(app, "Restore selected analysis").click().run()
    assert app.session_state["deal_profile"].verdict_inputs.monthly_other_income == before
    _button(app, "Confirm restore draft").click().run()
    assert app.session_state["deal_profile"].verdict_inputs.monthly_other_income == 0
    assert backend.analyses[1] == original


def test_wizard_outage_preserves_draft_without_save_success(monkeypatch):
    from rental_platform.services.api_client import AssessmentApiUnavailable

    class Offline:
        def create_with_analysis(self, request):
            raise AssessmentApiUnavailable("offline")

    monkeypatch.setattr(AssessmentApiClient, "from_local_environment", lambda: Offline())
    app = AppTest.from_file(RUNNER, default_timeout=30).run()
    app.session_state["deal_wizard_step"] = 4
    app.run()
    before = copy.deepcopy(app.session_state["deal_profile"])
    _button(app, "Save analysis").click().run()
    assert app.session_state["deal_profile"] == before
    assert app.error
    assert not any("saved" in item.value.lower() for item in app.success)


def test_malformed_decision_response_does_not_report_success(monkeypatch):
    class Malformed(_HistoryBackend):
        def record_decision(self, deal_id, request):
            return {"id": request["operation_id"],
                    "analysis_snapshot_id": request["analysis_snapshot_id"]}

    backend = Malformed()
    monkeypatch.setattr(AssessmentApiClient, "from_local_environment", lambda: backend)
    app = AppTest.from_file(RUNNER, default_timeout=30).run()
    app.session_state["deal_wizard_step"] = 4
    app.run()
    _button(app, "Save analysis").click().run()
    _button(app, "Refresh history").click().run()
    _button(app, "Record decision").click().run()
    assert app.error
    assert not any("decision recorded" in item.value.lower() for item in app.success)


def test_wizard_conflict_preserves_draft_and_offers_explicit_resolution(monkeypatch):
    from rental_platform.services.api_client import AssessmentApiConflict

    class Conflicted(_HistoryBackend):
        def save_revision_analysis(self, deal_id, request):
            raise AssessmentApiConflict("Revision changed")

    backend = Conflicted()
    monkeypatch.setattr(AssessmentApiClient, "from_local_environment", lambda: backend)
    app = AppTest.from_file(RUNNER, default_timeout=30).run()
    app.session_state["deal_wizard_step"] = 4
    app.run()
    _button(app, "Save analysis").click().run()
    before = copy.deepcopy(app.session_state["deal_profile"])
    _button(app, "Save analysis").click().run()
    assert app.session_state["deal_profile"] == before
    assert any("changed" in item.value for item in app.error)
    assert not any("saved" in item.value.lower() for item in app.success)
    assert _button(app, "Use latest revision, keep my draft")


@pytest.mark.parametrize("stage", ["create", "revision"])
def test_retry_of_saved_older_revision_requires_explicit_rebase(monkeypatch, stage):
    from rental_platform.services.api_client import AssessmentApiUnavailable

    class Concurrent(_HistoryBackend):
        stored = None

        def _commit_or_replay(self, request, create):
            if self.stored is None:
                result = super().create_with_analysis(request) if create else super().save_revision_analysis(self.deal["id"], request)
                self.stored = copy.deepcopy(result["analysis"])
                self.deal["revision"] += 1  # another writer commits after this operation
                raise AssessmentApiUnavailable("timeout")
            if request["operation_id"] != self.stored["id"]:
                return super().save_revision_analysis(self.deal["id"], request)
            return {"deal": copy.deepcopy(self.deal), "analysis": copy.deepcopy(self.stored)}

        def create_with_analysis(self, request):
            return self._commit_or_replay(request, True) if stage == "create" else super().create_with_analysis(request)

        def save_revision_analysis(self, deal_id, request):
            return self._commit_or_replay(request, False)

    backend = Concurrent()
    monkeypatch.setattr(AssessmentApiClient, "from_local_environment", lambda: backend)
    app = AppTest.from_file(RUNNER, default_timeout=30).run()
    app.session_state["deal_wizard_step"] = 4
    app.run()
    if stage == "revision":
        _button(app, "Save analysis").click().run()
    original = copy.deepcopy(app.session_state["deal_profile"])
    _button(app, "Save analysis").click().run()
    _button(app, "Save analysis").click().run()
    binding = app.session_state["wizard_history_binding"] if "wizard_history_binding" in app.session_state else {}
    assert binding.get("revision") != backend.deal["revision"]
    assert not app.success
    assert app.session_state["deal_profile"] == original
    _button(app, "Use latest revision, keep my draft").click().run()
    assert app.session_state["wizard_history_binding"]["revision"] == backend.deal["revision"]
    assert app.session_state["deal_profile"] == original
    revision = backend.deal["revision"]
    _button(app, "Save analysis").click().run()
    assert backend.deal["revision"] == revision + 1
    assert app.success


def test_decision_revision_conflict_offers_explicit_recovery(monkeypatch):
    from rental_platform.services.api_client import AssessmentApiConflict

    class Conflicted(_HistoryBackend):
        requests = []

        def record_decision(self, deal_id, request):
            self.requests.append(copy.deepcopy(request))
            if len(self.requests) == 1:
                raise AssessmentApiConflict("Revision changed")
            return super().record_decision(deal_id, request)

    backend = Conflicted()
    monkeypatch.setattr(AssessmentApiClient, "from_local_environment", lambda: backend)
    app = AppTest.from_file(RUNNER, default_timeout=30).run()
    app.session_state["deal_wizard_step"] = 4
    app.run()
    _button(app, "Save analysis").click().run()
    _button(app, "Refresh history").click().run()
    before = copy.deepcopy(app.session_state["deal_profile"])
    _button(app, "Record decision").click().run()
    assert app.session_state["deal_profile"] == before
    _button(app, "Reload revision for decision").click().run()
    assert app.session_state["deal_profile"] == before
    _button(app, "Record decision").click().run()
    assert len(backend.decisions) == 1
    assert backend.requests[0]["operation_id"] != backend.requests[1]["operation_id"]


@pytest.mark.parametrize("changed", ["analysis", "decision", "deal"])
def test_pending_decision_cannot_be_retried_under_different_selection(monkeypatch, changed):
    from rental_platform.services.api_client import AssessmentApiUnavailable

    class TimeoutOnce(_HistoryBackend):
        requests = []

        def record_decision(self, deal_id, request):
            self.requests.append(copy.deepcopy(request))
            if len(self.requests) == 1:
                raise AssessmentApiUnavailable("timeout")
            return super().record_decision(deal_id, request)

    backend = TimeoutOnce()
    monkeypatch.setattr(AssessmentApiClient, "from_local_environment", lambda: backend)
    app = AppTest.from_file(RUNNER, default_timeout=30).run()
    app.session_state["deal_wizard_step"] = 4
    app.run()
    _button(app, "Save analysis").click().run()
    _button(app, "Save analysis").click().run()
    _button(app, "Refresh history").click().run()
    _button(app, "Record decision").click().run()
    if changed == "deal":
        original_view = copy.deepcopy(app.session_state["wizard_history_view"])
        app.session_state["wizard_history_view"] = {**original_view, "id": "different-deal"}
        app.run()
    else:
        selector = app.selectbox(key=f"wizard_history_{changed}_choice")
        selector.set_value(1 if changed == "analysis" else "Pass").run()
    _button(app, "Record decision").click().run()
    assert len(backend.requests) == 1
    assert app.error
    assert not app.success
    if changed == "deal":
        app.session_state["wizard_history_view"] = original_view
        app.run()
    else:
        selector = app.selectbox(key=f"wizard_history_{changed}_choice")
        selector.set_value(0 if changed == "analysis" else "Investigate further").run()
    _button(app, "Record decision").click().run()
    assert len(backend.requests) == 2
    assert backend.requests[0] == backend.requests[1]


def test_decision_metrics_use_versioned_availability_not_legacy_values(monkeypatch):
    class Capture(_HistoryBackend):
        requests = []

        def record_decision(self, deal_id, request):
            self.requests.append(copy.deepcopy(request))
            return super().record_decision(deal_id, request)

    backend = Capture()
    monkeypatch.setattr(AssessmentApiClient, "from_local_environment", lambda: backend)
    app = AppTest.from_file(RUNNER, default_timeout=30).run()
    app.session_state["deal_wizard_step"] = 4
    app.session_state["deal_profile"].acquisition_details.purchase_price = 100000
    app.session_state["deal_profile"].verdict_inputs.rent_ready_repairs = None
    app.session_state["profile_version"] += 1
    app.run()
    _button(app, "Save analysis").click().run()
    payload = backend.analyses[0]["payload"]
    assert payload["results"]["verdict_outputs"]["total_cash_required"] is not None
    assert payload["results"]["evaluation"]["total_cash_required"]["state"] == "unavailable"
    _button(app, "Refresh history").click().run()
    _button(app, "Record decision").click().run()
    metrics = backend.requests[0]["metrics"]
    assert payload["results"]["evaluation"]["noi"]["value"] == 0
    assert metrics["noi"] == 0
    for metric, evaluation_key in {
        "monthly_cash_flow": "monthly_cash_flow",
        "dscr": "dscr",
        "cap_rate": "cap_rate",
        "cash_on_cash_return": "cash_on_cash",
        "total_cash_required": "total_cash_required",
        "noi": "noi",
    }.items():
        value = payload["results"]["evaluation"][evaluation_key]
        assert metrics[metric] == (value["value"] if value["state"] == "available" else None)


def test_legacy_decision_is_visible_even_without_analyses(monkeypatch):
    backend = _HistoryBackend()
    backend.deal = {"id": "legacy", "revision": 1, "address": "Old deal"}
    backend.decisions = [{
        "id": "legacy-decision", "decision_type": "pass",
        "analysis_snapshot_id": None, "computed_at": None,
    }]
    monkeypatch.setattr(AssessmentApiClient, "from_local_environment", lambda: backend)
    app = AppTest.from_file(RUNNER, default_timeout=30).run()
    app.session_state["deal_wizard_step"] = 4
    app.run()
    _button(app, "Find saved deals").click().run()
    _button(app, "Open selected history").click().run()
    assert any("Decision" in item.value and "Time unavailable" in item.value for item in app.caption)


def test_history_interleaves_analyses_and_decisions_by_time(monkeypatch):
    from rental_platform.services.analysis_history import make_snapshot

    backend = _HistoryBackend()
    backend.deal = {"id": "deal-chronology", "revision": 2, "address": "Chronology"}
    snapshot = make_snapshot(DealProfile())
    backend.analyses = [
        {"id": "a2", "deal_id": "deal-chronology", "assessment_revision": 2,
         "created_at": "2026-01-03T00:00:00Z", "payload": snapshot},
        {"id": "a1", "deal_id": "deal-chronology", "assessment_revision": 1,
         "created_at": "2026-01-01T00:00:00Z", "payload": snapshot},
    ]
    backend.decisions = [
        {"id": "d1", "decision_type": "pass", "analysis_snapshot_id": "a1",
         "computed_at": "2026-01-02T00:00:00Z"}
    ]
    monkeypatch.setattr(AssessmentApiClient, "from_local_environment", lambda: backend)
    app = AppTest.from_file(RUNNER, default_timeout=30).run()
    app.session_state["deal_wizard_step"] = 4
    app.run()
    _button(app, "Find saved deals").click().run()
    _button(app, "Open selected history").click().run()
    entries = [item.value for item in app.caption if item.value.startswith("History ·")]
    assert len(entries) == 3
    assert all("deal-chronology" in entry for entry in entries)
    assert ["Analysis" if "Analysis" in entry else "Decision" for entry in entries] == [
        "Analysis", "Decision", "Analysis"
    ]


def test_wizard_retries_ambiguous_save_with_same_operation(monkeypatch):
    from rental_platform.services.api_client import AssessmentApiUnavailable

    class TimeoutOnce(_HistoryBackend):
        requests = []
        def create_with_analysis(self, request):
            self.requests.append(copy.deepcopy(request))
            if len(self.requests) == 1:
                raise AssessmentApiUnavailable("Timeout")
            return super().create_with_analysis(request)

    backend = TimeoutOnce()
    monkeypatch.setattr(AssessmentApiClient, "from_local_environment", lambda: backend)
    app = AppTest.from_file(RUNNER, default_timeout=30).run()
    app.session_state["deal_wizard_step"] = 4
    app.run()
    _button(app, "Save analysis").click().run()
    app.session_state["deal_profile"].verdict_inputs.monthly_other_income = 999
    app.session_state["profile_version"] += 1
    app.run()
    _button(app, "Save analysis").click().run()
    assert backend.requests[0] == backend.requests[1]
    assert app.session_state["deal_profile"].verdict_inputs.monthly_other_income == 999


def test_wizard_does_not_create_backend_copy_of_unimported_json(monkeypatch):
    from rental_platform.pages.components import analysis_history

    backend = _HistoryBackend()
    monkeypatch.setattr(AssessmentApiClient, "from_local_environment", lambda: backend)
    app = AppTest.from_file(RUNNER, default_timeout=30).run()
    app.session_state["deal_wizard_step"] = 4
    app.run()
    profile = app.session_state["deal_profile"]
    monkeypatch.setattr(analysis_history, "load_deals_strict", lambda _: [profile], raising=False)
    _button(app, "Save analysis").click().run()
    assert backend.deal is None
    assert any("import" in item.value.lower() for item in app.error)


def test_loading_json_copy_with_same_id_does_not_reuse_prior_binding(monkeypatch):
    from rental_platform.pages.components import analysis_history

    backend = _HistoryBackend()
    monkeypatch.setattr(AssessmentApiClient, "from_local_environment", lambda: backend)
    app = AppTest.from_file(RUNNER, default_timeout=30).run()
    app.session_state["deal_wizard_step"] = 4
    app.run()
    _button(app, "Save analysis").click().run()
    copy_from_json = copy.deepcopy(app.session_state["deal_profile"])
    app.session_state["deal_profile"] = copy_from_json
    app.session_state["profile_version"] += 1
    monkeypatch.setattr(analysis_history, "load_deals_strict", lambda _: [copy_from_json], raising=False)
    app.run()
    _button(app, "Save analysis").click().run()
    assert len(backend.analyses) == 1
    assert any("import" in item.value.lower() for item in app.error)


def test_real_local_api_restart_and_restore(tmp_path, monkeypatch):
    """AppTest crosses the actual authenticated API without starting a server."""
    from urllib.error import HTTPError
    from urllib.parse import urlsplit
    from io import BytesIO
    from fastapi.testclient import TestClient
    from sqlmodel import Session, create_engine, select
    import app.database as database
    import app.auth.dependencies as auth
    from app.main import create_app
    from app.models.db.deal_verdict import DealVerdict
    from app.config import Settings
    from rental_platform.services.portfolio_sources import (
        comparison_rows, import_selected, load_portfolio,
    )
    from rental_platform.pages.components import analysis_history

    secret_file = tmp_path / "secret"
    secret_file.write_text("test-local-secret", encoding="utf-8")
    secret_file.chmod(0o600)
    monkeypatch.setenv("LOCAL_CREDENTIAL_PATH", str(secret_file))
    local_source = tmp_path / "deals.json"
    local_source.write_text("[]", encoding="utf-8")
    monkeypatch.setenv("LOCAL_DEALS_PATH", str(local_source))
    settings = Settings(
        deployment_mode="local", local_credential_path=str(secret_file),
        local_deals_path=str(local_source),
    )
    monkeypatch.setattr(auth, "get_settings", lambda: settings)
    monkeypatch.setattr("app.routers.v1.deals.get_settings", lambda: settings)
    monkeypatch.setattr(analysis_history, "load_deals_strict", lambda _: [])
    engine = create_engine(
        f"sqlite:///{tmp_path / 'history.sqlite'}",
        connect_args={"check_same_thread": False},
    )
    monkeypatch.setattr(database, "engine", engine)

    with TestClient(create_app()) as api:
        def local_open(request, *, timeout):
            assert request.headers.get("X-rental-local-credential") == "test-local-secret"
            target = urlsplit(request.full_url)
            assert "test-local-secret" not in request.full_url
            path = target.path + (f"?{target.query}" if target.query else "")
            response = api.request(request.method, path, content=request.data, headers=dict(request.header_items()))
            if response.status_code >= 400:
                raise HTTPError(request.full_url, response.status_code, "error", {}, BytesIO(response.content))
            class Response:
                def __enter__(self):
                    return self
                def __exit__(self, *args):
                    return False
                def read(self):
                    return response.content
            return Response()

        monkeypatch.setattr("rental_platform.services.api_client.urlopen", local_open)
        first = AppTest.from_file(RUNNER, default_timeout=30).run()
        first.session_state["deal_wizard_step"] = 4
        first.session_state["deal_profile"].acquisition_details.purchase_price = 100000
        first.session_state["deal_profile"].verdict_inputs.rent_ready_repairs = None
        first.session_state["profile_version"] += 1
        first.run()
        _button(first, "Save analysis").click().run()
        assert any("saved" in item.value.lower() for item in first.success)
        first.session_state["deal_profile"].verdict_inputs.monthly_other_income = 300
        first.session_state["profile_version"] += 1
        first.run()
        _button(first, "Save analysis").click().run()
        assert any("saved" in item.value.lower() for item in first.success)
        _button(first, "Refresh history").click().run()
        _button(first, "Record decision").click().run()
        assert any("decision recorded" in item.value.lower() for item in first.success)
        with Session(engine) as session:
            stored = session.exec(select(DealVerdict)).one()
            assert stored.total_cash_required is None
            assert stored.cash_on_cash_return is None
            backend_id = stored.deal_id

        client = AssessmentApiClient.from_local_environment()
        saved = client.get(backend_id)
        changed = copy.deepcopy(saved["deal_data"])
        changed["verdict_inputs"]["monthly_other_income"] = 400
        edited = client.update(backend_id, saved["revision"], {"deal_data": changed})
        assert client.list_decisions(backend_id)[0]["outdated"] is True
        moved = client.update_status(
            backend_id, "closed", expected_revision=edited["revision"],
            operation_id="restart-status-change",
        )
        assert moved["status"] == "closed"

        restarted = AppTest.from_file(RUNNER, default_timeout=30).run()
        restarted.session_state["deal_wizard_step"] = 4
        restarted.run()
        _button(restarted, "Find saved deals").click().run()
        _button(restarted, "Open selected history").click().run()
        assert len(restarted.session_state["wizard_history_analyses"]) == 2
        assert len(restarted.session_state["wizard_history_decisions"]) == 1
        restarted.selectbox(key="wizard_history_analysis_choice").set_value(1).run()
        _button(restarted, "Restore selected analysis").click().run()
        _button(restarted, "Confirm restore draft").click().run()
        assert restarted.session_state["deal_profile"].verdict_inputs.monthly_other_income == 0

        import json
        legacy = {
            "id": "restart-legacy", "status": "Analysis",
            "property_details": {"address": "Imported after restart"},
            "acquisition_details": {"purchase_price": 100000, "total_rehab_budget": 0},
            "other_details": {"unknown": 0},
        }
        source_bytes = json.dumps([legacy], indent=3).encode()
        local_source.write_bytes(source_bytes)
        assert import_selected(client, local_source, [legacy["id"]])["counts"]["imported"] == 1
        assert import_selected(client, local_source, [legacy["id"]])["counts"]["duplicate"] == 1
        portfolio = load_portfolio(client, local_source)
        assert portfolio.mapping_error is None
        assert portfolio.local_only == []
        assert len(portfolio.backend) == 2
        assert len(comparison_rows(portfolio)) == 2
        assert local_source.read_bytes() == source_bytes
    engine.dispose()
