"""Dashboard / overview page."""
from dataclasses import replace

import streamlit as st

from rental_platform.models import DealProfile
from rental_platform.pages.components.tool_guidance import TOOL_GUIDE, render_tool_details
from rental_platform.services.crm_service import (
    DEAL_STATUSES,
    load_deals_strict,
    local_deals_file,
)
from rental_platform.session import reset_deal
from rental_platform.services.portfolio_sources import activity_preview, load_portfolio, local_client
from rental_platform.services.api_client import AssessmentApiError
from rental_platform.pages.components.analysis_history import _refresh_history

DEALS_FILE = "deals.json"

def show_dashboard() -> None:
    deals_file = local_deals_file(DEALS_FILE)
    targets = st.session_state["_navigation_targets"]
    st.title("Home")
    st.header("Your next step")
    st.write("Work through a property analysis or return to your current deal.")
    profile = st.session_state["deal_profile"]
    has_draft = profile != DealProfile(id=profile.id) or st.session_state.get("deal_wizard_step", 0) > 0
    if has_draft:
        st.page_link(targets["analysis"], label="Continue current deal")
        if st.button("Start a new analysis"):
            st.session_state["home_confirm_new_analysis"] = True
        if st.session_state.get("home_confirm_new_analysis"):
            st.warning("Starting a new analysis will discard the current deal and its unsaved changes.")
            keep_col, discard_col = st.columns(2)
            if keep_col.button("Keep current deal", key="home_keep_current"):
                st.session_state.pop("home_confirm_new_analysis", None)
                st.rerun()
            if discard_col.button("Discard and start new analysis", key="home_discard_current"):
                st.session_state.pop("home_confirm_new_analysis", None)
                reset_deal()
                st.switch_page(targets["analysis"])
    else:
        if st.button("Start an analysis", type="primary"):
            st.switch_page(targets["analysis"])

    st.header("Saved work")
    client = local_client()
    portfolio = load_portfolio(client, deals_file)
    if portfolio.mapping_error:
        st.error(portfolio.mapping_error)
    if portfolio.backend_error:
        st.error(portfolio.backend_error)
    if portfolio.backend_partial:
        st.warning("Backend deal list may be incomplete; totals are unavailable.")
    else:
        if not portfolio.backend_error:
            st.metric("Backend deals", len(portfolio.backend))
            names = {"analysis": "Analysis", "under_contract": "Under Contract",
                     "closed": "Closed", "rejected": "Rejected"}
            counts = [
                f"{label}: {sum(d.get('status') == value for d in portfolio.backend)}"
                for value, label in names.items()
            ]
            unknown = sum(not isinstance(d.get("status"), str) or d["status"] not in names
                          for d in portfolio.backend)
            if unknown:
                counts.append(f"Unknown: {unknown}")
            st.caption("Backend pipeline · " + " | ".join(counts))
    st.caption("Local JSON records" if portfolio.mappings is not None else "Local JSON records · import status unknown")
    deals = None
    try:
        deals = load_deals_strict(deals_file)
    except (OSError, ValueError, TypeError, KeyError):
        st.error("Could not read the local deal file. Check or restore it before continuing.")
    else:
        if portfolio.mappings is not None:
            deals = [deal for deal in deals if deal.id not in portfolio.mappings]
        records = portfolio.local_only if portfolio.mappings is not None else portfolio.local_records
        st.metric("Local JSON records", len(deals))
        counts = [f"{status}: {sum(record.get('status') == status for record in records)}"
                  for status in DEAL_STATUSES]
        unknown = sum(not isinstance(record.get("status"), str)
                      or record["status"] not in DEAL_STATUSES for record in records)
        if unknown:
            counts.append(f"Unknown: {unknown}")
        st.write(" | ".join(counts))
        if not deals and not portfolio.backend and not portfolio.backend_error:
            st.info("No local JSON deals yet. Start an analysis to begin.")
        st.page_link(targets["deals"], label="Open deal pipeline")

    st.header("Recent activity")
    local_for_activity = portfolio.local_only if portfolio.mappings is not None else portfolio.local_records
    invalid_activity = False
    for record in local_for_activity:
        if not isinstance(record, dict):
            continue
        details = record.get("other_details")
        if details is None:
            continue
        if not isinstance(details, dict):
            invalid_activity = True
            continue
        history = details.get("_rental_activity")
        if history is None:
            continue
        if (not isinstance(history, dict) or history.get("version") != 1
            or not isinstance(history.get("events"), list)
            or any(not isinstance(event, dict) or event.get("event_type") != "status_changed"
                   or not isinstance(event.get("new_status"), str) for event in history["events"])):
            invalid_activity = True
    if invalid_activity:
        st.error("Some local activity could not be read. Check the local deal file.")
    events = []
    activity_available = False
    try:
        page = client.list_activity(limit=5, offset=0)
        if not isinstance(page, dict) or not isinstance(page.get("items"), list):
            raise ValueError
        events = page["items"]
        if any(not isinstance(item, dict) or not isinstance(item.get("deal_id"), str) for item in events):
            raise ValueError
        activity_available = True
    except (AssessmentApiError, ValueError, TypeError, KeyError, OSError):
        st.warning("Saved analysis and decision history is unavailable. Retry when the backend is running.")
    if portfolio.mappings is None:
        # Without provenance, never merge records that may be duplicates.
        if activity_available and events:
            st.warning("Backend activity cannot be combined while import status is unknown.")
        unverified = [r for r in portfolio.local_records if isinstance(r, dict) and isinstance(r.get("id"), str)]
        display = activity_preview(replace(portfolio, mappings={}, local_only=unverified), [])
    else:
        display = activity_preview(portfolio, events)
    if not display and activity_available and portfolio.mappings is not None and not invalid_activity:
        st.caption("No recorded activity.")
    for index, event in enumerate(display[:5]):
        backend_deal = next((d for d in portfolio.backend if d["id"] == event["deal_id"]), None)
        name = event.get("address") or (backend_deal or {}).get("address") or f"Deal {event['deal_id']}"
        if event["source"] == "Local JSON":
            st.caption("Recorded status change · Local JSON")
            st.page_link(targets["deals"], label=f"{name}: status changed to {event.get('new_status') or 'status unavailable'}")
            if st.button("Open local deal", key=f"home_local_activity_{index}"):
                st.session_state["crm_focus_id"] = event["deal_id"]
                st.switch_page(targets["deals"])
        else:
            kind = {"analysis_saved": "Saved analysis", "decision_recorded": "Decision recorded",
                    "status_changed": "Status changed"}.get(event.get("event_type"), "Recorded activity")
            if event.get("event_type") == "status_changed" and isinstance(event.get("new_status"), str):
                kind += f" to {event['new_status'].replace('_', ' ').title()}"
            st.write(f"{kind} · {name} · Backend")
            button_label = "Open deal" if event.get("event_type") == "status_changed" else "Open history"
            if st.button(button_label, key=f"home_activity_{index}"):
                if event.get("event_type") == "status_changed":
                    st.session_state["crm_focus_id"] = event["deal_id"]
                    st.switch_page(targets["deals"])
                try:
                    _refresh_history({"id": event["deal_id"]})
                    st.session_state.pop("wizard_history_focus_decision_id", None)
                    st.session_state.pop("wizard_history_analysis_choice", None)
                    if event.get("event_type") == "analysis_saved":
                        analyses = st.session_state.get("wizard_history_analyses", [])
                        selected = next((i for i, item in enumerate(analyses)
                                         if item["id"] == event.get("source_record_id")), None)
                        if selected is None:
                            raise ValueError("Referenced analysis unavailable")
                        st.session_state["wizard_history_analysis_choice"] = selected
                    if event.get("event_type") == "decision_recorded":
                        decisions = st.session_state.get("wizard_history_decisions", [])
                        if not any(d.get("id") == event.get("source_record_id") for d in decisions):
                            raise ValueError("Referenced decision unavailable")
                        st.session_state["wizard_history_focus_decision_id"] = event["source_record_id"]
                    st.switch_page(targets["analysis"])
                except (AssessmentApiError, ValueError, TypeError, KeyError):
                    st.error("Could not open this history. Your draft is unchanged; retry.")
        st.caption(event.get("created_at") or "Time unavailable")

    st.header("Which tool should I use?")
    st.write("Advanced tools are optional. Open the one that matches your question.")
    for key, title, purpose, inputs, assumptions, output in TOOL_GUIDE:
        with st.expander(title):
            render_tool_details(st, purpose, inputs, assumptions, output)
            st.page_link(targets[key], label=f"Open {title}")
    st.caption("Financial results are estimates, not guaranteed returns or legal, tax, or investment advice.")
