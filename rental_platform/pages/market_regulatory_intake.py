"""Market & Regulatory Intake page."""
import streamlit as st

from rental_platform.constants import (
    ASSET_TYPE_OPTIONS,
    MARKET_PHASE_OPTIONS,
    US_STATES,
)
from rental_platform.services.market_service import (
    apply_market_assumptions,
    get_market_assumptions,
    set_vacancy_override,
)
from rental_platform.services.verdict_service import refresh_deal_calculations
from rental_platform.session import mark_profile_mutated
from rental_platform.utils import get_safe_index


def show_market_regulatory_intake() -> None:
    st.header("Step 1: Market & Property Fundamentals")
    st.markdown(
        "Every great deal starts with understanding the fundamentals of the property "
        "and its environment. This wizard helps you capture the essential details that "
        "form the foundation of your entire analysis.\n\n"
        "**Why this is important:** Getting these details right ensures all subsequent "
        "calculations—from rehab costs to long-term projections—are accurate and reliable."
    )
    st.caption("Changes save automatically and refresh the shared deal state.")

    deal_profile = st.session_state["deal_profile"]
    prop = deal_profile.property_details
    expected_vacancy = (
        prop.vacancy_pct if prop.vacancy_pct is not None
        else get_market_assumptions(prop.market_phase, prop.state).vacancy_pct
    )
    if deal_profile.verdict_inputs.vacancy_pct != expected_vacancy:
        set_vacancy_override(deal_profile, deal_profile.verdict_inputs.vacancy_pct)

    with st.container(border=True):
        st.subheader("Property Details")
        st.markdown("Define the physical asset you are analysing.")

        address = st.text_input("Property Address", value=prop.address,
            help="Enter the full property address.")
        asset_type = st.selectbox("Asset Type", options=ASSET_TYPE_OPTIONS,
            index=get_safe_index(ASSET_TYPE_OPTIONS, prop.asset_type),
            help="Select the type of property.")

        col1, col2 = st.columns(2)
        with col1:
            sq_ft = st.number_input("Square Footage", min_value=0, value=prop.sq_ft,
                step=50, help="Total livable square footage.")
        with col2:
            year_built = st.number_input("Year Built", min_value=1800, max_value=2025,
                value=prop.year_built, step=1, help="The year the property was built.")

    with st.container(border=True):
        st.subheader("Market & Regulatory Environment")
        st.markdown("Assess the external factors that influence your investment.")

        market_phase = st.selectbox("Market Phase", options=MARKET_PHASE_OPTIONS,
            index=get_safe_index(MARKET_PHASE_OPTIONS, prop.market_phase),
            help="Select the current phase of the local real estate cycle.")
        state = st.selectbox("State / Regulatory Tag", US_STATES,
            index=get_safe_index(US_STATES, prop.state),
            help="Select the state to apply a Landlord Flexibility risk score.")

        existing_override = prop.vacancy_override
        if existing_override is None:
            existing_override = getattr(prop, "vacancy_override_pct", None)
        had_override = bool(prop.vacancy_is_override or existing_override is not None)
        canonical_override = (deal_profile.id, had_override, existing_override)
        if st.session_state.get("market_last_override_state") != canonical_override:
            st.session_state["market_explicit_vacancy_override"] = had_override
            st.session_state["market_vacancy_override"] = float(
                existing_override if existing_override is not None else (
                    prop.vacancy_pct if prop.vacancy_pct is not None else 5.0
                )
            )
        explicit_override = st.checkbox(
            "Use explicit vacancy override",
            value=had_override,
            key="market_explicit_vacancy_override",
        )
        if explicit_override:
            if not had_override:
                st.session_state["market_vacancy_override"] = float(
                    prop.vacancy_pct if prop.vacancy_pct is not None
                    else deal_profile.verdict_inputs.vacancy_pct
                )
            vacancy_override = st.number_input(
                "Vacancy Override (%)",
                min_value=0.0,
                max_value=100.0,
                value=float(existing_override if existing_override is not None else 5.0),
                step=0.5,
                key="market_vacancy_override",
                help="Investor-entered vacancy assumption for this assessment.",
            )
        else:
            vacancy_override = None

        assumptions = get_market_assumptions(
            market_phase,
            state,
            vacancy_override=float(vacancy_override) if explicit_override else None,
        )
        c1, c2 = st.columns(2)
        c1.metric(
            "Assumed Vacancy",
            f"{assumptions.vacancy_pct:g}%",
            help="Implicit phase default unless an explicit investor override is enabled.",
        )
        c2.info(
            f"**Risk:** {assumptions.state_risk.risk_level}\n\n"
            f"**Assumption date:** {assumptions.state_risk.as_of_date}\n\n"
            f"**Source:** {assumptions.state_risk.source}"
        )

    # Write to canonical profile and signal the mutation to the session layer
    prop.address = address
    prop.asset_type = asset_type
    prop.sq_ft = sq_ft
    prop.year_built = year_built
    prop.market_phase = market_phase
    prop.state = state
    prop.vacancy_override = vacancy_override
    prop.vacancy_override_pct = vacancy_override
    prop.vacancy_is_override = explicit_override
    apply_market_assumptions(deal_profile)
    st.session_state["market_last_override_state"] = (
        deal_profile.id, prop.vacancy_is_override, prop.vacancy_override
    )
    refresh_deal_calculations(deal_profile)
    mark_profile_mutated()

    st.success("Property and Market fundamentals updated.")
    st.info("Next, proceed to **Acquisition & Rehab** to model your entry costs.")

    with st.expander("View Current Deal Profile Data"):
        st.json(st.session_state["deal_profile"])
