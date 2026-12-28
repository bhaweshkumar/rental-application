"""Flip through the evaluation API: registry, results, snapshots, decisions, switching (REQ-901, 910; D5)."""
import uuid

from app.repositories.deal_repo import deal_repo
from tests.test_evaluation_decisions_api import FILLED, URL, _decide, _filled, _put, _save, h_fixture  # noqa: F401
from tests.strategy_helpers import disable

h = h_fixture
FLIP_INPUTS = {
    "property": {"state": "Texas", "sq_ft": 1500},
    "purchase_price": 200000,
    "financing": {"purchase_mode": "financed", "closing_costs_pct": 3},
    "value_add": {"rehab_rate_per_sqft": 30, "contingency_pct": 10, "arv": 330000},
    "flip": {"hold_months": 6, "monthly_holding_costs": 1500, "selling_costs_pct": 8, "loan_mode": "LTV %",
             "loan_ltv_pct": 80, "loan_rate_pct": 12, "points_pct": 2},
}


def _create(client, h, **extra):
    return client.post(URL, headers=h, json={"name": "Flip", "address": "9 Elm St", **extra})


def _flip(client, h, inputs=FLIP_INPUTS):
    d = _create(client, h, strategy="flip").json()["data"]
    return _put(client, h, d["id"], 1, inputs).json()["data"]


def test_create_flip_ok_str_still_rejected(client, h, monkeypatch):
    disable(monkeypatch, "str")
    r = _create(client, h, strategy="flip")
    assert r.status_code == 200 and r.json()["data"]["strategy"] == "flip"
    assert "flip" in {s["name"] for s in client.get(f"{URL}/strategies", headers=h).json()["data"] if s["enabled"]}
    w = _create(client, h, strategy="str")
    assert w.status_code == 422 and "strategy_not_available" in w.text


def test_new_flip_lists_flip_fields_not_ltr_fields(client, h):
    res = _create(client, h, strategy="flip").json()["data"]["results"]
    assert res["engine_version"] == "2026.12.11" and res["complete"] is False
    assert "monthly_rent" not in res["missing_fields"] and "year_built" not in res["missing_fields"]
    assert set(res["missing_fields"]) >= {"state", "sq_ft", "purchase_price", "arv", "hold_months"}
    assert res["net_profit"] is None and res["roi_pct"] is None


def test_worked_example_through_api(client, h):
    res = _flip(client, h)["results"]
    assert res["complete"] and res["missing_fields"] == []
    assert (res["net_profit"], res["roi_pct"], res["annualized_roi_pct"], res["max_allowable_offer"],
            res["total_cash_needed"]) == (26300, 22.42, 44.84, 181500, 117300)
    assert res["verdict"]["status"] == "near"


def test_flip_snapshot_payload_carries_flip_block(client, h):
    d = _flip(client, h)
    s = _save(client, h, d["id"], d["revision"]).json()["data"]["payload"]
    assert s["strategy"] == "flip" and s["schema_version"] == 2 and s["engine_version"] == "2026.12.11"
    assert s["results"]["flip"]["net_profit"] == 26300 and s["results"]["evaluation"]["status"] == "near"
    assert s["missing_fields"] == [] and s["inputs"]["evaluation"]["flip"]["hold_months"] == 6
    assert s["assumptions"]["criteria"] == {"mao_pct": 70, "min_net_profit": 25000, "min_roi_pct": 15}


def test_ltr_snapshot_has_no_flip_block(client, h):
    eid, rev = _filled(client, h)
    p = _save(client, h, eid, rev).json()["data"]["payload"]
    assert p["strategy"] == "ltr" and "flip" not in p["results"] and "metrics" in p["results"]["evaluation"]


def test_flip_snapshot_survives_switch_to_ltr_and_is_outdated(client, h):
    d = _flip(client, h)
    snap = _save(client, h, d["id"], d["revision"]).json()["data"]
    sw = _put(client, h, d["id"], d["revision"], {}, strategy="ltr").json()["data"]
    assert sw["inputs"]["flip"]["hold_months"] == 6 and sw["inputs"]["value_add"]["arv"] == 330000
    got = client.get(f"{URL}/{d['id']}/analyses/{snap['id']}", headers=h).json()["data"]
    assert got["outdated"] is True and got["payload"]["strategy"] == "flip"
    assert got["payload"]["results"]["flip"]["net_profit"] == 26300
    hist = client.get(f"{URL}/{d['id']}/history", headers=h).json()["data"]["items"]
    assert hist[0]["status"] == "near"


