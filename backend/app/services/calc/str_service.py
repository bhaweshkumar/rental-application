"""Short-term rental (STR) calculation (Phase 11, REQ-1203 to REQ-1206).

Framework-free. Unknown (None) and an entered 0 are distinct; a value whose inputs are
missing is None, never 0, inf or nan. Amounts round to cents at the end only.
Financing (loan, down payment, debt service) comes from the existing LTR financing rules.
"""
import copy
from dataclasses import dataclass, field
from typing import Optional

from app.constants.criteria_defaults import BUILT_IN_DSCR_TARGET, BUILT_IN_MONTHLY_CASH_FLOW_TARGET
from app.models.domain.domain import DealProfile
from app.services.calc.profit_first_service import round_to_cents
from app.services.calc.verdict_service import get_missing_fields_for_step, refresh_deal_calculations

MONTH_DAYS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)  # D4: non-leap year, 365 nights
YEAR_NIGHTS = 365

FIELD_STEPS = {
    "address": "property", "state": "property", "purchase_price": "property",
    "purchase_mode": "financing", "closing_costs_pct": "financing", "loan_amount": "financing",
    "interest_rate_pct": "financing", "term_years": "financing",
    **{f: "str" for f in (
        "adr", "occupancy_pct", "avg_stay_nights", "cleaning_cost_per_turn", "platform_fee_pct", "management_pct",
        "str_tax_pct", "monthly_supplies", "monthly_utilities", "monthly_insurance", "monthly_property_taxes",
        "monthly_hoa", "monthly_software", "monthly_other_fixed", "furnishing_cost",
    )},
}
_FIXED = ("monthly_supplies", "monthly_utilities", "monthly_insurance", "monthly_property_taxes", "monthly_hoa", "monthly_software", "monthly_other_fixed")
_REQUIRED_STR = ("avg_stay_nights", "cleaning_cost_per_turn", "platform_fee_pct", "management_pct", "str_tax_pct", *_FIXED, "furnishing_cost")
# LTR financing field name -> API field name
_FINANCING_NAMES = {"closing_costs": "closing_costs_pct", "annual_interest_rate_pct": "interest_rate_pct"}


@dataclass
class StrInputs:
    address: Optional[str] = None
    state: Optional[str] = None
    purchase_price: Optional[float] = None
    purchase_mode: Optional[str] = None
    closing_costs: Optional[float] = None  # dollars; None until the closing-cost percent is entered
    down_payment: Optional[float] = None  # None when the loan terms are unknown
    annual_debt_service: Optional[float] = None  # 0 for cash; None when financed terms are unknown
    financing_missing: list = field(default_factory=list)  # API names, from the LTR Financing rules
    adr: Optional[float] = None
    occupancy_pct: Optional[float] = None
    avg_stay_nights: Optional[float] = None
    cleaning_cost_per_turn: Optional[float] = None
    platform_fee_pct: Optional[float] = None
    management_pct: Optional[float] = None
    str_tax_pct: Optional[float] = None
    monthly_supplies: Optional[float] = None
    monthly_utilities: Optional[float] = None
    monthly_insurance: Optional[float] = None
    monthly_property_taxes: Optional[float] = None
    monthly_hoa: Optional[float] = None
    monthly_software: Optional[float] = None
    monthly_other_fixed: Optional[float] = None
    furnishing_cost: Optional[float] = None
    occupancy_by_month: Optional[list] = None
    adr_by_month: Optional[list] = None
    monthly_cash_flow_target: Optional[float] = None
    dscr_target: Optional[float] = None


def str_inputs_from_profile(p: DealProfile) -> StrInputs:
    s = p.other_details.get("str") or {}
    crit = p.other_details.get("str_criteria") or {}
    d = copy.deepcopy(p)
    refresh_deal_calculations(d)
    cap = d.capital_markets_details
    price = d.acquisition_details.purchase_price
    has_price = price is not None and price > 0
    mode = d.other_details.get("wizard_purchase_mode")

    names = [n for n in get_missing_fields_for_step("financing", d) if n not in ("monthly_payment", "annual_debt_service")]
    financing_missing = list(dict.fromkeys(_FINANCING_NAMES.get(n, n) for n in names))
    closing = cap.closing_costs if cap.closing_costs_explicit and has_price else None
    down = ds = None
    if mode == "cash" and has_price:
        down, ds = price, 0.0
    elif mode == "financed" and not {"loan_amount", "interest_rate_pct", "term_years"} & set(financing_missing):
        down, ds = cap.down_payment, cap.annual_debt_service
    return StrInputs(
        address=d.property_details.address, state=d.property_details.state, purchase_price=price, purchase_mode=mode,
        closing_costs=closing, down_payment=down, annual_debt_service=ds, financing_missing=financing_missing,
        **{f: s.get(f) for f in (
            "adr", "occupancy_pct", "avg_stay_nights", "cleaning_cost_per_turn", "platform_fee_pct", "management_pct",
            "str_tax_pct", *_FIXED, "furnishing_cost", "occupancy_by_month", "adr_by_month",
        )},
        monthly_cash_flow_target=crit.get("monthly_cash_flow_target"), dscr_target=crit.get("dscr_target"),
    )


