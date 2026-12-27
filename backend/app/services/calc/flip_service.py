"""Flip (buy, rehab, sell) calculation (Phase 8, REQ-904 to REQ-906).

Framework-free. Unknown (None) and an entered 0 are distinct; a value whose inputs are
missing is None, never 0, inf or nan. Amounts round to cents and percentages to two
decimals at the end only.
"""
from dataclasses import dataclass
from typing import Optional

from app.constants import REHAB_COSTS_PER_SQFT
from app.models.domain.domain import DealProfile
from app.services.calc.profit_first_service import round_to_cents

DEFAULT_MAO_PCT = 70.0
DEFAULT_MIN_NET_PROFIT = 25000.0
DEFAULT_MIN_ROI_PCT = 15.0

# API rehab level -> REHAB_COSTS_PER_SQFT key (the constants carry the long preset names).
_LEVELS = {"None": "None", "Light": "Light (Cosmetic/Paint)", "Medium": "Medium (Systems/Plumbing)", "Heavy": "Heavy (Gut/Studs)"}

FIELD_STEPS = {
    "address": "property", "state": "property", "sq_ft": "property", "purchase_price": "property",
    "purchase_mode": "financing", "closing_costs_pct": "financing",
    "rehab_rate_per_sqft": "value_add", "contingency_pct": "value_add", "arv": "value_add",
    "hold_months": "flip", "monthly_holding_costs": "flip", "selling_costs_pct": "flip",
    "loan_mode": "flip", "loan_ltv_pct": "flip", "loan_amount": "flip", "loan_rate_pct": "flip", "points_pct": "flip",
}


@dataclass
class FlipInputs:
    address: Optional[str] = None
    state: Optional[str] = None
    sq_ft: Optional[float] = None
    purchase_price: Optional[float] = None
    purchase_mode: Optional[str] = None
    closing_costs_pct: Optional[float] = None
    rehab_level: Optional[str] = None
    rehab_rate_per_sqft: Optional[float] = None
    contingency_pct: Optional[float] = None
    arv: Optional[float] = None
    hold_months: Optional[int] = None
    monthly_holding_costs: Optional[float] = None
    selling_costs_pct: Optional[float] = None
    loan_mode: Optional[str] = None
    loan_ltv_pct: Optional[float] = None
    loan_amount: Optional[float] = None
    loan_rate_pct: Optional[float] = None
    points_pct: Optional[float] = None
    mao_pct: Optional[float] = None
    min_net_profit: Optional[float] = None
    min_roi_pct: Optional[float] = None


def flip_inputs_from_profile(p: DealProfile) -> FlipInputs:
    flip = p.other_details.get("flip") or {}
    va = p.other_details.get("value_add") or {}
    crit = p.other_details.get("flip_criteria") or {}
    cap = p.capital_markets_details
    return FlipInputs(
        address=p.property_details.address,
        state=p.property_details.state,
        # Same rule as LTR: a new deal's default sq_ft is not an entry until confirmed; otherwise the stored value counts
        sq_ft=p.property_details.sq_ft if p.other_details.get("sq_ft_explicit") or not p.other_details.get("property_defaults_unconfirmed") else None,
        purchase_price=p.acquisition_details.purchase_price,
        purchase_mode=p.other_details.get("wizard_purchase_mode"),
        closing_costs_pct=cap.closing_costs_pct if cap.closing_costs_explicit else None,
        rehab_level=va.get("rehab_level"), rehab_rate_per_sqft=va.get("rehab_rate_per_sqft"),
        contingency_pct=va.get("contingency_pct"), arv=va.get("arv"),
        hold_months=flip.get("hold_months"), monthly_holding_costs=flip.get("monthly_holding_costs"),
        selling_costs_pct=flip.get("selling_costs_pct"), loan_mode=flip.get("loan_mode"),
        loan_ltv_pct=flip.get("loan_ltv_pct"), loan_amount=flip.get("loan_amount"),
        loan_rate_pct=flip.get("loan_rate_pct"), points_pct=flip.get("points_pct"),
        mao_pct=crit.get("mao_pct"), min_net_profit=crit.get("min_net_profit"), min_roi_pct=crit.get("min_roi_pct"),
    )


def _rate(i: FlipInputs) -> Optional[float]:
    """Rate per sq ft: the entered rate, else the rehab level preset, else unknown."""
    if i.rehab_rate_per_sqft is not None:
        return i.rehab_rate_per_sqft
    if i.rehab_level in _LEVELS:
        return float(REHAB_COSTS_PER_SQFT[_LEVELS[i.rehab_level]])
    return None


