"""Tax and refinance estimates page."""
from dataclasses import replace
import math
from numbers import Real

import streamlit as st

from rental_platform.pages.components.tool_guidance import render_tool_guidance
from rental_platform.services import (
    calculate_depreciation, calculate_depreciation_from_purchase,
    calculate_refinance_outputs,
)
from rental_platform.services.dcf_service import estimate_outstanding_principal
from rental_platform.session import mark_profile_mutated
from rental_platform.session.state_manager import PROFILE_VERSION_KEY

DEPRECIATION_PERIOD = 27.5


def _format_depreciation(value: float | None) -> str:
    return "Unavailable" if value is None else f"${value:,.0f}"


def _format_money(value: float | None, state: str) -> str:
    if state == "invalid":
        return "Invalid"
    return "Unavailable" if value is None else f"${value:,.2f}"


def _float_or_none(value):
    return None if value is None else float(value)


def _cost_seg_percentage(label: str, value: float | None) -> float | None:
    if value is None:
        return st.number_input(label, min_value=0, max_value=100, value=None, step=1)
    return st.slider(label, 0, 100, value, 1)


def _update_initial_cash(deal_profile, key) -> None:
    assumptions = deal_profile.refinance_assumptions
    assumptions.initial_cash_invested = st.session_state[key]
    assumptions.initial_cash_invested_explicit = assumptions.initial_cash_invested is not None
    deal_profile.refinance_assumptions = assumptions


def _show_refinance(deal_profile) -> None:
    assumptions = deal_profile.refinance_assumptions
    st.subheader("Refinance Estimate")
    st.caption(
        "Estimates for decision support only, not lender, legal, or tax advice. "
        "New loan = ARV × LTV; cash pulled out = new loan − payoff − closing costs "
        "(floored at zero); capital remaining = initial cash − cash pulled out."
    )
    arv = st.number_input("After Repair Value ($)", value=_float_or_none(assumptions.arv), step=1000.0, format="%.2f")
    ltv = st.number_input("Refinance LTV (%)", value=_float_or_none(assumptions.refinance_ltv_pct), step=1.0, format="%.2f")
    interest = st.number_input("Refinance Interest Rate (%)", value=_float_or_none(assumptions.refinance_interest_rate_pct), step=0.25, format="%.2f")
    months = st.number_input("Stabilization Timeline (Months)", value=assumptions.stabilization_months, step=1)

    cap = deal_profile.capital_markets_details
    estimated_payoff = None
    if isinstance(months, int) and not isinstance(months, bool) and months >= 0:
        try:
            if months == 0:
                # Validate loan inputs through the same calculator before using the initial balance.
                estimate_outstanding_principal(cap.loan_amount, cap.interest_rate_pct, cap.term_years, 1)
                estimated_payoff = cap.loan_amount
            elif months % 12 == 0 and months <= 120:
                estimated_payoff = estimate_outstanding_principal(
                    cap.loan_amount, cap.interest_rate_pct, cap.term_years, months // 12
                )
        except (ValueError, OverflowError):
            pass
    if estimated_payoff is None:
        st.caption("Estimated original payoff unavailable: enter a payoff or use a whole-year timeline from 12 to 120 months with valid original loan assumptions.")
    else:
        st.caption(
            f"Estimated original loan payoff at stabilization: ${estimated_payoff:,.2f}. "
            "Confirm or enter a payoff below; a selected payoff does not update automatically."
        )
    use_estimate = st.button("Use Estimated Original Payoff", disabled=estimated_payoff is None)
    payoff = st.number_input(
        "Original Loan Payoff ($)",
        value=float(estimated_payoff) if use_estimate else _float_or_none(assumptions.original_loan_payoff),
        step=1000.0, format="%.2f",
    )
    closing = st.number_input("Refinance Closing Costs ($)", value=_float_or_none(assumptions.closing_costs), step=100.0, format="%.2f")
    if assumptions.initial_cash_invested is None:
        st.caption(
            "Enter initial cash directly. The refinance estimate can use the verdict "
            "total when acquisition closing costs and rent-ready repairs are explicit."
        )
    cash_key = f"refinance_initial_cash_{deal_profile.id}"
    if (
        cash_key not in st.session_state
        or not assumptions.initial_cash_invested_explicit
        or st.session_state.get("refinance_cash_profile") is not deal_profile
        or st.session_state.get("refinance_cash_deal_id") != deal_profile.id
        or st.session_state.get("refinance_cash_version") != st.session_state.get(PROFILE_VERSION_KEY, 0)
    ):
        st.session_state[cash_key] = _float_or_none(assumptions.initial_cash_invested)
    st.session_state["refinance_cash_profile"] = deal_profile
    st.session_state["refinance_cash_deal_id"] = deal_profile.id
    cash = st.number_input(
        "Initial Cash Invested ($)", value=None, key=cash_key, step=1000.0, format="%.2f",
        on_change=_update_initial_cash, args=(deal_profile, cash_key),
    )
    assumptions = replace(
        assumptions, arv=arv, refinance_ltv_pct=ltv,
        refinance_interest_rate_pct=interest, stabilization_months=months,
        original_loan_payoff=payoff, closing_costs=closing, initial_cash_invested=cash,
    )
    result = calculate_refinance_outputs(assumptions)
    deal_profile.refinance_assumptions = assumptions
    deal_profile.refinance_outputs = result
    c1, c2, c3 = st.columns(3)
    c1.metric("New Loan Amount", _format_money(result.new_loan_amount, result.new_loan_state))
    c2.metric("Cash Pulled Out", _format_money(result.cash_pulled_out, result.cash_pulled_out_state))
    remaining = _format_money(result.capital_remaining, result.capital_remaining_state)
    if result.capital_remaining_state == "known" and result.capital_remaining <= 0:
        remaining = "No capital remaining"
    c3.metric("Capital Remaining", remaining)
    if result.reasons:
        st.warning("Refinance estimate: " + "; ".join(result.reasons))


