"""REQ-1802, REQ-1803, REQ-1805 (snapshot): comps API, accept as ARV, duplicate and snapshot evidence."""
import copy
import uuid
from datetime import date, timedelta

from tests.test_evaluation_decisions_api import FILLED, URL, _create, _filled, _put, _save, h_fixture  # noqa: F401


def comp(price=400000, adj=(), **kw):
    return {"address": "1 Elm St", "sq_ft": 1500, "sold_date": "2026-01-15", "sale_price": price,
            "adjustments": [{"label": "adj", "amount": a} for a in adj], **kw}


def _put_comps(client, h, eid, items):
    return client.put(f"{URL}/{eid}/comps", headers=h, json={"items": items})


def _get(client, h, eid):
    return client.get(f"{URL}/{eid}", headers=h).json()["data"]


def _three():
    return [comp(400000, [8000, -3000]), comp(410000), comp(430000)]


def test_req_1802_get_empty_is_unknown_not_error(client, h):
    eid = _create(client, h)["id"]
    r = client.get(f"{URL}/{eid}/comps", headers=h)
    assert r.status_code == 200
    d = r.json()["data"]
    assert d["items"] == [] and d["result"]["arv_suggestion"] is None and d["accepted"] is None


def test_req_1802_put_then_get_round_trips_and_leaves_evaluation_alone(client, h):
    eid, rev = _filled(client, h)
    before = _get(client, h, eid)
    r = _put_comps(client, h, eid, _three())
    assert r.status_code == 200, r.text
    got = client.get(f"{URL}/{eid}/comps", headers=h).json()["data"]
    assert got == r.json()["data"]
    assert [i["sale_price"] for i in got["items"]] == [400000, 410000, 430000]
    assert all(i["id"] for i in got["items"]) and got["result"]["arv_suggestion"] == 410000
    after = _get(client, h, eid)
    assert after["revision"] == before["revision"]
    assert after["inputs"]["value_add"]["arv"] == before["inputs"]["value_add"]["arv"] is None
    assert after["results"] == before["results"]


def test_req_1802_validation_422_saves_nothing(client, h):
    eid = _create(client, h)["id"]
    future = (date.today() + timedelta(days=1)).isoformat()
    bad = [
        [comp()] * 13,
        [comp(0)], [comp(-5)], [comp(sq_ft=0)], [comp(sold_date=future)], [comp(address="  ")],
        [comp(adj=[1] * 9)], [comp(adj=[0])], [comp(condition="mint")],
    ]
    for items in bad:
        assert _put_comps(client, h, eid, items).status_code == 422, items
    assert client.get(f"{URL}/{eid}/comps", headers=h).json()["data"]["items"] == []


def test_req_1802_archived_and_unknown(client, h):
    eid = _create(client, h)["id"]
    client.post(f"{URL}/{eid}/archive", headers=h)
    assert _put_comps(client, h, eid, _three()).status_code == 409
    assert client.post(f"{URL}/{eid}/comps/accept", headers=h, json={}).status_code == 409
    missing = str(uuid.uuid4())
    assert client.get(f"{URL}/{missing}/comps", headers=h).status_code == 404
    assert _put_comps(client, h, missing, _three()).status_code == 404
    assert client.post(f"{URL}/{missing}/comps/accept", headers=h, json={}).status_code == 404


