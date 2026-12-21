"""Acquisition & Rehab Modeler page."""
import streamlit as st

from rental_platform.pages.components.tool_guidance import render_tool_guidance
from rental_platform.constants import REHAB_COSTS_PER_SQFT
from rental_platform.services.rehab_service import calculate_rehab_costs
from rental_platform.services.brrrr_service import calculate_brrrr_metrics
from rental_platform.services.verdict_service import refresh_deal_calculations
from rental_platform.session import mark_profile_mutated


REHAB_LEVEL_OPTIONS = list(REHAB_COSTS_PER_SQFT.keys())


def _format_metric(value: float | None) -> str:
    return f"${value:,.0f}" if value is not None else "Unavailable"


def show_acquisition_rehab_modeler() -> None:
    st.header("Acquisition & Rehab Modeler")
    render_tool_guidance(st, "rehab")
    st.markdown(
        "Model the full cost of acquiring and improving the property. "
        "This includes the purchase price, rehab costs, and contingency buffer."
    )
    st.caption("Changes update the current deal in this session.")

    deal_profile = st.session_state["deal_profile"]
    acq = deal_profile.acquisition_details
    prop = deal_profile.property_details

    with st.container(border=True):
        st.subheader("Acquisition")
        purchase_price = st.number_input("Purchase Price ($)", min_value=0,
            value=acq.purchase_price, step=5000,
            help="The total purchase price of the property.",
            key="acquisition_purchase_price")
        arv = st.number_input("After Repair Value (ARV) ($)", min_value=0,
            value=acq.arv, step=5000,
            help="Estimated value of the property after all repairs are complete.",
            key="acquisition_arv")
        if arv == 0:
            st.warning("ARV is zero. Check the estimated value after repairs.")

    with st.container(border=True):
        st.subheader("Rehab Estimation")
        rehab_level_options = [None, *REHAB_LEVEL_OPTIONS]
        rehab_level_index = (
            REHAB_LEVEL_OPTIONS.index(acq.rehab_level) + 1
            if acq.rehab_level in REHAB_LEVEL_OPTIONS else 0
        )
        rehab_level = st.selectbox("Rehab Level", options=rehab_level_options,
            index=rehab_level_index,
            format_func=lambda value: "Unknown" if value is None else value,
            key="acquisition_rehab_level")
        contingency_pct = st.slider("Contingency (%)", 0, 30, acq.contingency_pct, 5,
            help="Buffer added to base rehab cost for unexpected expenses.",
            key="acquisition_contingency_pct")
        rehab_rate = REHAB_COSTS_PER_SQFT.get(rehab_level)
        sqft_label = f"{prop.sq_ft:,}" if prop.sq_ft is not None else "Unknown"
        rehab_rate_label = (
            f"${rehab_rate:,.0f}/sq ft"
            if rehab_rate is not None else "Unknown rehab level"
        )
        st.caption(
            f"Estimate uses {sqft_label} sq ft at {rehab_rate_label}."
        )

        try:
            rehab_costs = calculate_rehab_costs(
                prop.sq_ft, rehab_level, contingency_pct
            )
        except ValueError as exc:
            rehab_costs = None
            st.error(f"Invalid rehab inputs: {exc}")
        else:
            if rehab_costs is None:
                st.warning(
                    "Rehab estimate unavailable. Check the square footage and rehab level."
                )

        base_cost = total_budget = None
        if rehab_costs is not None:
            base_cost, contingency_amt, total_budget = rehab_costs
            c1, c2, c3 = st.columns(3)
            c1.metric("Base Rehab Cost", f"${base_cost:,.0f}")
            c2.metric("Contingency", f"${contingency_amt:,.0f}")
            c3.metric("Total Rehab Budget", f"${total_budget:,.0f}")

    with st.container(border=True):
        st.subheader("BRRRR Analysis")
        refi_ltv = st.slider("Refi LTV (%)", 50, 80, acq.refi_ltv_pct, 5,
            help="Expected LTV on the cash-out refinance after rehab.",
            key="acquisition_refi_ltv_pct")

        if total_budget is None:
            st.info("All-in cost, equity captured, and cash out require a rehab estimate.")

        try:
            brrrr = calculate_brrrr_metrics(purchase_price, total_budget, arv, refi_ltv)
        except ValueError as exc:
            st.error(f"Invalid BRRRR inputs: {exc}")
        else:
            b1, b2, b3, b4 = st.columns(4)
            b1.metric("All-In Cost", _format_metric(brrrr.all_in_cost))
            b2.metric("Equity Captured", _format_metric(brrrr.equity_capture))
            b3.metric("Refi Loan Amount", _format_metric(brrrr.refi_loan_amount))
            cash_out = brrrr.cash_out_proceeds
            delta = None
            if cash_out is not None:
                if cash_out > 0:
                    delta = "Positive = money back"
                elif cash_out < 0:
                    delta = "Negative = money left in"
            b4.metric("Cash Out", _format_metric(cash_out), delta=delta)

    # Persist to canonical profile
    acq.purchase_price = purchase_price
    acq.refi_ltv_pct = refi_ltv
    acq.arv = arv
    acq.rehab_level = rehab_level
    acq.rehab_cost_per_sqft = (
        float(REHAB_COSTS_PER_SQFT[rehab_level])
        if rehab_level is not None else None
    )
    acq.base_rehab_cost = base_cost
    acq.contingency_pct = contingency_pct
    acq.total_rehab_budget = total_budget
    refresh_deal_calculations(deal_profile)
    mark_profile_mutated()

    if rehab_costs is not None:
        st.success("Acquisition & Rehab model updated.")
    st.info("Optional next step: use **Capital Markets** to model your financing.")
