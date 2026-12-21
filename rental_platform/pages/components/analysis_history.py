"""Explicit persistence and read-only history controls for the wizard."""
import copy
import uuid
from datetime import datetime, timezone

import streamlit as st

from rental_platform.services.analysis_history import make_snapshot, restore_snapshot
from rental_platform.services.crm_service import load_deals_strict, local_deals_file
from rental_platform.services.api_client import (
    AssessmentApiClient, AssessmentApiConflict, AssessmentApiError,
)
from rental_platform.session import mark_profile_mutated

_BINDING = "wizard_history_binding"
_PENDING = "wizard_history_pending_save"
_DECISION_PENDING = "wizard_history_pending_decision"
_VIEW = "wizard_history_view"


def _client():
    return AssessmentApiClient.from_local_environment()


def _invalid():
    raise ValueError("Invalid response")


def _deal(data):
    if not isinstance(data, dict) or not isinstance(data.get("id"), str):
        _invalid()
    if not isinstance(data.get("revision"), int) or data["revision"] < 1:
        _invalid()
    return data


def _snapshot(data, deal_id=None):
    if not isinstance(data, dict) or not isinstance(data.get("id"), str):
        _invalid()
    if not isinstance(data.get("deal_id"), str) or (
        deal_id is not None and data["deal_id"] != deal_id
    ):
        _invalid()
    if not isinstance(data.get("payload"), dict):
        _invalid()
    if not isinstance(data.get("assessment_revision"), int):
        _invalid()
    return data


def _save(profile):
    ss = st.session_state
    if _PENDING not in ss:
        payload = make_snapshot(profile)
        binding = ss.get(_BINDING)
        profile_object = id(ss["deal_profile"])
        if binding and (
            binding["profile_id"] != profile.id
            or binding.get("profile_object") != profile_object
        ):
            binding = None
        if not binding:
            try:
                local_deals = load_deals_strict(local_deals_file())
            except (OSError, ValueError, TypeError, KeyError):
                raise AssessmentApiError(
                    "Cannot verify the local JSON source; repair it before saving."
                ) from None
            if any(deal.id == profile.id for deal in local_deals):
                raise AssessmentApiError(
                    "This is a local JSON deal. Import it explicitly and open its saved history first."
                )
        operation = (
            str(uuid.uuid4()) if binding else
            str(uuid.uuid5(uuid.NAMESPACE_URL, f"rental-wizard-create:{profile.id}"))
        )
        data = {
            "operation_id": operation,
            "deal_data": copy.deepcopy(payload["inputs"]["profile"]),
            "payload": payload,
        }
        if binding:
            data["expected_revision"] = binding["revision"]
        else:
            data["address"] = profile.property_details.address
            data["asset_type"] = profile.property_details.asset_type
        ss[_PENDING] = {
            "deal_id": binding["id"] if binding else None,
            "profile_id": profile.id,
            "profile_object": profile_object,
            "request": data,
        }
    pending = ss[_PENDING]
    client = _client()
    result = (
        client.save_revision_analysis(pending["deal_id"], pending["request"])
        if pending["deal_id"] else client.create_with_analysis(pending["request"])
    )
    if not isinstance(result, dict):
        _invalid()
    deal = _deal(result.get("deal"))
    snapshot = _snapshot(result.get("analysis"), deal["id"])
    request = pending["request"]
    if snapshot["id"] != request["operation_id"] or any(
        snapshot["payload"].get(key) != value
        for key, value in request["payload"].items()
    ):
        _invalid()
    if not snapshot.get("created_at"):
        _invalid()
    if pending["deal_id"] and deal["id"] != pending["deal_id"]:
        _invalid()
    expected_snapshot_revision = request.get("expected_revision", 0) + 1
    if snapshot["assessment_revision"] != expected_snapshot_revision or deal["revision"] < expected_snapshot_revision:
        _invalid()
    if deal["revision"] > snapshot["assessment_revision"]:
        pending["conflict_deal_id"] = deal["id"]
        ss["wizard_history_save_conflict"] = True
        st.warning(
            "The analysis was saved, but the deal has since changed. "
            "Review the latest revision before deciding whether to keep this draft."
        )
        return
    if id(ss["deal_profile"]) == pending["profile_object"]:
        ss[_BINDING] = {
            "id": deal["id"], "revision": deal["revision"],
            "profile_id": pending["profile_id"],
            "profile_object": pending["profile_object"],
        }
    if ss.get(_VIEW, {}).get("id") != deal["id"]:
        ss.pop("wizard_history_analyses", None)
        ss.pop("wizard_history_decisions", None)
    ss[_VIEW] = copy.deepcopy(deal)
    ss.pop(_PENDING)
    if make_snapshot(profile)["inputs"] != request["payload"]["inputs"]:
        st.success("An earlier draft was saved. Your current changes remain unsaved.")
    else:
        st.success("Analysis saved. Your editable draft remains unchanged.")


