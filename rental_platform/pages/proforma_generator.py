"""Proforma Generator page."""
import math
from numbers import Real

import streamlit as st
import pandas as pd
from dataclasses import asdict

from rental_platform.pages.components.tool_guidance import render_tool_guidance
from rental_platform.models import DcfAssumptions, DcfOutputs, DcfYear, ProformaAssumptions
from rental_platform.services.dcf_service import calculate_dcf
from rental_platform.services.proforma_service import generate_proforma
from rental_platform.session import mark_profile_mutated


def show_proforma_generator() -> None:
    st.header("Long-Term Proforma Generator")
    render_tool_guidance(st, "proforma")
    st.markdown(
        "A proforma projects property performance over your holding period, "
        "helping you understand long-term viability and returns."
    )

    deal_profile = st.session_state["deal_profile"]
    inputs = deal_profile.underwriting_inputs
    outputs = deal_profile.underwriting_outputs
    cap = deal_profile.capital_markets_details

    with st.container(border=True):
        st.subheader("Growth & Holding Assumptions")
        assumptions = deal_profile.proforma_assumptions
        dcf_assumptions = deal_profile.dcf_assumptions
        col1, col2, col3 = st.columns(3)
        with col1:
            rent_growth_pct = st.slider("Annual Rent Growth (%)", 0.0, 10.0, assumptions.rent_growth_pct, 0.5)
        with col2:
            expense_growth_pct = st.slider("Annual Expense Growth (%)", 0.0, 10.0, assumptions.expense_growth_pct, 0.5)
        with col3:
            holding_period_years = st.slider(
                "Holding Period (Years)", 1, 10,
                dcf_assumptions.holding_period_years, 1, key="dcf_holding_period_years",
            )
        discount_rate_pct = st.number_input(
            "Discount Rate (%)", min_value=0.0,
            value=dcf_assumptions.discount_rate_pct, step=0.01,
            key="dcf_discount_rate_pct",
        )
        exit_cap_rate_pct = st.number_input(
            "Exit Cap Rate (%)", min_value=0.0, max_value=100.0,
            value=dcf_assumptions.exit_cap_rate_pct, step=0.01, format="%.6f",
            key="dcf_exit_cap_rate_pct",
        )

    deal_profile.proforma_assumptions = ProformaAssumptions(
        holding_period_years=holding_period_years,
        rent_growth_pct=rent_growth_pct,
        expense_growth_pct=expense_growth_pct,
    )
    deal_profile.dcf_assumptions = DcfAssumptions(
        holding_period_years=holding_period_years,
        discount_rate_pct=discount_rate_pct,
        exit_cap_rate_pct=exit_cap_rate_pct,
    )
    mark_profile_mutated()

    for field, value, maximum in (
        ("monthly rent", inputs.monthly_gross_rent, None),
        ("vacancy percentage", inputs.vacancy_pct, 100),
        ("operating expense percentage", inputs.opex_pct, None),
    ):
        try:
            valid = (
                not isinstance(value, bool)
                and isinstance(value, Real)
                and math.isfinite(value)
                and value >= 0
                and (maximum is None or value <= maximum)
            )
        except OverflowError:
            valid = False
        if not valid:
            st.warning(f"Proforma unavailable: check the {field}.")
            return

    initial_gross_rent = inputs.monthly_gross_rent * 12
    egi_y1 = initial_gross_rent * (1 - (inputs.vacancy_pct / 100.0))
    initial_opex = egi_y1 * (inputs.opex_pct / 100.0)

    try:
        proforma_data = generate_proforma(
            initial_gross_rent=initial_gross_rent,
            initial_opex=initial_opex,
            vacancy_pct=inputs.vacancy_pct,
            annual_debt_service=cap.annual_debt_service,
            assumptions=deal_profile.proforma_assumptions,
        )
    except ValueError as exc:
        st.warning(f"Proforma unavailable: {exc}")
        return

    if not proforma_data:
        st.warning("Proforma unavailable. Check the operating inputs and growth assumptions.")
        return

    with st.container(border=True):
        st.subheader(f"{holding_period_years}-Year Proforma", divider="violet")
        df = pd.DataFrame([asdict(p) for p in proforma_data]).set_index("year")
        formatted_df = df.style.format({
            "gross_potential_rent": "${:,.0f}", "vacancy_loss": "(${:,.0f})",
            "effective_gross_income": "${:,.0f}", "operating_expenses": "(${:,.0f})",
            "noi": "${:,.0f}", "debt_service": "(${:,.0f})", "cash_flow_before_tax": "${:,.0f}",
        }).set_properties(**{"text-align": "right"})
        st.dataframe(formatted_df, use_container_width=True)

    with st.container(border=True):
        st.subheader("Cash Flow Projection", divider="violet")
        st.bar_chart(df, y="cash_flow_before_tax")

    with st.container(border=True):
        st.subheader("Discounted Cash Flow & IRR", divider="violet")
        st.caption(
            "Estimates use final-year NOI divided by the exit cap rate, less the "
            "estimated loan balance. No selling costs are assumed. Annual cash "
            "flows and sale proceeds are discounted at year end."
        )
        try:
            dcf = calculate_dcf(
                proforma_data,
                deal_profile.dcf_assumptions,
                outputs.total_cash_invested,
                cap.loan_amount,
                cap.interest_rate_pct,
                cap.term_years,
            )
        except ValueError as exc:
            dcf = DcfOutputs(
                years=[
                    DcfYear(year=row.year, cash_flow_before_tax=row.cash_flow_before_tax)
                    for row in proforma_data
                ],
                reasons=[f"DCF unavailable: {exc}"],
            )

        def money(value):
            if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
                return "Unavailable"
            return f"${value:,.2f}"

        st.metric("Initial Cash Required", money(outputs.total_cash_invested))
        st.metric("Terminal Sale Value", money(dcf.terminal_sale_value))
        st.metric("Outstanding Loan Principal", money(dcf.outstanding_loan_principal))
        st.metric("Terminal Proceeds", money(dcf.terminal_proceeds))
        dcf_df = pd.DataFrame([asdict(year) for year in dcf.years]).set_index("year")
        st.dataframe(
            dcf_df.style.format(
                {
                    "cash_flow_before_tax": "${:,.2f}",
                    "terminal_proceeds": "${:,.2f}",
                    "present_value": "${:,.2f}",
                },
                na_rep="Unavailable",
            ),
            use_container_width=True,
        )
        st.metric("Net Present Value (NPV)", money(dcf.net_present_value))
        st.metric(
            "Internal Rate of Return (IRR)",
            "Unavailable" if dcf.irr_pct is None else f"{dcf.irr_pct:,.2f}%",
        )
        for reason in dcf.reasons:
            st.warning(reason)

    if dcf.status == "available":
        st.success("Proforma projection updated.")
        st.info("Optional next step: use **Tax & Refinance** to explore estimates.")
