"""results.refinance and results.depreciation (Amendment A1: REQ-006, REQ-007, REQ-010)."""
import pytest

from tests.test_evaluation_decisions_api import FILLED, URL, _create, _filled, _put, h_fixture  # noqa: F401

h = h_fixture
VA = {"arv": 300000, "refinance_ltv_pct": 75}
REFI = {"refinance_interest_rate_pct": 7, "stabilization_months": 12, "closing_costs": 4000}


def _get(client, h, eid):
    return client.get(f"{URL}/{eid}", headers=h).json()["data"]


def _res(client, h, eid, rev, **groups):
    return _put(client, h, eid, rev, groups).json()["data"]


def test_refinance_matches_direct_service_for_known_financed_case(client, h):
    from rental_platform.models import RefinanceAssumptions
    from rental_platform.services.dcf_service import estimate_outstanding_principal
    from rental_platform.services.refinance_service import calculate_refinance_outputs

    eid, rev = _filled(client, h)
    d = _res(client, h, eid, rev, value_add=VA, refinance=REFI)
    r, cash = d["results"]["refinance"], d["results"]["outputs"]["total_cash_required"]
    payoff = estimate_outstanding_principal(150000.0, 7.0, 30, 1)
    out = calculate_refinance_outputs(RefinanceAssumptions(300000, 75, 7, 12, payoff, 4000, cash))
    assert r["status"] == out.status == "available" and r["reasons"] == []
    assert r["new_loan_amount"] == pytest.approx(out.new_loan_amount) == pytest.approx(225000)
    assert r["original_loan_payoff"] == pytest.approx(payoff)
    assert r["closing_costs"] == 4000
    assert r["cash_pulled_out"] == pytest.approx(out.cash_pulled_out)
    assert r["capital_remaining"] == pytest.approx(out.capital_remaining)
    assert r["cash_floored"] is False and r["cash_floored_explanation"] is None
    assert set(r["states"].values()) == {"known"}


def test_cash_floored_flag_and_explanation(client, h):
    eid, rev = _filled(client, h)
    d = _res(client, h, eid, rev, value_add={"arv": 100000, "refinance_ltv_pct": 50}, refinance=REFI)
    r = d["results"]["refinance"]
    assert r["cash_pulled_out"] == 0 and r["cash_floored"] is True and "instead of a negative" in r["cash_floored_explanation"]
    assert r["status"] == "available" and r["capital_remaining"] == d["results"]["outputs"]["total_cash_required"]


def test_cash_purchase_has_zero_payoff(client, h):
    eid, rev = _filled(client, h)
    d = _res(client, h, eid, rev, financing={"purchase_mode": "cash"}, value_add=VA, refinance=REFI)
    r = d["results"]["refinance"]
    assert r["original_loan_payoff"] == 0 and r["status"] == "available"
    assert r["cash_pulled_out"] == pytest.approx(225000 - 4000)


def test_closing_costs_unknown_until_entered_explicit_zero_known(client, h):
    eid, rev = _filled(client, h)
    d = _res(client, h, eid, rev, value_add=VA, refinance={"stabilization_months": 12})
    r = d["results"]["refinance"]
    assert r["closing_costs"] is None and r["cash_pulled_out"] is None and r["capital_remaining"] is None
    assert r["status"] == "unavailable" and r["states"]["closing_costs"] == "unavailable" and r["reasons"]
    assert r["new_loan_amount"] == pytest.approx(225000)
    d = _res(client, h, eid, d["revision"], refinance={"closing_costs": 0})
    r = d["results"]["refinance"]
    assert r["closing_costs"] == 0 and r["states"]["closing_costs"] == "known" and r["status"] == "available"


