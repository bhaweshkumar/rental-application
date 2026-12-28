"""REQ-702, REQ-704, REQ-705: strategy in the evaluation API and snapshots."""
import json
import uuid

import pytest
from sqlalchemy import text

from app.models.db.analysis_snapshot import AnalysisSnapshot
from tests.strategy_helpers import disable, register_fake

URL = "/api/v1/evaluations"


@pytest.fixture(name="h")
def h_fixture(client):
    r = client.post(
        "/api/v1/auth/register",
        json={"email": f"{uuid.uuid4().hex}@example.com", "display_name": "T", "password": "securepassword"},
    )
    return {"Authorization": f"Bearer {r.json()['data']['access_token']}"}


def _create(client, h, **extra):
    return client.post(URL, headers=h, json={"name": "Oak", "address": "1 Oak St", **extra})


def _put(client, h, id_, rev, inputs=None, **extra):
    return client.put(f"{URL}/{id_}", headers=h, json={"expected_revision": rev, "inputs": inputs or {}, **extra})


def test_create_defaults_to_ltr_and_accepts_ltr(client, h):
    assert _create(client, h).json()["data"]["strategy"] == "ltr"
    assert _create(client, h, strategy="ltr").json()["data"]["strategy"] == "ltr"


def test_create_with_known_but_disabled_strategy_is_422_with_code(client, h, monkeypatch):
    disable(monkeypatch, "str")  # every real strategy is enabled; a test-only disabled entry stands in
    r = _create(client, h, strategy="str")
    assert r.status_code == 422
    assert "strategy_not_available" in r.text


def test_create_with_unknown_strategy_is_plain_422(client, h):
    r = _create(client, h, strategy="bogus")
    assert r.status_code == 422
    assert "strategy_not_available" not in r.text


def test_strategies_list_is_not_shadowed_by_id_route(client, h):
    r = client.get(f"{URL}/strategies", headers=h)
    assert r.status_code == 200
    assert r.json()["data"] == [
        {"name": "ltr", "label": "Long-term rental", "enabled": True},
        {"name": "flip", "label": "Flip", "enabled": True},
        {"name": "wholesale", "label": "Wholesale", "enabled": True},
        {"name": "str", "label": "Short-term rental", "enabled": True},
        {"name": "multifamily", "label": "Multifamily", "enabled": True},
    ]


def test_list_rows_use_strategy_completeness_and_carry_strategy(client, h, monkeypatch):
    register_fake(monkeypatch, "flip")  # fake flip needs only purchase_price
    flip = _create(client, h, strategy="flip").json()["data"]
    ltr = _create(client, h).json()["data"]
    _put(client, h, flip["id"], 1, {"purchase_price": 150000})  # complete under fake, incomplete under LTR
    # complete under LTR but missing price in fake: build via the fake requiring a field LTR never fills
    register_fake(monkeypatch, "flip", required="no_such_field")
    other = _create(client, h, strategy="flip").json()["data"]
    rows = {i["id"]: i for i in client.get(URL, headers=h).json()["data"]["items"]}
    # first flip deal is now judged by the (re-registered) fake that needs a field nobody has -> incomplete
    assert rows[flip["id"]]["complete"] is False and rows[other["id"]]["complete"] is False
    assert rows[ltr["id"]]["strategy"] == "ltr" and rows[flip["id"]]["strategy"] == "flip"
    register_fake(monkeypatch, "flip")
    rows = {i["id"]: i for i in client.get(URL, headers=h).json()["data"]["items"]}
    # price present: complete only because the registry (not LTR, which is incomplete) decides
    assert rows[flip["id"]]["complete"] is True
    assert rows[other["id"]]["complete"] is False and rows[ltr["id"]]["complete"] is False


def _insert_str_row(client, h, db, monkeypatch):
    """A saved deal whose strategy is str while only ltr is enabled (registry reverted)."""
    d = _create(client, h, strategy="str").json()["data"]
    disable(monkeypatch, "str")
    return d


def test_stored_unavailable_strategy_is_incomplete_in_list_and_409_elsewhere(client, h, db, monkeypatch):
    d = _insert_str_row(client, h, db, monkeypatch)
    eid = d["id"]
    items = client.get(URL, headers=h).json()["data"]["items"]
    assert [(i["strategy"], i["complete"]) for i in items if i["id"] == eid] == [("str", False)]
    for resp in (
        client.get(f"{URL}/{eid}", headers=h),
        client.get(f"{URL}/{eid}/decision-readiness", headers=h),
        client.post(f"{URL}/{eid}/analyses", headers=h, json={"expected_revision": 1, "operation_id": str(uuid.uuid4())}),
        client.post(f"{URL}/{eid}/decisions", headers=h, json={
            "decision_type": "investigate_further", "expected_revision": 1, "operation_id": str(uuid.uuid4())}),
    ):
        assert resp.status_code == 409, resp.text
        assert "strategy_not_available" in resp.text
    history = client.get(f"{URL}/{eid}/history", headers=h).json()["data"]
    assert history["items"] == []