def _refresh_history(deal):
    client = _client()
    deal = _deal(client.get(deal["id"]))
    items = []
    offset = 0
    while True:
        page = client.list_analyses(deal["id"], limit=100, offset=offset)
        if not isinstance(page, dict) or not isinstance(page.get("items"), list):
            _invalid()
        items.extend(_snapshot(item, deal["id"]) for item in page["items"])
        if page.get("has_more") is False:
            break
        next_offset = page.get("next_offset")
        if not isinstance(next_offset, int) or next_offset <= offset:
            _invalid()
        offset = next_offset
    decisions = client.list_decisions(deal["id"])
    if not isinstance(decisions, list) or any(not isinstance(item, dict) for item in decisions):
        _invalid()
    st.session_state[_VIEW] = deal
    st.session_state["wizard_history_analyses"] = items
    st.session_state["wizard_history_decisions"] = decisions


def _record_decision(deal, snapshot, decision_type):
    ss = st.session_state
    if _DECISION_PENDING not in ss:
        payload = snapshot["payload"]
        missing = payload.get("missing_fields")
        if not isinstance(missing, list) or any(not isinstance(x, str) for x in missing):
            _invalid()
        if decision_type in {"pursue", "pass"} and missing:
            st.error("This analysis is incomplete. Choose Investigate further or save a complete analysis.")
            return
        evaluation = payload.get("results", {}).get("evaluation", {})
        availability = payload.get("availability", {})
        if not isinstance(evaluation, dict) or not isinstance(availability, dict):
            _invalid()
        metrics = {}
        for metric, source in {
            "monthly_cash_flow": "monthly_cash_flow",
            "dscr": "dscr",
            "cap_rate": "cap_rate",
            "cash_on_cash_return": "cash_on_cash",
            "total_cash_required": "total_cash_required",
            "noi": "noi",
        }.items():
            item = evaluation.get(source)
            value = item.get("value") if isinstance(item, dict) else None
            metrics[metric] = value if (
                isinstance(item, dict)
                and item.get("state") == "available"
                and availability.get(source) == "available"
                and isinstance(value, (int, float))
                and not isinstance(value, bool)
            ) else None
        ss[_DECISION_PENDING] = {
            "deal_id": deal["id"],
            "request": {
                "expected_revision": deal["revision"],
                "operation_id": str(uuid.uuid4()),
                "analysis_snapshot_id": snapshot["id"],
                "decision_type": decision_type,
                "snapshot_payload": copy.deepcopy(payload),
                "missing_fields": missing,
                "metrics": metrics,
                "allow_historical": True,
            },
        }
    pending = ss[_DECISION_PENDING]
    if (
        pending["deal_id"] != deal["id"]
        or pending["request"]["analysis_snapshot_id"] != snapshot["id"]
        or pending["request"]["decision_type"] != decision_type
    ):
        raise AssessmentApiError(
            "Select the pending deal, analysis, and decision before retrying."
        )
    result = _client().record_decision(pending["deal_id"], pending["request"])
    request = pending["request"]
    if (
        not isinstance(result, dict)
        or result.get("id") != request["operation_id"]
        or result.get("analysis_snapshot_id") != request["analysis_snapshot_id"]
        or result.get("decision_type") != request["decision_type"]
        or not isinstance(result.get("assessment_revision"), int)
        or result["assessment_revision"] < 1
        or not result.get("computed_at")
        or result.get("missing_fields") != request["missing_fields"]
        or not isinstance(result.get("snapshot_payload"), dict)
        or any(result["snapshot_payload"].get(k) != v for k, v in request["snapshot_payload"].items())
    ):
        _invalid()
    ss.pop(_DECISION_PENDING)
    st.success("Decision recorded for the selected saved analysis.")


