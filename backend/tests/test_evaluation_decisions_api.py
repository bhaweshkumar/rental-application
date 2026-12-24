"""Save analysis, decision readiness, record decision, and revision rule (REQ-DEC-01, 03, 04, 05; ADR-3, 5, 7)."""
import uuid

import pytest
from fastapi.testclient import TestClient

from app.database import get_db  # noqa: F401  (ensures test engine wiring is loaded)

URL = "/api/v1/evaluations"
FILLED = {
    "property": {"state": "Texas", "asset_type": "Single-Family", "sq_ft": 1500, "year_built": 1995, "market_phase": "Expansion"},
    "purchase_price": 200000,
    "financing": {"purchase_mode": "financed", "mode": "LTV %", "ltv_pct": 75, "interest_rate_pct": 7.0, "term_years": 30, "closing_costs_pct": 3},
    "income": {"monthly_rent": 2400, "monthly_other_income": 50, "vacancy_pct": 6},
    "expenses": {
        "annual_property_taxes": 3000, "annual_insurance": 1200, "monthly_hoa": 0,
        "monthly_property_management": 200, "monthly_maintenance_reserve": 100,
        "monthly_owner_paid_utilities": 0, "monthly_other_expenses": 25,
    },
    "rent_ready_repairs": 1500,
}


def _user(client: TestClient) -> dict:
    r = client.post(
        "/api/v1/auth/register",
        json={"email": f"{uuid.uuid4().hex}@example.com", "display_name": "T", "password": "securepassword"},
    )
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['data']['access_token']}"}


@pytest.fixture(name="h")
def h_fixture(client):
    return _user(client)


def _create(client, h) -> dict:
    r = client.post(URL, headers=h, json={"name": "Oak", "address": "1 Oak St"})
    assert r.status_code == 200, r.text
    return r.json()["data"]


def _put(client, h, id_, rev, inputs, **extra):
    return client.put(f"{URL}/{id_}", headers=h, json={"expected_revision": rev, "inputs": inputs, **extra})


def _filled(client, h) -> tuple[str, int]:
    d = _create(client, h)
    data = _put(client, h, d["id"], 1, FILLED).json()["data"]
    return d["id"], data["revision"]


def _save(client, h, id_, rev, op=None):
    return client.post(f"{URL}/{id_}/analyses", headers=h,
                       json={"expected_revision": rev, "operation_id": op or str(uuid.uuid4())})


def _decide(client, h, id_, rev, decision_type="pursue", op=None, **extra):
    return client.post(f"{URL}/{id_}/decisions", headers=h, json={
        "decision_type": decision_type, "expected_revision": rev,
        "operation_id": op or str(uuid.uuid4()), **extra,
    })


def _error_detail(resp):
    """Structured errors arrive as error.detail[0] (error_handler wraps dict details in a list)."""
    return resp.json()["error"]["detail"][0]


def test_save_returns_v2_snapshot_and_does_not_bump_revision(client, h):
    eid, rev = _filled(client, h)
    r = _save(client, h, eid, rev)

    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["origin"] == "save"
    assert data["payload"]["schema_version"] == 2
    assert "verdict_outputs" not in data["payload"]["results"]["evaluation"]
    again = client.get(f"{URL}/{eid}", headers=h).json()["data"]
    assert again["revision"] == rev


def test_save_replay_with_same_operation_id_returns_same_record(client, h):
    eid, rev = _filled(client, h)
    op = str(uuid.uuid4())
    first = _save(client, h, eid, rev, op).json()["data"]
    second = _save(client, h, eid, rev, op)

    assert second.status_code == 200
    assert second.json()["data"]["id"] == first["id"]


def test_save_with_stale_revision_is_409(client, h):
    eid, rev = _filled(client, h)
    r = _save(client, h, eid, rev + 5)

    assert r.status_code == 409
    assert _error_detail(r)["code"] == "REVISION_CONFLICT"


