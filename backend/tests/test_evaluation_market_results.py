"""results.market and results.value_add blocks, and additive snapshot keys (REQ-001/002/007/008, D-A1-5/6)."""
import copy

import pytest

from rental_platform.models.serialization import deal_from_record
from rental_platform.services.analysis_history import build_snapshot_payload
from tests.test_evaluation_decisions_api import FILLED, URL, _create, _filled, _put, _save, h_fixture  # noqa: F401

h = h_fixture


def _get(client, h, eid):
    return client.get(f"{URL}/{eid}", headers=h).json()["data"]


def _prop(client, h, eid, rev, **prop):
    return _put(client, h, eid, rev, {"property": prop}).json()["data"]


@pytest.mark.parametrize("state,label", [
    ("Texas", "Low Risk"), ("Indiana", "Low Risk"), ("Alabama", "Low Risk"),
    ("California", "High Risk"), ("New Jersey", "High Risk"), ("Ohio", "Unknown"),
])
def test_risk_labels(client, h, state, label):
    d = _create(client, h)
    m = _prop(client, h, d["id"], 1, state=state)["results"]["market"]
    assert m["risk_label"] == label and m["state"] == state
    assert m["risk_as_of"] and m["risk_source"]


def test_no_state_unknown(client, h):
    m = _create(client, h)["results"]["market"]
    assert m["risk_label"] == "Unknown" and m["state"] is None


@pytest.mark.parametrize("phase,pct", [("Recovery", 5), ("Expansion", 5), ("Hyper-Supply", 8), ("Recession", 8)])
def test_phase_defaults(client, h, phase, pct):
    d = _create(client, h)
    m = _prop(client, h, d["id"], 1, market_phase=phase)["results"]["market"]
    assert (m["market_phase"], m["vacancy_pct"], m["vacancy_is_override"]) == (phase, pct, False)


def test_override_survives_phase_switch_and_clears(client, h):
    d = _create(client, h)
    r = _put(client, h, d["id"], 1, {"property": {"market_phase": "Recovery"}, "income": {"vacancy_pct": 6}}).json()["data"]
    assert r["results"]["market"]["vacancy_pct"] == 6 and r["results"]["market"]["vacancy_is_override"]
    r = _prop(client, h, d["id"], r["revision"], market_phase="Recession")
    assert r["results"]["market"]["vacancy_pct"] == 6 and r["results"]["market"]["vacancy_is_override"]
    r = _put(client, h, d["id"], r["revision"], {"income": {"vacancy_is_override": False}}).json()["data"]
    m = r["results"]["market"]
    assert (m["vacancy_pct"], m["vacancy_is_override"]) == (8, False)


def test_displayed_vacancy_equals_verdict_input(client, h):
    eid, _ = _filled(client, h)
    r = _get(client, h, eid)
    assert r["results"]["market"]["vacancy_pct"] == r["inputs"]["income"]["vacancy_pct"] == 6


def _va(client, h, sq_ft, price, rate, cont, arv, ltv=75):
    eid, rev = _filled(client, h)
    _put(client, h, eid, rev, {"property": {"sq_ft": sq_ft}, "purchase_price": price,
                               "financing": {"purchase_mode": "financed", "mode": "Down Payment $", "down_payment": price * 0.25,
                                             "interest_rate_pct": 7.0, "term_years": 30, "closing_costs_pct": 3}})
    rev = _get(client, h, eid)["revision"]
    va = {"rehab_rate_per_sqft": rate, "contingency_pct": cont, "arv": arv, "refinance_ltv_pct": ltv}
    return _put(client, h, eid, rev, {"value_add": va}).json()["data"]["results"]["value_add"]


def test_light_example(client, h):
    v = _va(client, h, 1500, 200000, 20, 10, 250000)
    assert (v["total_rehab"], v["all_in_cost"], v["equity_capture"]) == (33000, 233000, 17000)
    assert v["status"] == "available" and v["missing"] == []


def test_heavy_example(client, h):
    v = _va(client, h, 2000, 150000, 70, 15, 300000)
    assert (v["total_rehab"], v["all_in_cost"], v["equity_capture"]) == (161000, 311000, -11000)


def test_unavailable_when_nothing_saved(client, h):
    eid, _ = _filled(client, h)
    v = _get(client, h, eid)["results"]["value_add"]
    assert v["status"] == "unavailable"
    assert all(v[k] is None for k in ("base_rehab", "total_rehab", "all_in_cost", "equity_capture", "refi_loan", "cash_out", "total_capital_needed"))
    assert {"rehab_rate_per_sqft", "contingency_pct", "arv", "refinance_ltv_pct"} <= set(v["missing"])
    assert "value_add" in _create(client, h)["results"]


def test_unknown_arv_vs_zero_arv(client, h):
    eid, rev = _filled(client, h)
    r = _put(client, h, eid, rev, {"value_add": {"rehab_rate_per_sqft": 20, "contingency_pct": 10, "refinance_ltv_pct": 75}}).json()["data"]
    v = r["results"]["value_add"]
    assert "arv" in v["missing"] and v["equity_capture"] is None and not any("ARV" in w for w in v["warnings"])
    r = _put(client, h, eid, r["revision"], {"value_add": {"arv": 0}}).json()["data"]
    v = r["results"]["value_add"]
    assert v["equity_capture"] is not None and any("ARV is explicitly zero" in w for w in v["warnings"])


