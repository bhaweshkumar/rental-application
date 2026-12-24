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
    assert d["inputs"]["expenses"]["totals"] == {"annual_total": 9000}  # other method's value preserved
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


def test_totals_are_per_method_and_never_reinterpreted(client, h):
    eid, rev = _filled(client, h)
    d = _put(client, h, eid, rev, {"expenses": {"mode": "monthly_total", "total_amount": 900}}).json()["data"]
    assert d["inputs"]["expenses"]["total_amount"] == 900
    r1 = d["revision"]
    d = _put(client, h, eid, r1, {"expenses": {"mode": "annual_total"}}).json()["data"]
    assert d["revision"] > r1  # the switch is a recorded change
    assert d["inputs"]["expenses"]["total_amount"] is None
    assert d["inputs"]["expenses"]["totals"] == {"monthly_total": 900}
    assert not d["results"]["complete"]
    assert "annual_expenses" in d["results"]["missing_fields_by_step"]["expenses"]
    d = _put(client, h, eid, d["revision"], {"expenses": {"mode": "itemized"}}).json()["data"]
    d = _put(client, h, eid, d["revision"], {"expenses": {"mode": "annual_total"}}).json()["data"]
    assert d["inputs"]["expenses"]["total_amount"] is None
    d = _put(client, h, eid, d["revision"], {"expenses": {"total_amount": 0}}).json()["data"]
    assert d["inputs"]["expenses"]["total_amount"] == 0 and d["results"]["complete"]
    assert d["results"]["outputs"]["annual_operating_expenses"] == 0  # engine uses only the active slot
    d = _put(client, h, eid, d["revision"], {"expenses": {"mode": "monthly_total"}}).json()["data"]
    assert d["inputs"]["expenses"]["total_amount"] == 900
    assert d["results"]["outputs"]["annual_operating_expenses"] == 10800


def test_legacy_single_total_reads_into_its_mode_slot(client, h):
    from sqlmodel import Session  # noqa: F401
    from rental_platform.models.domain import DealProfile
    from rental_platform.services.verdict_service import expense_entry, expense_totals

    deal = DealProfile()
    deal.other_details["expense_entry"] = {"mode": "annual_total", "total_amount": 7000}
    assert expense_totals(deal) == {"annual_total": 7000}
    assert expense_entry(deal) == ("annual_total", 7000)
    deal.other_details["expense_entry"] = {"mode": "itemized"}
    assert expense_totals(deal) == {} and expense_entry(deal) == ("itemized", None)
