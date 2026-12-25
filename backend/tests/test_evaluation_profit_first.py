"""results.profit_first (Amendment A1: REQ-005 to REQ-007, REQ-009)."""
import copy
import uuid

import pytest

from tests.test_evaluation_decisions_api import FILLED, URL, _create, _filled, _put, h_fixture  # noqa: F401

h = h_fixture
TAPS = ("profit_tap_pct", "owners_pay_tap_pct", "tax_tap_pct", "opex_tap_pct")


def _get(client, h, eid):
    return client.get(f"{URL}/{eid}", headers=h).json()["data"]


def _res(client, h, eid, rev, **groups):
    return _put(client, h, eid, rev, groups).json()["data"]


def _pf(d):
    return d["results"]["profit_first"]


def _direct(gross, taps, opex):
    from rental_platform.models import ProfitFirstInputs
    from rental_platform.services.profit_first_service import calculate_profit_first_allocations
    return calculate_profit_first_allocations(gross, ProfitFirstInputs(*taps), opex)


def test_block_equals_direct_service_for_known_case(client, h):
    eid, rev = _filled(client, h)
    d = _get(client, h, eid)
    b = _pf(d)
    gross = (2400 + 50) * 12
    opex = d["results"]["outputs"]["annual_operating_expenses"]
    assert b["status"] == "available" and b["reasons"] == []
    o = _direct(gross, (5, 15, 10, 70), opex)
    assert b["annual_gross_revenue"] == gross and b["true_opex"] == pytest.approx(opex)
    assert b["opex_limit"] == pytest.approx(o.opex_limit)
    assert b["allocations"]["profit"] == pytest.approx(o.profit_allocation)
    assert b["allocations"]["owners_pay"] == pytest.approx(o.owners_pay_allocation)
    assert b["allocations"]["tax"] == pytest.approx(o.tax_allocation)
    assert b["allocations"]["opex"] == pytest.approx(o.opex_allocation)
    assert b["monthly_sweep"]["profit"] == pytest.approx(o.monthly_sweeps["profit"])
    assert b["tap_sum"] == 100
    assert {k: v["source"] for k, v in b["taps"].items()} == dict.fromkeys(TAPS, "default")
    assert [b["taps"][k]["value"] for k in TAPS] == [5, 15, 10, 70]
    assert b["opex_status"] == "within_limit"
    # annual allocations add up to gross revenue in cents
    assert round(sum(b["allocations"].values()) * 100) == gross * 100


@pytest.mark.parametrize("taps", [(5, 15, 10, 69), (5, 15, 10, 71)])
def test_sum_99_and_101_invalid_no_allocations(client, h, taps):
    eid, rev = _filled(client, h)
    d = _res(client, h, eid, rev, profit_first=dict(zip(TAPS, taps)))
    b = _pf(d)
    assert b["status"] == "invalid" and b["tap_sum"] == sum(taps)
    assert b["allocations"] is None and b["monthly_sweep"] is None and b["opex_limit"] is None
    assert b["sweep_schedule"] is None
    assert any("exactly 100" in r for r in b["reasons"])
    assert b["taps"]["opex_tap_pct"]["value"] == taps[3]  # stored as typed


def test_boundaries_0_and_100_and_422_outside(client, h):
    eid, rev = _filled(client, h)
    d = _res(client, h, eid, rev, profit_first={"profit_tap_pct": 100, "owners_pay_tap_pct": 0, "tax_tap_pct": 0, "opex_tap_pct": 0})
    b = _pf(d)
    assert b["status"] == "available" and b["allocations"]["profit"] == pytest.approx(29400)
    assert b["allocations"]["opex"] == 0 and b["opex_status"] == "operationally_bloated"
    for bad in (-1, 101, 5.5, "5"):
        r = _put(client, h, eid, d["revision"], {"profit_first": {"profit_tap_pct": bad}})
        assert r.status_code == 422, bad


def test_unknown_rent_unavailable_null_not_zero(client, h):
    eid, rev = _create(client, h)["id"], 1
    b = _pf(_get(client, h, eid))
    assert b["status"] == "unavailable" and b["reasons"]
    for k in ("annual_gross_revenue", "true_opex", "opex_limit", "allocations", "monthly_sweep", "sweep_schedule"):
        assert b[k] is None
    assert b["opex_status"] == "unavailable"


