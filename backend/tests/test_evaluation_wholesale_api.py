"""Wholesale through the evaluation API: registry, inputs, results, snapshots, decisions, switching (REQ-1001 to 1003, 1010, D7)."""
from app.repositories.deal_repo import deal_repo
from tests.test_evaluation_decisions_api import URL, _decide, _filled, _put, _save, h_fixture  # noqa: F401
from tests.strategy_helpers import disable
from tests.test_evaluation_flip_api import FLIP_INPUTS

h = h_fixture
W_INPUTS = {
    "purchase_price": 150000,
    "value_add": {"arv": 300000},
    "wholesale": {"repair_estimate": 40000, "assignment_fee": 12000, "marketing_cost": 500, "closing_costs": 1000},
}


def _create(client, h, **extra):
    return client.post(URL, headers=h, json={"name": "W", "address": "9 Elm St", **extra})


def _wholesale(client, h, inputs=W_INPUTS):
    d = _create(client, h, strategy="wholesale").json()["data"]
    return _put(client, h, d["id"], 1, inputs).json()["data"]


def test_create_wholesale_ok_str_still_rejected(client, h, monkeypatch):
    disable(monkeypatch, "str")
    r = _create(client, h, strategy="wholesale")
    assert r.status_code == 200 and r.json()["data"]["strategy"] == "wholesale"
    assert "wholesale" in {s["name"] for s in client.get(f"{URL}/strategies", headers=h).json()["data"] if s["enabled"]}
    w = _create(client, h, strategy="str")
    assert w.status_code == 422 and "strategy_not_available" in w.text


def test_new_wholesale_lists_only_wholesale_fields(client, h):
    res = _create(client, h, strategy="wholesale").json()["data"]["results"]
    assert res["engine_version"] == "2026.12.11" and res["complete"] is False
    assert res["missing_fields"] == ["purchase_price", "arv", "repair_estimate", "assignment_fee", "marketing_cost", "closing_costs"]
    assert res["end_buyer_max_price"] is None and res["net_wholesale_profit"] is None


def test_worked_example_through_api_complete_without_sqft_state_financing(client, h):
    d = _wholesale(client, h)
    res = d["results"]
    assert res["complete"] and res["missing_fields"] == []
    assert (res["end_buyer_max_price"], res["max_contract_price"], res["end_buyer_price"], res["spread"],
            res["net_wholesale_profit"], res["end_buyer_profit_estimate"]) == (170000, 158000, 162000, 20000, 10500, 98000)
    assert res["verdict"]["status"] == "meets_criteria"
    assert d["inputs"]["wholesale"]["assignment_fee"] == 12000 and d["inputs"]["wholesale_criteria"]["min_net_profit"] is None


def test_input_ranges_and_null_removal_and_explicit_zero(client, h):
    d = _create(client, h, strategy="wholesale").json()["data"]
    bad = _put(client, h, d["id"], 1, {"wholesale": {"assignment_fee": -1}})
    assert bad.status_code == 422 and "assignment_fee" in bad.text
    bad = _put(client, h, d["id"], 1, {"wholesale_criteria": {"investor_target_pct": 101}})
    assert bad.status_code == 422 and "investor_target_pct" in bad.text
    ok = _put(client, h, d["id"], 1, {"wholesale": {"marketing_cost": 0}, "wholesale_criteria": {"min_net_profit": 0}}).json()["data"]
    assert ok["inputs"]["wholesale"]["marketing_cost"] == 0
    assert ok["results"]["criteria"]["min_net_profit"] == {"value": 0, "is_default": False}
    cleared = _put(client, h, d["id"], ok["revision"], {"wholesale": {"marketing_cost": None}}).json()["data"]
    assert cleared["inputs"]["wholesale"]["marketing_cost"] is None and "marketing_cost" in cleared["results"]["missing_fields"]


def test_arv_round_trips_with_flip(client, h):
    d = _wholesale(client, h)
    f = _put(client, h, d["id"], d["revision"], {}, strategy="flip").json()["data"]
    assert f["inputs"]["value_add"]["arv"] == 300000
    f = _put(client, h, d["id"], f["revision"], {"value_add": {"arv"  : 310000}}).json()["data"]
    back = _put(client, h, d["id"], f["revision"], {}, strategy="wholesale").json()["data"]
    assert back["inputs"]["value_add"]["arv"] == 310000 and back["inputs"]["wholesale"]["repair_estimate"] == 40000


def test_wholesale_snapshot_payload_carries_block(client, h):
    d = _wholesale(client, h)
    s = _save(client, h, d["id"], d["revision"]).json()["data"]["payload"]
    assert s["strategy"] == "wholesale" and s["schema_version"] == 2 and s["engine_version"] == "2026.12.11"
    assert s["results"]["wholesale"]["net_wholesale_profit"] == 10500 and s["results"]["evaluation"]["status"] == "meets_criteria"
    assert s["missing_fields"] == [] and s["inputs"]["evaluation"]["wholesale"]["assignment_fee"] == 12000
    assert s["assumptions"]["criteria"] == {"investor_target_pct": 70, "min_net_profit": 10000}
    assert "flip" not in s["results"]


