"""CRM Lead Funnel page."""
import streamlit as st

from rental_platform.services.crm_service import (
    DEAL_STATUSES,
    group_deals_by_status,
    load_deals,
    save_deal_profile,
    update_deal_status,
)
from rental_platform.session import mark_profile_mutated

DEALS_FILE = "deals.json"


def show_crm_funnel() -> None:
    st.header("Lead Funnel (CRM)")
    st.markdown("Manage and track deals through your acquisition pipeline.")

    deal_profile = st.session_state["deal_profile"]

    col_save, col_pipeline = st.columns([1, 2])

    with col_save:
        st.subheader("Save Current Deal")
        status = st.selectbox("Deal Status", list(DEAL_STATUSES),
            key="crm_save_status",
            index=["Analysis", "Under Contract", "Closed", "Rejected"].index(
                deal_profile.status if deal_profile.status in
                ["Analysis", "Under Contract", "Closed", "Rejected"] else "Analysis"
            ))
        if st.button("Save Deal", use_container_width=True):
            deal_profile.status = status
            save_deal_profile(deal_profile, DEALS_FILE)
            mark_profile_mutated()
            st.success("Deal saved.")

    with col_pipeline:
        st.subheader("Saved Pipeline")
        deals = load_deals(DEALS_FILE)
        if not deals:
            st.info("No saved deals yet.")
        else:
            grouped = group_deals_by_status(deals)
            st.metric("Saved Deals", str(len(deals)))
            metric_columns = st.columns(len(DEAL_STATUSES))
            for column, pipeline_status in zip(metric_columns, DEAL_STATUSES):
                with column:
                    st.metric(pipeline_status, str(len(grouped[pipeline_status])))

            for pipeline_status in DEAL_STATUSES:
                st.subheader(pipeline_status)
                for d in grouped[pipeline_status]:
                    addr = d.property_details.address or d.id[:8]
                    st.markdown(f"**{addr}**")
                    selected_status = st.selectbox(
                        "Move to",
                        list(DEAL_STATUSES),
                        index=list(DEAL_STATUSES).index(pipeline_status),
                        key=f"crm_status_{d.id}",
                    )
                    col_move, col_load = st.columns(2)
                    with col_move:
                        if st.button(
                            "Move",
                            key=f"crm_move_{d.id}",
                            use_container_width=True,
                        ):
                            update_deal_status(DEALS_FILE, d.id, selected_status)
                            mark_profile_mutated()
                            st.rerun()
                    with col_load:
                        if st.button(
                            "Load",
                            key=f"crm_load_{d.id}",
                            use_container_width=True,
                        ):
                            st.session_state["deal_profile"] = d
                            mark_profile_mutated()
                            st.rerun()