def _show_error(exc):
    if isinstance(exc, AssessmentApiError):
        st.error(f"{exc} Your draft is unchanged. Retry the same action.")
    else:
        st.error("The history response was incomplete or invalid. Your draft is unchanged; retry.")


def _render_decisions(profile, analyses):
    st.markdown("#### Recorded decisions")
    focus = st.session_state.get("wizard_history_focus_decision_id")
    decisions = st.session_state.get("wizard_history_decisions", [])
    for decision in sorted(decisions, key=lambda item: item.get("id") != focus):
        if focus and decision.get("id") == focus:
            st.markdown("**Selected decision from recent activity**")
        source = next((x for x in analyses if x["id"] == decision.get("analysis_snapshot_id")), None)
        outdated = decision.get("outdated") is True
        if source is not None:
            outdated = outdated or source["payload"].get("inputs", {}).get("profile") != make_snapshot(profile)["inputs"]["profile"]
        label = "Outdated" if outdated else ("Source unavailable" if source is None else "Current draft matches")
        st.caption(
            f"Decision · {decision.get('decision_type') or 'Type unavailable'} · "
            f"{decision.get('computed_at') or 'Time unavailable'} · {label}"
        )
        st.json(decision, expanded=False)


def _render_timeline(deal, analyses, decisions):
    entries = [
        ("Analysis", item.get("created_at"), item.get("id")) for item in analyses
    ] + [
        ("Decision", item.get("computed_at"), item.get("id")) for item in decisions
    ]

    def timestamp(entry):
        try:
            parsed = datetime.fromisoformat(entry[1].replace("Z", "+00:00"))
            return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
        except (ValueError, TypeError, AttributeError):
            return None

    entries.sort(key=lambda entry: (timestamp(entry) is None, timestamp(entry) or datetime.max.replace(tzinfo=timezone.utc)))
    st.markdown("#### Chronological history")
    for kind, recorded, record_id in entries:
        time_label = recorded if timestamp((kind, recorded, record_id)) else "Time unavailable"
        st.caption(f"History · {kind} · Deal {deal['id']} · {time_label} · {record_id or 'ID unavailable'}")


