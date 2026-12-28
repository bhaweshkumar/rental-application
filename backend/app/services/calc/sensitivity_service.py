"""Sensitivity grid (Phase 16): re-runs the strategy engine on flexed deep copies of a profile.

Framework-free. No formulas live here; every cell is the registry `compute_results` output (spec D6).
"""
import copy
from bisect import bisect_left
from typing import Optional

from app.constants.criteria_defaults import BUILT_IN_DSCR_TARGET, BUILT_IN_MONTHLY_CASH_FLOW_TARGET

METRICS = ("monthly_cash_flow", "dscr", "cap_rate")
MAX_STEPS = 9
# input -> (unit, default steps, label)
INPUTS = {
    "purchase_price": ("percent", [-10, -5, 0, 5, 10], "Purchase price"),
    "monthly_rent": ("percent", [-10, -5, 0, 5, 10], "Monthly rent"),
    "interest_rate_pct": ("points", [-1, -0.5, 0, 0.5, 1], "Interest rate"),
    "vacancy_pct": ("points", [-2, -1, 0, 1, 2], "Vacancy"),
}
_CRITERION = {"monthly_cash_flow": "monthly_cash_flow", "dscr": "dscr"}
_PASS = {"met": "pass", "not_met": "fail", "cannot_evaluate": "unknown", "not_applicable": "not_applicable"}


class NotSupported(Exception):
    pass


class IncompleteBase(Exception):
    def __init__(self, missing_fields: list[str]):
        super().__init__("incomplete")
        self.missing_fields = missing_fields


def _label(unit: str, step: float) -> str:
    n = f"{step:+g}" if step else "0"
    return f"{n}%" if unit == "percent" else f"{n} pts"


def _read(profile, name):
    return {
        "purchase_price": lambda: profile.acquisition_details.purchase_price,
        "monthly_rent": lambda: profile.verdict_inputs.monthly_rent,
        "interest_rate_pct": lambda: profile.capital_markets_details.interest_rate_pct,
        "vacancy_pct": lambda: profile.verdict_inputs.vacancy_pct,
    }[name]()


def _write(profile, name, value):
    if name == "purchase_price":
        profile.acquisition_details.purchase_price = round(value)  # model field is whole dollars
    elif name == "monthly_rent":
        profile.verdict_inputs.monthly_rent = value
    elif name == "interest_rate_pct":
        profile.capital_markets_details.interest_rate_pct = value
    else:
        profile.verdict_inputs.vacancy_pct = value


def _flexed(name: str, unit: str, base, step: float) -> tuple[Optional[float], Optional[str]]:
    if base is None:
        return None, "missing_input"
    value = base * (1 + step / 100) if unit == "percent" else base + step
    bad = {
        "purchase_price": value <= 0,
        "monthly_rent": value < 0,
        "interest_rate_pct": value < 0,
        "vacancy_pct": not 0 <= value <= 100,
    }[name]
    return (None, "invalid_input") if bad else (value, None)


