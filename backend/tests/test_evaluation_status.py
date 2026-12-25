"""Pipeline status on evaluations (Phase 4 A1, REQ-404 to REQ-410)."""
import json
import uuid

import pytest
from sqlmodel import Session, select

from sqlalchemy import insert, update

from app.models.db.activity_event import ActivityEvent, ActivityEventType
from app.models.db.deal import Deal, DealStatus
from app.repositories.deal_repo import IdempotencyConflictError, deal_repo
from app.routers.v1.imports import get_imports_dir
from tests.test_evaluation_decisions_api import (  # noqa: F401
    URL, _create, _decide, _filled, _put, _save, _user, h_fixture,
)

STATUSES = ["analysis", "under_contract", "closed", "rejected"]


def _set(client, h, eid, status, op=None):
    return client.patch(f"{URL}/{eid}/status", headers=h,
                        json={"status": status, "operation_id": op or str(uuid.uuid4())})


def _events(client, h, eid):
    return [e for e in client.get(f"{URL}/{eid}/activity", headers=h).json()["data"]["items"]
            if e["event_type"] == "status_changed"]


def _list(client, h, archived=False):
    return client.get(f"{URL}?archived={str(archived).lower()}", headers=h).json()["data"]


@pytest.mark.parametrize("old", STATUSES)
@pytest.mark.parametrize("new", STATUSES)
def test_every_transition(client, h, old, new):
    eid = _create(client, h)["id"]
    if old != "analysis":
        assert _set(client, h, eid, old).status_code == 200
    n = len(_events(client, h, eid))
    r = _set(client, h, eid, new)
    assert r.status_code == 200 and r.json()["data"]["status"] == new
    assert len(_events(client, h, eid)) == n + (0 if old == new else 1)


def test_event_records_old_and_new_and_source_op_id(client, h):
    eid = _create(client, h)["id"]
    op = str(uuid.uuid4())
    _set(client, h, eid, "closed", op)
    ev = _events(client, h, eid)
    assert [(e["source_record_id"], e["old_status"], e["new_status"]) for e in ev] == [(op, "analysis", "closed")]


def test_replay_same_op_writes_one_event(client, h):
    eid = _create(client, h)["id"]
    op = str(uuid.uuid4())
    assert _set(client, h, eid, "closed", op).status_code == 200
    assert _set(client, h, eid, "closed", op).status_code == 200
    assert len(_events(client, h, eid)) == 1


def test_replay_other_status_conflicts(client, h):
    eid = _create(client, h)["id"]
    op = str(uuid.uuid4())
    _set(client, h, eid, "closed", op)
    r = _set(client, h, eid, "rejected", op)
    assert r.status_code == 409 and r.json()["error"]["detail"][0]["code"] == "IDEMPOTENCY_CONFLICT"
    assert _list(client, h)["items"][0]["status"] == "closed"


@pytest.mark.parametrize("bad", ["deleted", "bogus", ""])
def test_invalid_status_422(client, h, bad):
    eid = _create(client, h)["id"]
    assert _set(client, h, eid, bad).status_code == 422


def test_operation_id_length_422(client, h):
    eid = _create(client, h)["id"]
    assert _set(client, h, eid, "closed", "x" * 37).status_code == 422
    r = client.patch(f"{URL}/{eid}/status", headers=h, json={"status": "closed", "operation_id": ""})
    assert r.status_code == 422


def test_404_other_owner_unknown_and_plain_deal(client, h):
    eid = _create(client, h)["id"]
    assert _set(client, _user(client), eid, "closed").status_code == 404
    assert _set(client, h, str(uuid.uuid4()), "closed").status_code == 404
    plain = client.post("/api/v1/deals", headers=h, json={"address": "x", "asset_type": None, "deal_data": {"a": 1}})
    assert _set(client, h, plain.json()["data"]["id"], "closed").status_code == 404


def test_archived_409_and_status_kept(client, h):
    eid = _create(client, h)["id"]
    _set(client, h, eid, "closed")
    client.post(f"{URL}/{eid}/archive", headers=h)
    r = _set(client, h, eid, "rejected")
    assert r.status_code == 409 and r.json()["error"]["detail"][0]["code"] == "EVALUATION_ARCHIVED"
    assert _list(client, h, True)["items"][0]["status"] == "closed"


def test_revision_and_decisions_unchanged(client, h):
    eid, rev = _filled(client, h)
    _save(client, h, eid, rev)
    decision = _decide(client, h, eid, rev, "investigate_further").json()["data"]
    before = client.get(f"{URL}/{eid}", headers=h).json()["data"]
    r = _set(client, h, eid, "under_contract").json()["data"]
    assert r["revision"] == rev and r["current_step"] == before["current_step"]
    assert r["inputs"] == before["inputs"] and r["results"] == before["results"]
    d = client.get(f"{URL}/{eid}/decisions/{decision['id']}", headers=h).json()["data"]
    assert d["outdated"] is False
    hist = client.get(f"{URL}/{eid}/history", headers=h).json()["data"]
    assert hist["current_revision"] == rev and not any(i["outdated"] for i in hist["items"])


