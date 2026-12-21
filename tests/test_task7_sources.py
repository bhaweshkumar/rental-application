import json

import pytest

from rental_platform.services.api_client import AssessmentApiError
from tests.portfolio_test_support import PaginatedPortfolioClient


class FakeClient(PaginatedPortfolioClient):
    def __init__(self):
        self.mappings = []
        self.deals = []
        self.calls = []
        self.partial = False

    def list_legacy_mappings(self, *, limit=100, offset=0, snapshot=None):
        if self.partial:
            return {"items": [], "has_more": True}
        return {
            "items": self.mappings[offset:offset + limit],
            "total": len(self.mappings), "offset": offset, "snapshot": "stable",
            "has_more": False, "next_offset": None, "complete": True,
        }

    def list(self):
        return self.deals

    def import_deals(self, records, *, source_path=None):
        self.calls.append(records)
        outcome = "imported" if len(self.calls) == 1 else "duplicate"
        return {"counts": {"imported": int(outcome == "imported"), "duplicate": int(outcome == "duplicate"),
                           "failed": 0, "conflicting": 0},
                "results": [{"legacy_id": record["legacy_id"], "index": i,
                             "outcome": outcome, "reason": None, "deal_id": "backend"}
                            for i, record in enumerate(records)]}


def _record(record_id):
    return {"id": record_id, "status": "Analysis", "property_details": {"address": "Same"},
            "other_details": {"unknown": 0}}


def test_mapping_deduplicates_by_legacy_id_not_deal_data_id(tmp_path):
    from rental_platform.services.portfolio_sources import load_portfolio
    path = tmp_path / "deals.json"
    path.write_text(json.dumps([_record("legacy"), _record("local")]))
    client = FakeClient()
    client.mappings = [{"legacy_id": "legacy", "deal_id": "backend", "deleted": False, "archived": False}]
    client.deals = [{"id": "backend", "revision": 1, "status": "closed", "address": "Same",
                     "deal_data": _record("different-model-id"), "source": {"kind": "legacy_json", "legacy_id": "legacy"}}]
    portfolio = load_portfolio(client, path)
    assert [r["id"] for r in portfolio.local_only] == ["local"]
    assert [r["id"] for r in portfolio.backend] == ["backend"]
    assert portfolio.mapping_error is None


def test_partial_mapping_cannot_authorize_local_write(tmp_path):
    from rental_platform.services.portfolio_sources import assert_local_write_safe
    client = FakeClient()
    client.partial = True
    with pytest.raises(AssessmentApiError):
        assert_local_write_safe(client, "local")


def test_mapping_loader_requires_complete_consistent_pages():
    from rental_platform.services.portfolio_sources import complete_mappings

    class Paged:
        def __init__(self):
            self.changed = False

        def list_legacy_mappings(self, *, limit, offset, snapshot):
            rows = [{"legacy_id": f"legacy-{i}", "deal_id": f"backend-{i}",
                     "deleted": False, "archived": False} for i in range(101)]
            more = offset == 0
            return {"items": rows[offset:offset + 100], "total": 101, "offset": offset,
                    "snapshot": "changed" if self.changed and offset else "stable",
                    "has_more": more, "complete": not more,
                    "next_offset": 100 if more else None}

    client = Paged()
    assert len(complete_mappings(client)) == 101
    client.changed = True
    with pytest.raises(AssessmentApiError):
        complete_mappings(client)


def test_deleted_mapping_blocks_local_write(tmp_path):
    from rental_platform.services.portfolio_sources import assert_local_write_safe
    client = FakeClient()
    client.mappings = [{"legacy_id": "local", "deal_id": "deleted-id", "deleted": True, "archived": False}]
    with pytest.raises(AssessmentApiError):
        assert_local_write_safe(client, "local")


def test_local_save_rejects_profile_id_already_used_by_backend():
    from rental_platform.services.portfolio_sources import assert_local_save_safe
    client = FakeClient()
    client.deals = [{"id": "server-id", "deal_data": {"id": "profile-id"}}]
    with pytest.raises(AssessmentApiError):
        assert_local_save_safe(client, "profile-id")


