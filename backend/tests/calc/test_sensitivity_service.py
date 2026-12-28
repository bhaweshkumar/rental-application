"""Phase 16 sensitivity service (REQ-1701)."""
import copy
import time
from dataclasses import asdict

import pytest

from app.models.schemas.evaluations import EvaluationInputs
from app.services import evaluation_service as svc
from app.services.calc import sensitivity_service as ss
from tests.test_evaluation_decisions_api import FILLED

CELL_KEYS = {"row_index", "col_index", "step_label", "flexed_value", "value", "reason", "pass_state", "rank", "is_base"}


def _profile(**overrides):
    inputs = copy.deepcopy(FILLED)
    for path, value in overrides.items():
        inputs[path] = value
    return svc.apply_inputs(svc.build_new_profile("Oak", "1 Oak St"), EvaluationInputs.model_validate(inputs))


def _grid(profile, a, b, metric="monthly_cash_flow", **steps):
    axes = [{"input": a, "steps": steps.get("a")}, {"input": b, "steps": steps.get("b")}]
    return ss.run(profile, "ltr", axes, metric)


def test_step_zero_equals_base_and_cell_schema():
    p = _profile()
    out = _grid(p, "purchase_price", "monthly_rent")
    base = svc.compute_results(p, "ltr")["outputs"]["monthly_cash_flow"]
    assert out["mode"] == "two_way" and len(out["cells"]) == 25
    zero = [c for c in out["cells"] if c["is_base"]]
    assert len(zero) == 1 and zero[0]["value"] == base
    assert all(set(c) == CELL_KEYS for c in out["cells"])
    assert out["base"]["engine_version"] == svc.ENGINE_VERSION
    assert {c["rank"] for c in out["cells"]} <= {0, 1, 2, 3, 4}
    assert out["cells"][0]["step_label"] == "-10% / -10%"


def test_profile_not_mutated():
    p = _profile()
    before = asdict(p)
    _grid(p, "purchase_price", "interest_rate_pct")
    assert asdict(p) == before


def test_pass_state_comes_from_criteria_and_cap_rate_has_none():
    p = _profile()
    cf = ss.run(p, "ltr", [{"input": "monthly_rent"}], "monthly_cash_flow")
    assert {c["pass_state"] for c in cf["cells"]} <= {"pass", "fail", "unknown", "not_applicable", "none"}
    assert any(c["pass_state"] == "fail" for c in cf["cells"]) or any(c["pass_state"] == "pass" for c in cf["cells"])
    cap = _grid(p, "purchase_price", "monthly_rent", "cap_rate")
    assert {c["pass_state"] for c in cap["cells"]} == {"none"}


def test_one_way_returns_all_metrics_per_row():
    out = ss.run(_profile(), "ltr", [{"input": "vacancy_pct"}], None)
    assert out["mode"] == "one_way" and out["metrics"] == list(ss.METRICS)
    assert len(out["cells"]) == 5 * len(ss.METRICS)
    assert out["cells"][1]["col_index"] == 1 and out["cells"][1]["step_label"] == "-2 pts"


def test_unset_price_missing_input_and_nothing_else_flagged():
    p = _profile()
    p.acquisition_details.purchase_price = None
    out = ss.run(p, "ltr", [{"input": "purchase_price"}], "monthly_cash_flow", check_base=False)
    assert {c["reason"] for c in out["cells"]} == {"missing_input"} and all(c["value"] is None for c in out["cells"])


def test_rent_zero_flexes_to_zero_and_is_computed():
    p = _profile()
    p.verdict_inputs.monthly_rent = 0.0
    out = ss.run(p, "ltr", [{"input": "monthly_rent"}], "monthly_cash_flow", check_base=False)
    assert all(c["reason"] != "missing_input" and c["flexed_value"] == 0 for c in out["cells"])