def test_unknown_stabilization_or_arv_is_null_not_zero(client, h):
    eid, rev = _filled(client, h)
    r = _get(client, h, eid)["results"]["refinance"]
    assert r["status"] == "unavailable"
    for k in ("new_loan_amount", "original_loan_payoff", "closing_costs", "cash_pulled_out", "capital_remaining"):
        assert r[k] is None
    d = _res(client, h, eid, rev, value_add=VA, refinance={"closing_costs": 1000})
    r = d["results"]["refinance"]
    assert r["original_loan_payoff"] is None and r["cash_pulled_out"] is None
    assert any("stabilization_months" in x for x in r["reasons"])


def test_zero_months_payoff_is_loan_amount(client, h):
    eid, rev = _filled(client, h)
    d = _res(client, h, eid, rev, value_add=VA, refinance=REFI | {"stabilization_months": 0})
    assert d["results"]["refinance"]["original_loan_payoff"] == pytest.approx(150000)


def test_depreciation_unavailable_until_land_pct_entered(client, h):
    eid, rev = _filled(client, h)
    p = _get(client, h, eid)["results"]["depreciation"]
    assert p["status"] == "unavailable" and p["reasons"]
    for k in ("improvement_basis", "year_1_standard", "year_1_bonus", "total_year_1", "remaining_basis", "annual_after_year_1"):
        assert p[k] is None
    d = _res(client, h, eid, rev, depreciation={"land_value_pct": 20})
    assert d["results"]["depreciation"]["status"] == "available"
    d = _res(client, h, eid, d["revision"], depreciation={"land_value_pct": 0})
    assert d["results"]["depreciation"]["improvement_basis"] == 200000  # explicit 0 is known


def test_depreciation_matches_direct_service_cost_seg_off_and_on(client, h):
    from rental_platform.models import TaxOptimizationInputs
    from rental_platform.services.tax_service import calculate_depreciation_from_purchase as calc

    eid, rev = _filled(client, h)
    d = _res(client, h, eid, rev, depreciation={"land_value_pct": 20})
    p = d["results"]["depreciation"]
    o = calc(200000, 20, 27.5, TaxOptimizationInputs(False, None, None))
    assert p["improvement_basis"] == pytest.approx(160000) and p["year_1_bonus"] == 0
    assert p["year_1_standard"] == pytest.approx(o.year_1_standard_depreciation)
    assert p["total_year_1"] == pytest.approx(o.total_year_1_depreciation)
    assert p["annual_after_year_1"] == pytest.approx(o.annual_std_depreciation_after_y1)
    d = _res(client, h, eid, d["revision"], depreciation={"enable_cost_segregation": True, "cost_seg_5_year_pct": 15, "cost_seg_15_year_pct": 10})
    p = d["results"]["depreciation"]
    o = calc(200000, 20, 27.5, TaxOptimizationInputs(True, 15, 10))
    assert p["year_1_bonus"] == pytest.approx(o.year_1_bonus_depreciation) == pytest.approx(40000)
    assert p["total_year_1"] == pytest.approx(o.total_year_1_depreciation)
    assert p["remaining_basis"] == pytest.approx(o.remaining_basis_for_std_dep)


def test_cost_seg_enabled_without_percentages_is_unavailable_and_sum_over_100_invalid(client, h):
    eid, rev = _filled(client, h)
    d = _res(client, h, eid, rev, depreciation={"land_value_pct": 20, "enable_cost_segregation": True})
    assert d["results"]["depreciation"]["status"] == "unavailable"
    assert d["inputs"]["depreciation"]["cost_seg_5_year_pct"] is None  # suggestions are never saved
    r = _put(client, h, eid, d["revision"], {"depreciation": {"cost_seg_5_year_pct": 70, "cost_seg_15_year_pct": 40}})
    assert r.status_code == 200
    p = r.json()["data"]["results"]["depreciation"]
    assert p["status"] == "invalid" and p["reasons"] and p["total_year_1"] is None