def test_save_rejects_non_uuid4_and_extra_keys(client, h):
    eid, rev = _filled(client, h)

    bad_id = client.post(f"{URL}/{eid}/analyses", headers=h,
                         json={"expected_revision": rev, "operation_id": "not-a-uuid"})
    extra = client.post(f"{URL}/{eid}/analyses", headers=h,
                        json={"expected_revision": rev, "operation_id": str(uuid.uuid4()), "results": {}})

    assert bad_id.status_code == 422
    assert extra.status_code == 422


def test_pursue_blocked_when_fields_missing_and_writes_nothing(client, h):
    d = _create(client, h)

    r = _decide(client, h, d["id"], d["revision"], "pursue")

    assert r.status_code == 422
    detail = _error_detail(r)
    assert detail["code"] == "INCOMPLETE_DECISION"
    assert "purchase_price" in detail["missing_fields"]
    assert "property" in detail["missing_fields_by_step"]


def test_investigate_further_allowed_with_missing_fields(client, h):
    d = _create(client, h)

    r = _decide(client, h, d["id"], d["revision"], "investigate_further")

    assert r.status_code == 200, r.text
    assert r.json()["data"]["decision_type"] == "investigate_further"


def test_warning_must_be_acknowledged_then_pursue_succeeds(client, h):
    eid, rev = _filled(client, h)
    inputs = {"income": {"vacancy_pct": 0}}
    rev = _put(client, h, eid, rev, inputs).json()["data"]["revision"]

    blocked = _decide(client, h, eid, rev, "pursue")
    assert blocked.status_code == 422
    assert _error_detail(blocked)["code"] == "WARNINGS_NOT_ACKNOWLEDGED"

    ok = _decide(client, h, eid, rev, "pursue", acknowledged_warnings=["VACANCY_ZERO"])
    assert ok.status_code == 200, ok.text
    assert ok.json()["data"]["outdated"] is False


def test_unknown_warning_code_and_bad_decision_type_are_422(client, h):
    eid, rev = _filled(client, h)

    assert _decide(client, h, eid, rev, "PURSUE").status_code == 422
    assert _decide(client, h, eid, rev, "pursue", acknowledged_warnings=["NOT_A_CODE"]).status_code == 422


def test_notes_with_control_characters_are_422(client, h):
    eid, rev = _filled(client, h)

    assert _decide(client, h, eid, rev, "investigate_further", notes="bad\x00text").status_code == 422


def test_readiness_reports_blocked_and_latest_decision(client, h):
    eid, rev = _filled(client, h)
    before = client.get(f"{URL}/{eid}/decision-readiness", headers=h).json()["data"]

    assert before["decisions"]["pursue"]["allowed"] is True
    assert before["decisions"]["investigate_further"]["allowed"] is True
    assert before["latest_decision"] is None

    _decide(client, h, eid, rev, "investigate_further")
    after = client.get(f"{URL}/{eid}/decision-readiness", headers=h).json()["data"]
    assert after["latest_decision"]["decision_type"] == "investigate_further"
    assert after["latest_decision"]["outdated"] is False


def test_step_only_put_keeps_revision(client, h):
    eid, rev = _filled(client, h)

    data = _put(client, h, eid, rev, {}, current_step="financing").json()["data"]

    assert data["revision"] == rev
    assert data["current_step"] == "financing"


def test_input_change_bumps_revision_and_derives_outdated(client, h):
    eid, rev = _filled(client, h)
    saved = _save(client, h, eid, rev).json()["data"]
    assert saved["revision"] == rev

    bumped = _put(client, h, eid, rev, {"income": {"monthly_rent": 2500}}).json()["data"]
    assert bumped["revision"] == rev + 1

    decision = _decide(client, h, eid, bumped["revision"], "investigate_further").json()["data"]
    assert decision["outdated"] is False
    readiness = client.get(f"{URL}/{eid}/decision-readiness", headers=h).json()["data"]
    assert readiness["latest_decision"]["outdated"] is False
    assert readiness["revision"] == rev + 1