def test_local_save_rejects_backend_record_with_unknown_profile_identity():
    from rental_platform.services.portfolio_sources import assert_local_save_safe
    client = FakeClient()
    client.deals = [{"id": "server-id", "deal_data": {}}]
    with pytest.raises(AssessmentApiError):
        assert_local_save_safe(client, "local-id")


def test_local_save_rejects_backend_source_path_mismatch(tmp_path):
    from rental_platform.services.portfolio_sources import assert_local_save_safe
    client = FakeClient()
    client.local_source = lambda: {"path": str(tmp_path / "other.json")}
    with pytest.raises(AssessmentApiError, match="LOCAL_DEALS_PATH"):
        assert_local_save_safe(client, "local-id", filepath=tmp_path / "deals.json")


def test_import_commit_wins_before_waiting_local_status_write(client, tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor, TimeoutError
    from threading import Event
    from app.auth.dependencies import LocalPrincipal, get_current_user
    from app.config import Settings
    from app.routers.v1 import deals as router
    from rental_platform.services.api_client import AssessmentApiClient
    from rental_platform.services.crm_service import update_deal_status
    from rental_platform.services.portfolio_sources import assert_local_save_safe

    source = tmp_path / "deals.json"
    record = _record("import-wins")
    original = json.dumps([record], indent=3).encode()
    source.write_bytes(original)
    settings = Settings(deployment_mode="local", local_deals_path=str(source))
    monkeypatch.setattr(router, "get_settings", lambda: settings)
    client.app.dependency_overrides[get_current_user] = LocalPrincipal
    inserted, release = Event(), Event()
    import_record = router.import_record

    def pause_before_commit(*args, **kwargs):
        result = import_record(*args, **kwargs)
        inserted.set()
        if not release.wait(10):
            raise RuntimeError("Test did not release import")
        return result

    class LocalApi(AssessmentApiClient):
        def _request(self, method, path, payload=None):
            response = client.request(method, f"/api/v1{path}", json=payload)
            assert response.status_code == 200
            return response.json()["data"]

    monkeypatch.setattr(router, "import_record", pause_before_commit)
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            importing = executor.submit(client.post, "/api/v1/deals/import", json={
                "records": [{"legacy_id": record["id"], "record": record}],
            })
            assert inserted.wait(10)
            writing = executor.submit(
                update_deal_status, str(source), record["id"], "Closed",
                before_write=lambda: assert_local_save_safe(
                    LocalApi(), record["id"], filepath=source,
                ),
            )
            try:
                with pytest.raises(TimeoutError):
                    writing.result(timeout=0.25)
            finally:
                release.set()
            assert importing.result(timeout=10).json()["data"]["results"][0]["outcome"] == "imported"
            with pytest.raises(AssessmentApiError, match="backend"):
                writing.result(timeout=10)
        assert source.read_bytes() == original
    finally:
        release.set()
        client.app.dependency_overrides.pop(get_current_user, None)


def test_explicit_import_preserves_original_and_retry_payload(tmp_path):
    from rental_platform.services.portfolio_sources import import_selected
    path = tmp_path / "deals.json"
    original = json.dumps([_record("legacy")], indent=3).encode()
    path.write_bytes(original)
    client = FakeClient()
    first = import_selected(client, path, ["legacy"])
    second = import_selected(client, path, ["legacy"])
    assert first["counts"]["imported"] == 1
    assert second["counts"]["duplicate"] == 1
    assert client.calls[0] == client.calls[1]
    assert client.calls[0][0]["record"]["other_details"]["unknown"] == 0
    assert path.read_bytes() == original


def test_import_rejects_success_shaped_incomplete_results(tmp_path):
    from rental_platform.services.portfolio_sources import import_selected
    path = tmp_path / "deals.json"
    path.write_text(json.dumps([_record("one")]))
    client = FakeClient()
    client.import_deals = lambda records, **kwargs: {"counts": {"imported": 1}, "results": [{}]}
    with pytest.raises(AssessmentApiError):
        import_selected(client, path, ["one"])


def test_mixed_import_keeps_events_and_reports_each_outcome_on_retry(tmp_path):
    from rental_platform.services.portfolio_sources import import_selected
    records = [_record("good"), _record("bad"), _record("duplicate")]
    records[0]["unknown"] = {"zero": 0}
    records[0]["other_details"]["_rental_activity"] = {"version": 1, "events": [{
        "id": "event-1", "event_type": "status_changed", "new_status": "Closed",
        "old_status": "Analysis", "created_at": "2026-12-19T12:00:00+00:00",
    }]}
    records[1]["property_details"] = "invalid"
    path = tmp_path / "deals.json"
    original = json.dumps(records, indent=4).encode()
    path.write_bytes(original)

    class Mixed:
        def __init__(self):
            self.requests = []

        def import_deals(self, selected, *, source_path=None):
            self.requests.append(selected)
            outcomes = ["imported" if len(self.requests) == 1 else "duplicate", "failed", "duplicate"]
            return {
                "counts": {key: outcomes.count(key) for key in ("imported", "duplicate", "failed", "conflicting")},
                "results": [{"index": i, "legacy_id": row["legacy_id"], "outcome": outcomes[i],
                             "deal_id": "backend" if outcomes[i] != "failed" else None,
                             "reason": "Invalid property" if outcomes[i] == "failed" else None}
                            for i, row in enumerate(selected)],
            }

    client = Mixed()
    first = import_selected(client, path, ["good", "bad", "duplicate"])
    second = import_selected(client, path, ["good", "bad", "duplicate"])
    assert first["counts"] == {"imported": 1, "duplicate": 1, "failed": 1, "conflicting": 0}
    assert second["counts"]["duplicate"] == 2
    assert client.requests[0] == client.requests[1]
    assert client.requests[0][0]["record"] == records[0]
    assert path.read_bytes() == original


def test_comparison_uses_backend_identity_and_preserves_missing_values(tmp_path):
    from rental_platform.services.portfolio_sources import comparison_rows, load_portfolio
    path = tmp_path / "deals.json"
    local = _record("legacy")
    local["acquisition_details"] = {"purchase_price": 100000, "total_rehab_budget": 0}
    path.write_text(json.dumps([local]))
    client = FakeClient()
    client.mappings = [{"legacy_id": "legacy", "deal_id": "backend", "deleted": False, "archived": False}]
    client.deals = [{"id": "backend", "revision": 1, "status": "analysis",
                     "address": "Same", "deal_data": local}]
    rows = comparison_rows(load_portfolio(client, path))
    assert len(rows) == 1
    assert rows[0].deal_id == "backend"
    assert rows[0].metrics["all_in_cost"] == 100000
    assert rows[0].metrics["monthly_cash_flow"] is None


def test_activity_combines_sources_newest_first_without_inventing_time(tmp_path):
    from rental_platform.services.portfolio_sources import activity_preview, load_portfolio
    local = _record("local")
    local["other_details"]["_rental_activity"] = {"version": 1, "events": [{
        "id": "local-event", "event_type": "status_changed", "new_status": "Closed",
        "created_at": "2026-12-19T12:00:00+00:00",
    }]}
    path = tmp_path / "deals.json"
    path.write_text(json.dumps([local]))
    client = FakeClient()
    events = [{"id": "backend-event", "deal_id": "backend", "event_type": "decision_recorded",
               "created_at": "2026-12-20T12:00:00+00:00"},
              {"id": "old-unknown", "deal_id": "backend", "event_type": "analysis_saved"}]
    combined = activity_preview(load_portfolio(client, path), events)
    assert [item["id"] for item in combined] == ["backend-event", "local-event", "old-unknown"]
    assert combined[-1]["created_at"] is None