def test_ltr_snapshot_has_no_wholesale_block(client, h):
    eid, rev = _filled(client, h)
    p = _save(client, h, eid, rev).json()["data"]["payload"]
    assert p["strategy"] == "ltr" and "wholesale" not in p["results"]


def test_snapshot_survives_switch_away_and_is_outdated(client, h):
    d = _wholesale(client, h)
    snap = _save(client, h, d["id"], d["revision"]).json()["data"]
    sw = _put(client, h, d["id"], d["revision"], {}, strategy="ltr").json()["data"]
    assert sw["inputs"]["wholesale"]["assignment_fee"] == 12000
    got = client.get(f"{URL}/{d['id']}/analyses/{snap['id']}", headers=h).json()["data"]
    assert got["outdated"] is True and got["payload"]["strategy"] == "wholesale"
    assert got["payload"]["results"]["wholesale"]["spread"] == 20000
    back = _put(client, h, d["id"], sw["revision"], {}, strategy="wholesale").json()["data"]
    assert back["results"]["net_wholesale_profit"] == 10500


def test_pursue_blocked_by_missing_with_own_grouping_then_warnings(client, h):
    d = _create(client, h, strategy="wholesale").json()["data"]
    blocked = _decide(client, h, d["id"], 1)
    assert blocked.status_code == 422 and "INCOMPLETE_DECISION" in blocked.text
    by_step = blocked.json()["error"]["detail"][0]["missing_fields_by_step"]
    assert by_step == {"property": ["purchase_price"], "wholesale": ["arv", "repair_estimate", "assignment_fee", "marketing_cost", "closing_costs"]}
    assert _decide(client, h, d["id"], 1, "investigate_further").status_code == 200

    zero = {**W_INPUTS, "wholesale": {**W_INPUTS["wholesale"], "repair_estimate": 0, "marketing_cost": 0}}
    d = _put(client, h, d["id"], 1, zero).json()["data"]
    ready = client.get(f"{URL}/{d['id']}/decision-readiness", headers=h).json()["data"]
    assert [w["code"] for w in ready["warnings"]] == ["WHOLESALE_REPAIRS_ZERO", "WHOLESALE_COSTS_ZERO"]
    assert ready["decisions"]["pursue"]["allowed"] is True
    no_ack = _decide(client, h, d["id"], d["revision"])
    assert no_ack.status_code == 422 and "WARNINGS_NOT_ACKNOWLEDGED" in no_ack.text
    ok = _decide(client, h, d["id"], d["revision"], acknowledged_warnings=["WHOLESALE_REPAIRS_ZERO", "WHOLESALE_COSTS_ZERO"])
    assert ok.status_code == 200


def test_mixed_decision_gap_counts_use_each_strategys_required_set(client, h, db):
    def totals():
        m = deal_repo.local_metrics(db)
        return {k: sum(month[k] for month in m.values()) for k in ("complete_decisions", "decisions_with_gaps")}

    before = totals()
    eid, rev = _filled(client, h)
    assert _decide(client, h, eid, rev).status_code == 200  # complete LTR
    d = _create(client, h, strategy="wholesale").json()["data"]
    assert _decide(client, h, d["id"], 1, "investigate_further").status_code == 200  # gaps
    w = _wholesale(client, h)
    assert _decide(client, h, w["id"], w["revision"], "pass").status_code == 200  # complete Wholesale
    after = totals()
    assert {k: after[k] - before[k] for k in after} == {"complete_decisions": 2, "decisions_with_gaps": 1}


def test_switch_ltr_wholesale_ltr_keeps_inputs_and_flip_inputs(client, h):
    eid, rev = _filled(client, h)
    snap = _save(client, h, eid, rev).json()["data"]
    sw = _put(client, h, eid, rev, {**FLIP_INPUTS, **W_INPUTS}, strategy="wholesale").json()["data"]
    assert sw["revision"] > rev and sw["inputs"]["income"]["monthly_rent"] == 2400
    assert sw["inputs"]["flip"]["hold_months"] == 6 and sw["inputs"]["wholesale"]["assignment_fee"] == 12000
    back = _put(client, h, eid, sw["revision"], {}, strategy="ltr").json()["data"]
    assert back["inputs"]["wholesale"]["assignment_fee"] == 12000 and back["inputs"]["income"]["monthly_rent"] == 2400
    assert back["results"]["complete"] is True
    assert client.get(f"{URL}/{eid}/analyses/{snap['id']}", headers=h).json()["data"]["outdated"] is True


def test_compare_excludes_wholesale(client, h):
    eid, _ = _filled(client, h)
    w = _wholesale(client, h)
    r = client.get(f"{URL}/compare?ids={eid}&ids={w['id']}&metric=cap_rate", headers=h)
    assert r.status_code == 200 and r.json()["data"]["excluded"] == [{"id": w["id"], "reason": "unsupported_strategy"}]