@pytest.mark.parametrize("group,bad", [
    ("refinance", {"refinance_interest_rate_pct": -1}), ("refinance", {"refinance_interest_rate_pct": 101}),
    ("refinance", {"stabilization_months": -1}), ("refinance", {"stabilization_months": 121}),
    ("refinance", {"stabilization_months": 1.5}), ("refinance", {"closing_costs": -1}), ("refinance", {"bogus": 1}),
    ("depreciation", {"land_value_pct": -1}), ("depreciation", {"land_value_pct": 101}),
    ("depreciation", {"cost_seg_5_year_pct": 101}), ("depreciation", {"cost_seg_15_year_pct": -1}),
    ("depreciation", {"enable_cost_segregation": "maybe"}), ("depreciation", {"bogus": 1}),
])
def test_invalid_values_422(client, h, group, bad):
    eid, rev = _filled(client, h)
    assert _put(client, h, eid, rev, {group: bad}).status_code == 422


def test_round_trip_and_null_removes(client, h):
    eid, rev = _filled(client, h)
    d = _res(client, h, eid, rev, refinance=REFI, depreciation={"land_value_pct": 20})
    assert d["inputs"]["refinance"] == REFI
    assert d["inputs"]["depreciation"] == {"land_value_pct": 20, "enable_cost_segregation": None, "cost_seg_5_year_pct": None, "cost_seg_15_year_pct": None}
    d = _res(client, h, eid, d["revision"], refinance={"closing_costs": None}, depreciation={"land_value_pct": None})
    assert d["inputs"]["refinance"]["closing_costs"] is None and d["inputs"]["refinance"]["stabilization_months"] == 12
    assert d["results"]["depreciation"]["status"] == "unavailable"


def test_corrupt_saved_values_do_not_500(client, h):
    from sqlalchemy.orm.attributes import flag_modified
    from sqlmodel import Session

    from app.models.db import Deal
    from tests.conftest import test_engine

    eid, _ = _filled(client, h)
    with Session(test_engine) as db:
        deal = db.get(Deal, eid)
        deal.deal_data["other_details"]["refinance"] = {"stabilization_months": "x", "closing_costs": "y"}
        deal.deal_data["other_details"]["value_add"] = VA
        deal.deal_data["other_details"]["depreciation"] = {"land_value_pct": 500, "enable_cost_segregation": True}
        flag_modified(deal, "deal_data")
        db.commit()
    r = client.get(f"{URL}/{eid}", headers=h)
    assert r.status_code == 200
    assert r.json()["data"]["results"]["refinance"]["status"] == "invalid"
    assert r.json()["data"]["results"]["depreciation"]["status"] == "invalid"


def test_completeness_verdict_and_value_add_unchanged(client, h):
    eid, rev = _filled(client, h)
    d0 = _res(client, h, eid, rev, value_add=VA)
    before = d0["results"]
    r = _res(client, h, eid, d0["revision"], refinance=REFI, depreciation={"land_value_pct": 20, "enable_cost_segregation": True, "cost_seg_5_year_pct": 15, "cost_seg_15_year_pct": 10})["results"]
    for k in ("complete", "missing_fields", "missing_fields_by_step", "verdict", "criteria_results", "outputs", "output_states", "financing", "value_add", "projection"):
        assert r[k] == before[k]
    assert set(r["value_add"]) == set(before["value_add"])
    d = _create(client, h)
    _put(client, h, d["id"], 1, {"refinance": REFI, "depreciation": {"land_value_pct": 20}})
    assert _get(client, h, d["id"])["results"]["complete"] is False


def test_identical_requests_give_identical_blocks(client, h):
    eid, rev = _filled(client, h)
    _res(client, h, eid, rev, value_add=VA, refinance=REFI, depreciation={"land_value_pct": 20})
    a, b = _get(client, h, eid)["results"], _get(client, h, eid)["results"]
    assert a["refinance"] == b["refinance"] and a["depreciation"] == b["depreciation"]


