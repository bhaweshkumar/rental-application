"""CRM Lead Funnel page."""
import copy
import uuid

import streamlit as st

from rental_platform.services.crm_service import (
    DEAL_STATUSES,
    group_deals_by_status,
    load_deals_strict,
    _deal_from_record,
    save_deal_profile,
    update_deal_status,
)
from rental_platform.session import mark_profile_mutated
from rental_platform.services.api_client import AssessmentApiError
from rental_platform.services.portfolio_sources import (
    assert_local_write_safe, import_selected, load_portfolio, local_client,
)

DEALS_FILE = "deals.json"


def show_crm_funnel() -> None:
    st.header("Lead Funnel (CRM)")
    st.markdown("Manage and track deals through your acquisition pipeline.")
    st.caption("Deals from local JSON and backend are distinct sources. Import is explicit.")

    deal_profile = st.session_state["deal_profile"]
    client = local_client()
    portfolio = load_portfolio(client, DEALS_FILE)
    if portfolio.mapping_error:
        st.error(portfolio.mapping_error)
    if portfolio.backend_error:
        st.error(portfolio.backend_error)
    if portfolio.backend_partial:
        st.warning("Backend deal list may be incomplete.")
    try:
        deals = load_deals_strict(DEALS_FILE)
    except (OSError, ValueError, TypeError, KeyError):
        st.error("Some local deal data could not be read. Repair it before changing local records.")
        if portfolio.local_error:
            return
        deals = []
        seen = set()
        for record in portfolio.local_records:
            if not isinstance(record, dict) or not isinstance(record.get("id"), str) or not record["id"] or record["id"] in seen:
                continue
            seen.add(record["id"])
            try:
                deals.append(_deal_from_record(record))
            except (TypeError, ValueError, KeyError):
                st.caption(f"Local JSON record {record['id']} cannot be loaded as a draft; it remains available for import.")

    if portfolio.mappings is not None:
        deals = [deal for deal in deals if deal.id not in portfolio.mappings]
    writes_available = not (portfolio.mapping_error or portfolio.backend_error or portfolio.local_error)
    save_available = writes_available
    binding = st.session_state.get("wizard_history_binding")
    if binding and binding.get("profile_object") == id(deal_profile):
        save_available = False

    col_save, col_pipeline = st.columns([1, 2])

    with col_save:
        st.subheader("Save Current Deal")
        status = st.selectbox("Deal Status", list(DEAL_STATUSES),
            key="crm_save_status",
            index=["Analysis", "Under Contract", "Closed", "Rejected"].index(
                deal_profile.status if deal_profile.status in
                ["Analysis", "Under Contract", "Closed", "Rejected"] else "Analysis"
            ))
        if st.button("Save Deal", use_container_width=True, disabled=not save_available):
            updated = copy.deepcopy(deal_profile)
            updated.status = status
            try:
                assert_local_write_safe(client, updated.id)
                save_deal_profile(updated, DEALS_FILE)
            except (AssessmentApiError, OSError, ValueError, TypeError, KeyError):
                st.error("Could not save the deal. Check the local file and try again.")
            else:
                deal_profile.status = status
                mark_profile_mutated()
                st.success("Deal saved.")

    with col_pipeline:
        st.subheader("Saved Pipeline")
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
                            disabled=not writes_available,
                        ):
                            try:
                                assert_local_write_safe(client, d.id)
                                update_deal_status(DEALS_FILE, d.id, selected_status)
                            except (AssessmentApiError, OSError, ValueError, TypeError, KeyError):
                                st.error("Could not update the status. Check the local file and try again.")
                            else:
                                mark_profile_mutated()
                                st.rerun()
                    with col_load:
                        if st.button(
                            "Load",
                            key=f"crm_load_{d.id}",
                            use_container_width=True,
                        ):
                            st.session_state["crm_pending_load"] = d.id
                    if st.session_state.get("crm_pending_load") == d.id:
                        st.warning("Loading this deal will discard the current deal and its unsaved changes.")
                        keep_col, discard_col = st.columns(2)
                        if keep_col.button("Keep current deal", key=f"crm_keep_{d.id}"):
                            st.session_state.pop("crm_pending_load", None)
                            st.rerun()
                        if discard_col.button("Discard and load deal", key=f"crm_confirm_load_{d.id}"):
                            st.session_state.pop("crm_pending_load", None)
                            st.session_state["deal_profile"] = d
                            mark_profile_mutated()
                            st.rerun()

    st.subheader("Backend deals")
    status_names = {"analysis": "Analysis", "under_contract": "Under Contract",
                    "closed": "Closed", "rejected": "Rejected"}
    for deal in portfolio.backend:
        deal_id = deal["id"]
        current = status_names.get(deal.get("status"))
        st.markdown(f"**{deal.get('address') or deal_id}** · Backend")
        if current is None or not isinstance(deal.get("revision"), int):
            st.error("Backend deal status or revision unavailable; reload before changing it.")
            continue
        selected = st.selectbox("Move backend deal to", list(DEAL_STATUSES),
                                index=list(DEAL_STATUSES).index(current),
                                key=f"backend_status_{deal_id}")
        if st.button("Move backend deal", key=f"backend_move_{deal_id}"):
            pending_key = f"backend_status_pending_{deal_id}"
            pending = st.session_state.get(pending_key)
            if pending is None:
                pending = {"status": selected, "revision": deal["revision"], "operation": str(uuid.uuid4())}
                st.session_state[pending_key] = pending
            if pending["status"] != selected:
                st.error("Retry the pending status change before selecting another.")
                continue
            try:
                result = client.update_status(
                    deal_id, {v: k for k, v in status_names.items()}[selected],
                    expected_revision=pending["revision"], operation_id=pending["operation"],
                )
                if not isinstance(result, dict) or result.get("id") != deal_id or result.get("status") != {v: k for k, v in status_names.items()}[selected]:
                    raise ValueError
            except (AssessmentApiError, OSError, ValueError, TypeError, KeyError):
                st.error("Could not confirm the backend status change. Retry or reload; your draft is unchanged.")
            else:
                st.session_state.pop(pending_key)
                st.rerun()

    st.subheader("Import local JSON")
    st.caption("Select records to import. The original file is not changed.")
    ids = [r.get("id") for r in portfolio.local_records if isinstance(r, dict)]
    options = [item for item in ids if isinstance(item, str) and item and ids.count(item) == 1]
    selected_ids = st.multiselect("Local deals to import", options)
    if st.button("Import selected", disabled=not writes_available or not selected_ids):
        try:
            result = import_selected(client, DEALS_FILE, selected_ids)
        except (AssessmentApiError, OSError, ValueError, TypeError, KeyError):
            st.error("Import could not be confirmed. Retry the same selection.")
        else:
            counts = result["counts"]
            st.write(" | ".join(f"{key}: {counts.get(key, 0)}" for key in ("imported", "duplicate", "conflicting", "failed")))
            for item in result["results"]:
                st.write(f"{item.get('legacy_id')}: {item.get('outcome')} · {item.get('reason') or 'No error'}")
