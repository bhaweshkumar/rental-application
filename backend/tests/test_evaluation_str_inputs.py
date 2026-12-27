"""STR input groups (REQ-1202): ranges, partial writes, null removal, zero vs unknown, 12-entry lists."""
import pytest

from tests.test_evaluation_decisions_api import URL, _create, _put, h_fixture  # noqa: F401

h = h_fixture
STR = ["adr", "occupancy_pct", "avg_stay_nights", "cleaning_cost_per_turn", "platform_fee_pct", "management_pct",
       "str_tax_pct", "monthly_supplies", "monthly_utilities", "monthly_insurance", "monthly_property_taxes",
       "monthly_hoa", "monthly_software", "monthly_other_fixed", "furnishing_cost", "occupancy_by_month", "adr_by_month"]
CRIT = ["monthly_cash_flow_target", "dscr_target"]


def test_groups_empty_then_round_trip(client, h):
    d = _create(client, h)
    assert d["inputs"]["str"] == dict.fromkeys(STR) and d["inputs"]["str_criteria"] == dict.fromkeys(CRIT)
    months = [50, None, 60] + [None] * 9
    r = _put(client, h, d["id"], 1, {"str": {"adr": 180, "occupancy_by_month": months}, "str_criteria": {"dscr_target": 0}}).json()["data"]
    assert r["revision"] == 2
    assert r["inputs"]["str"] == dict.fromkeys(STR) | {"adr": 180, "occupancy_by_month": months}
    assert r["inputs"]["str_criteria"] == dict.fromkeys(CRIT) | {"dscr_target": 0}


def test_explicit_zero_stored_and_null_removes(client, h):
    d = _create(client, h)
    r = _put(client, h, d["id"], 1, {"str": {"occupancy_pct": 0, "monthly_hoa": 0, "adr_by_month": [0] * 12}}).json()["data"]
    assert r["inputs"]["str"]["occupancy_pct"] == 0 and r["inputs"]["str"]["adr"] is None
    assert r["inputs"]["str"]["adr_by_month"] == [0] * 12
    r = _put(client, h, d["id"], 2, {"str": {"occupancy_pct": None, "adr_by_month": None}}).json()["data"]
    assert r["inputs"]["str"]["occupancy_pct"] is None and r["inputs"]["str"]["adr_by_month"] is None
    assert r["inputs"]["str"]["monthly_hoa"] == 0


@pytest.mark.parametrize("group,body,field", [
    ("str", {"occupancy_pct": 101}, "occupancy_pct"), ("str", {"occupancy_pct": -1}, "occupancy_pct"),
    ("str", {"platform_fee_pct": 101}, "platform_fee_pct"), ("str", {"management_pct": -1}, "management_pct"),
    ("str", {"str_tax_pct": 101}, "str_tax_pct"), ("str", {"avg_stay_nights": 0.4}, "avg_stay_nights"),
    ("str", {"adr": -1}, "adr"), ("str", {"furnishing_cost": -1}, "furnishing_cost"),
    ("str", {"monthly_hoa": -1}, "monthly_hoa"), ("str", {"nope": 1}, "nope"),
    ("str", {"occupancy_by_month": [50] * 11}, "occupancy_by_month"), ("str", {"adr_by_month": [100] * 13}, "adr_by_month"),
    ("str", {"occupancy_by_month": [50] * 11 + [101]}, "occupancy_by_month"),
    ("str", {"adr_by_month": [100] * 11 + [-1]}, "adr_by_month"),
    ("str_criteria", {"monthly_cash_flow_target": -1}, "monthly_cash_flow_target"),
    ("str_criteria", {"dscr_target": 101}, "dscr_target"),
])
def test_out_of_range_is_422_naming_the_field(client, h, group, body, field):
    d = _create(client, h)
    r = _put(client, h, d["id"], 1, {group: body})
    assert r.status_code == 422 and field in r.text


def test_boundaries_accepted(client, h):
    d = _create(client, h)
    ok = {"str": {"avg_stay_nights": 0.5, "occupancy_pct": 100, "str_tax_pct": 0, "occupancy_by_month": [0] * 12},
          "str_criteria": {"monthly_cash_flow_target": 0, "dscr_target": 0}}
    assert _put(client, h, d["id"], 1, ok).status_code == 200


def test_other_strategy_inputs_stay_after_str_write(client, h):
    d = _create(client, h)
    r = _put(client, h, d["id"], 1, {"flip": {"hold_months": 6}, "wholesale": {"assignment_fee": 5}}).json()["data"]
    r = _put(client, h, d["id"], r["revision"], {"str": {"adr": 100}}).json()["data"]
    assert r["inputs"]["flip"]["hold_months"] == 6 and r["inputs"]["wholesale"]["assignment_fee"] == 5