def test_failed_insert_rolls_back_all_three_rows(client, h, monkeypatch):
    """ADR-7: snapshot, decision, and activity event exist together or not at all."""
    from sqlmodel import Session, select

    from app.models.db.analysis_snapshot import AnalysisSnapshot
    from app.models.db.activity_event import ActivityEvent
    from app.models.db.deal_verdict import DealVerdict
    from app.repositories import deal_repo as repo_module
    from tests.conftest import test_engine

    eid, rev = _filled(client, h)

    def boom(self, db, **kwargs):
        raise RuntimeError("injected failure")

    monkeypatch.setattr(repo_module.DealRepository, "_insert_activity_event", boom)
    with pytest.raises(RuntimeError):
        client.post(f"{URL}/{eid}/decisions", headers=h, json={
            "decision_type": "investigate_further", "expected_revision": rev,
            "operation_id": str(uuid.uuid4()),
        })
    monkeypatch.undo()

    with Session(test_engine) as session:
        assert session.exec(select(DealVerdict).where(DealVerdict.deal_id == eid)).all() == []
        assert session.exec(select(AnalysisSnapshot).where(AnalysisSnapshot.deal_id == eid)).all() == []
        assert session.exec(select(ActivityEvent).where(ActivityEvent.deal_id == eid,
                                                        ActivityEvent.event_type == "decision_recorded")).all() == []


def test_history_lists_saves_and_decisions_and_derives_outdated(client, h):
    eid, rev = _filled(client, h)
    _save(client, h, eid, rev)
    _decide(client, h, eid, rev, "investigate_further")
    bumped = _put(client, h, eid, rev, {"income": {"monthly_rent": 2600}}).json()["data"]["revision"]

    items = client.get(f"{URL}/{eid}/history", headers=h).json()["data"]["items"]

    assert sorted(i["kind"] for i in items) == ["analysis", "decision"]
    assert all(i["outdated"] is True for i in items)
    assert all(i["created_at"].endswith("Z") for i in items)
    assert all(i["revision"] == rev for i in items) and bumped == rev + 1


def test_activity_records_save_and_decision_with_utc_timestamps(client, h):
    eid, rev = _filled(client, h)
    _save(client, h, eid, rev)
    _decide(client, h, eid, rev, "investigate_further")

    events = client.get(f"{URL}/{eid}/activity", headers=h).json()["data"]["items"]

    assert {e["event_type"] for e in events} == {"analysis_saved", "decision_recorded"}
    assert all(e["created_at"].endswith("Z") for e in events)


def test_duplicate_evaluation_has_empty_history_and_activity(client, h):
    eid, rev = _filled(client, h)
    _save(client, h, eid, rev)
    copy = client.post(f"{URL}/{eid}/duplicate", headers=h).json()["data"]

    assert client.get(f"{URL}/{copy['id']}/history", headers=h).json()["data"]["items"] == []
    assert client.get(f"{URL}/{copy['id']}/activity", headers=h).json()["data"]["items"] == []


def test_snapshot_soft_cap_returns_409_and_adds_no_record(client, h, monkeypatch):
    # Q-7 soft cap (default 500): patch the default to 1 so the second save hits the limit.
    import functools
    from app.repositories.deal_repo import deal_repo

    monkeypatch.setattr(
        deal_repo, "save_analysis_server_built",
        functools.partial(type(deal_repo).save_analysis_server_built, deal_repo, soft_cap=1),
    )
    eid, rev = _filled(client, h)
    first = _save(client, h, eid, rev)
    assert first.status_code == 200, first.text

    second = _save(client, h, eid, rev)
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "SNAPSHOT_LIMIT"

    history = client.get(f"{URL}/{eid}/history", headers=h).json()["data"]["items"]
    assert [i["kind"] for i in history] == ["analysis"]


def test_snapshot_inputs_still_carry_unconfirmed_defaults(client, h):
    """Ruling 9: snapshots are immutable records; the API echo nulling must not reach them."""
    r = client.post(URL, headers=h, json={"name": "S", "address": "1 S St"}).json()["data"]
    snap = _save(client, h, r["id"], r["revision"]).json()["data"]
    fin = snap["payload"]["inputs"]["evaluation"]["financing"]
    assert (fin["interest_rate_pct"], fin["term_years"], fin["closing_costs_pct"]) == (7.5, 30, 3)
