"""Multifamily unit-mix calculation (Phase 18, REQ-1903 to REQ-1906).

Framework-free. Unknown (None) and an entered 0 are distinct; a value whose inputs are
missing is None, never 0, inf or nan. Amounts round to cents at the end only.
Financing (loan, down payment, debt service) comes from the existing LTR financing rules.
"""
import copy
import re
from dataclasses import dataclass, field
from typing import Optional

from app.constants.criteria_defaults import BUILT_IN_DSCR_TARGET, BUILT_IN_MONTHLY_CASH_FLOW_TARGET
from app.models.domain.domain import DealProfile
from app.services.calc.profit_first_service import round_to_cents
from app.services.calc.verdict_service import get_missing_fields_for_step, refresh_deal_calculations

HIGH_VACANCY_PCT = 30.0  # REQ-1906, informational threshold [Assumption]

FIELD_STEPS = {
    "address": "property", "state": "property", "purchase_price": "property",
    "purchase_mode": "financing", "closing_costs_pct": "financing", "loan_amount": "financing",
    "interest_rate_pct": "financing", "term_years": "financing",
    **{f: "multifamily" for f in (
        "units", "vacancy_pct", "other_monthly_income", "expense_method", "expense_ratio_pct", "monthly_operating_expenses",
    )},
}
_ORDER = list(FIELD_STEPS)
_ROW_FIELD = re.compile(r"^units\[(\d+)\]\.")
# LTR financing field name -> API field name
_FINANCING_NAMES = {"closing_costs": "closing_costs_pct", "annual_interest_rate_pct": "interest_rate_pct"}


@dataclass
class MultifamilyInputs:
    address: Optional[str] = None
    state: Optional[str] = None
    purchase_price: Optional[float] = None
    purchase_mode: Optional[str] = None
    closing_costs: Optional[float] = None
    down_payment: Optional[float] = None
    annual_debt_service: Optional[float] = None
    financing_missing: list = field(default_factory=list)
    units: list = field(default_factory=list)  # rows: label, count, monthly_rent, vacancy_pct (any may be None)
    other_monthly_income: Optional[float] = None
    vacancy_pct: Optional[float] = None
    expense_method: Optional[str] = None
    expense_ratio_pct: Optional[float] = None
    monthly_operating_expenses: Optional[float] = None
    monthly_cash_flow_target: Optional[float] = None
    dscr_target: Optional[float] = None


def multifamily_inputs_from_profile(p: DealProfile) -> MultifamilyInputs:
    g = p.other_details.get("multifamily") or {}
    crit = p.other_details.get("multifamily_criteria") or {}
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
    return MultifamilyInputs(
        address=d.property_details.address, state=d.property_details.state, purchase_price=price, purchase_mode=mode,
        closing_costs=closing, down_payment=down, annual_debt_service=ds, financing_missing=financing_missing,
        units=[dict(r) for r in (g.get("units") or [])],
        **{f: g.get(f) for f in (
            "other_monthly_income", "vacancy_pct", "expense_method", "expense_ratio_pct", "monthly_operating_expenses",
        )},
        monthly_cash_flow_target=crit.get("monthly_cash_flow_target"), dscr_target=crit.get("dscr_target"),
    )


def _price(i: MultifamilyInputs) -> Optional[float]:
    return i.purchase_price if i.purchase_price is not None and i.purchase_price > 0 else None


def _count(r: dict) -> Optional[int]:
    c = r.get("count")
    return c if c is not None and c > 0 else None  # a count below 1 can only come from direct profile data


def _vac(i: MultifamilyInputs, r: dict) -> Optional[float]:
    """Row vacancy, else the flat value, else unknown (D4)."""
    v = r.get("vacancy_pct")
    return i.vacancy_pct if v is None else v


def _sort_key(n: str) -> tuple:
    m = _ROW_FIELD.match(n)
    if m:
        return (_ORDER.index("units"), int(m.group(1)), n)
    return (_ORDER.index(n), 0, n)