def test_counts_sum_and_new_default(client, h):
    a, b, c = (_create(client, h)["id"] for _ in range(3))
    _set(client, h, b, "closed")
    _set(client, h, c, "rejected")
    d = _list(client, h)
    by = d["counts"]["by_status"]
    assert by == {"analysis": 1, "under_contract": 0, "closed": 1, "rejected": 1}
    assert sum(by.values()) == d["counts"]["total"] == 3
    assert {i["id"]: i["status"] for i in d["items"]} == {a: "analysis", b: "closed", c: "rejected"}


def test_empty_counts_have_all_keys(client, h):
    assert _list(client, h)["counts"]["by_status"] == dict.fromkeys(STATUSES, 0)


def test_legacy_status_normalizes_to_analysis():
    from types import SimpleNamespace

    from app.routers.v1.evaluations import _pipeline_status

    assert _pipeline_status(SimpleNamespace(status=DealStatus.closed)) == "closed"
    assert _pipeline_status(SimpleNamespace(status=DealStatus.deleted)) == "analysis"
    assert _pipeline_status(SimpleNamespace(status="legacy")) == "analysis"


def test_status_persists_new_session_and_isolated(client, h, engine):
    a, b = _create(client, h)["id"], _create(client, h)["id"]
    _set(client, h, a, "under_contract")
    with Session(engine) as s:
        assert s.get(Deal, a).status == DealStatus.under_contract
        assert s.get(Deal, b).status == DealStatus.analysis
    assert client.get(f"{URL}/{a}", headers=h).json()["data"]["status"] == "under_contract"


def test_closed_stays_in_compare_and_archive_keeps_status(client, h):
    a, b = _filled(client, h)[0], _filled(client, h)[0]
    _set(client, h, a, "closed")
    client.post(f"{URL}/{b}/archive", headers=h)
    r = client.get(f"{URL}/compare?ids={a}&ids={b}&metric=cap_rate", headers=h)
    assert r.status_code == 200 and not r.json()["data"]["excluded"]


def test_duplicate_starts_as_analysis(client, h):
    eid = _create(client, h)["id"]
    _set(client, h, eid, "closed")
    dup = client.post(f"{URL}/{eid}/duplicate", headers=h).json()["data"]
    assert dup["status"] == "analysis"


def test_non_evaluation_deal_absent_from_list_and_counts(client, h):
    client.post("/api/v1/deals", headers=h, json={"address": "x", "asset_type": None, "deal_data": {"a": 1}})
    d = _list(client, h)
    assert d["items"] == [] and d["counts"]["total"] == 0
    assert sum(d["counts"]["by_status"].values()) == 0


# --- race handling (repo level) -------------------------------------------------------------

def _events_of(engine, eid):
    with Session(engine) as s:
        return s.exec(select(ActivityEvent).where(ActivityEvent.deal_id == eid)).all()


def _owner(engine, eid):
    with Session(engine) as s:
        return s.get(Deal, eid).user_id


@pytest.mark.parametrize("target, expect_old", [("closed", None), ("rejected", "closed")])
def test_lost_update_race_rereads_fresh_status(client, h, engine, monkeypatch, target, expect_old):
    eid = _create(client, h)["id"]
    owner = _owner(engine, eid)
    real = deal_repo._utc_now
    fired = []

    def racing_now():  # runs between the status read and the UPDATE
        if not fired:
            fired.append(1)
            db.execute(update(Deal).where(Deal.id == eid).values(status=DealStatus.closed))
        return real()

    with Session(engine) as db:
        monkeypatch.setattr(deal_repo, "_utc_now", racing_now)
        out = deal_repo.set_status_with_activity(
            db, deal_id=eid, user_id=owner, new_status=DealStatus(target), operation_id=str(uuid.uuid4()),
        )
        db.commit()
        assert out.status == DealStatus(target)
    events = _events_of(engine, eid)
    if expect_old is None:
        assert events == []  # fresh status already equals the target: no event, no stale old_status
    else:
        assert [(e.old_status, e.new_status) for e in events] == [("closed", "rejected")]


