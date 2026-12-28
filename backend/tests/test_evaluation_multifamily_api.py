"""Multifamily through the evaluation API: registry, inputs, results, snapshots, decisions, switching (REQ-1901 to 1911)."""
import itertools
import subprocess

import pytest

from app.services import strategies
from tests.strategy_helpers import disable
from tests.test_evaluation_decisions_api import URL, _create as _create_ltr, _decide, _filled, _put, _save, h_fixture  # noqa: F401
from tests.test_evaluation_flip_api import FLIP_INPUTS
from tests.test_evaluation_str_api import S_INPUTS
from tests.test_evaluation_wholesale_api import W_INPUTS

h = h_fixture
UNITS = [{"label": "1BR", "count": 2, "monthly_rent": 1100}, {"label": "2BR", "count": 2, "monthly_rent": 1400}]
MF = {"units": UNITS, "vacancy_pct": 5, "other_monthly_income": 200, "expense_method": "ratio", "expense_ratio_pct": 40}
# Spec worked example: cash, 2% closing.
M_INPUTS = {"purchase_price": 500000, "property": {"state": "Texas"},
            "financing": {"purchase_mode": "cash", "closing_costs_pct": 2}, "multifamily": MF}


def _create(client, h, **extra):
    return client.post(URL, headers=h, json={"name": "M", "address": "9 Elm St", **extra})


def _mf(client, h, inputs=M_INPUTS):
    d = _create(client, h, strategy="multifamily").json()["data"]
    return _put(client, h, d["id"], 1, inputs).json()["data"]


def test_create_ok_and_listed_enabled(client, h):
    r = _create(client, h, strategy="multifamily")
    assert r.status_code == 200 and r.json()["data"]["strategy"] == "multifamily"
    listed = {s["name"]: s["enabled"] for s in client.get(f"{URL}/strategies", headers=h).json()["data"]}
    assert listed["multifamily"] is True


def test_unavailable_and_unknown_strategy(client, h, monkeypatch):
    disable(monkeypatch, "multifamily")
    r = _create(client, h, strategy="multifamily")
    assert r.status_code == 422 and "strategy_not_available" in r.text  # create is 422; a stored deal maps to 409
    assert "strategy_not_available" not in _create(client, h, strategy="nope").text


def test_no_migration_added():
    out = subprocess.run(["git", "status", "--porcelain", "alembic/versions"], capture_output=True, text=True).stdout
    assert out == ""


def test_new_lists_only_multifamily_fields(client, h):
    res = _create(client, h, strategy="multifamily").json()["data"]["results"]
    assert not {"sq_ft", "year_built", "market_phase", "monthly_rent"} & set(res["missing_fields"])
    assert {"state", "purchase_price", "units", "other_monthly_income", "expense_method"} <= set(res["missing_fields"])
    assert res["noi"] is None and res["verdict"]["status"] == "incomplete"


def test_worked_example_through_api(client, h):
    res = _mf(client, h)["results"]
    assert res["complete"] and res["missing_fields"] == []
    assert (res["noi"], res["cap_rate_pct"], res["grm"], res["noi_per_unit"]) == (35640, 7.13, 8.33, 8910)
    assert (res["total_cash_needed"], res["cash_on_cash_pct"], res["break_even_occupancy_pct"]) == (510000, 6.99, 38.08)
    assert res["verdict"]["status"] == "meets_criteria" and res["unit_count"] == 4


def test_financed_uses_financing_service(client, h):
    inputs = M_INPUTS | {"financing": {"purchase_mode": "financed", "ltv_pct": 80, "interest_rate_pct": 7, "term_years": 30, "closing_costs_pct": 2}}
    res = _mf(client, h, inputs)["results"]
    assert res["complete"] and res["total_cash_needed"] == 100000 + 10000
    assert res["dscr"] == pytest.approx(res["noi"] / res["annual_debt_service"], abs=0.005)


def test_units_round_trip_replace_whole_and_clear(client, h):
    d = _mf(client, h)
    assert d["inputs"]["multifamily"]["units"] == [dict(r, vacancy_pct=None) for r in UNITS]
    one = [{"count": 3, "monthly_rent": 0, "vacancy_pct": 0}]
    r = _put(client, h, d["id"], d["revision"], {"multifamily": {"units": one}}).json()["data"]
    assert r["inputs"]["multifamily"]["units"] == [{"label": None, "count": 3, "monthly_rent": 0, "vacancy_pct": 0}]
    r = _put(client, h, d["id"], r["revision"], {"multifamily": {"units": None, "other_monthly_income": 0}}).json()["data"]
    assert r["inputs"]["multifamily"]["units"] is None and r["inputs"]["multifamily"]["other_monthly_income"] == 0