def test_update_with_stale_revision_conflicts(client, h):
    d = _create(client, h).json()["data"]
    r = _put(client, h, d["id"], 99, strategy="ltr")
    assert r.status_code == 409
    assert "REVISION_CONFLICT" in r.text


def test_update_to_disabled_strategy_is_422(client, h, monkeypatch):
    disable(monkeypatch, "str")
    d = _create(client, h).json()["data"]
    r = _put(client, h, d["id"], 1, strategy="str")
    assert r.status_code == 422 and "strategy_not_available" in r.text


def test_switch_bumps_revision_keeps_inputs_and_outdates_snapshots(client, h, monkeypatch, db):
    register_fake(monkeypatch, "flip")
    d = _create(client, h).json()["data"]
    d = _put(client, h, d["id"], 1, {"purchase_price": 200000, "income": {"monthly_rent": 2400}}).json()["data"]
    snap = client.post(f"{URL}/{d['id']}/analyses", headers=h,
                       json={"expected_revision": d["revision"], "operation_id": str(uuid.uuid4())}).json()["data"]
    assert snap["payload"]["strategy"] == "ltr"

    sw = _put(client, h, d["id"], d["revision"], strategy="flip").json()["data"]
    assert sw["strategy"] == "flip"
    assert sw["revision"] == d["revision"] + 1
    assert sw["inputs"]["purchase_price"] == 200000
    assert sw["inputs"]["income"]["monthly_rent"] == 2400
    assert sw["results"]["engine_version"] == "fake"
    old = client.get(f"{URL}/{d['id']}/analyses/{snap['id']}", headers=h).json()["data"]
    assert old["outdated"] is True and old["payload"]["strategy"] == "ltr"

    # switching back keeps everything too
    back = _put(client, h, d["id"], sw["revision"], strategy="ltr").json()["data"]
    assert back["strategy"] == "ltr" and back["inputs"]["purchase_price"] == 200000


def test_same_strategy_put_does_not_bump(client, h):
    d = _create(client, h).json()["data"]
    r = _put(client, h, d["id"], 1, strategy="ltr").json()["data"]
    assert r["revision"] == 1


def test_new_snapshot_records_strategy_and_schema_version_stays_2(client, h, monkeypatch):
    register_fake(monkeypatch, "flip")
    d = _create(client, h, strategy="flip").json()["data"]
    s = client.post(f"{URL}/{d['id']}/analyses", headers=h,
                    json={"expected_revision": 1, "operation_id": str(uuid.uuid4())}).json()["data"]
    assert s["payload"]["strategy"] == "flip" and s["payload"]["schema_version"] == 2
    assert s["payload"]["engine_version"] == "2026.12.10"


def test_snapshot_without_strategy_key_reads_as_ltr(client, h, db):
    d = _create(client, h).json()["data"]
    s = client.post(f"{URL}/{d['id']}/analyses", headers=h,
                    json={"expected_revision": 1, "operation_id": str(uuid.uuid4())}).json()["data"]
    row = db.get(AnalysisSnapshot, s["id"])
    stripped = {k: v for k, v in row.payload.items() if k != "strategy"}
    db.rollback()
    db.execute(text("UPDATE analysis_snapshots SET payload=:p WHERE id=:i"), {"p": json.dumps(stripped), "i": s["id"]})
    db.commit()
    db.expire_all()
    assert "strategy" not in db.get(AnalysisSnapshot, s["id"]).payload
    got = client.get(f"{URL}/{d['id']}/analyses/{s['id']}", headers=h).json()["data"]
    assert got["payload"]["strategy"] == "ltr"


def test_pursue_follows_registered_strategy_required_fields(client, h, monkeypatch):
    register_fake(monkeypatch, "flip")
    d = _create(client, h, strategy="flip").json()["data"]
    ready = client.get(f"{URL}/{d['id']}/decision-readiness", headers=h).json()["data"]
    assert ready["missing_fields"] == ["purchase_price"]
    assert ready["decisions"]["pursue"]["allowed"] is False
    blocked = client.post(f"{URL}/{d['id']}/decisions", headers=h, json={
        "decision_type": "pursue", "expected_revision": 1, "operation_id": str(uuid.uuid4())})
    assert blocked.status_code == 422

    d = _put(client, h, d["id"], 1, {"purchase_price": 150000}).json()["data"]
    ready = client.get(f"{URL}/{d['id']}/decision-readiness", headers=h).json()["data"]
    assert ready["decisions"]["pursue"]["allowed"] is True
    ok = client.post(f"{URL}/{d['id']}/decisions", headers=h, json={
        "decision_type": "pursue", "expected_revision": d["revision"], "operation_id": str(uuid.uuid4())})
    assert ok.status_code == 200, ok.text
