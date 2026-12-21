"""CRM Lead Funnel page."""
import copy
import uuid

import streamlit as st

from rental_platform.services.crm_service import (
    DEAL_STATUSES,
    group_deals_by_status,
    load_deals_strict,
    local_deals_file,
    _deal_from_record,
    save_deal_profile,
    update_deal_status,
)
from rental_platform.session import mark_profile_mutated
from rental_platform.pages.components.analysis_history import _refresh_history
from rental_platform.services.api_client import AssessmentApiConflict, AssessmentApiError
from rental_platform.services.portfolio_sources import (
    assert_local_save_safe, import_selected, load_portfolio, local_client,
)

DEALS_FILE = "deals.json"


def show_crm_funnel() -> None:
    deals_file = local_deals_file(DEALS_FILE)
    st.header("Lead Funnel (CRM)")
    st.markdown("Manage and track deals through your acquisition pipeline.")
    st.caption("Deals from local JSON and backend are distinct sources. Import is explicit.")

    deal_profile = st.session_state["deal_profile"]
    client = local_client()
    portfolio = load_portfolio(client, deals_file)
    if portfolio.mapping_error:
        st.error(portfolio.mapping_error)
    if portfolio.backend_error:
        st.error(portfolio.backend_error)
    if portfolio.backend_partial:
        st.warning("Backend deal list may be incomplete.")
    focused = st.session_state.get("crm_focus_id")
    if focused:
        st.info(f"Showing deal {focused}.")
        if st.button("Show all deals", key="crm_clear_focus"):
            st.session_state.pop("crm_focus_id", None)
            st.rerun()
    try:
        deals = load_deals_strict(deals_file)
    except (OSError, ValueError, TypeError, KeyError):
        st.error("Some local deal data could not be read. Repair it before changing local records.")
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
    identities_unknown = any(
        not isinstance(deal.get("deal_data"), dict)
        or not isinstance(deal["deal_data"].get("id"), str)
        or not deal["deal_data"]["id"]
        for deal in portfolio.backend
    )
    if identities_unknown or portfolio.backend_partial:
        st.warning("Some backend identities cannot be verified; local writes are disabled.")
    writes_available = not (portfolio.mapping_error or portfolio.backend_error or
                            portfolio.local_error or portfolio.backend_partial or identities_unknown)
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
                save_deal_profile(
                    updated, deals_file,
                    before_write=lambda: assert_local_save_safe(client, updated.id, filepath=deals_file),
                )
            except (AssessmentApiError, OSError, ValueError, TypeError, KeyError) as exc:
                st.error(f"Could not save the deal. {exc} Check the local source configuration and retry.")
            else:
                deal_profile.status = status
                mark_profile_mutated()
                st.success("Deal saved.")

    with col_pipeline:
        st.subheader("Saved Pipeline")
        st.caption("Local JSON pipeline")
        if not deals and not portfolio.local_error:
            st.info("No local JSON deals to show.")
        elif deals:
            grouped = group_deals_by_status(deals)
            st.metric("Saved Deals", str(len(deals)))
            metric_columns = st.columns(len(DEAL_STATUSES))
            for column, pipeline_status in zip(metric_columns, DEAL_STATUSES):
                with column:
                    st.metric(pipeline_status, str(len(grouped[pipeline_status])))

            for pipeline_status in DEAL_STATUSES:
                st.subheader(pipeline_status)
                for d in grouped[pipeline_status]:
                    if focused and d.id != focused:
                        continue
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
                                update_deal_status(
                                    deals_file, d.id, selected_status,
                                    before_write=lambda: assert_local_save_safe(client, d.id, filepath=deals_file),
                                )
                            except (AssessmentApiError, OSError, ValueError, TypeError, KeyError) as exc:
                                st.error(f"Could not update the status. {exc} Check the local source configuration and retry.")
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
    backend_deals = list(portfolio.backend)
    if focused and all(deal["id"] != focused for deal in backend_deals) and all(deal.id != focused for deal in deals):
        try:
            found = client.get(focused)
            if not isinstance(found, dict) or found.get("id") != focused:
                raise ValueError
            backend_deals.append(found)
        except (AssessmentApiError, OSError, TypeError, ValueError, KeyError):
            st.error("The requested backend deal is unavailable. Retry or return to all deals.")
    for deal in backend_deals:
        deal_id = deal["id"]
        if focused and deal_id != focused:
            continue
        raw_status = deal.get("status")
        current = status_names.get(raw_status) if isinstance(raw_status, str) else None
        st.markdown(f"**{deal.get('address') or deal_id}** · Backend")
        if st.button("Open backend history", key=f"backend_history_{deal_id}"):
            try:
                target = st.session_state.get("_navigation_targets", {}).get("analysis")
                if target is None:
                    raise ValueError
                _refresh_history({"id": deal_id})
                st.session_state.pop("wizard_history_focus_decision_id", None)
                st.session_state.pop("wizard_history_analysis_choice", None)
                st.switch_page(target)
            except (AssessmentApiError, OSError, ValueError, TypeError, KeyError):
                st.error("Could not open this deal's history. Your draft is unchanged; retry.")
        if current is None or type(deal.get("revision")) is not int or deal["revision"] < 1:
            st.error("Backend deal status or revision unavailable; reload before changing it.")
            continue
        selected = st.selectbox("Move backend deal to", list(DEAL_STATUSES),
                                index=list(DEAL_STATUSES).index(current),
                                key=f"backend_status_{deal_id}")
        if st.button(
            "Move backend deal", key=f"backend_move_{deal_id}",
            disabled=selected == current and not st.session_state.get(f"backend_status_pending_{deal_id}"),
        ):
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
                if (not isinstance(result, dict) or result.get("id") != deal_id or
                    result.get("status") != {v: k for k, v in status_names.items()}[selected] or
                    type(result.get("revision")) is not int or
                    result["revision"] < pending["revision"] + 1):
                    raise ValueError
            except AssessmentApiConflict:
                st.session_state[f"backend_status_conflict_{deal_id}"] = True
                st.error("The backend revision changed. Reload before trying a new status.")
            except (AssessmentApiError, OSError, ValueError, TypeError, KeyError):
                st.error("Could not confirm the backend status change. Retry or reload; your draft is unchanged.")
            else:
                st.session_state.pop(pending_key)
                st.rerun()
        if st.session_state.get(f"backend_status_conflict_{deal_id}"):
            if st.button("Reload backend deal", key=f"backend_reload_{deal_id}"):
                try:
                    latest = client.get(deal_id)
                    if (not isinstance(latest, dict) or latest.get("id") != deal_id
                        or type(latest.get("revision")) is not int or latest["revision"] < 1):
                        raise ValueError
                except (AssessmentApiError, OSError, ValueError, TypeError, KeyError):
                    st.error("Could not reload the backend deal. Your draft is unchanged.")
                else:
                    st.session_state.pop(f"backend_status_pending_{deal_id}", None)
                    st.session_state.pop(f"backend_status_conflict_{deal_id}", None)
                    st.rerun()

    st.subheader("Import local JSON")
    st.caption("Select records to import. The original file is not changed.")
    if portfolio.mappings is not None:
        mapped = [r for r in portfolio.local_records if isinstance(r, dict)
                  and isinstance(r.get("id"), str) and r["id"] in portfolio.mappings]
        if mapped:
            with st.expander("Imported local JSON copies (read-only)"):
                st.caption("These copies are retained but are not counted as additional deals.")
                for record in mapped:
                    mapping = portfolio.mappings[record["id"]]
                    state = "deleted" if mapping["deleted"] else ("archived" if mapping["archived"] else "active")
                    st.caption(f"{record['id']} · Backend {mapping['deal_id']} · {state}")
                    st.json(record, expanded=False)
    ids = [r.get("id") for r in portfolio.local_records if isinstance(r, dict)]
    options = [item for item in ids if isinstance(item, str) and item and ids.count(item) == 1]
    selected_ids = st.multiselect("Local deals to import", options)
    if st.button("Import selected", disabled=bool(portfolio.backend_error) or not selected_ids):
        try:
            result = import_selected(client, deals_file, selected_ids)
        except (AssessmentApiError, OSError, ValueError, TypeError, KeyError):
            st.error("Import could not be confirmed. Retry the same selection.")
        else:
            counts = result["counts"]
            st.write(" | ".join(f"{key}: {counts.get(key, 0)}" for key in ("imported", "duplicate", "conflicting", "failed")))
            for item in result["results"]:
                st.write(f"{item.get('legacy_id')}: {item.get('outcome')} · {item.get('reason') or 'No error'}")