def test_invalid_saved_combo_does_not_500(client, h):
    from sqlmodel import Session

    from app.models.db.deal import Deal
    from tests.conftest import test_engine

    eid, rev = _filled(client, h)
    _put(client, h, eid, rev, {"value_add": {"rehab_rate_per_sqft": 20}})
    with Session(test_engine) as sess:
        deal = sess.get(Deal, eid)
        data = copy.deepcopy(deal.deal_data)
        data["other_details"]["value_add"]["contingency_pct"] = 500
        deal.deal_data = data
        sess.add(deal)
        sess.commit()
    r = client.get(f"{URL}/{eid}", headers=h)
    assert r.status_code == 200
    v = r.json()["data"]["results"]["value_add"]
    assert v["status"] == "unavailable" and v["warnings"]


def test_completeness_and_gating_unchanged_by_value_add(client, h):
    eid, rev = _filled(client, h)
    before = _get(client, h, eid)["results"]
    r = _put(client, h, eid, rev, {"value_add": {"arv": 400000, "rehab_rate_per_sqft": 30}}).json()["data"]["results"]
    for k in ("complete", "missing_fields", "missing_fields_by_step", "verdict", "criteria_results", "outputs", "financing"):
        assert r[k] == before[k]


def test_new_snapshot_has_both_keys_and_reopens_identical(client, h):
    eid, rev = _filled(client, h)
    snap = _save(client, h, eid, rev).json()["data"]
    p = snap["payload"]
    assert p["schema_version"] == 2
    assert p["results"]["market"]["risk_label"] == "Low Risk"
    assert p["results"]["value_add"]["status"] == "unavailable"
    again = client.get(f"{URL}/{eid}/analyses/{snap['id']}", headers=h).json()["data"]
    assert again["payload"] == p


def test_old_shape_snapshot_reopens_unchanged(client, h):
    from sqlalchemy import update
    from sqlmodel import Session

    from app.models.db.analysis_snapshot import AnalysisSnapshot
    from tests.conftest import test_engine

    eid, rev = _filled(client, h)
    snap = _save(client, h, eid, rev).json()["data"]
    old = copy.deepcopy(snap["payload"])
    del old["results"]["market"], old["results"]["value_add"]
    with Session(test_engine) as sess:
        # core UPDATE bypasses the ORM immutability guard; simulates a pre-change row
        sess.execute(update(AnalysisSnapshot).where(AnalysisSnapshot.id == snap["id"]).values(payload=old))
        sess.commit()
    again = client.get(f"{URL}/{eid}/analyses/{snap['id']}", headers=h)
    assert again.status_code == 200 and again.json()["data"]["payload"] == old


VA = {"rehab_rate_per_sqft": 20, "contingency_pct": 10, "arv": 250000, "refinance_ltv_pct": 75}


def _no_sqft_eval(client, h):
    d = _create(client, h)
    f = {k: v for k, v in FILLED.items() if k != "property"}
    r = _put(client, h, d["id"], 1, f | {"value_add": VA}).json()["data"]
    return d["id"], r


def test_unset_sq_ft_is_unknown_for_value_add(client, h):
    eid, r = _no_sqft_eval(client, h)
    v = r["results"]["value_add"]
    assert v["status"] != "available" and v["base_rehab"] is None and v["total_rehab"] is None
    assert "sq_ft" in v["missing"]
    assert r["inputs"]["property"]["sq_ft"] == 1000  # stored number still shown
    # setting sq_ft confirms it; clearing makes it unknown again
    r = _prop(client, h, eid, r["revision"], sq_ft=1500)
    v = r["results"]["value_add"]
    assert v["total_rehab"] == 33000 and "sq_ft" not in v["missing"]
    r = _prop(client, h, eid, r["revision"], sq_ft=None)
    assert "sq_ft" in r["results"]["value_add"]["missing"] and r["results"]["value_add"]["total_rehab"] is None


def test_sq_ft_resend_noop_and_first_confirmation_bumps_once(client, h):
    eid, r = _no_sqft_eval(client, h)
    r1 = _prop(client, h, eid, r["revision"], sq_ft=1000)  # first confirmation of a legacy value
    assert r1["revision"] == r["revision"] + 1
    r2 = _prop(client, h, eid, r1["revision"], sq_ft=1000)
    assert r2["revision"] == r1["revision"]


def test_financed_unknown_price_total_capital_is_none(client, h):
    d = _create(client, h)
    fin = {"purchase_mode": "financed", "mode": "LTV %", "ltv_pct": 75, "interest_rate_pct": 7.0, "term_years": 30, "closing_costs_pct": 3}
    r = _put(client, h, d["id"], 1, {"property": {"sq_ft": 1500}, "financing": fin, "value_add": VA}).json()["data"]
    v = r["results"]["value_add"]
    assert v["total_capital_needed"] is None and "purchase_price" in v["missing"]


def test_snapshot_inputs_include_saved_value_add_only(client, h):
    eid, rev = _filled(client, h)
    plain = _save(client, h, eid, rev).json()["data"]["payload"]
    assert "value_add" not in plain["inputs"]["evaluation"]
    rev = _get(client, h, eid)["revision"]
    _put(client, h, eid, rev, {"value_add": {"arv": 250000, "contingency_pct": 10}})
    rev = _get(client, h, eid)["revision"]
    snap = _save(client, h, eid, rev).json()["data"]
    assert snap["payload"]["inputs"]["evaluation"]["value_add"] == {"arv": 250000, "contingency_pct": 10}
    again = client.get(f"{URL}/{eid}/analyses/{snap['id']}", headers=h).json()["data"]
    assert again["payload"] == snap["payload"]
    assert "value_add" not in _get(client, h, eid)["inputs"]["property"]
