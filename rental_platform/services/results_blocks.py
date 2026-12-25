"""Additive `market` and `value_add` results blocks shared by the API results and snapshots (REQ-001/002/007/008)."""
from dataclasses import asdict
from math import isfinite

from rental_platform.constants.real_estate import (
    LANDLORD_FLEXIBILITY_RISK,
    STATE_RISK_ASSUMPTION_AS_OF,
    STATE_RISK_ASSUMPTION_SOURCE,
)
from rental_platform.models import (
    DcfAssumptions, ProfitFirstInputs, ProformaAssumptions, RefinanceAssumptions, TaxOptimizationInputs,
)
from rental_platform.services.dcf_service import calculate_dcf, estimate_outstanding_principal_months
from rental_platform.services.profit_first_service import (
    allocate_cents, calculate_profit_first_allocations, round_to_cents,
)
from rental_platform.services.proforma_service import generate_proforma
from rental_platform.services.refinance_service import calculate_refinance_outputs
from rental_platform.services.tax_service import calculate_depreciation_from_purchase
from rental_platform.services.value_add_service import ValueAddResult, calculate_value_add
from rental_platform.services.verdict_service import build_assessment, evaluate_assessment

DEPRECIATION_PERIOD_YEARS = 27.5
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


def build_refinance_block(deal) -> dict:
    """Cash-out refinance estimate from saved value_add ARV/LTV and saved refinance inputs.

    Original-loan payoff is the remaining principal after stabilization_months exact months
    (0 for cash purchases). Closing costs are never zero-filled. Never feeds completeness or the verdict.
    """
    va, saved = deal.other_details.get("value_add") or {}, deal.other_details.get("refinance") or {}
    a = build_assessment(deal)
    ev = evaluate_assessment(a)
    cash = ev.total_cash_required.value if ev.total_cash_required.state == "available" else None
    months = saved.get("stabilization_months")
    block = {
        "status": "unavailable", "new_loan_amount": None, "original_loan_payoff": None,
        "purchase_mode": mode if (mode := deal.other_details.get("wizard_purchase_mode")) in ("cash", "financed") else None,
        "closing_costs": saved.get("closing_costs"), "cash_pulled_out": None, "capital_remaining": None,
        "capital_remaining_status": None, "states": {}, "cash_floored": False,
        "cash_floored_explanation": None, "reasons": [],
    }
    payoff, payoff_state = None, "unavailable"
    try:
        if a.purchase_mode == "cash":
            payoff, payoff_state = 0.0, "known"
        elif months is None:
            block["reasons"].append("stabilization_months is required for original loan payoff")
        else:
            payoff = estimate_outstanding_principal_months(
                a.loan_amount, a.annual_interest_rate_pct, a.term_years, months)
            payoff_state = "known" if payoff is not None else "unavailable"
            if payoff is None:
                block["reasons"].append("loan amount, rate and term are required for original loan payoff")
    except ValueError as exc:
        payoff_state = "invalid"
        block["reasons"].append(f"original loan payoff is invalid: {exc}")
    if cash is None:
        block["reasons"].append("total initial cash is unknown")
    try:
        out = calculate_refinance_outputs(RefinanceAssumptions(
            va.get("arv"), va.get("refinance_ltv_pct"), saved.get("refinance_interest_rate_pct"), months,
            payoff, saved.get("closing_costs"), cash))
    except ValueError as exc:
        return block | {"status": "invalid", "reasons": [str(exc)]}
    floor_note = "computed cash pulled out was negative and floored at zero"
    block["cash_floored"] = floor_note in out.reasons
    if block["cash_floored"]:
        block["cash_floored_explanation"] = (
            "The new loan does not cover the original loan payoff and closing costs, "
            "so cash pulled out is shown as 0 instead of a negative amount.")
    block["reasons"] += [r for r in out.reasons if r != floor_note]
    block |= {
        "status": "invalid" if payoff_state == "invalid" else out.status,
        "new_loan_amount": out.new_loan_amount, "original_loan_payoff": payoff,
        "cash_pulled_out": out.cash_pulled_out, "capital_remaining": out.capital_remaining,
        "capital_remaining_status": out.capital_remaining_status,
        "states": {
            "new_loan_amount": out.new_loan_state, "original_loan_payoff": payoff_state,
            "closing_costs": "unavailable" if saved.get("closing_costs") is None else (
                "known" if isinstance(saved["closing_costs"], (int, float)) else "invalid"),
            "cash_pulled_out": out.cash_pulled_out_state, "capital_remaining": out.capital_remaining_state,
        },
    }
    return block