def render_analysis_history(profile):
    ss = st.session_state
    st.subheader("Saved analyses and decisions")
    st.caption("Saving is explicit. Historical records are read-only.")
    if ss.get(_PENDING):
        st.warning("A previous save is unresolved. Retry it before saving new changes.")
    if st.button("Save analysis", key="history_save_analysis"):
        try:
            _save(profile)
        except AssessmentApiConflict as exc:
            ss["wizard_history_save_conflict"] = True
            _show_error(exc)
        except (AssessmentApiError, ValueError, TypeError, KeyError) as exc:
            _show_error(exc)
    conflict_deal_id = ss.get(_PENDING, {}).get("conflict_deal_id") or ss.get(_PENDING, {}).get("deal_id")
    if ss.get("wizard_history_save_conflict") and conflict_deal_id:
        st.warning(
            "The saved deal changed. Review its history before choosing to keep your draft; "
            "a later save will create a new revision."
        )
        if st.button("Use latest revision, keep my draft", key="history_resolve_conflict"):
            try:
                pending = ss[_PENDING]
                latest = _deal(_client().get(conflict_deal_id))
                ss[_BINDING] = {
                    "id": latest["id"], "revision": latest["revision"],
                    "profile_id": pending["profile_id"],
                    "profile_object": pending["profile_object"],
                }
                ss[_VIEW] = latest
                ss.pop(_PENDING)
                ss.pop("wizard_history_save_conflict")
                st.info("Latest revision selected. Your draft is unchanged; save explicitly when ready.")
            except (AssessmentApiError, ValueError, TypeError, KeyError) as exc:
                _show_error(exc)

    if st.button("Find saved deals", key="history_find_deals"):
        try:
            deals = _client().list()
            if not isinstance(deals, list):
                _invalid()
            ss["wizard_history_deals"] = [_deal(item) for item in deals]
        except (AssessmentApiError, ValueError, TypeError, KeyError) as exc:
            _show_error(exc)
    deals = ss.get("wizard_history_deals", [])
    if deals:
        choice = st.selectbox(
            "Saved deal", range(len(deals)),
            format_func=lambda i: f"{deals[i].get('address') or 'Address unavailable'} · {deals[i]['id']}",
            key="wizard_history_deal_choice",
        )
        if st.button("Open selected history", key="history_open_deal"):
            try:
                _refresh_history(deals[choice])
            except (AssessmentApiError, ValueError, TypeError, KeyError) as exc:
                _show_error(exc)

    deal = ss.get(_VIEW)
    if not deal:
        st.caption("Save an analysis or find a saved deal to view history.")
        return
    st.caption(f"History for {deal.get('address') or 'address unavailable'} · {deal['id']}")
    if st.button("Refresh history", key="history_refresh"):
        try:
            _refresh_history(deal)
            binding = ss.get(_BINDING)
            if binding and binding["id"] == deal["id"] and not ss.get(_PENDING):
                # Do not silently adopt a concurrent revision for a subsequent write.
                pass
        except (AssessmentApiError, ValueError, TypeError, KeyError) as exc:
            _show_error(exc)
    analyses = ss.get("wizard_history_analyses", [])
    if "wizard_history_analyses" in ss:
        _render_timeline(deal, analyses, ss.get("wizard_history_decisions", []))
    if not analyses:
        st.caption(
            "No saved analyses for this deal." if "wizard_history_analyses" in ss
            else "No loaded analyses. Select Refresh history to load records."
        )
        _render_decisions(profile, analyses)
        return
    index = st.selectbox(
        "Saved analysis", range(len(analyses)),
        format_func=lambda i: (
            f"Analysis · {analyses[i].get('created_at') or 'Time unavailable'}"
            f" · revision {analyses[i].get('assessment_revision', 'unavailable')}"
            f" · {analyses[i]['id']}"
        ),
        key="wizard_history_analysis_choice",
    )
    selected = analyses[index]
    st.caption("Read-only saved analysis")
    st.json(selected["payload"], expanded=False)
    decision_types = {
        "Investigate further": "investigate_further",
        "Pursue": "pursue",
        "Pass": "pass",
    }
    choice = st.selectbox("Decision", list(decision_types), key="wizard_history_decision_choice")
    if ss.get(_DECISION_PENDING):
        pending = ss[_DECISION_PENDING]
        st.warning(
            f"A decision request is unresolved: deal {pending['deal_id']}, "
            f"analysis {pending['request']['analysis_snapshot_id']}, "
            f"decision {pending['request']['decision_type']}. Select these to retry."
        )
    if st.button("Record decision", key="history_record_decision"):
        try:
            _record_decision(deal, selected, decision_types[choice])
        except AssessmentApiConflict as exc:
            ss["wizard_history_decision_conflict"] = True
            _show_error(exc)
        except (AssessmentApiError, ValueError, TypeError, KeyError) as exc:
            _show_error(exc)
    if ss.get("wizard_history_decision_conflict") and ss.get(_DECISION_PENDING):
        st.warning("The saved deal changed. Reload history, then confirm the decision again.")
        if st.button("Reload revision for decision", key="history_resolve_decision_conflict"):
            try:
                _refresh_history({"id": ss[_DECISION_PENDING]["deal_id"]})
                ss.pop(_DECISION_PENDING)
                ss.pop("wizard_history_decision_conflict")
                st.info("History refreshed. Review the selected analysis and record your decision again.")
            except (AssessmentApiError, ValueError, TypeError, KeyError) as exc:
                _show_error(exc)

    if st.button("Restore selected analysis", key="history_restore", disabled=bool(ss.get(_PENDING) or ss.get(_DECISION_PENDING))):
        ss["wizard_history_restore_id"] = selected["id"]
    if ss.get("wizard_history_restore_id") == selected["id"]:
        st.warning("Restore replaces the current editable draft. The saved analysis will not change.")
        if st.button("Confirm restore draft", key="history_confirm_restore"):
            try:
                restored = restore_snapshot(selected["payload"])
                ss["deal_profile"] = restored
                mark_profile_mutated()
                ss[_BINDING] = {
                    "id": deal["id"], "revision": deal["revision"],
                    "profile_id": restored.id, "profile_object": id(restored),
                }
                ss.pop("wizard_history_restore_id", None)
                st.rerun()
            except (ValueError, TypeError, KeyError) as exc:
                _show_error(exc)
        if st.button("Cancel restore", key="history_cancel_restore"):
            ss.pop("wizard_history_restore_id", None)
            st.rerun()

    _render_decisions(profile, analyses)