def _price(i: StrInputs) -> Optional[float]:
    return i.purchase_price if i.purchase_price is not None and i.purchase_price > 0 else None


def _stay(i: StrInputs) -> Optional[float]:
    # The schema floor is 0.5; <= 0 can only come from direct profile data and is treated as missing.
    return i.avg_stay_nights if i.avg_stay_nights is not None and i.avg_stay_nights > 0 else None


def _month_values(i: StrInputs) -> Optional[list[tuple[float, float, int]]]:
    """(adr, occupancy, days) per month with the flat fallback, or None when any month has no value (REQ-1203)."""
    occ_m = i.occupancy_by_month or [None] * 12
    adr_m = i.adr_by_month or [None] * 12
    out = []
    for k, days in enumerate(MONTH_DAYS):
        occ = occ_m[k] if k < len(occ_m) and occ_m[k] is not None else i.occupancy_pct
        adr = adr_m[k] if k < len(adr_m) and adr_m[k] is not None else i.adr
        if occ is None or adr is None:
            return None
        out.append((adr, occ, days))
    return out


def missing_fields(i: StrInputs) -> list[str]:
    """Required inputs that are unknown, by API field name, in step order (REQ-1203)."""
    checks = [
        ("address", bool((i.address or "").strip())), ("state", bool(i.state)), ("purchase_price", _price(i) is not None),
        ("purchase_mode", i.purchase_mode in ("cash", "financed")),
    ]
    out = [n for n, ok in checks if not ok]
    out += [n for n in i.financing_missing if n not in out]
    if _month_values(i) is None:
        out += ["adr", "occupancy_pct"]
    out += [n for n in _REQUIRED_STR if getattr(i, n) is None or (n == "avg_stay_nights" and _stay(i) is None)]
    order = list(FIELD_STEPS)
    return sorted(dict.fromkeys(out), key=order.index)


def missing_fields_by_step(names: list[str]) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {"property": [], "financing": [], "str": []}
    for n in names:
        grouped[FIELD_STEPS[n]].append(n)
    return grouped


def warnings(i: StrInputs) -> list[dict]:
    """Explicit-zero warnings; non-blocking, acknowledged before Pursue or Pass (REQ-1206)."""
    out = []
    zero_rev = [n for n, flat in (("adr", i.adr), ("occupancy_pct", i.occupancy_pct)) if flat == 0]
    zero_rev += [n for n, vals in (("adr_by_month", i.adr_by_month), ("occupancy_by_month", i.occupancy_by_month)) if vals and 0 in [v for v in vals if v is not None]]
    if zero_rev:
        out.append({"code": "STR_REVENUE_ZERO", "message": "Average daily rate or occupancy is 0.", "fields": zero_rev})
    zero = [f for f in ("platform_fee_pct", "management_pct", "cleaning_cost_per_turn", "monthly_supplies", "monthly_utilities") if getattr(i, f) == 0]
    if zero:
        out.append({"code": "STR_COSTS_ZERO", "message": "Platform fee, management, cleaning, supplies or utilities are 0.", "fields": zero})
    return out


def _judge_ge(value: float, target: float) -> bool:
    """value >= target compared at cents, so float noise never flips a boundary."""
    return round_to_cents(value) >= round_to_cents(target)


def _c(x: Optional[float]) -> Optional[float]:
    return None if x is None else round_to_cents(x) / 100


def _sum(*parts: Optional[float]) -> Optional[float]:
    return None if any(p is None for p in parts) else sum(parts)


def _times(a: Optional[float], b: Optional[float], div: float = 1.0) -> Optional[float]:
    return None if a is None or b is None else a * b / div