def test_req_1802_openapi_lists_routes(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert "put" in paths["/api/v1/evaluations/{evaluation_id}/comps"]
    assert "get" in paths["/api/v1/evaluations/{evaluation_id}/comps"]
    assert "post" in paths["/api/v1/evaluations/{evaluation_id}/comps/accept"]


def test_req_1803_accept_sets_arv_and_matches_typed_path(client, h):
    eid, rev = _filled(client, h)
    twin, twin_rev = _filled(client, h)
    _put_comps(client, h, eid, _three())
    r = client.post(f"{URL}/{eid}/comps/accept", headers=h, json={})
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["inputs"]["value_add"]["arv"] == 410000
    assert d["inputs"]["comps_accepted"]["arv"] == 410000 and d["inputs"]["comps_accepted"]["comp_count"] == 3
    typed = _put(client, h, twin, twin_rev, {"value_add": {"arv": 410000}}).json()["data"]
    assert d["revision"] == rev + 1 == typed["revision"]
    assert d["status"] == typed["status"]
    assert d["results"] == typed["results"]


def test_req_1803_insufficient_comps_422_changes_nothing(client, h):
    eid, rev = _filled(client, h)
    _put_comps(client, h, eid, _three()[:2])
    assert client.post(f"{URL}/{eid}/comps/accept", headers=h, json={}).status_code == 422
    d = _get(client, h, eid)
    assert d["revision"] == rev and d["inputs"]["value_add"]["arv"] is None and d["inputs"]["comps_accepted"] is None


def test_req_1803_client_money_rejected(client, h):
    eid, rev = _filled(client, h)
    _put_comps(client, h, eid, _three())
    assert client.post(f"{URL}/{eid}/comps/accept", headers=h, json={"arv": 1}).status_code == 422
    assert _get(client, h, eid)["inputs"]["value_add"]["arv"] is None


def test_req_1803_half_cent_median_stores_rounded_up(client, h):
    eid, _ = _filled(client, h)
    _put_comps(client, h, eid, [comp(405000.005)] * 3)
    d = client.post(f"{URL}/{eid}/comps/accept", headers=h, json={}).json()["data"]
    assert d["inputs"]["value_add"]["arv"] == 405000.01


def test_req_1803_no_activity_event_and_later_comp_edit_keeps_arv(client, h):
    eid, _ = _filled(client, h)
    _put_comps(client, h, eid, _three())
    client.post(f"{URL}/{eid}/comps/accept", headers=h, json={})
    assert client.get(f"{URL}/{eid}/activity", headers=h).json()["data"]["items"] == []
    _put_comps(client, h, eid, [comp(500000)] * 3)
    d = _get(client, h, eid)
    assert d["inputs"]["value_add"]["arv"] == 410000 and d["inputs"]["comps_accepted"]["arv"] == 410000
    body = client.get(f"{URL}/{eid}/comps", headers=h).json()["data"]
    assert body["result"]["arv_suggestion"] == 500000 and body["accepted"]["arv"] == 410000


def test_req_1803_provider_source_dropped_when_value_differs(client, h):
    eid, rev = _filled(client, h)
    src = {"arv": {"provider": "RentCast", "retrieved_at": "2026-01-01T00:00:00Z", "value": 999999}}
    r = _put(client, h, eid, rev, {"value_add": {"arv": 999999}, "provider_sources": src})
    assert r.status_code == 200, r.text
    assert "arv" in r.json()["data"]["inputs"]["provider_sources"]
    _put_comps(client, h, eid, _three())
    d = client.post(f"{URL}/{eid}/comps/accept", headers=h, json={}).json()["data"]
    assert "arv" not in d["inputs"]["provider_sources"]


def test_req_1803_manual_arv_edit_keeps_accepted_block(client, h):
    eid, _ = _filled(client, h)
    _put_comps(client, h, eid, _three())
    d = client.post(f"{URL}/{eid}/comps/accept", headers=h, json={}).json()["data"]
    d2 = _put(client, h, eid, d["revision"], {"value_add": {"arv": 1234}}).json()["data"]
    assert d2["inputs"]["value_add"]["arv"] == 1234 and d2["inputs"]["comps_accepted"]["arv"] == 410000
    assert len(client.get(f"{URL}/{eid}/comps", headers=h).json()["data"]["items"]) == 3


def test_req_1802_duplicate_copies_items_drops_accepted(client, h):
    eid, _ = _filled(client, h)
    _put_comps(client, h, eid, _three())
    client.post(f"{URL}/{eid}/comps/accept", headers=h, json={})
    dup = client.post(f"{URL}/{eid}/duplicate", headers=h).json()["data"]
    assert dup["inputs"]["value_add"]["arv"] == 410000 and dup["inputs"]["comps_accepted"] is None
    a = client.get(f"{URL}/{eid}/comps", headers=h).json()["data"]
    b = client.get(f"{URL}/{dup['id']}/comps", headers=h).json()["data"]
    strip = lambda items: [{k: v for k, v in i.items() if k != "id"} for i in items]  # noqa: E731
    assert strip(a["items"]) == strip(b["items"])
    assert not {i["id"] for i in a["items"]} & {i["id"] for i in b["items"]}
    assert a["accepted"] is not None and b["accepted"] is None


def test_req_1802_evaluation_without_comps_has_no_comps_key(client, h):
    eid = _create(client, h)["id"]
    assert _get(client, h, eid)["inputs"]["comps_accepted"] is None


def test_req_1805_snapshot_carries_comps_after_accept(client, h):
    eid, _ = _filled(client, h)
    _put_comps(client, h, eid, _three())
    d = client.post(f"{URL}/{eid}/comps/accept", headers=h, json={}).json()["data"]
    snap = _save(client, h, eid, d["revision"]).json()["data"]["payload"]
    assert snap["comps"]["accepted"]["arv"] == 410000
    assert snap["comps"]["result"]["arv_suggestion"] == 410000 and len(snap["comps"]["items"]) == 3
    assert snap["schema_version"] == 2


def test_req_1805_snapshot_without_comps_has_no_key(client, h):
    eid, rev = _filled(client, h)
    assert "comps" not in _save(client, h, eid, rev).json()["data"]["payload"]
