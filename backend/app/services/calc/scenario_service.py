"""Scenarios (Phase 28): named input overrides over the base profile, compared side by side.

Framework-free. No formula lives here: every column is the engine's `compute_ltr_results` on a deep copy of the
base profile with the scenario's overrides written in (spec D1, D3). Overrides are absolute values (D2).
"""
import copy
import math
from typing import Optional

from app.services.calc.sensitivity_service import IncompleteBase, NotSupported, _CRITERION, _PASS

MAX_SCENARIOS = 10
MAX_OVERRIDES = 8
MAX_COMPARE = 5
NAME_MAX = 60
METRICS = (
    "monthly_cash_flow", "dscr", "cap_rate", "cash_on_cash_return", "total_cash_required", "pmi_monthly",
    "points_cost", "heloc_monthly_interest", "annual_debt_service_incl_extras",
)
# name -> (lower, upper, whole_number, lower_is_exclusive); None means unbounded
BOUNDS = {
    "purchase_price": (0, None, False, True),
    "monthly_rent": (0, None, False, False),
    "interest_rate_pct": (0, None, False, False),
    "vacancy_pct": (0, 100, False, False),
    "ltv_pct": (1, 100, True, False),
    "pmi_rate_pct": (0, 5, False, False),
    "points_pct": (0, 5, False, False),
    "heloc_amount": (0, None, False, False),
    "heloc_rate_pct": (0, 25, False, False),
    "capex_reserve_pct": (0, 30, False, False),
}
_LOCATION = {  # name -> (profile group, attribute)
    "purchase_price": ("acquisition_details", "purchase_price"),
    "monthly_rent": ("verdict_inputs", "monthly_rent"),
    "interest_rate_pct": ("capital_markets_details", "interest_rate_pct"),
    "vacancy_pct": ("verdict_inputs", "vacancy_pct"),
    "ltv_pct": ("capital_markets_details", "ltv_pct"),
    "pmi_rate_pct": ("verdict_inputs", "pmi_rate_pct"),
    "points_pct": ("capital_markets_details", "points_pct"),
    "heloc_amount": ("capital_markets_details", "heloc_amount"),
    "heloc_rate_pct": ("capital_markets_details", "heloc_rate_pct"),
    "capex_reserve_pct": ("verdict_inputs", "capex_reserve_pct"),
}


class InvalidOverride(ValueError):
    """args[0] is the offending input name."""


class UnknownOverride(ValueError):
    """args[0] is the unknown input name."""


def validate_override(name: str, value) -> None:
    if name not in BOUNDS:
        raise UnknownOverride(name)
    low, high, whole, exclusive = BOUNDS[name]
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise InvalidOverride(name)
    if whole and not isinstance(value, int):
        raise InvalidOverride(name)
    if value < low or (exclusive and value == low) or (high is not None and value > high):
        raise InvalidOverride(name)


def validate_overrides(overrides: dict) -> None:
    for name, value in overrides.items():
        validate_override(name, value)


def apply_overrides(profile, overrides: dict, loan: bool):
    """Deep copy with overrides written. Returns (copy, reason); a non-None reason means no result."""
    p = copy.deepcopy(profile)
    for name, value in overrides.items():
        if name in ("interest_rate_pct", "ltv_pct") and not loan:
            return None, "not_applicable"
        try:
            validate_override(name, value)
        except (InvalidOverride, UnknownOverride):
            return None, "invalid_input"
        group, attr = _LOCATION[name]
        setattr(getattr(p, group), attr, round(value) if name == "purchase_price" else value)
        if name == "interest_rate_pct":
            p.capital_markets_details.interest_rate_explicit = True
        if name == "ltv_pct":  # a Down Payment $ deal would otherwise overwrite the override
            p.other_details["wizard_financing_mode"] = "LTV %"
    return p, None


def _column(res: Optional[dict], reason: Optional[str]) -> dict:
    metrics = {m: None for m in METRICS}
    states, passes = {}, {"monthly_cash_flow": "unknown", "dscr": "unknown"}
    if res is not None:
        metrics = {m: res["outputs"].get(m) for m in METRICS}
        states = dict(res.get("extras_state") or {})
        for key, criterion in _CRITERION.items():
            hit = next((c for c in res["criteria_results"] if c["criterion"] == criterion), None)
            passes[key] = _PASS.get(hit["status"], "unknown") if hit else "unknown"
    return {"reason": reason, "metrics": metrics, "pass_state": passes, "extras_state": states}


def _delta(col: dict, base: dict) -> dict:
    return {
        m: None if col["metrics"][m] is None or base["metrics"][m] is None
        else round(col["metrics"][m] - base["metrics"][m], 4)
        for m in METRICS
    }


def compare(profile, strategy: str, scenarios: list[dict], compute) -> dict:
    """scenarios: [{id, name, overrides}]. `compute` is the engine's LTR compute with extras always shown."""
    if strategy != "ltr":
        raise NotSupported(strategy)
    base_res = compute(profile)
    if not base_res["complete"]:
        raise IncompleteBase(list(base_res["missing_fields"]))
    loan = (base_res["financing"]["loan_amount"] or 0) > 0
    base = _column(base_res, None)
    columns = []
    for sc in scenarios:
        p, reason = apply_overrides(profile, sc["overrides"], loan)
        res = compute(p) if p is not None else None
        if res is not None:
            combined = res["outputs"].get("combined_ltv_pct")
            if combined is not None and combined > 100:
                res, reason = None, "invalid_input"
            elif not res["complete"]:
                res, reason = None, "incomplete"
        col = _column(res, reason)
        columns.append({"id": sc["id"], "name": sc["name"], "overrides": sc["overrides"], **col,
                        "delta": _delta(col, base)})
    base["delta"] = {m: 0.0 if base["metrics"][m] is not None else None for m in METRICS}
    return {"engine_version": base_res["engine_version"], "base": base, "scenarios": columns}