def show_tax_optimizer() -> None:
    st.header("Tax & Refinance")
    render_tool_guidance(st, "tax")
    deal_profile = st.session_state["deal_profile"]
    acq = deal_profile.acquisition_details
    tax_inputs = deal_profile.tax_optimization_inputs

    _show_refinance(deal_profile)
    st.subheader("Depreciation Estimate")
    st.caption(
        "Estimated depreciation for planning only; not tax advice or tax savings. "
        "Consult a qualified tax professional. Residential depreciation uses 27.5 years. "
        "Cost segregation assumes 100% first-year bonus depreciation where applicable."
    )
    land_value_pct = st.slider("Land Value (% of purchase price)", 0, 100, 20, 1,
        help="Land is not depreciable. Estimate what portion of the purchase price is land.")
    with st.container(border=True):
        st.subheader("Depreciation Method")
        enable_cost_seg = st.checkbox("Enable Cost Segregation (Accelerated Depreciation)",
            value=tax_inputs.enable_cost_segregation)
        if enable_cost_seg:
            col1, col2 = st.columns(2)
            with col1:
                cost_seg_5 = _cost_seg_percentage("5-Year Property (%)", tax_inputs.cost_seg_5_year_pct)
            with col2:
                cost_seg_15 = _cost_seg_percentage("15-Year Property (%)", tax_inputs.cost_seg_15_year_pct)
        else:
            cost_seg_5 = tax_inputs.cost_seg_5_year_pct
            cost_seg_15 = tax_inputs.cost_seg_15_year_pct

    tax_inputs.enable_cost_segregation = enable_cost_seg
    tax_inputs.cost_seg_5_year_pct = cost_seg_5
    tax_inputs.cost_seg_15_year_pct = cost_seg_15
    if (
        isinstance(acq.purchase_price, Real) and not isinstance(acq.purchase_price, bool)
        and math.isfinite(acq.purchase_price) and acq.purchase_price > 0
    ):
        improvement_basis = acq.purchase_price * (1 - land_value_pct / 100.0)
        tax_outputs = calculate_depreciation(improvement_basis, DEPRECIATION_PERIOD, tax_inputs)
    else:
        tax_outputs = calculate_depreciation_from_purchase(
            acq.purchase_price, land_value_pct, DEPRECIATION_PERIOD, tax_inputs
        )
    deal_profile.tax_optimization_outputs = tax_outputs
    mark_profile_mutated()
    # This page's own version bump must not trigger a reseed on the next rerun.
    st.session_state["refinance_cash_version"] = st.session_state[PROFILE_VERSION_KEY]
    with st.container(border=True):
        st.subheader("Depreciation Summary")
        c1, c2, c3 = st.columns(3)
        c1.metric("Year 1 Bonus Depreciation", _format_depreciation(tax_outputs.year_1_bonus_depreciation))
        c2.metric("Year 1 Standard Depreciation", _format_depreciation(tax_outputs.year_1_standard_depreciation))
        c3.metric("Total Year 1 Depreciation", _format_depreciation(tax_outputs.total_year_1_depreciation))
        st.metric("Annual Depreciation (Yr 2+)", _format_depreciation(tax_outputs.annual_std_depreciation_after_y1))
    if tax_outputs.status != "available":
        st.warning(f"Depreciation is {tax_outputs.status}: {'; '.join(tax_outputs.reasons)}")
    else:
        st.success("Depreciation estimate updated.")
        st.info("Optional next step: use **Profit Allocation** to model cash distribution.")