def missing_fields(i: MultifamilyInputs) -> list[str]:
    """Required inputs that are unknown, by API field name, in step order (REQ-1903)."""
    checks = [
        ("address", bool((i.address or "").strip())), ("state", bool(i.state)), ("purchase_price", _price(i) is not None),
        ("purchase_mode", i.purchase_mode in ("cash", "financed")),
    ]
    out = [n for n, ok in checks if not ok]
    out += [n for n in i.financing_missing if n not in out]
    if not i.units:
        out.append("units")
    for k, r in enumerate(i.units):
        if _count(r) is None:
            out.append(f"units[{k}].count")
        if r.get("monthly_rent") is None:
            out.append(f"units[{k}].monthly_rent")
    if any(_vac(i, r) is None for r in i.units):
        out.append("vacancy_pct")
    if i.other_monthly_income is None:
        out.append("other_monthly_income")
    if i.expense_method not in ("ratio", "total"):
        out.append("expense_method")
    elif i.expense_method == "ratio" and i.expense_ratio_pct is None:
        out.append("expense_ratio_pct")
    elif i.expense_method == "total" and i.monthly_operating_expenses is None:
        out.append("monthly_operating_expenses")
    return sorted(dict.fromkeys(out), key=_sort_key)


def _step_of(n: str) -> str:
    return "multifamily" if _ROW_FIELD.match(n) else FIELD_STEPS[n]


def missing_fields_by_step(names: list[str]) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {"property": [], "financing": [], "multifamily": []}
    for n in names:
        grouped[_step_of(n)].append(n)
    return grouped


def warnings(i: MultifamilyInputs) -> list[dict]:
    """Non-blocking warnings, acknowledged before Pursue or Pass (REQ-1906)."""
    out = []
    zero_rent = [f"units[{k}].monthly_rent" for k, r in enumerate(i.units) if r.get("monthly_rent") == 0]
    if zero_rent:
        out.append({"code": "MF_RENT_ZERO", "message": "Monthly rent is 0 for a unit type.", "fields": zero_rent})
    zero_vac = [f"units[{k}].vacancy_pct" for k, r in enumerate(i.units) if r.get("vacancy_pct") == 0]
    if i.vacancy_pct == 0:
        zero_vac.append("vacancy_pct")
    if zero_vac:
        out.append({"code": "MF_VACANCY_ZERO", "message": "Vacancy is 0 percent.", "fields": zero_vac})
    used = i.expense_ratio_pct if i.expense_method == "ratio" else i.monthly_operating_expenses
    zero_exp = ["expense_ratio_pct" if i.expense_method == "ratio" else "monthly_operating_expenses"] if i.expense_method in ("ratio", "total") and used == 0 else []
    if zero_exp:
        out.append({"code": "MF_EXPENSES_ZERO", "message": "Operating expenses are 0.", "fields": zero_exp})
    high = [f"units[{k}].vacancy_pct" for k, r in enumerate(i.units) if (_vac(i, r) or 0) > HIGH_VACANCY_PCT]
    if high:
        out.append({"code": "MF_VACANCY_HIGH", "message": f"Vacancy is above {HIGH_VACANCY_PCT:.0f} percent.", "fields": high})
    return out


def _judge_ge(value: float, target: float) -> bool:
    """value >= target compared at cents, so float noise never flips a boundary."""
    return round_to_cents(value) >= round_to_cents(target)


def _c(x: Optional[float]) -> Optional[float]:
    return None if x is None else round_to_cents(x) / 100


def _div(a: Optional[float], b: Optional[float], mult: float = 1.0) -> Optional[float]:
    return None if a is None or b is None or b <= 0 else a / b * mult