@pytest.mark.parametrize("competing, ok", [("closed", True), ("rejected", False)])
def test_integrity_race_on_event_id(client, h, engine, monkeypatch, competing, ok):
    eid = _create(client, h)["id"]
    owner = _owner(engine, eid)
    op = str(uuid.uuid4())
    event_id = str(uuid.uuid5(deal_repo._activity_namespace, f"status:{eid}:{op}"))
    with Session(engine) as db:  # the competing request already committed its event
        db.execute(insert(ActivityEvent.__table__).values(
            id=event_id, deal_id=eid, created_at=deal_repo._utc_now(), event_type=ActivityEventType.status_changed.value,
            source_record_id=op, old_status="analysis", new_status=competing,
        ))
        db.commit()
    with Session(engine) as db:
        real_get, misses = db.get, []

        def blind_get(model, ident, **kw):  # the first existence check misses the in-flight winner
            if model is ActivityEvent and not misses:
                misses.append(1)
                return None
            return real_get(model, ident, **kw)

        monkeypatch.setattr(db, "get", blind_get)
        call = lambda: deal_repo.set_status_with_activity(  # noqa: E731
            db, deal_id=eid, user_id=owner, new_status=DealStatus.closed, operation_id=op,
        )
        if ok:
            assert call().id == eid
        else:
            with pytest.raises(IdempotencyConflictError):
                call()


def test_same_operation_id_across_deals_and_users(client, h):
    op = str(uuid.uuid4())
    a, b = _create(client, h)["id"], _create(client, h)["id"]
    assert _set(client, h, a, "closed", op).status_code == 200
    assert _set(client, h, b, "rejected", op).status_code == 200
    other = _user(client)
    c = _create(client, other)["id"]
    assert _set(client, other, c, "under_contract", op).status_code == 200
    assert len(_events(client, h, a)) == len(_events(client, h, b)) == len(_events(client, other, c)) == 1


# --- import (REQ-410), snapshots, deleted rows, archived counts -----------------------------

def _crm(address, status="Closed"):
    return {"id": uuid.uuid4().hex, "status": status, "property_details": {"address": address, "state": "Texas"},
            "acquisition_details": {"purchase_price": 200000}, "verdict_inputs": {"monthly_rent": 2000}}


def _import(client, h, imports, records):
    client.app.dependency_overrides[get_imports_dir] = lambda: str(imports / "imports")
    return client.post("/api/v1/imports/crm-deals", headers=h,
                       files={"file": ("d.json", json.dumps(records).encode(), "application/json")})


def test_import_lands_as_analysis_and_reimport_keeps_status(client, h, tmp_path):
    rec = _crm("9 Import St", "Closed")
    first = _import(client, h, tmp_path, [rec]).json()["data"]["imported"][0]["id"]
    assert _list(client, h)["items"][0]["status"] == "analysis"
    assert _set(client, h, first, "under_contract").status_code == 200
    again = _import(client, h, tmp_path, [rec]).json()["data"]
    assert not again["imported"] and again["skipped"]
    assert _list(client, h)["items"][0]["status"] == "under_contract"


def test_plain_deals_post_record_absent_from_pipeline(client, h):
    client.post("/api/v1/deals", headers=h, json={"address": "p", "asset_type": None, "deal_data": {"a": 1}})
    d = _list(client, h)
    assert d["items"] == [] and sum(d["counts"]["by_status"].values()) == 0


def test_status_change_adds_no_analysis_or_decision_events_and_snapshot_not_outdated(client, h):
    eid, rev = _filled(client, h)
    snap = _save(client, h, eid, rev).json()["data"]
    _decide(client, h, eid, rev, "investigate_further")
    kinds = lambda: sorted(  # noqa: E731
        e["event_type"] for e in client.get(f"{URL}/{eid}/activity", headers=h).json()["data"]["items"])
    before = kinds()
    _set(client, h, eid, "closed")
    assert sorted(set(kinds()) - set(before)) == ["status_changed"] and len(kinds()) == len(before) + 1
    assert [k for k in kinds() if k != "status_changed"] == before
    assert client.get(f"{URL}/{eid}/analyses/{snap['id']}", headers=h).json()["data"]["outdated"] is False


def test_deleted_row_excluded_from_list_and_counts(client, h, engine):
    a, b = _create(client, h)["id"], _create(client, h)["id"]
    with Session(engine) as s:  # list_by_user_id excludes soft-deleted deals by design
        s.get(Deal, b).status = DealStatus.deleted
        s.commit()
    d = _list(client, h)
    assert [i["id"] for i in d["items"]] == [a]
    assert sum(d["counts"]["by_status"].values()) == d["counts"]["total"] == 1


def test_archived_set_counts_by_status(client, h):
    a, b = _create(client, h)["id"], _create(client, h)["id"]
    _set(client, h, a, "closed")
    client.post(f"{URL}/{a}/archive", headers=h)
    client.post(f"{URL}/{b}/archive", headers=h)
    d = _list(client, h, True)
    assert d["counts"]["by_status"] == {"analysis": 1, "under_contract": 0, "closed": 1, "rejected": 0}
    assert d["counts"]["total"] == 2
    assert _list(client, h)["counts"]["total"] == 0