def test_opex_below_equal_above_limit(client, h):
    eid, rev = _filled(client, h)
    opex = _get(client, h, eid)["results"]["outputs"]["annual_operating_expenses"]
    gross = 2450 * 12
    # equal: opex_tap chosen so limit == opex is not generally an integer; check both sides plus the service rule
    pct = round(opex / gross * 100)
    rest = 100 - pct
    d = _res(client, h, eid, rev, profit_first={"profit_tap_pct": rest, "owners_pay_tap_pct": 0, "tax_tap_pct": 0, "opex_tap_pct": pct})
    b = _pf(d)
    assert b["opex_status"] == ("within_limit" if opex <= b["opex_limit"] else "operationally_bloated")
    d = _res(client, h, eid, d["revision"], profit_first={"profit_tap_pct": 0, "owners_pay_tap_pct": 0, "tax_tap_pct": 0, "opex_tap_pct": 100})
    assert _pf(d)["opex_status"] == "within_limit"
    d = _res(client, h, eid, d["revision"], profit_first={"profit_tap_pct": 100, "opex_tap_pct": 0})
    assert _pf(d)["opex_status"] == "operationally_bloated"


def test_opex_exactly_equal_to_limit_is_within_per_service_rule():
    assert _direct(1000.0, (0, 0, 0, 100), 1000.0).opex_status == "Within modeled limit"
    assert _direct(1000.0, (0, 0, 0, 100), 1000.01).opex_status == "Operationally Bloated"


def test_extra_cent_on_25th(client, h):
    eid, rev = _filled(client, h)
    # monthly rent 1000.01 -> gross 12000.12; profit 100% -> monthly 1000.01 -> 10th 500.00, 25th 500.01
    d = _res(client, h, eid, rev, income={"monthly_rent": 1000.01, "monthly_other_income": 0},
             profit_first={"profit_tap_pct": 100, "owners_pay_tap_pct": 0, "tax_tap_pct": 0, "opex_tap_pct": 0})
    s = _pf(d)["sweep_schedule"]["amounts"]["profit"]
    assert (s["monthly_cents"], s["tenth_cents"], s["twenty_fifth_cents"]) == (100001, 50000, 50001)
    assert _pf(d)["sweep_schedule"]["days"] == [10, 25]


def test_default_vs_saved_source_and_null_reverts(client, h):
    eid, rev = _filled(client, h)
    d = _res(client, h, eid, rev, profit_first={"profit_tap_pct": 10, "opex_tap_pct": 65})
    b = _pf(d)
    assert b["taps"]["profit_tap_pct"] == {"value": 10, "source": "saved"}
    assert b["taps"]["owners_pay_tap_pct"] == {"value": 15, "source": "default"}
    assert b["status"] == "available"
    d = _res(client, h, eid, d["revision"], profit_first={"profit_tap_pct": None, "opex_tap_pct": None})
    b = _pf(d)
    assert {v["source"] for v in b["taps"].values()} == {"default"} and b["taps"]["profit_tap_pct"]["value"] == 5
    assert "profit_first" not in d["inputs"] or all(v is None for v in d["inputs"]["profit_first"].values())


def test_saved_only_one_tap_makes_mixed_sum_invalid(client, h):
    eid, rev = _filled(client, h)
    b = _pf(_res(client, h, eid, rev, profit_first={"profit_tap_pct": 20}))
    assert b["status"] == "invalid" and b["tap_sum"] == 115 and b["allocations"] is None


def test_identical_requests_identical(client, h):
    eid, rev = _filled(client, h)
    a = _pf(_res(client, h, eid, rev, profit_first={"profit_tap_pct": 10, "opex_tap_pct": 65}))
    b = _pf(_get(client, h, eid))
    assert a == b


def test_completeness_verdict_and_other_blocks_unchanged(client, h):
    eid, rev = _filled(client, h)
    before = _get(client, h, eid)["results"]
    after = _res(client, h, eid, rev, profit_first={"profit_tap_pct": 1, "opex_tap_pct": 0})["results"]
    for k in before:
        if k != "profit_first":
            assert before[k] == after[k], k


def _save(client, h, eid, rev):
    return client.post(f"{URL}/{eid}/analyses", headers=h, json={"expected_revision": rev, "operation_id": str(uuid.uuid4())})


