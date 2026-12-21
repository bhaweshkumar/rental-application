"""Atomic, owner-scoped import of validated source records and recorded events."""
import copy
import uuid

from sqlalchemy import or_, update
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.models.db.activity_event import ActivityEvent, ActivityEventType
from app.models.db.deal import Deal, DealStatus
from app.models.db.legacy_import import LegacyDealImport, LegacyEventImport
from app.models.db.user import User


def source_metadata(legacy_id: str) -> dict:
    return {"kind": "legacy_json", "legacy_id": legacy_id}


def _conflict(reason: str) -> dict:
    return {"outcome": "conflicting", "reason": reason}


def _matches_event(stored: ActivityEvent, incoming: ActivityEvent) -> bool:
    return (
        stored.created_at == incoming.created_at
        and stored.event_type == incoming.event_type
        and stored.old_status == incoming.old_status
        and stored.new_status == incoming.new_status
        and stored.source_record_id == incoming.source_record_id
    )


def import_record(
    db: Session, *, user_id: str, legacy_id: str, record: dict,
    status: DealStatus, address: str | None, asset_type: str | None,
    events: list[ActivityEvent],
) -> dict:
    """Caller commits. Owner write lock serializes lookup + insert/replay.

    Lock before provenance reads, so concurrent identical imports see the
    committed winner instead of stale absence. No source or backend deal is
    updated. A savepoint protects the whole record, including its provenance.
    """
    db.execute(
        update(User).where(User.id == user_id).values(id=User.id)
        .execution_options(synchronize_session=False)
    )
    mapping = db.get(LegacyDealImport, (user_id, legacy_id), populate_existing=True)
    if mapping is not None:
        deal = db.get(Deal, mapping.deal_id, populate_existing=True)
        if deal is None or deal.user_id != user_id:
            return _conflict("Import mapping requires manual reconciliation")
        if mapping.source_record != record:
            return _conflict("Legacy ID already maps to different source content")
        deal_id = mapping.deal_id
    else:
        # Older code used a global ID but recorded no import provenance.
        # Matching content is not proof of identity. Never adopt those rows.
        ambiguous = db.exec(select(Deal.id).where(
            Deal.user_id == user_id,
            or_(Deal.id == legacy_id, Deal.deal_data["id"].as_string() == legacy_id),
        )).first()
        if ambiguous is not None:
            return _conflict(
                "Unmapped existing deal may share this legacy ID; "
                "manual reconciliation is required"
            )
        deal_id = str(uuid.uuid4())

    new_events = []
    event_mappings = []
    for event in events:
        legacy_event_id = event.id
        event_mapping = db.get(
            LegacyEventImport, (user_id, legacy_event_id), populate_existing=True,
        )
        if event_mapping is not None:
            stored = db.get(ActivityEvent, event_mapping.activity_event_id)
            if (
                event_mapping.legacy_id != legacy_id
                or stored is None or stored.deal_id != deal_id
                or not _matches_event(stored, event)
            ):
                return _conflict("Recorded event ID maps to different content or deal")
            activity_event_id = stored.id
        else:
            ambiguous_event = db.exec(
                select(ActivityEvent.id).join(Deal, ActivityEvent.deal_id == Deal.id)
                .where(
                    Deal.user_id == user_id,
                    or_(
                        ActivityEvent.id == legacy_event_id,
                        (
                            (ActivityEvent.event_type == ActivityEventType.status_changed)
                            & (ActivityEvent.source_record_id == legacy_event_id)
                        ),
                    ),
                )
            ).first()
            if ambiguous_event is not None:
                return _conflict(
                    "Unmapped existing activity shares this event ID; "
                    "manual reconciliation is required"
                )
            activity_event_id = str(uuid.uuid4())
            new_events.append((event, legacy_event_id, activity_event_id))
        event_mappings.append({
            "legacy_event_id": legacy_event_id,
            "activity_event_id": activity_event_id,
        })

    try:
        with db.begin_nested():
            if mapping is None:
                db.add(Deal(
                    id=deal_id, user_id=user_id, address=address,
                    asset_type=asset_type, status=status,
                    deal_data=copy.deepcopy(record),
                ))
                db.flush()
                db.add(LegacyDealImport(
                    user_id=user_id, legacy_id=legacy_id, deal_id=deal_id,
                    source_record=copy.deepcopy(record),
                ))
                db.flush()
            for incoming, legacy_event_id, activity_event_id in new_events:
                db.add(ActivityEvent(
                    id=activity_event_id, deal_id=deal_id,
                    created_at=incoming.created_at, event_type=incoming.event_type,
                    source_record_id=legacy_event_id,
                    old_status=incoming.old_status, new_status=incoming.new_status,
                ))
                db.flush()
                db.add(LegacyEventImport(
                    user_id=user_id, legacy_id=legacy_id,
                    legacy_event_id=legacy_event_id,
                    activity_event_id=activity_event_id,
                ))
                db.flush()
    except IntegrityError:
        return _conflict("Import identity collision; no record data was written")
    return {
        "outcome": "imported" if mapping is None or new_events else "duplicate",
        "reason": None,
        "deal_id": deal_id,
        "source": source_metadata(legacy_id),
        "event_mappings": event_mappings,
    }
