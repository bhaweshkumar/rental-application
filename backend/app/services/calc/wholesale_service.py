"""Wholesale (contract and assign) calculation (Phase 9, REQ-1003 to REQ-1006).

Framework-free. Unknown (None) and an entered 0 are distinct; a value whose inputs are
missing is None, never 0, inf or nan. Amounts round to cents at the end only.
"""
from dataclasses import dataclass
from typing import Optional

from app.models.domain.domain import DealProfile
from app.services.calc.profit_first_service import round_to_cents

DEFAULT_INVESTOR_TARGET_PCT = 70.0
DEFAULT_MIN_NET_PROFIT = 10000.0

FIELD_STEPS = {
    "address": "property", "purchase_price": "property",
    "arv": "wholesale", "repair_estimate": "wholesale", "assignment_fee": "wholesale",
    "marketing_cost": "wholesale", "closing_costs": "wholesale",
}


@dataclass
class WholesaleInputs:
    address: Optional[str] = None
    purchase_price: Optional[float] = None  # the contract price
    arv: Optional[float] = None
    repair_estimate: Optional[float] = None
    assignment_fee: Optional[float] = None
    marketing_cost: Optional[float] = None
    closing_costs: Optional[float] = None
    investor_target_pct: Optional[float] = None
    min_net_profit: Optional[float] = None


def wholesale_inputs_from_profile(p: DealProfile) -> WholesaleInputs:
    w = p.other_details.get("wholesale") or {}
    va = p.other_details.get("value_add") or {}
    crit = p.other_details.get("wholesale_criteria") or {}
    return WholesaleInputs(
        address=p.property_details.address, purchase_price=p.acquisition_details.purchase_price, arv=va.get("arv"),
        repair_estimate=w.get("repair_estimate"), assignment_fee=w.get("assignment_fee"),
        marketing_cost=w.get("marketing_cost"), closing_costs=w.get("closing_costs"),
        investor_target_pct=crit.get("investor_target_pct"), min_net_profit=crit.get("min_net_profit"),
    )


def _price(i: WholesaleInputs) -> Optional[float]:
    return i.purchase_price if i.purchase_price is not None and i.purchase_price > 0 else None


def _arv(i: WholesaleInputs) -> Optional[float]:
    return i.arv if i.arv is not None and i.arv > 0 else None


def missing_fields(i: WholesaleInputs) -> list[str]:
    """Required inputs that are unknown, by API field name, in step order (REQ-1003)."""
    checks = [
        ("address", bool((i.address or "").strip())), ("purchase_price", _price(i) is not None),
        ("arv", _arv(i) is not None), ("repair_estimate", i.repair_estimate is not None),
        ("assignment_fee", i.assignment_fee is not None), ("marketing_cost", i.marketing_cost is not None),
        ("closing_costs", i.closing_costs is not None),
    ]
    return [name for name, ok in checks if not ok]


def missing_fields_by_step(names: list[str]) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {"property": [], "wholesale": []}
    for n in names:
        grouped[FIELD_STEPS[n]].append(n)
    return grouped


def warnings(i: WholesaleInputs) -> list[dict]:
    """Explicit-zero warnings; non-blocking, acknowledged before Pursue or Pass (REQ-1006)."""
    out = []
    if i.repair_estimate == 0:
        out.append({"code": "WHOLESALE_REPAIRS_ZERO", "message": "Repair estimate is 0.", "fields": ["repair_estimate"]})
    zero = [f for f in ("marketing_cost", "closing_costs") if getattr(i, f) == 0]
    if zero:
        out.append({"code": "WHOLESALE_COSTS_ZERO", "message": "Marketing or closing costs are 0.", "fields": zero})
    return out


def _judge_ge(value: float, target: float) -> bool:
    """value >= target compared at cents, so float noise never flips a boundary."""
    return round_to_cents(value) >= round_to_cents(target)