def calculate_multifamily(i: MultifamilyInputs, engine_version: str,
    *,
    default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET,
    default_dscr_target: float = BUILT_IN_DSCR_TARGET,
) -> dict:
    """The Multifamily results block. Formulas: spec "Financial Constraints"."""
    missing = missing_fields(i)
    price = _price(i)
    cash = i.purchase_mode == "cash"
    target = default_monthly_cash_flow_target if i.monthly_cash_flow_target is None else i.monthly_cash_flow_target
    dscr_target = default_dscr_target if i.dscr_target is None else i.dscr_target

    rows = i.units
    counts = [_count(r) for r in rows]
    rents = [r.get("monthly_rent") for r in rows]
    vacs = [_vac(i, r) for r in rows]
    known_cr = bool(rows) and all(c is not None and m is not None for c, m in zip(counts, rents))
    unit_count = sum(counts) if rows and all(c is not None for c in counts) else None
    monthly_rent_total = sum(c * m for c, m in zip(counts, rents)) if known_cr else None
    gpr = None if monthly_rent_total is None else 12 * monthly_rent_total
    vacancy_loss = sum(12 * c * m * v / 100 for c, m, v in zip(counts, rents, vacs)) if known_cr and all(v is not None for v in vacs) else None
    other = None if i.other_monthly_income is None else 12 * i.other_monthly_income
    egi = None if gpr is None or vacancy_loss is None or other is None else gpr - vacancy_loss + other
    if i.expense_method == "ratio":
        opex = None if egi is None or i.expense_ratio_pct is None else egi * i.expense_ratio_pct / 100
    elif i.expense_method == "total":
        opex = None if i.monthly_operating_expenses is None else 12 * i.monthly_operating_expenses
    else:
        opex = None
    noi = None if egi is None or opex is None else egi - opex
    ds = i.annual_debt_service
    annual_cf = None if noi is None or ds is None else noi - ds
    monthly_cf = None if annual_cf is None else annual_cf / 12
    cash_needed = None if i.down_payment is None or i.closing_costs is None else i.down_payment + i.closing_costs
    coc = _div(annual_cf, cash_needed, 100)
    cap_rate = _div(noi, price, 100) if noi is not None else None
    dscr = None if noi is None or cash or not ds else noi / ds
    be = None
    if opex is not None and ds is not None and gpr is not None and other is not None:
        be = _div(opex + ds, gpr + other, 100)

    by_type = []
    for k, r in enumerate(rows):
        c, m, v = counts[k], rents[k], vacs[k]
        annual = None if c is None or m is None else 12 * c * m
        loss = None if annual is None or v is None else annual * v / 100
        by_type.append({
            "label": r.get("label"), "count": c, "monthly_rent": m, "annual_gross": _c(annual), "vacancy_pct": v,
            "vacancy_loss": _c(loss), "effective_rent": _c(None if loss is None else annual - loss),
        })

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
        "unit_count": unit_count,
        "gross_potential_rent": _c(gpr),
        "vacancy_loss": _c(vacancy_loss),
        "other_income": _c(other),
        "effective_gross_income": _c(egi),
        "operating_expenses": _c(opex),
        "expense_ratio_pct": _c(_div(opex, egi, 100)),
        "noi": _c(noi),
        "annual_debt_service": _c(ds),
        "annual_cash_flow": _c(annual_cf),
        "monthly_cash_flow": _c(monthly_cf),
        "total_cash_needed": _c(cash_needed),
        "cash_on_cash_pct": _c(coc),
        "cap_rate_pct": _c(cap_rate),
        "dscr": None if dscr is None else round(dscr, 2),
        "grm": _c(_div(price, gpr)),
        "price_per_unit": _c(_div(price, unit_count)),
        "noi_per_unit": _c(None if noi is None or not unit_count else noi / unit_count),
        "avg_rent_per_unit": _c(_div(monthly_rent_total, unit_count)),
        "break_even_occupancy_pct": _c(be),
        "by_unit_type": by_type,
        "verdict": {"status": status, "reasons": reasons},
        "warnings": warnings(i),
    }
