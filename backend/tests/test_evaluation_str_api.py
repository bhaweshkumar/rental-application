"""STR through the evaluation API: registry, results, snapshots, decisions, switching (REQ-1201, 1204, 1206, 1210, D7)."""
import itertools

import pytest

from app.repositories.deal_repo import deal_repo
from tests.test_evaluation_decisions_api import FILLED, URL, _decide, _filled, _put, _save, h_fixture  # noqa: F401
from tests.test_evaluation_flip_api import FLIP_INPUTS
from tests.test_evaluation_wholesale_api import W_INPUTS

h = h_fixture
STR_BLOCK = {
    "adr": 200, "occupancy_pct": 65, "avg_stay_nights": 3, "cleaning_cost_per_turn": 80, "platform_fee_pct": 3,
    "management_pct": 20, "str_tax_pct": 8, "monthly_supplies": 150, "monthly_utilities": 300, "monthly_insurance": 200,
    "monthly_property_taxes": 350, "monthly_hoa": 0, "monthly_software": 40, "monthly_other_fixed": 0, "furnishing_cost": 25000,
}
# The spec worked example: cash purchase, 3% closing.
S_INPUTS = {"purchase_price": 300000, "property": {"state": "Texas"},
            "financing": {"purchase_mode": "cash", "closing_costs_pct": 3}, "str": STR_BLOCK}


def _create(client, h, **extra):
    return client.post(URL, headers=h, json={"name": "S", "address": "9 Elm St", **extra})


def _str(client, h, inputs=S_INPUTS):
    d = _create(client, h, strategy="str").json()["data"]
    return _put(client, h, d["id"], 1, inputs).json()["data"]


def test_create_str_ok_and_listed_enabled(client, h):
    r = _create(client, h, strategy="str")
    assert r.status_code == 200 and r.json()["data"]["strategy"] == "str"
    assert all(s["enabled"] for s in client.get(f"{URL}/strategies", headers=h).json()["data"])


def test_new_str_lists_only_str_fields(client, h):
    res = _create(client, h, strategy="str").json()["data"]["results"]
    assert res["engine_version"] == "2026.12.11" and res["complete"] is False
    assert not {"sq_ft", "year_built", "market_phase", "monthly_rent"} & set(res["missing_fields"])
    assert {"state", "purchase_price", "purchase_mode", "closing_costs_pct", "adr", "occupancy_pct", "furnishing_cost"} <= set(res["missing_fields"])
    assert res["noi"] is None and res["monthly_cash_flow"] is None and res["verdict"]["status"] == "incomplete"


def test_worked_example_through_api(client, h):
    res = _str(client, h)["results"]
    assert res["complete"] and res["missing_fields"] == []
    assert (res["revenue"], res["noi"], res["monthly_cash_flow"], res["total_cash_needed"]) == (47450.00, 13933.83, 1161.15, 334000.00)
    assert (res["cash_on_cash_pct"], res["cap_rate_pct"], res["dscr"], res["break_even_occupancy_pct"]) == (4.17, 4.64, None, 30.71)
    assert res["verdict"]["status"] == "meets_criteria"


def test_financed_uses_financing_service(client, h):
    inputs = S_INPUTS | {"financing": {"purchase_mode": "financed", "ltv_pct": 80, "interest_rate_pct": 7, "term_years": 30, "closing_costs_pct": 3}}
    res = _str(client, h, inputs)["results"]
    assert res["complete"] and res["total_cash_needed"] == 60000 + 9000 + 25000
    assert res["annual_debt_service"] == pytest.approx(240000 * (0.07 / 12 * (1 + 0.07 / 12) ** 360 / ((1 + 0.07 / 12) ** 360 - 1)) * 12, abs=0.01)
    assert res["dscr"] == pytest.approx(res["noi"] / res["annual_debt_service"], abs=0.005)
    assert res["annual_cash_flow"] == pytest.approx(res["noi"] - res["annual_debt_service"], abs=0.01)


def test_blank_month_without_flat_value_lists_adr_and_occupancy(client, h):
    flat = {k: v for k, v in STR_BLOCK.items() if k not in ("adr", "occupancy_pct")}
    inputs = S_INPUTS | {"str": flat | {"adr_by_month": [200] * 12, "occupancy_by_month": [60] * 11 + [None]}}
    res = _str(client, h, inputs)["results"]
    assert {"adr", "occupancy_pct"} <= set(res["missing_fields"]) and res["revenue"] is None
    full = S_INPUTS | {"str": flat | {"adr_by_month": [200] * 12, "occupancy_by_month": [60] * 12}}
    assert _str(client, h, full)["results"]["complete"] is True


