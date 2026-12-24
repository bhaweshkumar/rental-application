"""Expense total mode and unit count (FR-01, FR-02)."""
from tests.test_evaluation_decisions_api import FILLED, URL, _create, _filled, _put, h_fixture  # noqa: F401

h = h_fixture


def _res(client, h, eid):
    return client.get(f"{URL}/{eid}", headers=h).json()["data"]


def test_monthly_total_equals_annual_total_annualized(client, h):
    eid, rev = _filled(client, h)
    d = _put(client, h, eid, rev, {"expenses": {"mode": "monthly_total", "total_amount": 500}}).json()["data"]
    monthly = d["results"]["outputs"]
    d2 = _put(client, h, eid, d["revision"], {"expenses": {"mode": "annual_total", "total_amount": 6000}}).json()["data"]
    assert monthly["annual_operating_expenses"] == 6000
    assert d2["results"]["outputs"] == monthly


def test_switching_method_does_not_double_count(client, h):
    eid, rev = _filled(client, h)
    itemized = _res(client, h, eid)["results"]["outputs"]["annual_operating_expenses"]
    d = _put(client, h, eid, rev, {"expenses": {"mode": "annual_total", "total_amount": 9000}}).json()["data"]
    assert d["results"]["outputs"]["annual_operating_expenses"] == 9000
    d = _put(client, h, eid, d["revision"], {"expenses": {"mode": "itemized"}}).json()["data"]
    assert d["results"]["outputs"]["annual_operating_expenses"] == itemized
    assert d["inputs"]["expenses"]["total_amount"] == 9000  # other method's value preserved
    assert d["inputs"]["expenses"]["annual_property_taxes"] == 3000


def _warnings(client, h, eid):
    return client.get(f"{URL}/{eid}/decision-readiness", headers=h).json()["data"]["warnings"]


def test_unknown_total_is_missing_zero_is_warned(client, h):
    eid, rev = _filled(client, h)
    d = _put(client, h, eid, rev, {"expenses": {"mode": "monthly_total"}}).json()["data"]
    assert not d["results"]["complete"]
    assert "monthly_expenses" in d["results"]["missing_fields_by_step"]["expenses"]
    assert not [w for w in _warnings(client, h, eid) if w["code"] == "REQUIRED_EXPENSE_ZERO"]
    d = _put(client, h, eid, d["revision"], {"expenses": {"total_amount": 0}}).json()["data"]
    assert d["results"]["complete"]
    assert d["results"]["outputs"]["annual_operating_expenses"] == 0
    zero = [w for w in _warnings(client, h, eid) if w["code"] == "REQUIRED_EXPENSE_ZERO"]
    assert [w["fields"] for w in zero] == [["total_amount"]]


def test_legacy_default_is_itemized(client, h):
    eid, _ = _filled(client, h)
    assert _res(client, h, eid)["inputs"]["expenses"]["mode"] == "itemized"


def test_unit_count_roundtrip_and_bounds(client, h):
    eid, rev = _filled(client, h)
    for bad in (0, 10001):
        assert _put(client, h, eid, rev, {"property": {"unit_count": bad}}).status_code == 422
    d = _put(client, h, eid, rev, {"property": {"unit_count": 4}}).json()["data"]
    assert d["inputs"]["property"]["unit_count"] == 4
    assert d["revision"] == rev + 1
    assert _res(client, h, eid)["inputs"]["property"]["unit_count"] == 4
    # unknown unit count never blocks completion
    e2, _ = _filled(client, h)
    assert _res(client, h, e2)["results"]["complete"]
