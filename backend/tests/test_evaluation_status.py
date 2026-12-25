"""Pipeline status on evaluations (Phase 4 A1, REQ-404 to REQ-410)."""
import uuid

import pytest
from sqlmodel import Session, select

from app.models.db.activity_event import ActivityEvent
from app.models.db.deal import Deal, DealStatus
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


def test_event_records_old_and_new_and_op_id(client, h):
    eid = _create(client, h)["id"]
    op = str(uuid.uuid4())
    _set(client, h, eid, "closed", op)
    ev = _events(client, h, eid)
    assert [(e["id"], e["old_status"], e["new_status"]) for e in ev] == [(op, "analysis", "closed")]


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