def test_str_snapshot_payload_carries_block(client, h):
    d = _str(client, h)
    s = _save(client, h, d["id"], d["revision"]).json()["data"]["payload"]
    assert s["strategy"] == "str" and s["schema_version"] == 2 and s["engine_version"] == "2026.12.11"
    assert s["results"]["str"]["noi"] == 13933.83 and s["results"]["evaluation"]["status"] == "meets_criteria"
    assert s["missing_fields"] == [] and s["inputs"]["evaluation"]["str"]["adr"] == 200
    assert s["assumptions"]["criteria"] == {"monthly_cash_flow_target": 300, "dscr_target": 1.2}
    assert "flip" not in s["results"] and "wholesale" not in s["results"]


def test_other_snapshots_have_no_str_block(client, h):
    eid, rev = _filled(client, h)
    assert "str" not in _save(client, h, eid, rev).json()["data"]["payload"]["results"]


def test_snapshot_survives_switch_away_and_is_outdated(client, h):
    d = _str(client, h)
    snap = _save(client, h, d["id"], d["revision"]).json()["data"]
    sw = _put(client, h, d["id"], d["revision"], {}, strategy="ltr").json()["data"]
    assert sw["inputs"]["str"]["adr"] == 200
    got = client.get(f"{URL}/{d['id']}/analyses/{snap['id']}", headers=h).json()["data"]
    assert got["outdated"] is True and got["payload"]["results"]["str"]["revenue"] == 47450.00
    assert _put(client, h, d["id"], sw["revision"], {}, strategy="str").json()["data"]["results"]["noi"] == 13933.83


def test_pursue_blocked_with_str_grouping_then_warnings(client, h):
    d = _create(client, h, strategy="str").json()["data"]
    blocked = _decide(client, h, d["id"], 1)
    assert blocked.status_code == 422 and "INCOMPLETE_DECISION" in blocked.text
    by_step = blocked.json()["error"]["detail"][0]["missing_fields_by_step"]
    assert set(by_step) == {"property", "financing", "str"} and "purchase_price" in by_step["property"] and "adr" in by_step["str"]
    assert _decide(client, h, d["id"], 1, "investigate_further").status_code == 200

    zero = S_INPUTS | {"str": STR_BLOCK | {"adr": 0, "platform_fee_pct": 0}}
    d = _put(client, h, d["id"], 1, zero).json()["data"]
    ready = client.get(f"{URL}/{d['id']}/decision-readiness", headers=h).json()["data"]
    assert [w["code"] for w in ready["warnings"]] == ["STR_REVENUE_ZERO", "STR_COSTS_ZERO"]
    no_ack = _decide(client, h, d["id"], d["revision"])
    assert no_ack.status_code == 422 and "WARNINGS_NOT_ACKNOWLEDGED" in no_ack.text
    ok = _decide(client, h, d["id"], d["revision"], acknowledged_warnings=["STR_REVENUE_ZERO", "STR_COSTS_ZERO"])
    assert ok.status_code == 200


def test_warnings_absent_for_unknown_and_positive(client, h):
    d = _str(client, h)
    assert d["results"]["warnings"] == []
    d = _put(client, h, d["id"], d["revision"], {"str": {"adr": None}}).json()["data"]
    assert d["results"]["warnings"] == []


def test_mixed_decision_gap_counts_use_each_strategys_required_set(client, h, db):
    def totals():
        m = deal_repo.local_metrics(db)
        return {k: sum(month[k] for month in m.values()) for k in ("complete_decisions", "decisions_with_gaps")}

    before = totals()
    eid, rev = _filled(client, h)
    assert _decide(client, h, eid, rev).status_code == 200
    d = _create(client, h, strategy="str").json()["data"]
    assert _decide(client, h, d["id"], 1, "investigate_further").status_code == 200
    s = _str(client, h)
    assert _decide(client, h, s["id"], s["revision"], "pass").status_code == 200
    after = totals()
    assert {k: after[k] - before[k] for k in after} == {"complete_decisions": 2, "decisions_with_gaps": 1}


_ALL = FLIP_INPUTS | W_INPUTS | S_INPUTS


@pytest.mark.parametrize("a,b", [p for p in itertools.permutations(["ltr", "flip", "wholesale", "str"], 2) if "str" in p])
def test_switch_and_back_keeps_every_input(client, h, a, b):
    d = _create(client, h, strategy=a).json()["data"]
    d = _put(client, h, d["id"], 1, _ALL).json()["data"]
    sw = _put(client, h, d["id"], d["revision"], {}, strategy=b).json()["data"]
    assert sw["strategy"] == b and sw["revision"] == d["revision"] + 1
    back = _put(client, h, d["id"], sw["revision"], {}, strategy=a).json()["data"]
    assert back["inputs"] == d["inputs"]