def _ranks(values: list) -> list:
    """Quintile 0 (worst) to 4 (best) of the non-null values, higher is better; ties share a rank; all equal is 2."""
    live = sorted(v for v in values if v is not None)
    if not live or live[0] == live[-1]:
        return [None if v is None else 2 for v in values]
    return [None if v is None else min(4, bisect_left(live, v) * 5 // len(live)) for v in values]


def _flex_run(profile, flexes, loan, compute, defaults=None):
    """Flex a deep copy and run the engine once. Returns (flexed_value, reason, engine result or None)."""
    p = copy.deepcopy(profile)
    reason = None
    for name, unit, step in flexes:
        value, why = _flexed(name, unit, _read(p, name), step)
        if name == "interest_rate_pct" and not loan:
            why = "not_applicable"
        reason = reason or why
        if why is None:
            _write(p, name, value)
    if reason:
        return None, reason, None
    res = compute(p, **(defaults or {}))
    return _read(p, flexes[0][0]), (None if res["complete"] else "incomplete"), res


def _metric_cell(flexed, reason, res, metric) -> dict:
    out = {"flexed_value": flexed, "value": None, "reason": reason, "pass_state": "none", "rank": None}
    if reason is None:
        out["value"] = res["outputs"].get(metric)
        if out["value"] is None:
            states = res.get("output_states", {})
            out["reason"] = "not_applicable" if states.get(metric) == "not_applicable" else "incomplete"
        elif metric in _CRITERION:
            hit = next((c for c in res["criteria_results"] if c["criterion"] == _CRITERION[metric]), None)
            out["pass_state"] = _PASS.get(hit["status"], "unknown") if hit else "unknown"
    if out["value"] is None and metric in _CRITERION:
        out["pass_state"] = "not_applicable" if out["reason"] == "not_applicable" else "unknown"
    return out


def run(profile, strategy: str, axes: list[dict], metric: Optional[str], check_base: bool = True,
        *, default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET, default_dscr_target: float = BUILT_IN_DSCR_TARGET) -> dict:
    """axes: [{input, steps?}] (1 = one-way, 2 = two-way). metric is used by two-way only."""
    from app.services import strategies  # lazy: strategies imports the engine lazily too

    if strategy != "ltr":
        raise NotSupported(strategy)
    if len(axes) not in (1, 2) or len({a["input"] for a in axes}) != len(axes):
        raise ValueError("one axis, or two different axes")
    spec = []
    for a in axes:
        if a["input"] not in INPUTS:
            raise ValueError(f"unknown input {a['input']}")
        unit, default, label = INPUTS[a["input"]]
        steps = list(a.get("steps") or default)
        if not 1 <= len(steps) <= MAX_STEPS:
            raise ValueError(f"steps per axis must be 1 to {MAX_STEPS}")
        spec.append((a["input"], unit, label, steps))
    if len(axes) == 2 and metric not in METRICS:
        raise ValueError("metric required for two-way")

    compute = strategies.get(strategy).compute_results
    defaults = {"default_monthly_cash_flow_target": default_monthly_cash_flow_target, "default_dscr_target": default_dscr_target}
    base = compute(profile, **defaults)
    if check_base and not base["complete"]:
        raise IncompleteBase(list(base["missing_fields"]))
    loan = (base["financing"]["loan_amount"] or 0) > 0 if "financing" in base else True
    cells = []
    if len(spec) == 1:
        name, unit, _, steps = spec[0]
        for i, s in enumerate(steps):
            run_ = _flex_run(profile, [(name, unit, s)], loan, compute, defaults)
            for j, m in enumerate(METRICS):
                cells.append({"row_index": i, "col_index": j, "step_label": _label(unit, s),
                              **_metric_cell(*run_, m), "is_base": s == 0})
        for j in range(len(METRICS)):
            col = [c for c in cells if c["col_index"] == j]
            for c, r in zip(col, _ranks([c["value"] for c in col])):
                c["rank"] = r
        mode, shown = "one_way", None
    else:
        (n1, u1, _, s1), (n2, u2, _, s2) = spec
        for i, a in enumerate(s1):
            for j, b in enumerate(s2):
                run_ = _flex_run(profile, [(n1, u1, a), (n2, u2, b)], loan, compute, defaults)
                cells.append({"row_index": i, "col_index": j, "step_label": f"{_label(u1, a)} / {_label(u2, b)}",
                              **_metric_cell(*run_, metric), "is_base": a == 0 and b == 0})
        for c, r in zip(cells, _ranks([c["value"] for c in cells])):
            c["rank"] = r
        mode, shown = "two_way", metric
    return {
        "mode": mode,
        "metric": shown,
        "metrics": list(METRICS),
        "base": {"engine_version": base["engine_version"], "values": {m: base["outputs"].get(m) for m in METRICS}},
        "axes": [{"input": n, "label": lb, "unit": u,
                  "steps": [{"step": s, "label": _label(u, s)} for s in st]} for n, u, lb, st in spec],
        "cells": cells,
    }
