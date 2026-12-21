"""Reusable verdict summary UI component."""
import streamlit as st
from rental_platform.services.verdict_service import refresh_deal_calculations


def cash_required_is_available(deal_profile) -> bool:
    return (
        deal_profile.verdict_outputs.total_cash_required is not None
        and deal_profile.verdict_inputs.rent_ready_repairs is not None
        and deal_profile.capital_markets_details.closing_costs is not None
    )


def render_verdict_summary(deal_profile, *, title: str = "Deal Verdict") -> None:
    """Renders the guided verdict report for a single property."""
    refresh_deal_calculations(deal_profile)
    outputs = deal_profile.verdict_outputs

    status = outputs.verdict_status
    st.subheader(title)

    if status == "Pass":
        st.success("Pass: the property clears the passive rental threshold.")
    elif status == "Caution":
        st.warning("Caution: the property works on paper, but it misses at least one preferred threshold.")
    else:
        st.error("Fail: the property does not currently qualify as a strong passive rental deal.")

    metrics = st.columns(5)
    cash_flow = f"${outputs.monthly_cash_flow:,.0f}" if outputs.monthly_cash_flow is not None else "Unavailable"
    dscr = f"{outputs.dscr:.2f}" if outputs.dscr is not None else "Unavailable"
    metrics[0].metric("Monthly Cash Flow", cash_flow)
    metrics[1].metric("DSCR", dscr)
    cap_rate = f"{outputs.cap_rate:.2f}%" if outputs.cap_rate is not None else "Unavailable"
    metrics[2].metric("Cap Rate", cap_rate)
    cash_on_cash = (
        f"{outputs.cash_on_cash_return:.2f}%"
        if outputs.cash_on_cash_return is not None and cash_required_is_available(deal_profile)
        else "Unavailable"
    )
    cash_required = (
        f"${outputs.total_cash_required:,.0f}"
        if cash_required_is_available(deal_profile) else "Unavailable"
    )
    metrics[3].metric("Cash-on-Cash", cash_on_cash)
    metrics[4].metric("Cash Required", cash_required)
    if deal_profile.verdict_inputs.rent_ready_repairs is None:
        st.caption("Enter one-time rent-ready repairs to calculate cash required and cash-on-cash.")

    st.markdown("##### Why This Verdict")
    for reason in outputs.verdict_reasons:
        st.write(f"- {reason}")

    detail_col1, detail_col2, detail_col3 = st.columns(3)
    detail_col1.metric("Effective Gross Income", f"${outputs.effective_gross_income:,.0f}/yr")
    expenses = (
        f"${outputs.annual_operating_expenses:,.0f}/yr"
        if outputs.annual_operating_expenses is not None else "Unavailable"
    )
    noi = f"${outputs.noi:,.0f}/yr" if outputs.noi is not None else "Unavailable"
    detail_col2.metric("Operating Expenses", expenses)
    detail_col3.metric("Net Operating Income", noi)