def calculate_str(i: StrInputs, engine_version: str,
    *,
    default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET,
    default_dscr_target: float = BUILT_IN_DSCR_TARGET,
) -> dict:
    """The STR results block. Formulas: spec "Financial Constraints"."""
    missing = missing_fields(i)
    price, stay = _price(i), _stay(i)
    cash = i.purchase_mode == "cash"
    target = default_monthly_cash_flow_target if i.monthly_cash_flow_target is None else i.monthly_cash_flow_target
    dscr_target = default_dscr_target if i.dscr_target is None else i.dscr_target

    months = _month_values(i)
    nights = None if months is None else sum(d * o / 100 for _, o, d in months)
    revenue = None if months is None else sum(a * d * o / 100 for a, o, d in months)
    turnovers = None if nights is None or stay is None else nights / stay
    platform = _times(revenue, i.platform_fee_pct, 100)
    mgmt = _times(revenue, i.management_pct, 100)
    tax = _times(revenue, i.str_tax_pct, 100)
    cleaning = _times(turnovers, i.cleaning_cost_per_turn)
    fixed = {n[len("monthly_"):]: (None if getattr(i, n) is None else 12 * getattr(i, n)) for n in _FIXED}
    fixed_annual = _sum(*fixed.values())
    opex = _sum(platform, mgmt, tax, cleaning, fixed_annual)
    noi = None if revenue is None or opex is None else revenue - opex
    ds = i.annual_debt_service
    annual_cf = None if noi is None or ds is None else noi - ds
    monthly_cf = None if annual_cf is None else annual_cf / 12
    cash_needed = _sum(i.down_payment, i.closing_costs, i.furnishing_cost)
    coc = None if annual_cf is None or cash_needed is None or cash_needed <= 0 else annual_cf / cash_needed * 100
    cap_rate = None if noi is None or price is None else noi / price * 100
    dscr = None if noi is None or cash or not ds else noi / ds

    be = None
    pcts = _sum(i.platform_fee_pct, i.management_pct, i.str_tax_pct)
    if revenue is not None and nights and pcts is not None and stay is not None and i.cleaning_cost_per_turn is not None and fixed_annual is not None and ds is not None:
        contribution = revenue / nights * (1 - pcts / 100) - i.cleaning_cost_per_turn / stay
        if contribution > 0:
            be = (fixed_annual + ds) / contribution / YEAR_NIGHTS * 100

    usd = lambda v: f"${v:,.0f}"  # noqa: E731
    if monthly_cf is None:
        cf = ("cannot_evaluate", "Monthly cash flow is unavailable, so the target cannot be checked.")
    elif _judge_ge(monthly_cf, target):
        cf = ("pass", f"Monthly cash flow meets the {usd(target)} target.")
    else:
        cf = ("fail", f"Monthly cash flow is below the {usd(target)} target.")
    if cash:
        ds_c = ("pass", "Cash purchase: there is no debt service, so DSCR does not apply.")
    elif dscr is None:
        ds_c = ("cannot_evaluate", "DSCR is unavailable, so the target cannot be checked.")
    elif round(dscr, 2) >= round(dscr_target, 2):
        ds_c = ("pass", f"DSCR meets the {dscr_target:.2f} target.")
    else:
        ds_c = ("fail", f"DSCR is below the {dscr_target:.2f} target.")
    criteria_results = [
        {"criterion": "monthly_cash_flow_target", "target": target, "status": cf[0], "reason": cf[1]},
        {"criterion": "dscr_target", "target": dscr_target, "status": ds_c[0], "reason": ds_c[1]},
    ]

    if missing:
        status, reasons = "incomplete", ["Missing or invalid inputs: " + ", ".join(missing)]
    elif round_to_cents(monthly_cf) < 0:
        status, reasons = "misses_criteria", ["Monthly cash flow is negative."]
    elif cf[0] == "pass" and ds_c[0] == "pass":
        status, reasons = "meets_criteria", ["Monthly cash flow and DSCR meet the criteria."]
    else:
        status, reasons = "near", [c[1] for c in (cf, ds_c) if c[0] != "pass"]

    return {
        "engine_version": engine_version,
        "complete": not missing,
        "missing_fields": missing,
        "missing_fields_by_step": missing_fields_by_step(missing),
        "criteria": {
            "monthly_cash_flow_target": {"value": target, "is_default": i.monthly_cash_flow_target is None},
            "dscr_target": {"value": dscr_target, "is_default": i.dscr_target is None},
        },
        "criteria_results": criteria_results,
        "revenue": _c(revenue),
        "costs": {
            "platform_fees": _c(platform), "management": _c(mgmt), "str_tax": _c(tax), "cleaning": _c(cleaning),
            **{k: _c(v) for k, v in fixed.items()}, "fixed_total": _c(fixed_annual), "operating_expenses": _c(opex),
        },
        "noi": _c(noi),
        "annual_debt_service": _c(ds),
        "annual_cash_flow": _c(annual_cf),
        "monthly_cash_flow": _c(monthly_cf),
        "total_cash_needed": _c(cash_needed),
        "cash_on_cash_pct": _c(coc),
        "cap_rate_pct": _c(cap_rate),
        "dscr": None if dscr is None else round(dscr, 2),
        "break_even_occupancy_pct": _c(be),
        "nights_booked": None if nights is None else round(nights, 2),
        "turnovers": None if turnovers is None else round(turnovers, 4),
        "verdict": {"status": status, "reasons": reasons},
        "warnings": warnings(i),
    }