def build_depreciation_block(deal) -> dict:
    """Year-1 depreciation estimate; unavailable until a land percentage is entered. Planning estimate only.

    Cost segregation is off unless enabled; its percentages must be saved (suggestions are UI-only).
    """
    saved = deal.other_details.get("depreciation") or {}
    price = build_assessment(deal).purchase_price
    land = saved.get("land_value_pct")
    enabled = saved.get("enable_cost_segregation")
    r = calculate_depreciation_from_purchase(
        price, land, DEPRECIATION_PERIOD_YEARS,
        TaxOptimizationInputs(
            enabled is True, saved.get("cost_seg_5_year_pct"), saved.get("cost_seg_15_year_pct")))
    ok = r.status == "available"
    return {
        "status": r.status,
        "improvement_basis": price * (1 - land / 100.0) if ok else None,
        "year_1_standard": r.year_1_standard_depreciation if ok else None,
        "year_1_bonus": r.year_1_bonus_depreciation if ok else None,
        "total_year_1": r.total_year_1_depreciation if ok else None,
        "remaining_basis": r.remaining_basis_for_std_dep if ok else None,
        "annual_after_year_1": r.annual_std_depreciation_after_y1 if ok else None,
        "reasons": list(r.reasons), "label": r.label,
    }


PROFIT_FIRST_DEFAULTS = {"profit_tap_pct": 5, "owners_pay_tap_pct": 15, "tax_tap_pct": 10, "opex_tap_pct": 70}
_PF_BUCKETS = {"profit_tap_pct": "profit", "owners_pay_tap_pct": "owners_pay", "tax_tap_pct": "tax", "opex_tap_pct": "opex"}
_PF_OPEX_STATUS = {"Within modeled limit": "within_limit", "Operationally Bloated": "operationally_bloated"}


def build_profit_first_block(deal) -> dict:
    """Profit First allocation estimate; numbers come from calculate_profit_first_allocations unchanged.

    Gross revenue is (rent + other income) * 12 before vacancy; true OpEx is the same annual figure the
    projection uses. A TAP sum off 100 gives "invalid" with no allocations and is never corrected.
    Unknown rent or OpEx gives "unavailable" with null values. Never feeds completeness or the verdict.
    """
    saved = deal.other_details.get("profit_first") or {}
    used = {k: saved.get(k, d) for k, d in PROFIT_FIRST_DEFAULTS.items()}
    a = build_assessment(deal)
    ev = evaluate_assessment(a)
    egi, noi = (m.value if m.state == "available" else None for m in (ev.effective_gross_income, ev.noi))
    gross = None if a.monthly_rent is None else (a.monthly_rent + a.monthly_other_income) * 12
    vacancy = a.vacancy_pct if a.vacancy_pct is not None and 0 <= a.vacancy_pct <= 100 else None
    opex = None if egi is None or noi is None or vacancy is None else egi - noi
    block = {
        "status": "unavailable", "reasons": [],
        "taps": {k: {"value": used[k], "source": "saved" if k in saved else "default"} for k in used},
        "tap_sum": sum(used.values()), "annual_gross_revenue": gross, "true_opex": opex,
        "opex_limit": None, "opex_status": "unavailable", "allocations": None,
        "monthly_sweep": None, "sweep_schedule": None,
    }
    if block["tap_sum"] != 100:
        return block | {"status": "invalid", "reasons": [
            f"Profit, owner pay, tax and operating-expense shares total {block['tap_sum']}%; they must total exactly 100%."]}
    for label, value in (("gross rent", gross), ("operating expenses", opex)):
        if value is None:
            block["reasons"].append(f"{label} is unknown")
        elif not isfinite(value) or value < 0:
            block["reasons"].append(f"{label} is not a valid non-negative amount")
    if block["reasons"]:
        return block
    taps = ProfitFirstInputs(**used)
    try:
        out = calculate_profit_first_allocations(gross, taps, opex)
    except ValueError as exc:  # last resort; the checks above should make this unreachable
        return block | {"status": "invalid", "reasons": [str(exc)]}
    # Exact cents: annual buckets sum to gross, monthly buckets sum to gross/12, halves sum to the month.
    names = list(_PF_BUCKETS.values())
    annual = dict(zip(names, allocate_cents(round_to_cents(gross), taps)))
    monthly = dict(zip(names, allocate_cents(round_to_cents(gross / 12), taps)))
    return block | {
        "status": "available", "opex_limit": out.opex_limit, "opex_status": _PF_OPEX_STATUS[out.opex_status],
        "allocations": {b: c / 100 for b, c in annual.items()},
        "monthly_sweep": {b: c / 100 for b, c in monthly.items()},
        "sweep_schedule": {"days": [10, 25], "amounts": {
            b: {"monthly_cents": m, "tenth_cents": m // 2, "twenty_fifth_cents": m - m // 2} for b, m in monthly.items()}},
    }
