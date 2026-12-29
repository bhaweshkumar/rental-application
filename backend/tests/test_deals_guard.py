"""ADR-9: /deals write routes refuse evaluation deals; plain deals keep working."""
import uuid

import pytest

from tests.test_evaluation_decisions_api import FILLED, _create, _decide, _put, _save, _user  # noqa: F401


@pytest.fixture(name="h")
def h_fixture(client):
    return _user(client)


def _evaluation(client, h) -> str:
    d = _create(client, h)
    _put(client, h, d["id"], 1, FILLED)
    return d["id"]


def test_archive_route_refuses_evaluation_deal_and_writes_nothing(client, h):
    eid = _evaluation(client, h)
    before = client.get(f"/api/v1/evaluations/{eid}", headers=h).json()["data"]

    r = client.post(f"/api/v1/deals/{eid}/archive", headers=h)

    assert r.status_code == 409
    assert r.json()["error"]["detail"][0]["code"] == "EVALUATION_MANAGED"
    assert client.get(f"/api/v1/evaluations/{eid}", headers=h).json()["data"]["revision"] == before["revision"]


def test_guard_function_is_called_by_each_write_route():
    """Body-validated routes (PUT, PATCH, POST analyses/decisions/revision-analysis) are checked by source."""
    import inspect

    from app.routers.v1 import deals

    for name in ("update_deal", "update_deal_status", "save_analysis", "record_decision",
                 "save_revision_analysis", "archive_deal"):
        assert "reject_if_evaluation(" in inspect.getsource(getattr(deals, name)), name


def test_plain_deal_still_accepts_status_change(client, h):
    created = client.post("/api/v1/deals", headers=h, json={"address": "x", "asset_type": None, "deal_data": {"a": 1}})
    deal_id = created.json()["data"]["id"]

    r = client.patch(f"/api/v1/deals/{deal_id}/status", headers=h, json={"status": "Analysis", "expected_revision": 1,
                                                                        "operation_id": str(uuid.uuid4())})

    assert r.status_code != 409


def test_archived_evaluation_put_save_decide_return_409(client, h):
    eid = _evaluation(client, h)
    client.post(f"/api/v1/evaluations/{eid}/archive", headers=h)
    rs = [
        _put(client, h, eid, 2, FILLED),
        _save(client, h, eid, 2),
        _decide(client, h, eid, 2, "investigate_further"),
    ]
    for r in rs:
        assert r.status_code == 409, r.text
        assert r.json()["error"]["detail"][0]["code"] == "EVALUATION_ARCHIVED"


def test_archived_plain_deal_put_returns_409(client, h):
    d = client.post("/api/v1/deals", headers=h, json={"address": "9 Pine St", "asset_type": "sfh", "deal_data": {}})
    assert d.status_code == 200, d.text
    did = d.json()["data"]["id"]
    assert client.post(f"/api/v1/deals/{did}/archive", headers=h).status_code == 200
    r = client.put(f"/api/v1/deals/{did}", headers=h, json={"expected_revision": 1, "address": "10 Pine St"})
    assert r.status_code == 409
    assert r.json()["error"]["detail"][0]["code"] == "EVALUATION_ARCHIVED"
