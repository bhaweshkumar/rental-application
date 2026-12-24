"""Additive `market` and `value_add` results blocks shared by the API results and snapshots (REQ-001/002/007/008)."""
from dataclasses import asdict

from rental_platform.constants.real_estate import (
    LANDLORD_FLEXIBILITY_RISK,
    STATE_RISK_ASSUMPTION_AS_OF,
    STATE_RISK_ASSUMPTION_SOURCE,
)
from rental_platform.models import DcfAssumptions, ProformaAssumptions
from rental_platform.services.dcf_service import calculate_dcf
from rental_platform.services.proforma_service import generate_proforma
from rental_platform.services.value_add_service import ValueAddResult, calculate_value_add
from rental_platform.services.verdict_service import build_assessment, evaluate_assessment

_VA_KEYS = ("rehab_rate_per_sqft", "contingency_pct", "arv", "refinance_ltv_pct")


def build_market_block(deal) -> dict:
    """`deal` must be refreshed. vacancy_pct is the value the verdict inputs actually use."""
    prop = deal.property_details
    state = prop.state or None
    return {
        "market_phase": prop.market_phase or None,
        "state": state,
        "risk_label": LANDLORD_FLEXIBILITY_RISK.get(state, "Unknown"),
        "risk_as_of": STATE_RISK_ASSUMPTION_AS_OF,
        "risk_source": STATE_RISK_ASSUMPTION_SOURCE,
        "vacancy_pct": deal.verdict_inputs.vacancy_pct,
        "vacancy_is_override": bool(prop.vacancy_is_override),
    }


def build_value_add_block(deal) -> dict:
    """Only user-saved value_add inputs are used; no domain defaults for ARV, level, or contingency."""
    saved = deal.other_details.get("value_add") or {}
    a = build_assessment(deal)
    try:
        r = calculate_value_add(
            # the domain default sq_ft (1000) is not an entry; only a confirmed value counts
            deal.property_details.sq_ft if deal.other_details.get("sq_ft_explicit") else None,
            a.purchase_price,
            *(saved.get(k) for k in _VA_KEYS),
            a.purchase_mode, a.down_payment, a.closing_costs, a.rent_ready_repairs,
        )
    except ValueError as exc:
        r = ValueAddResult(warnings=[f"Saved value-add inputs are invalid: {exc}"])
    return asdict(r)


PROJECTION_DEFAULTS = {
    "holding_period_years": 5, "rent_growth_pct": 3.0, "expense_growth_pct": 2.0,
    "discount_rate_pct": 5.0, "exit_cap_rate_pct": 5.0,
}


def build_projection_block(deal) -> dict:
    """Proforma + DCF estimate (no selling costs). `deal` must be refreshed.

    Saved other_details["projection"] values override defaults; each assumption reports its source.
    Unknown rent, expenses, debt service or initial cash give status "unavailable", never zeros.
    Never feeds completeness or the verdict.
    """
    saved = deal.other_details.get("projection") or {}
    used = {k: saved.get(k, d) for k, d in PROJECTION_DEFAULTS.items()}
    block = {
        "status": "unavailable", "reasons": [],
        "assumptions": {k: {"value": used[k], "source": "saved" if k in saved else "default"} for k in used},
        "years": [], "initial_cash_required": None, "terminal_sale_value": None,
        "outstanding_loan_principal": None, "terminal_proceeds": None,
        "net_present_value": None, "irr_pct": None, "selling_costs_included": False,
        "purchase_mode": deal.other_details.get("wizard_purchase_mode") if deal.other_details.get("wizard_purchase_mode") in ("cash", "financed") else None,
    }
    a = build_assessment(deal)
    ev = evaluate_assessment(a)
    available = lambda m: m.value if m.state == "available" else None  # noqa: E731
    egi, noi, cash = (available(ev.effective_gross_income), available(ev.noi), available(ev.total_cash_required))
    gpr = None if a.monthly_rent is None else (a.monthly_rent + a.monthly_other_income) * 12
    vacancy = a.vacancy_pct if a.vacancy_pct is not None and 0 <= a.vacancy_pct <= 100 else None
    opex = None if egi is None or noi is None or vacancy is None else egi - noi
    cap = deal.capital_markets_details
    terms_known = (a.loan_amount or 0) > 0 and a.annual_interest_rate_pct is not None and a.term_years is not None
    debt = 0.0 if a.purchase_mode == "cash" else (cap.annual_debt_service if terms_known else None)
    loan = 0.0 if a.purchase_mode == "cash" else a.loan_amount
    for label, value in (("gross rent", gpr), ("operating expenses", opex),
                         ("vacancy (must be 0 to 100)", vacancy), ("debt service (loan amount, rate and term)", debt), ("total initial cash", cash)):
        if value is None:
            block["reasons"].append(f"{label} is unknown")
    block["initial_cash_required"] = cash
    try:
        rows = generate_proforma(gpr, opex, vacancy, debt, ProformaAssumptions(
            used["holding_period_years"], used["rent_growth_pct"], used["expense_growth_pct"]))
        if not rows:
            if not block["reasons"]:
                block["reasons"].append("projection overflowed")
            return block
        dcf = calculate_dcf(
            rows, DcfAssumptions(used["holding_period_years"], used["discount_rate_pct"], used["exit_cap_rate_pct"]),
            cash, loan, a.annual_interest_rate_pct, a.term_years)
    except ValueError as exc:
        return block | {"status": "invalid", "reasons": [str(exc)]}
    pv = {y.year: y.present_value for y in dcf.years}
    block["years"] = [asdict(r) | {"present_value": pv.get(r.year)} for r in rows]
    for k in ("terminal_sale_value", "outstanding_loan_principal", "terminal_proceeds", "net_present_value", "irr_pct"):
        block[k] = getattr(dcf, k)
    block["status"] = dcf.status
    block["reasons"] = list(dcf.reasons)
    return block