def _c(x: Optional[float]) -> Optional[float]:
    return None if x is None else round_to_cents(x) / 100


def _sum(*parts: Optional[float]) -> Optional[float]:
    return None if any(p is None for p in parts) else sum(parts)


def calculate_wholesale(i: WholesaleInputs, engine_version: str) -> dict:
    """The Wholesale results block. Formulas: spec "Financial Constraints"."""
    missing = missing_fields(i)
    price, arv = _price(i), _arv(i)
    pct = DEFAULT_INVESTOR_TARGET_PCT if i.investor_target_pct is None else i.investor_target_pct
    min_profit = DEFAULT_MIN_NET_PROFIT if i.min_net_profit is None else i.min_net_profit
    fee, repairs = i.assignment_fee, i.repair_estimate

    max_price = None if arv is None or repairs is None else arv * pct / 100 - repairs
    max_contract = None if max_price is None or fee is None else max_price - fee
    buyer_price = None if price is None or fee is None else price + fee
    spread = None if max_price is None or price is None else max_price - price
    net = _sum(fee, None if i.marketing_cost is None else -i.marketing_cost, None if i.closing_costs is None else -i.closing_costs)
    buyer_profit = None if arv is None or buyer_price is None or repairs is None else arv - buyer_price - repairs
    total_costs = _sum(i.marketing_cost, i.closing_costs)
    covers = None if spread is None or fee is None else _judge_ge(spread, fee)

    usd = lambda v: f"${v:,.0f}"  # noqa: E731
    if net is None:
        prof = ("cannot_evaluate", "Net wholesale profit is unavailable, so the minimum cannot be checked.")
    elif _judge_ge(net, min_profit):
        prof = ("pass", f"Net wholesale profit meets the {usd(min_profit)} minimum.")
    else:
        prof = ("fail", f"Net wholesale profit is below the {usd(min_profit)} minimum.")
    if covers is None:
        sp = ("cannot_evaluate", "The spread is unavailable, so the fee cannot be checked.")
    elif covers:
        sp = ("pass", "The spread covers the assignment fee.")
    else:
        sp = ("fail", "The spread is less than the assignment fee.")
    criteria_results = [
        {"criterion": "min_net_profit", "target": min_profit, "status": prof[0], "reason": prof[1]},
        {"criterion": "spread_covers_fee", "target": fee, "status": sp[0], "reason": sp[1]},
    ]

    if missing:
        status, reasons = "incomplete", ["Missing or invalid inputs: " + ", ".join(missing)]
    elif net < 0 or prof[0] == "fail" or sp[0] == "fail":  # a loss misses whatever the minimum is
        loss = ("fail", "Net wholesale profit is negative.")
        status, reasons = "misses_criteria", [c[1] for c in (loss if net < 0 else prof, sp) if c[0] == "fail"]
    else:
        status, reasons = "meets_criteria", ["Net wholesale profit and the spread meet the criteria."]

    return {
        "engine_version": engine_version,
        "complete": not missing,
        "missing_fields": missing,
        "missing_fields_by_step": missing_fields_by_step(missing),
        "criteria": {
            "investor_target_pct": {"value": pct, "is_default": i.investor_target_pct is None},
            "min_net_profit": {"value": min_profit, "is_default": i.min_net_profit is None},
        },
        "criteria_results": criteria_results,
        "costs": {"assignment_fee": _c(fee), "marketing": _c(i.marketing_cost), "closing": _c(i.closing_costs), "total": _c(total_costs)},
        "end_buyer_max_price": _c(max_price),
        "max_contract_price": _c(max_contract),
        "end_buyer_price": _c(buyer_price),
        "spread": _c(spread),
        "fee_achievable": covers,
        "net_wholesale_profit": _c(net),
        "end_buyer_profit_estimate": _c(buyer_profit),
        "verdict": {"status": status, "reasons": reasons},
        "warnings": warnings(i),
    }
