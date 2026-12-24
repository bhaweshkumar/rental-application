"""Value-add inputs: optional, stored only when sent, null clears, no-op never bumps revision (REQ-008, D-A1-1, D-A1-5)."""
import pytest

from tests.test_evaluation_decisions_api import URL, _create, _filled, _put, h_fixture  # noqa: F401

h = h_fixture
FIELDS = ["rehab_level", "rehab_rate_per_sqft", "contingency_pct", "arv", "refinance_ltv_pct"]
SENT = {"rehab_level": "Medium", "rehab_rate_per_sqft": 30, "contingency_pct": 10, "arv": 300000, "refinance_ltv_pct": 70}


def _get(client, h, eid):
    return client.get(f"{URL}/{eid}", headers=h).json()["data"]


def test_round_trip_and_defaults_not_echoed(client, h):
    d = _create(client, h)
    assert d["inputs"]["value_add"] == dict.fromkeys(FIELDS)
    r = _put(client, h, d["id"], 1, {"value_add": {"arv": 250000}}).json()["data"]
    assert r["revision"] == 2
    assert r["inputs"]["value_add"] == dict.fromkeys(FIELDS) | {"arv": 250000}
    r = _put(client, h, d["id"], 2, {"value_add": SENT}).json()["data"]
    assert _get(client, h, d["id"])["inputs"]["value_add"] == SENT


def test_clear_with_null(client, h):
    d = _create(client, h)
    _put(client, h, d["id"], 1, {"value_add": SENT})
    r = _put(client, h, d["id"], 2, {"value_add": {"arv": None}}).json()["data"]
    assert r["revision"] == 3 and r["inputs"]["value_add"]["arv"] is None
    assert r["inputs"]["value_add"]["rehab_level"] == "Medium"
    r = _put(client, h, d["id"], 3, {"value_add": dict.fromkeys(FIELDS)}).json()["data"]
    assert r["inputs"]["value_add"] == dict.fromkeys(FIELDS)


@pytest.mark.parametrize("va", [{"arv": 250000}, {}, {"refinance_ltv_pct": None}])
def test_noop_keeps_revision(client, h, va):
    d = _create(client, h)
    rev = _put(client, h, d["id"], 1, {"value_add": {"arv": 250000}}).json()["data"]["revision"]
    r = _put(client, h, d["id"], rev, {"value_add": va}).json()["data"]
    assert r["revision"] == rev


def test_archived_rejects_write(client, h):
    d = _create(client, h)
    client.post(f"{URL}/{d['id']}/archive", headers=h)
    assert _put(client, h, d["id"], 1, {"value_add": {"arv": 1}}).status_code == 409


def test_legacy_and_optional_completeness(client, h):
    eid, rev = _filled(client, h)
    before = _get(client, h, eid)
    assert before["results"]["complete"] is True
    r = _put(client, h, eid, rev, {"value_add": {"arv": 400000}}).json()["data"]
    assert r["results"]["complete"] is True
    assert r["results"]["missing_fields"] == before["results"]["missing_fields"]
    assert "value_add" not in r["results"]["missing_fields_by_step"]
    assert _put(client, h, eid, r["revision"], {}, current_step="value_add").json()["data"]["current_step"] == "value_add"


def _stored_key(eid):
    from sqlmodel import Session
    from app.models.db import Deal
    from tests.conftest import test_engine
    with Session(test_engine) as db:
        return "value_add" in db.get(Deal, eid).deal_data["other_details"]


def test_legacy_evaluation_unchanged(client, h):
    eid, rev = _filled(client, h)  # complete, value_add never written
    before = _get(client, h, eid)
    assert before["inputs"]["value_add"] == dict.fromkeys(FIELDS)
    assert before["results"]["complete"] is True
    for kwargs, inputs in (({"current_step": "value_add"}, {}), ({}, {"value_add": {}})):
        r = _put(client, h, eid, rev, inputs, **kwargs).json()["data"]
        assert r["revision"] == rev == before["revision"]
        assert r["inputs"]["value_add"] == dict.fromkeys(FIELDS)
        assert r["results"]["complete"] is True
        assert r["results"]["missing_fields"] == before["results"]["missing_fields"]
        assert r["results"]["missing_fields_by_step"] == before["results"]["missing_fields_by_step"]
    assert not _stored_key(eid)


def test_clearing_last_field_bumps_and_removes_key(client, h):
    d = _create(client, h)
    _put(client, h, d["id"], 1, {"value_add": {"arv": 1}})
    assert _stored_key(d["id"])
    r = _put(client, h, d["id"], 2, {"value_add": {"arv": None}}).json()["data"]
    assert r["revision"] == 3 and not _stored_key(d["id"])


@pytest.mark.parametrize("field", ["contingency_pct", "refinance_ltv_pct"])
@pytest.mark.parametrize("value,status", [(0, 200), (100, 200), (101, 422), (-1, 422)])
def test_pct_boundaries(client, h, field, value, status):
    d = _create(client, h)
    assert _put(client, h, d["id"], 1, {"value_add": {field: value}}).status_code == status


def test_extra_field_in_value_add_422(client, h):
    d = _create(client, h)
    assert _put(client, h, d["id"], 1, {"value_add": {"bogus": 1}}).status_code == 422


@pytest.mark.parametrize("bad", [{"contingency_pct": 101}, {"refinance_ltv_pct": -1}, {"rehab_level": "Gut"}, {"arv": -5}])
def test_invalid_422(client, h, bad):
    d = _create(client, h)
    assert _put(client, h, d["id"], 1, {"value_add": bad}).status_code == 422