@pytest.mark.parametrize("body,field", [
    ({"units": [{"count": 0, "monthly_rent": 1}]}, "units"), ({"units": [UNITS[0], {"count": 501, "monthly_rent": 1}]}, "1"),
    ({"units": [UNITS[0], {"count": 1.5, "monthly_rent": 1}]}, "count"), ({"units": [{"count": 1, "monthly_rent": -1}]}, "monthly_rent"),
    ({"units": [UNITS[0], {"count": 1, "monthly_rent": 1, "vacancy_pct": 101}]}, "vacancy_pct"),
    ({"units": [{"count": 1, "monthly_rent": 1, "label": "x" * 41}]}, "label"), ({"units": []}, "units"),
    ({"units": [UNITS[0]] * 26}, "units"), ({"vacancy_pct": 101}, "vacancy_pct"), ({"expense_ratio_pct": -1}, "expense_ratio_pct"),
    ({"expense_method": "both"}, "expense_method"), ({"monthly_operating_expenses": -1}, "monthly_operating_expenses"),
    ({"other_monthly_income": -1}, "other_monthly_income"),
])
def test_invalid_is_422_naming_the_field(client, h, body, field):
    d = _create_ltr(client, h)
    r = _put(client, h, d["id"], 1, {"multifamily": body})
    assert r.status_code == 422 and field in r.text


def test_25_rows_ok_and_criteria_validation(client, h):
    d = _create_ltr(client, h)
    assert _put(client, h, d["id"], 1, {"multifamily": {"units": [UNITS[0]] * 25}}).status_code == 200
    assert _put(client, h, d["id"], 2, {"multifamily_criteria": {"dscr_target": 101}}).status_code == 422


def test_snapshot_payload_carries_block(client, h):
    d = _mf(client, h)
    s = _save(client, h, d["id"], d["revision"]).json()["data"]["payload"]
    assert s["strategy"] == "multifamily" and s["schema_version"] == 2
    assert s["results"]["multifamily"]["noi"] == 35640 and s["results"]["evaluation"]["status"] == "meets_criteria"
    assert s["missing_fields"] == [] and s["inputs"]["evaluation"]["multifamily"]["vacancy_pct"] == 5
    assert s["assumptions"]["criteria"] == {"monthly_cash_flow_target": 300, "dscr_target": 1.2}
    assert not {"flip", "wholesale", "str"} & set(s["results"])


def test_other_snapshots_have_no_multifamily_block(client, h):
    eid, rev = _filled(client, h)
    assert "multifamily" not in _save(client, h, eid, rev).json()["data"]["payload"]["results"]


def test_snapshot_survives_switch_and_is_outdated(client, h):
    d = _mf(client, h)
    snap = _save(client, h, d["id"], d["revision"]).json()["data"]
    sw = _put(client, h, d["id"], d["revision"], {}, strategy="ltr").json()["data"]
    got = client.get(f"{URL}/{d['id']}/analyses/{snap['id']}", headers=h).json()["data"]
    assert got["outdated"] is True and got["payload"]["results"]["multifamily"]["noi"] == 35640
    assert _put(client, h, d["id"], sw["revision"], {}, strategy="multifamily").json()["data"]["results"]["noi"] == 35640


def test_pursue_blocked_with_grouping_then_warnings(client, h):
    d = _create(client, h, strategy="multifamily").json()["data"]
    blocked = _decide(client, h, d["id"], 1)
    assert blocked.status_code == 422 and "INCOMPLETE_DECISION" in blocked.text
    by_step = blocked.json()["error"]["detail"][0]["missing_fields_by_step"]
    assert set(by_step) == {"property", "financing", "multifamily"} and "units" in by_step["multifamily"]

    zero = M_INPUTS | {"multifamily": MF | {"other_monthly_income": 0, "vacancy_pct": 0, "expense_ratio_pct": 0}}
    d = _put(client, h, d["id"], 1, zero).json()["data"]
    ready = client.get(f"{URL}/{d['id']}/decision-readiness", headers=h).json()["data"]
    codes = [w["code"] for w in ready["warnings"]]
    assert codes == ["MF_VACANCY_ZERO", "MF_EXPENSES_ZERO"]
    no_ack = _decide(client, h, d["id"], d["revision"])
    assert no_ack.status_code == 422 and "WARNINGS_NOT_ACKNOWLEDGED" in no_ack.text
    assert _decide(client, h, d["id"], d["revision"], acknowledged_warnings=codes).status_code == 200


def test_no_warnings_for_unknown_or_normal(client, h):
    d = _mf(client, h)
    assert d["results"]["warnings"] == []
    d = _put(client, h, d["id"], d["revision"], {"multifamily": {"vacancy_pct": None}}).json()["data"]
    assert d["results"]["warnings"] == []


_ALL = FLIP_INPUTS | W_INPUTS | S_INPUTS | M_INPUTS | {"multifamily": MF}
_NAMES = ["ltr", "flip", "wholesale", "str", "multifamily"]


@pytest.mark.parametrize("a,b", [p for p in itertools.permutations(_NAMES, 2) if "multifamily" in p])
def test_switch_and_back_keeps_every_input(client, h, a, b):
    d = _create(client, h, strategy=a).json()["data"]
    d = _put(client, h, d["id"], 1, _ALL).json()["data"]
    sw = _put(client, h, d["id"], d["revision"], {}, strategy=b).json()["data"]
    assert sw["strategy"] == b and sw["revision"] == d["revision"] + 1
    back = _put(client, h, d["id"], sw["revision"], {}, strategy=a).json()["data"]
    assert back["inputs"] == d["inputs"] and back["inputs"]["multifamily"]["units"][1]["count"] == 2


def test_registry_has_five_enabled():
    assert {n for n, s in strategies.STRATEGIES.items() if s.enabled} == set(_NAMES)