def test_snapshot_additive_saved_inputs_only_and_deterministic(client, h):
    eid, rev = _filled(client, h)
    plain = _save(client, h, eid, rev).json()["data"]["payload"]
    assert plain["schema_version"] == 2 and plain["results"]["profit_first"]["status"] == "available"
    assert "profit_first" not in plain["inputs"]["evaluation"]
    rev = _get(client, h, eid)["revision"]
    _res(client, h, eid, rev, profit_first={"profit_tap_pct": 10, "opex_tap_pct": 65})
    rev = _get(client, h, eid)["revision"]
    a = _save(client, h, eid, rev).json()["data"]
    b = _save(client, h, eid, rev).json()["data"]["payload"]
    assert a["payload"]["inputs"]["evaluation"]["profit_first"] == {"profit_tap_pct": 10, "opex_tap_pct": 65}
    assert a["payload"]["results"]["profit_first"] == b["results"]["profit_first"]
    assert client.get(f"{URL}/{eid}/analyses/{a['id']}", headers=h).json()["data"]["payload"] == a["payload"]


def test_legacy_snapshot_reopens_unchanged(client, h):
    from sqlalchemy import update
    from sqlmodel import Session

    from app.models.db.analysis_snapshot import AnalysisSnapshot
    from tests.conftest import test_engine

    eid, rev = _filled(client, h)
    snap = _save(client, h, eid, rev).json()["data"]
    old = copy.deepcopy(snap["payload"])
    del old["results"]["profit_first"]
    with Session(test_engine) as sess:
        sess.execute(update(AnalysisSnapshot).where(AnalysisSnapshot.id == snap["id"]).values(payload=old))
        sess.commit()
    assert client.get(f"{URL}/{eid}/analyses/{snap['id']}", headers=h).json()["data"]["payload"] == old


@pytest.mark.parametrize("rent,taps", [(1234.57, (5, 15, 10, 70)), (1000.01, (33, 33, 34, 0))])
def test_cents_are_exact_for_non_round_rent(client, h, rent, taps):
    from rental_platform.services.profit_first_service import round_to_cents
    eid, rev = _filled(client, h)
    d = _res(client, h, eid, rev, income={"monthly_rent": rent, "monthly_other_income": 0}, profit_first=dict(zip(TAPS, taps)))
    b = _pf(d)
    gross = rent * 12
    assert sum(round(v * 100) for v in b["allocations"].values()) == round_to_cents(gross)
    amounts = b["sweep_schedule"]["amounts"]
    assert sum(a["monthly_cents"] for a in amounts.values()) == round_to_cents(gross / 12)
    for a in amounts.values():
        assert a["tenth_cents"] + a["twenty_fifth_cents"] == a["monthly_cents"]
        assert a["twenty_fifth_cents"] - a["tenth_cents"] in (0, 1)


def test_invalid_reason_is_plain_language(client, h):
    eid, rev = _filled(client, h)
    b = _pf(_res(client, h, eid, rev, profit_first={"profit_tap_pct": 20}))
    assert b["reasons"] == ["Profit, owner pay, tax and operating-expense shares total 115%; they must total exactly 100%."]


def test_negative_gross_or_opex_is_unavailable_not_invalid():
    from rental_platform.models import DealProfile
    from rental_platform.services import results_blocks as rb
    from types import SimpleNamespace
    ok = SimpleNamespace(value=1.0, state="available")
    a = SimpleNamespace(monthly_rent=-100.0, monthly_other_income=0.0, vacancy_pct=0.0)
    ev = SimpleNamespace(effective_gross_income=ok, noi=ok)
    orig = (rb.build_assessment, rb.evaluate_assessment)
    rb.build_assessment, rb.evaluate_assessment = lambda d: a, lambda x: ev
    try:
        b = rb.build_profit_first_block(DealProfile())
        assert b["status"] == "unavailable" and b["allocations"] is None and "gross rent" in b["reasons"][0]
        a.monthly_rent = 100.0
        ev.noi = SimpleNamespace(value=2.0, state="available")  # opex = 1 - 2 < 0
        b = rb.build_profit_first_block(DealProfile())
        assert b["status"] == "unavailable" and "operating expenses" in b["reasons"][0]
    finally:
        rb.build_assessment, rb.evaluate_assessment = orig