def test_pursue_blocked_by_missing_then_warnings_then_allowed(client, h):
    d = _create(client, h, strategy="flip").json()["data"]
    blocked = _decide(client, h, d["id"], 1)
    assert blocked.status_code == 422 and "INCOMPLETE_DECISION" in blocked.text and "arv" in blocked.text
    by_step = blocked.json()["error"]["detail"][0]["missing_fields_by_step"]
    assert set(by_step) == {"property", "financing", "value_add", "flip"}
    assert "arv" in by_step["value_add"] and "hold_months" in by_step["flip"] and "state" in by_step["property"]
    assert _decide(client, h, d["id"], 1, "investigate_further").status_code == 200

    zero = {**FLIP_INPUTS, "flip": {**FLIP_INPUTS["flip"], "monthly_holding_costs": 0}}
    d = _put(client, h, d["id"], 1, zero).json()["data"]
    ready = client.get(f"{URL}/{d['id']}/decision-readiness", headers=h).json()["data"]
    assert ready["status"] == "near"
    assert [w["code"] for w in ready["warnings"]] == ["FLIP_HOLDING_COSTS_ZERO"]
    assert ready["decisions"]["pursue"]["allowed"] is True
    no_ack = _decide(client, h, d["id"], d["revision"])
    assert no_ack.status_code == 422 and "WARNINGS_NOT_ACKNOWLEDGED" in no_ack.text
    ok = _decide(client, h, d["id"], d["revision"], acknowledged_warnings=["FLIP_HOLDING_COSTS_ZERO"])
    assert ok.status_code == 200 and ok.json()["data"]["verdict_status"] in ("near", "meets_criteria")


def test_mixed_ltr_and_flip_decisions_count_against_own_required_set(client, h, db):
    def totals():
        m = deal_repo.local_metrics(db)
        return {k: sum(month[k] for month in m.values()) for k in ("complete_decisions", "decisions_with_gaps")}

    before = totals()
    eid, rev = _filled(client, h)
    assert _decide(client, h, eid, rev).status_code == 200  # complete LTR pursue
    d = _create(client, h, strategy="flip").json()["data"]
    assert _decide(client, h, d["id"], 1, "investigate_further").status_code == 200  # Flip with gaps
    f = _flip(client, h)
    assert _decide(client, h, f["id"], f["revision"], "pass").status_code == 200  # complete Flip pass
    after = totals()
    assert {k: after[k] - before[k] for k in after} == {"complete_decisions": 2, "decisions_with_gaps": 1}


def test_switch_ltr_flip_ltr_keeps_inputs_and_bumps_revision(client, h):
    eid, rev = _filled(client, h)
    snap = _save(client, h, eid, rev).json()["data"]
    sw = _put(client, h, eid, rev, FLIP_INPUTS, strategy="flip").json()["data"]
    assert sw["revision"] > rev
    assert sw["inputs"]["income"]["monthly_rent"] == 2400 and sw["inputs"]["flip"]["hold_months"] == 6
    back = _put(client, h, eid, sw["revision"], {}, strategy="ltr").json()["data"]
    assert back["inputs"]["flip"]["hold_months"] == 6 and back["inputs"]["income"]["monthly_rent"] == 2400
    assert back["results"]["complete"] is True and back["results"]["engine_version"] == "2026.12.11"
    assert client.get(f"{URL}/{eid}/analyses/{snap['id']}", headers=h).json()["data"]["outdated"] is True


def test_compare_with_flip_id_is_not_a_server_error(client, h):
    eid, _ = _filled(client, h)
    f = _flip(client, h)
    r = client.get(f"{URL}/compare?ids={eid}&ids={f['id']}&metric=cap_rate", headers=h)
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["excluded"] == [{"id": f["id"], "reason": "unsupported_strategy"}]
    assert [x["id"] for x in data["rows"]] == [eid]


def test_loan_amount_may_not_exceed_purchase_price(client, h):
    d = _create(client, h, strategy="flip").json()["data"]
    flip = {"loan_mode": "Loan amount $", "loan_amount": 250000}
    r = _put(client, h, d["id"], 1, {"purchase_price": 200000, "flip": flip})
    assert r.status_code == 422 and "loan_amount" in r.text
    ok = _put(client, h, d["id"], 1, {"purchase_price": 200000, "flip": {**flip, "loan_amount": 200000}})
    assert ok.status_code == 200
    rev = ok.json()["data"]["revision"]
    low = _put(client, h, d["id"], rev, {"purchase_price": 150000})  # price drop re-applies the check
    assert low.status_code == 422 and "loan_amount" in low.text
    # unknown price: the check applies once price is known
    d2 = _create(client, h, strategy="flip").json()["data"]
    assert _put(client, h, d2["id"], 1, {"flip": flip}).status_code == 200
    assert _put(client, h, d2["id"], 2, {"purchase_price": 100000}).status_code == 422


def test_sq_ft_from_unconfirmed_free_deal_counts_when_shown(client, h, db):
    from app.services import evaluation_service as svc
    from app.services.calc.flip_service import flip_inputs_from_profile
    p = svc.build_new_profile("n", "1 Main St")
    p.property_details.sq_ft = 1800  # as a lead or provider import would store it
    assert flip_inputs_from_profile(p).sq_ft is None  # new deals still need an explicit value
    p.other_details.pop("property_defaults_unconfirmed")
    assert flip_inputs_from_profile(p).sq_ft == 1800
