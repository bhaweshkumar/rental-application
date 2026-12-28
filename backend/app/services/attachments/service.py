"""Database-side logic for attachments and inspection checklists (REQ-3009 to REQ-3014, REQ-3022)."""
from datetime import datetime

from sqlalchemy import delete, func
from sqlmodel import Session, select

from app.models.db.attachment import Attachment
from app.models.db.deal import Deal
from app.models.db.inspection import InspectionChecklist, InspectionItem
from . import store
from .limits import TEMPLATE, TEMPLATE_VERSION


def effective_alt_text(att: Attachment, deal: Deal) -> str:
    if att.alt_text:
        return att.alt_text
    if att.caption:
        return att.caption
    if deal.address:
        return f"Photo of {deal.address}, {att.original_name}"
    return f"Photo, {att.original_name}"


def attachment_dict(att: Attachment, deal: Deal) -> dict:
    return {
        "id": att.id,
        "deal_id": att.deal_id,
        "original_name": att.original_name,
        "content_type": att.content_type,
        "kind": att.kind,
        "size_bytes": att.size_bytes,
        "caption": att.caption,
        "alt_text": att.alt_text,
        "effective_alt_text": effective_alt_text(att, deal),
        "orientation": att.orientation,
        "metadata_stripped": att.metadata_stripped,
        "created_at": att.created_at,
    }


def usage(db: Session, deal_id: str) -> tuple[int, int]:
    count, total = db.exec(
        select(func.count(Attachment.id), func.coalesce(func.sum(Attachment.size_bytes), 0)).where(Attachment.deal_id == deal_id)
    ).one()
    return int(count), int(total)


def get_checklist(db: Session, deal_id: str) -> InspectionChecklist | None:
    return db.exec(select(InspectionChecklist).where(InspectionChecklist.deal_id == deal_id)).first()


def _items(db: Session, checklist_id: str) -> list[InspectionItem]:
    return list(db.exec(select(InspectionItem).where(InspectionItem.checklist_id == checklist_id).order_by(InspectionItem.position)))


def create_checklist(db: Session, deal_id: str, user_id: str) -> InspectionChecklist:
    cl = InspectionChecklist(deal_id=deal_id, user_id=user_id, template_version=TEMPLATE_VERSION)
    db.add(cl)
    pos = 0
    for group, labels in TEMPLATE:
        for label in labels:
            db.add(InspectionItem(checklist_id=cl.id, group_name=group, label=label, position=pos))
            pos += 1
    db.commit()
    return cl


def checklist_dict(db: Session, cl: InspectionChecklist) -> dict:
    items = _items(db, cl.id)
    summary = {"pass": 0, "fail": 0, "unknown": 0}
    for it in items:
        summary[it.state] += 1  # unknown is its own count, never folded into pass
    return {
        "id": cl.id,
        "deal_id": cl.deal_id,
        "template_version": cl.template_version,
        "created_at": cl.created_at,
        "updated_at": cl.updated_at,
        "summary": summary,
        "items": [
            {
                "id": i.id, "group_name": i.group_name, "label": i.label, "position": i.position,
                "state": i.state, "note": i.note, "attachment_ids": list(i.attachment_ids or []), "is_custom": i.is_custom,
            }
            for i in items
        ],
    }


def touch(db: Session, cl: InspectionChecklist) -> None:
    cl.updated_at = datetime.utcnow()
    db.add(cl)


def unlink_attachments(db: Session, deal_id: str, attachment_ids: set[str]) -> None:
    """Remove ids from every item of the deal's checklist (REQ-3009, REQ-3013); caller commits."""
    cl = get_checklist(db, deal_id)
    if cl is None:
        return
    for it in _items(db, cl.id):
        kept = [a for a in (it.attachment_ids or []) if a not in attachment_ids]
        if len(kept) != len(it.attachment_ids or []):
            it.attachment_ids = kept
            db.add(it)


def delete_deal_children(db: Session, deal_id: str, *, include_checklist: bool = True) -> None:
    """REQ-3022: explicit cleanup in order, no reliance on cascade (SQLite foreign keys are off).

    Any future permanent deal purge MUST call this. There is no purge today.
    """
    cl = get_checklist(db, deal_id)
    if include_checklist and cl is not None:
        db.exec(delete(InspectionItem).where(InspectionItem.checklist_id == cl.id))
        db.exec(delete(InspectionChecklist).where(InspectionChecklist.id == cl.id))
    elif cl is not None:
        ids = set(db.exec(select(Attachment.id).where(Attachment.deal_id == deal_id)))
        unlink_attachments(db, deal_id, ids)
    store.remove_deal_dir(deal_id)  # raises OSError on failure, before any attachment row is removed
    db.exec(delete(Attachment).where(Attachment.deal_id == deal_id))
    db.commit()