def _price(i: FlipInputs) -> Optional[float]:
    return i.purchase_price if i.purchase_price is not None and i.purchase_price > 0 else None


def _arv(i: FlipInputs) -> Optional[float]:
    return i.arv if i.arv is not None and i.arv > 0 else None


def _hold(i: FlipInputs) -> Optional[int]:
    return i.hold_months if i.hold_months is not None and i.hold_months > 0 else None


def missing_fields(i: FlipInputs) -> list[str]:
    """Required inputs that are unknown, by API field name, in step order (REQ-903)."""
    checks = [
        ("address", bool((i.address or "").strip())), ("state", bool(i.state)),
        ("sq_ft", i.sq_ft is not None), ("purchase_price", _price(i) is not None),
        ("purchase_mode", i.purchase_mode in ("cash", "financed")),
        ("closing_costs_pct", i.closing_costs_pct is not None),
        ("rehab_rate_per_sqft", _rate(i) is not None), ("contingency_pct", i.contingency_pct is not None),
        ("arv", _arv(i) is not None), ("hold_months", _hold(i) is not None),
        ("monthly_holding_costs", i.monthly_holding_costs is not None),
        ("selling_costs_pct", i.selling_costs_pct is not None),
    ]
    if i.purchase_mode == "financed":
        checks.append(("loan_mode", i.loan_mode in ("LTV %", "Loan amount $")))
        if i.loan_mode == "LTV %":
            checks.append(("loan_ltv_pct", i.loan_ltv_pct is not None))
        elif i.loan_mode == "Loan amount $":
            checks.append(("loan_amount", i.loan_amount is not None))
        checks += [("loan_rate_pct", i.loan_rate_pct is not None), ("points_pct", i.points_pct is not None)]
    return [name for name, ok in checks if not ok]


def missing_fields_by_step(names: list[str]) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {"property": [], "financing": [], "value_add": [], "flip": []}
    for n in names:
        grouped[FIELD_STEPS[n]].append(n)
    return grouped


def warnings(i: FlipInputs) -> list[dict]:
    """Explicit-zero warnings; non-blocking, acknowledged before Pursue or Pass (REQ-906)."""
    out = []
    if i.rehab_rate_per_sqft == 0 or i.sq_ft == 0:  # an entered 0 only; a level preset is not
        out.append({"code": "FLIP_REHAB_ZERO", "message": "Rehab cost is 0.", "fields": ["rehab_rate_per_sqft"]})
    if i.monthly_holding_costs == 0:
        out.append({"code": "FLIP_HOLDING_COSTS_ZERO", "message": "Monthly holding costs are 0.", "fields": ["monthly_holding_costs"]})
    if i.selling_costs_pct == 0:
        out.append({"code": "FLIP_SELLING_COSTS_ZERO", "message": "Selling costs are 0%.", "fields": ["selling_costs_pct"]})
    return out


def _judge_ge(value: float, target: float) -> bool:
    """value >= target compared at cents, so float noise (26400.000000000004) never flips a boundary."""
    return round_to_cents(value) >= round_to_cents(target)


def _roi(net_profit: Optional[float], cash_needed: Optional[float]) -> Optional[float]:
    return None if net_profit is None or cash_needed is None or cash_needed <= 0 else net_profit / cash_needed * 100


def _c(x: Optional[float]) -> Optional[float]:
    return None if x is None else round_to_cents(x) / 100


def _sum(*parts: Optional[float]) -> Optional[float]:
    return None if any(p is None for p in parts) else sum(parts)


def _times(a: Optional[float], b: Optional[float], div: float = 1.0) -> Optional[float]:
    return None if a is None or b is None else a * b / div