def test_noop_keeps_revision(client, h):
    eid, rev = _filled(client, h)
    rev = _res(client, h, eid, rev, refinance={"closing_costs": 5})["revision"]
    assert _res(client, h, eid, rev, refinance={"closing_costs": 5})["revision"] == rev


def _save(client, h, eid, rev):
    import uuid
    return client.post(f"{URL}/{eid}/analyses", headers=h, json={"expected_revision": rev, "operation_id": str(uuid.uuid4())})


def test_snapshot_carries_blocks_and_saved_inputs_only_when_saved(client, h):
    eid, rev = _filled(client, h)
    plain = _save(client, h, eid, rev).json()["data"]["payload"]
    assert plain["schema_version"] == 2 and plain["results"]["refinance"]["status"] == "unavailable"
    assert plain["results"]["depreciation"]["status"] == "unavailable"
    assert "refinance" not in plain["inputs"]["evaluation"] and "depreciation" not in plain["inputs"]["evaluation"]
    rev = _get(client, h, eid)["revision"]
    _put(client, h, eid, rev, {"value_add": VA, "refinance": {"closing_costs": 0, "stabilization_months": 6}, "depreciation": {"land_value_pct": 20}})
    snap = _save(client, h, eid, _get(client, h, eid)["revision"]).json()["data"]
    p = snap["payload"]
    assert p["inputs"]["evaluation"]["refinance"] == {"closing_costs": 0, "stabilization_months": 6}
    assert p["inputs"]["evaluation"]["depreciation"] == {"land_value_pct": 20}
    assert p["results"]["refinance"]["status"] == "available" and p["results"]["depreciation"]["status"] == "available"
    assert p["schema_version"] == 2
    assert client.get(f"{URL}/{eid}/analyses/{snap['id']}", headers=h).json()["data"]["payload"] == p


def test_legacy_snapshot_without_blocks_reopens_unchanged(client, h):
    import copy

    from sqlalchemy import update
    from sqlmodel import Session

    from app.models.db.analysis_snapshot import AnalysisSnapshot
    from tests.conftest import test_engine

    eid, rev = _filled(client, h)
    snap = _save(client, h, eid, rev).json()["data"]
    old = copy.deepcopy(snap["payload"])
    del old["results"]["refinance"], old["results"]["depreciation"]
    with Session(test_engine) as sess:
        sess.execute(update(AnalysisSnapshot).where(AnalysisSnapshot.id == snap["id"]).values(payload=old))
        sess.commit()
    assert client.get(f"{URL}/{eid}/analyses/{snap['id']}", headers=h).json()["data"]["payload"] == old


def test_snapshot_blocks_are_deterministic(client, h):
    eid, rev = _filled(client, h)
    _put(client, h, eid, rev, {"value_add": VA, "refinance": REFI, "depreciation": {"land_value_pct": 20}})
    rev = _get(client, h, eid)["revision"]
    a = _save(client, h, eid, rev).json()["data"]["payload"]["results"]
    b = _save(client, h, eid, rev).json()["data"]["payload"]["results"]
    assert a["refinance"] == b["refinance"] and a["depreciation"] == b["depreciation"]


def test_purchase_mode_in_refinance_block(client, h):
    eid, rev = _filled(client, h)
    d = _res(client, h, eid, rev, value_add=VA, refinance=REFI | {"stabilization_months": 12})
    r = d["results"]["refinance"]
    assert r["purchase_mode"] == "financed"
    d = _res(client, h, eid, d["revision"], financing={"term_years": 1})
    r = d["results"]["refinance"]
    assert r["purchase_mode"] == "financed" and r["original_loan_payoff"] == 0
    d = _res(client, h, eid, d["revision"], financing={"purchase_mode": "cash"})
    assert d["results"]["refinance"]["purchase_mode"] == "cash"
    assert _get(client, h, _create(client, h)["id"])["results"]["refinance"]["purchase_mode"] is None