def test_cash_purchase_rate_axis_not_applicable():
    p = _profile(financing={"purchase_mode": "cash", "closing_costs_pct": 3})
    out = ss.run(p, "ltr", [{"input": "interest_rate_pct"}], "monthly_cash_flow")
    cf = [c for c in out["cells"] if c["col_index"] == 0]
    assert {c["reason"] for c in cf} == {"not_applicable"} and all(c["value"] is None for c in cf)


def test_invalid_flexed_values_are_null_not_zero():
    p = _profile()
    out = ss.run(p, "ltr", [{"input": "purchase_price", "steps": [-100, 0]}], "monthly_cash_flow")
    cf = [c for c in out["cells"] if c["col_index"] == 0]
    assert cf[0]["reason"] == "invalid_input" and cf[0]["value"] is None and cf[1]["value"] is not None
    v = ss.run(p, "ltr", [{"input": "vacancy_pct", "steps": [-10, 100]}], "monthly_cash_flow")
    assert v["cells"][0]["reason"] == "invalid_input"  # 6 - 10 < 0
    assert [c["reason"] for c in v["cells"] if c["col_index"] == 0][1] == "invalid_input"  # 106 > 100
    r = ss.run(p, "ltr", [{"input": "interest_rate_pct", "steps": [-8]}], "monthly_cash_flow")
    assert r["cells"][0]["reason"] == "invalid_input"


def test_incomplete_cell_is_null_only_for_that_cell(monkeypatch):
    p = _profile()
    from app.services import strategies
    entry = strategies.STRATEGIES["ltr"]
    real = entry.compute_results
    calls = {"n": 0}

    def flaky(profile, **kw):
        res = real(profile, **kw)
        calls["n"] += 1
        if calls["n"] == 3:
            res = {**res, "complete": False}
        return res

    monkeypatch.setitem(strategies.STRATEGIES, "ltr", type(entry)(**{**entry.__dict__, "compute_results": flaky}))
    out = ss.run(p, "ltr", [{"input": "monthly_rent"}], "monthly_cash_flow", check_base=False)
    cf = [c for c in out["cells"] if c["col_index"] == 0]
    assert sum(c["reason"] == "incomplete" for c in cf) == 1 and sum(c["value"] is not None for c in cf) == 4


def test_dscr_unavailable_is_null_never_zero():
    p = _profile(financing={"purchase_mode": "cash", "closing_costs_pct": 3})
    out = ss.run(p, "ltr", [{"input": "monthly_rent"}], None)
    dscr = [c for c in out["cells"] if c["col_index"] == 1]
    assert all(c["value"] is None for c in dscr)


def test_errors_and_caps():
    p = _profile()
    with pytest.raises(ss.NotSupported):
        ss.run(p, "flip", [{"input": "monthly_rent"}], None)
    with pytest.raises(ss.IncompleteBase) as e:
        ss.run(svc.build_new_profile("a", "b"), "ltr", [{"input": "monthly_rent"}], None)
    assert e.value.missing_fields
    with pytest.raises(ValueError):
        ss.run(p, "ltr", [{"input": "monthly_rent", "steps": list(range(10))}], None)
    with pytest.raises(ValueError):
        _grid(p, "monthly_rent", "monthly_rent")
    with pytest.raises(ValueError):
        ss.run(p, "ltr", [{"input": "bogus"}], None)


def test_rank_ties_and_all_equal():
    assert ss._ranks([1.0, 1.0, 1.0]) == [2, 2, 2]
    assert ss._ranks([None, 5.0]) == [None, 2]
    assert ss._ranks([1, 2, 3, 4, 5]) == [0, 1, 2, 3, 4]


def test_max_grid_timing_report():
    p = _profile()
    t = time.perf_counter()
    svc.compute_results(p, "ltr")
    one = time.perf_counter() - t
    t = time.perf_counter()
    ss.run(p, "ltr", [{"input": "monthly_rent", "steps": list(range(-4, 5))}, {"input": "purchase_price", "steps": list(range(-4, 5))}], "monthly_cash_flow")
    big = time.perf_counter() - t
    print(f"TIMING one_run={one * 1000:.1f}ms grid_9x9={big:.2f}s")
    assert big < 2.0