def calculate_flip(i: FlipInputs, engine_version: str) -> dict:
    """The Flip results block. Formulas: spec "Financial Constraints"."""
    missing = missing_fields(i)
    price, arv, hold = _price(i), _arv(i), _hold(i)
    rate = _rate(i)

    closing = _times(price, i.closing_costs_pct, 100)
    rehab_base = _times(i.sq_ft, rate)
    contingency = _times(rehab_base, i.contingency_pct, 100)
    rehab_total = _sum(rehab_base, contingency)
    holding = _times(i.monthly_holding_costs, hold)
    if i.purchase_mode == "cash":
        loan = 0.0
    elif i.loan_mode == "LTV %":
        loan = _times(price, i.loan_ltv_pct, 100)
    elif i.loan_mode == "Loan amount $":
        loan = i.loan_amount
    else:
        loan = None
    if i.purchase_mode == "cash":
        points = interest = 0.0
    else:
        points = _times(loan, i.points_pct, 100)
        interest = _times(_times(loan, i.loan_rate_pct, 100), hold, 12)
    financing = _sum(points, interest)
    selling = _times(arv, i.selling_costs_pct, 100)
    all_in = _sum(price, closing, rehab_total, holding, financing)
    net_profit = None if arv is None or selling is None or all_in is None else arv - selling - all_in
    cash_needed = None if all_in is None or loan is None else all_in - loan
    roi = _roi(net_profit, cash_needed)
    annualized = None if roi is None or hold is None else roi * 12 / hold
    mao_pct = DEFAULT_MAO_PCT if i.mao_pct is None else i.mao_pct
    min_profit = DEFAULT_MIN_NET_PROFIT if i.min_net_profit is None else i.min_net_profit
    min_roi = DEFAULT_MIN_ROI_PCT if i.min_roi_pct is None else i.min_roi_pct
    mao = None if arv is None or rehab_total is None else arv * mao_pct / 100 - rehab_total

    def judge(value, ok, label, target, unit):
        if value is None:
            return "cannot_evaluate", f"{label} is unavailable, so the target cannot be checked."
        return ("pass", f"{label} meets the {unit(target)} target.") if ok else ("fail", f"{label} is below the {unit(target)} target.")

    usd, pct = (lambda v: f"${v:,.0f}"), (lambda v: f"{v:g}%")
    prof = judge(net_profit, net_profit is not None and _judge_ge(net_profit, min_profit), "Net profit", min_profit, usd)
    r = judge(roi, roi is not None and _judge_ge(roi, min_roi), "ROI", min_roi, pct)
    if mao is None or price is None:
        m = ("cannot_evaluate", "Max allowable offer is unavailable, so the purchase price cannot be checked.")
    elif _judge_ge(mao, price):
        m = ("pass", "The purchase price is at or below the max allowable offer.")
    else:
        m = ("fail", "The purchase price is above the max allowable offer.")
    criteria_results = [
        {"criterion": "min_net_profit", "target": min_profit, "status": prof[0], "reason": prof[1]},
        {"criterion": "min_roi_pct", "target": min_roi, "status": r[0], "reason": r[1]},
        {"criterion": "mao_pct", "target": mao_pct, "status": m[0], "reason": m[1]},
    ]

    if missing:
        status, reasons = "incomplete", ["Missing or invalid inputs: " + ", ".join(missing)]
    elif net_profit < 0:
        status, reasons = "misses_criteria", ["Net profit is negative."]
    elif prof[0] == "fail":
        status, reasons = "misses_criteria", [prof[1]]
    elif r[0] != "pass" or m[0] != "pass":  # a fail or an unknown optional criterion is never meets_criteria
        status, reasons = "near", [c[1] for c in (r, m) if c[0] != "pass"]
    else:
        status, reasons = "meets_criteria", ["Net profit, ROI and the purchase price meet the criteria."]

    return {
        "engine_version": engine_version,
        "complete": not missing,
        "missing_fields": missing,
        "missing_fields_by_step": missing_fields_by_step(missing),
        "criteria": {
            "mao_pct": {"value": mao_pct, "is_default": i.mao_pct is None},
            "min_net_profit": {"value": min_profit, "is_default": i.min_net_profit is None},
            "min_roi_pct": {"value": min_roi, "is_default": i.min_roi_pct is None},
        },
        "criteria_results": criteria_results,
        "costs": {
            "purchase": _c(price), "closing": _c(closing), "rehab_base": _c(rehab_base),
            "contingency": _c(contingency), "rehab_total": _c(rehab_total), "holding": _c(holding),
            "points": _c(points), "interest": _c(interest), "financing_total": _c(financing),
            "selling": _c(selling), "all_in": _c(all_in),
        },
        "net_profit": _c(net_profit),
        "roi_pct": _c(roi),
        "annualized_roi_pct": _c(annualized),
        "max_allowable_offer": _c(mao),
        "total_cash_needed": _c(cash_needed),
        "hold_months": hold,
        "verdict": {"status": status, "reasons": reasons},
        "warnings": warnings(i),
    }
