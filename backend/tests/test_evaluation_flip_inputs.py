"""Flip input groups (REQ-902): ranges, partial writes, null removal, zero vs unknown, inputs kept across strategies."""
import pytest

from tests.test_evaluation_decisions_api import URL, _create, _put, h_fixture  # noqa: F401

h = h_fixture
FLIP = ["hold_months", "monthly_holding_costs", "selling_costs_pct", "loan_mode", "loan_ltv_pct",
        "loan_amount", "loan_rate_pct", "points_pct"]
CRIT = ["mao_pct", "min_net_profit", "min_roi_pct"]
SENT = {"hold_months": 6, "monthly_holding_costs": 1500, "selling_costs_pct": 8, "loan_mode": "LTV %",
        "loan_ltv_pct": 80, "loan_amount": 150000, "loan_rate_pct": 12, "points_pct": 2}


def test_groups_empty_then_round_trip(client, h):
    d = _create(client, h)
    assert d["inputs"]["flip"] == dict.fromkeys(FLIP) and d["inputs"]["flip_criteria"] == dict.fromkeys(CRIT)
    r = _put(client, h, d["id"], 1, {"flip": {"hold_months": 4}, "flip_criteria": {"min_roi_pct": -5}}).json()["data"]
    assert r["revision"] == 2
    assert r["inputs"]["flip"] == dict.fromkeys(FLIP) | {"hold_months": 4}
    assert r["inputs"]["flip_criteria"] == dict.fromkeys(CRIT) | {"min_roi_pct": -5}
    r = _put(client, h, d["id"], 2, {"flip": SENT}).json()["data"]
    assert r["inputs"]["flip"] == SENT


def test_explicit_zero_stored_and_null_removes(client, h):
    d = _create(client, h)
    r = _put(client, h, d["id"], 1, {"flip": {"monthly_holding_costs": 0, "points_pct": 0}, "flip_criteria": {"min_net_profit": 0}}).json()["data"]
    assert r["inputs"]["flip"]["monthly_holding_costs"] == 0 and r["inputs"]["flip"]["points_pct"] == 0
    assert r["inputs"]["flip"]["hold_months"] is None
    assert r["inputs"]["flip_criteria"]["min_net_profit"] == 0
    r = _put(client, h, d["id"], 2, {"flip": {"points_pct": None}}).json()["data"]
    assert r["inputs"]["flip"]["points_pct"] is None and r["inputs"]["flip"]["monthly_holding_costs"] == 0
    assert _put(client, h, d["id"], 3, {"flip": {}}).json()["data"]["revision"] == 3  # no-op keeps revision


@pytest.mark.parametrize("group,body,field", [
    ("flip", {"hold_months": 0}, "hold_months"), ("flip", {"hold_months": 61}, "hold_months"),
    ("flip", {"hold_months": 1.5}, "hold_months"), ("flip", {"monthly_holding_costs": -1}, "monthly_holding_costs"),
    ("flip", {"selling_costs_pct": 101}, "selling_costs_pct"), ("flip", {"loan_mode": "x"}, "loan_mode"),
    ("flip", {"loan_ltv_pct": 0}, "loan_ltv_pct"), ("flip", {"loan_ltv_pct": 101}, "loan_ltv_pct"),
    ("flip", {"loan_amount": -1}, "loan_amount"), ("flip", {"loan_rate_pct": 101}, "loan_rate_pct"),
    ("flip", {"points_pct": -1}, "points_pct"), ("flip", {"nope": 1}, "nope"),
    ("flip_criteria", {"mao_pct": 0}, "mao_pct"), ("flip_criteria", {"mao_pct": 101}, "mao_pct"),
    ("flip_criteria", {"min_net_profit": -1}, "min_net_profit"),
])
def test_out_of_range_is_422_naming_the_field(client, h, group, body, field):
    d = _create(client, h)
    r = _put(client, h, d["id"], 1, {group: body})
    assert r.status_code == 422 and field in r.text


def test_boundaries_accepted(client, h):
    d = _create(client, h)
    ok = {"flip": {"hold_months": 60, "loan_ltv_pct": 1, "selling_costs_pct": 100},
          "flip_criteria": {"mao_pct": 1, "min_roi_pct": -100}}
    assert _put(client, h, d["id"], 1, ok).status_code == 200

