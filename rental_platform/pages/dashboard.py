"""Dashboard / overview page."""
from datetime import datetime, timezone

import streamlit as st

from rental_platform.models import DealProfile
from rental_platform.pages.components.tool_guidance import TOOL_GUIDE, render_tool_details
from rental_platform.services.crm_service import (
    DEAL_STATUSES,
    group_deals_by_status,
    load_deals_strict,
)
from rental_platform.session import reset_deal
from rental_platform.services.portfolio_sources import load_portfolio, local_client
from rental_platform.services.api_client import AssessmentApiError
from rental_platform.pages.components.analysis_history import _refresh_history

DEALS_FILE = "deals.json"

def show_dashboard() -> None:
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
        st.page_link(targets["analysis"], label="Start an analysis")

    st.header("Saved work")
    client = local_client()
    portfolio = load_portfolio(client, DEALS_FILE)
    if portfolio.mapping_error:
        st.error(portfolio.mapping_error)
    if portfolio.backend_error:
        st.error(portfolio.backend_error)
    if portfolio.backend_partial:
        st.warning("Backend deal list may be incomplete; totals are unavailable.")
    else:
        if not portfolio.backend_error:
            st.metric("Backend deals", len(portfolio.backend))
    st.caption("Local JSON records" if portfolio.mappings is not None else "Local JSON records · import status unknown")
    deals = None
    try:
        deals = load_deals_strict(DEALS_FILE)
    except (OSError, ValueError, TypeError, KeyError):
        st.error("Could not read the local deal file. Check or restore it before continuing.")
    else:
        if portfolio.mappings is not None:
            deals = [deal for deal in deals if deal.id not in portfolio.mappings]
        grouped = group_deals_by_status(deals)
        st.metric("Local JSON records", len(deals))
        st.write(" | ".join(f"{status}: {len(grouped[status])}" for status in DEAL_STATUSES))
        if not deals and not portfolio.backend and not portfolio.backend_error:
            st.info("No local JSON deals yet. Start an analysis to begin.")
        st.page_link(targets["deals"], label="Open deal pipeline")

    st.header("Recent activity")
    if deals is not None:
        activity = []
        invalid_activity = False
        for deal in deals:
            details = deal.other_details
            if not isinstance(details, dict):
                invalid_activity = True
                continue
            history = details.get("_rental_activity")
            if history is None:
                continue
            if not isinstance(history, dict) or history.get("version") != 1 or not isinstance(history.get("events"), list):
                invalid_activity = True
                continue
            for event in history["events"]:
                if not isinstance(event, dict) or event.get("event_type") != "status_changed" or not isinstance(event.get("new_status"), str):
                    invalid_activity = True
                    continue
                recorded_at = event.get("created_at")
                try:
                    timestamp = datetime.fromisoformat(recorded_at) if isinstance(recorded_at, str) else None
                    if timestamp is not None and timestamp.utcoffset() is None:
                        timestamp = None
                except ValueError:
                    timestamp = None
                activity.append((timestamp, deal.property_details.address or deal.id, event["new_status"]))
        if invalid_activity:
            st.error("Some local activity could not be read. Check the local deal file.")
        if activity:
            st.caption("Recorded status changes from local JSON")
            activity.sort(key=lambda item: item[0] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
            for timestamp, name, status in activity[:5]:
                st.page_link(targets["deals"], label=f"{name}: status changed to {status}")
                st.caption(timestamp.astimezone(timezone.utc).isoformat(timespec="seconds") if timestamp else "Time unavailable")
    try:
        page = client.list_activity(limit=5, offset=0)
        if not isinstance(page, dict) or not isinstance(page.get("items"), list):
            raise ValueError
        events = page["items"]
        if any(not isinstance(item, dict) or not isinstance(item.get("deal_id"), str) for item in events):
            raise ValueError
        if not events and not activity if deals is not None else not events:
            st.caption("No recorded backend activity.")
        for event in events:
            backend_deal = next((d for d in portfolio.backend if d["id"] == event["deal_id"]), None)
            name = (backend_deal or {}).get("address") or f"Deal {event['deal_id']}"
            kind = {"analysis_saved": "Saved analysis", "decision_recorded": "Decision recorded",
                    "status_changed": "Status changed"}.get(event.get("event_type"), "Recorded activity")
            st.write(f"{kind} · {name} · Backend")
            st.caption(event.get("created_at") or "Time unavailable")
            if st.button("Open history", key=f"home_activity_{event.get('id')}"):
                try:
                    _refresh_history({"id": event["deal_id"]})
                    if event.get("event_type") == "analysis_saved":
                        analyses = st.session_state.get("wizard_history_analyses", [])
                        index = next((i for i, item in enumerate(analyses)
                                      if item["id"] == event.get("source_record_id")), None)
                        if index is not None:
                            st.session_state["wizard_history_analysis_choice"] = index
                    st.switch_page(targets["analysis"])
                except (AssessmentApiError, ValueError, TypeError, KeyError):
                    st.error("Could not open this history. Your draft is unchanged; retry.")
    except (AssessmentApiError, ValueError, TypeError, KeyError, OSError):
        st.warning("Saved analysis and decision history is unavailable. Retry when the backend is running.")

    st.header("Which tool should I use?")
    st.write("Advanced tools are optional. Open the one that matches your question.")
    for key, title, purpose, inputs, assumptions, output in TOOL_GUIDE:
        with st.expander(title):
            render_tool_details(st, purpose, inputs, assumptions, output)
            st.page_link(targets[key], label=f"Open {title}")
    st.caption("Financial results are estimates, not guaranteed returns or legal, tax, or investment advice.")
