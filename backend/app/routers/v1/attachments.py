"""Deal attachments and inspection checklist (Phase 29). Files stay on local disk; logs never carry names or paths."""
import errno
import os
import uuid
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.auth.dependencies import LocalPrincipal, get_current_user
from app.database import get_db
from app.models.db.attachment import Attachment
from app.models.db.deal import Deal
from app.models.db.inspection import InspectionItem
from app.models.db.user import User
from app.repositories.deal_repo import deal_repo
from app.routers.v1.deals import _deal_owner_id, _envelope
from app.services.attachments import service, store
from app.services.attachments.limits import MAX_DEAL_BYTES, MAX_FILE_BYTES, MAX_FILES_PER_DEAL, MAX_ITEM_PHOTOS
from app.services.attachments.strip import JPEG, PDF, PNG, ParseError, sniff, strip_jpeg, strip_png

router = APIRouter(prefix="/deals/{deal_id}", tags=["attachments"])
CHUNK = 1024 * 1024
MSG = {
    "storage_full": "Not enough disk space. Free some space and try again.",
    "storage_error": "The file could not be saved.",
    "storage_unsafe": "The attachments folder is not safe to use.",
    "file_missing": "This file is missing from disk. Delete this entry or upload it again.",
}


def _err(status: int, code: str, message: str | None = None) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message or MSG[code]})


ARCHIVED = ("deal_archived", "This deal is archived.")


def _deal(db: Session, deal_id: str, user: User | LocalPrincipal, *, write: bool) -> tuple[Deal, str]:
    """404 for a missing, foreign, soft-deleted or non-UUID deal (REQ-3021); 409 for a write on an archived deal."""
    owner = _deal_owner_id(db, user, create=False)
    deal = deal_repo.get_by_id_for_user(db, deal_id=deal_id, user_id=owner) if owner and store.is_uuid(deal_id) else None
    if deal is None:
        raise HTTPException(status_code=404, detail="Deal not found")
    if write and deal.archived:
        raise _err(409, *ARCHIVED)
    return deal, owner


def _attachment(db: Session, deal: Deal, attachment_id: str) -> Attachment:
    att = db.get(Attachment, attachment_id) if store.is_uuid(attachment_id) else None
    if att is None or att.deal_id != deal.id:
        raise HTTPException(status_code=404, detail="Attachment not found")
    return att


# ── attachments ──────────────────────────────────────────────────────────────
class AttachmentPatch(BaseModel):
    caption: str | None = Field(default=None, max_length=250)
    alt_text: str | None = Field(default=None, max_length=250)


@router.post("/attachments", status_code=201)
def upload_attachment(
    deal_id: str,
    file: Annotated[UploadFile, File()],
    db: Session = Depends(get_db),
    user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    deal, owner = _deal(db, deal_id, user, write=True)
    # Step 1: limits that need no bytes.
    count, total = service.usage(db, deal.id)
    if count >= MAX_FILES_PER_DEAL:
        raise _err(409, "too_many_files", f"A deal holds at most {MAX_FILES_PER_DEAL} files.")
    if total >= MAX_DEAL_BYTES:
        raise _err(413, "deal_quota_exceeded", "A deal holds at most 200 MiB of files.")
    # Step 2: per-deal folder.
    try:
        folder = store.deal_dir(deal.id, create=True)
    except (store.StorageUnsafe, OSError) as exc:
        raise _err(500, "storage_unsafe") from exc
    tmp = store.new_temp(deal.id)
    tmp2 = tmp.with_name(tmp.name + "-s")
    final: store.Path | None = None
    att_id = str(uuid.uuid4())
    try:
        # Step 3: stream to a temp file, counting raw bytes.
        size = 0
        head = b""
        fd = store.open_temp(tmp)
        with os.fdopen(fd, "wb") as out:
            while chunk := file.file.read(CHUNK):
                size += len(chunk)
                if size > MAX_FILE_BYTES:
                    raise _err(413, "file_too_large", "A file can be at most 15 MiB.")
                if len(head) < 16:
                    head += chunk[: 16 - len(head)]
                out.write(chunk)
        # Step 4: magic bytes, then whitelist strip into a second temp file.
        ctype = sniff(head)
        if ctype is None:
            raise _err(415, "unsupported_type", "Only JPEG, PNG and PDF files are accepted.")
        orientation = None
        stripped = False
        stored = tmp
        if ctype in (JPEG, PNG):
            data = tmp.read_bytes()
            try:
                if ctype == JPEG:
                    data, orientation = strip_jpeg(data)
                else:
                    data = strip_png(data)
            except ParseError as exc:
                raise _err(422, "invalid_file", "The image could not be read. Try another file.") from exc
            fd = store.open_temp(tmp2)
            with os.fdopen(fd, "wb") as out:
                out.write(data)
            tmp.unlink(missing_ok=True)
            stored, size, stripped = tmp2, len(data), True
        # Step 5: row first, re-checking the limits in the same transaction.
        count, total = service.usage(db, deal.id)
        if count >= MAX_FILES_PER_DEAL:
            raise _err(409, "too_many_files", f"A deal holds at most {MAX_FILES_PER_DEAL} files.")
        if total + size > MAX_DEAL_BYTES:
            raise _err(413, "deal_quota_exceeded", "A deal holds at most 200 MiB of files.")
        att = Attachment(
            id=att_id, deal_id=deal.id, user_id=owner, original_name=store.sanitize_name(file.filename),
            content_type=ctype, kind="document" if ctype == PDF else "photo", size_bytes=size,
            orientation=orientation, metadata_stripped=stripped,
        )
        db.add(att)
        db.commit()
        # Step 6: atomic rename; on failure remove the temp file and the row.
        final = folder / att_id
        try:
            store.commit_file(stored, final)
        except OSError as exc:
            stored.unlink(missing_ok=True)
            try:
                db.delete(att)
                db.commit()
            except Exception:  # row stays without a file; the 410 path lets the owner delete it
                db.rollback()
            raise _err(*_os_error(exc)) from exc
        return _envelope(service.attachment_dict(att, deal))
    except OSError as exc:
        raise _err(*_os_error(exc)) from exc
    except HTTPException:
        db.rollback()
        raise
    finally:
        tmp.unlink(missing_ok=True)
        tmp2.unlink(missing_ok=True)


def _os_error(exc: OSError) -> tuple[int, str]:
    return (507, "storage_full") if exc.errno == errno.ENOSPC else (500, "storage_error")


@router.get("/attachments")
def list_attachments(deal_id: str, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    deal, _ = _deal(db, deal_id, user, write=False)
    rows = db.exec(select(Attachment).where(Attachment.deal_id == deal.id).order_by(Attachment.created_at.desc(), Attachment.id)).all()
    return _envelope([service.attachment_dict(a, deal) for a in rows])


@router.patch("/attachments/{attachment_id}")
def patch_attachment(
    deal_id: str, attachment_id: str, body: AttachmentPatch,
    db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    deal, _ = _deal(db, deal_id, user, write=True)
    att = _attachment(db, deal, attachment_id)
    for field in body.model_fields_set:
        setattr(att, field, (getattr(body, field) or "").strip() or None)
    db.add(att)
    db.commit()
    return _envelope(service.attachment_dict(att, deal))


@router.get("/attachments/{attachment_id}/file")
def download_attachment(
    deal_id: str, attachment_id: str, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user),
) -> Response:
    deal, _ = _deal(db, deal_id, user, write=False)
    att = _attachment(db, deal, attachment_id)
    try:
        data = store.read_bytes(store.file_path(deal.id, att.id))
    except store.StorageUnsafe as exc:
        raise _err(500, "storage_unsafe") from exc
    except OSError as exc:
        raise _err(500, "storage_error", "The file could not be read.") from exc
    if data is None:
        raise _err(410, "file_missing")
    ascii_name = att.original_name.encode("ascii", "replace").decode().replace('"', "_").replace("?", "_")
    headers = {
        "X-Content-Type-Options": "nosniff",
        "Content-Disposition": f"inline; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(att.original_name, safe='')}",
        "Cache-Control": "private, no-store",
    }
    if att.content_type == PDF:
        headers["Content-Security-Policy"] = "sandbox"  # [Assumption] some PDF viewers refuse this; verify in a real browser
    return Response(content=data, media_type=att.content_type, headers=headers)


@router.delete("/attachments/{attachment_id}", status_code=204)
def delete_attachment(
    deal_id: str, attachment_id: str, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user),
) -> Response:
    deal, _ = _deal(db, deal_id, user, write=True)
    att = _attachment(db, deal, attachment_id)
    try:
        store.remove_file(store.file_path(deal.id, att.id))
    except (store.StorageUnsafe, OSError) as exc:
        raise _err(500, "storage_error") from exc
    service.unlink_attachments(db, deal.id, {att.id})
    db.delete(att)
    db.commit()
    return Response(status_code=204)


@router.delete("/attachments", status_code=204)
def delete_deal_files(deal_id: str, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> Response:
    deal, _ = _deal(db, deal_id, user, write=True)
    try:
        service.delete_deal_children(db, deal.id, include_checklist=False)
    except (store.StorageUnsafe, OSError) as exc:
        db.rollback()
        raise _err(500, "storage_error") from exc
    return Response(status_code=204)


# ── inspection checklist ─────────────────────────────────────────────────────
State = Literal["pass", "fail", "unknown"]


class ItemPatch(BaseModel):
    state: State | None = None
    note: str | None = Field(default=None, max_length=1000)
    attachment_ids: list[str] | None = None


class ItemCreate(BaseModel):
    label: str = Field(min_length=1, max_length=200)
    group_name: str = Field(default="Custom", min_length=1, max_length=40)


def _checklist(db: Session, deal: Deal):
    cl = service.get_checklist(db, deal.id)
    if cl is None:
        raise HTTPException(status_code=404, detail="Inspection checklist not found")
    return cl


def _item(db: Session, cl, item_id: str) -> InspectionItem:
    it = db.get(InspectionItem, item_id) if store.is_uuid(item_id) else None
    if it is None or it.checklist_id != cl.id:
        raise HTTPException(status_code=404, detail="Inspection item not found")
    return it


@router.post("/inspection", status_code=201)
def create_inspection(deal_id: str, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    deal, owner = _deal(db, deal_id, user, write=True)
    if service.get_checklist(db, deal.id) is not None:
        raise _err(409, "checklist_exists", "This deal already has an inspection checklist.")
    return _envelope(service.checklist_dict(db, service.create_checklist(db, deal.id, owner)))


@router.get("/inspection")
def get_inspection(deal_id: str, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    deal, _ = _deal(db, deal_id, user, write=False)
    return _envelope(service.checklist_dict(db, _checklist(db, deal)))


@router.delete("/inspection", status_code=204)
def delete_inspection(deal_id: str, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> Response:
    deal, _ = _deal(db, deal_id, user, write=True)
    cl = _checklist(db, deal)
    from sqlalchemy import delete as sql_delete

    db.exec(sql_delete(InspectionItem).where(InspectionItem.checklist_id == cl.id))
    db.delete(cl)
    db.commit()
    return Response(status_code=204)


@router.patch("/inspection/items/{item_id}")
def patch_item(
    deal_id: str, item_id: str, body: ItemPatch,
    db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    deal, _ = _deal(db, deal_id, user, write=True)
    cl = _checklist(db, deal)
    it = _item(db, cl, item_id)
    sent = body.model_fields_set
    if "state" in sent:
        if body.state is None:
            raise HTTPException(status_code=422, detail="state must be pass, fail or unknown")
        it.state = body.state
    if "note" in sent:
        it.note = (body.note or "").strip() or None
    if "attachment_ids" in sent:
        ids = body.attachment_ids or []
        if len(ids) > MAX_ITEM_PHOTOS or len(set(ids)) != len(ids):
            raise HTTPException(status_code=422, detail=f"An item links at most {MAX_ITEM_PHOTOS} different photos.")
        valid = {a.id for a in db.exec(select(Attachment).where(Attachment.deal_id == deal.id, Attachment.kind == "photo")).all()}
        if not set(ids) <= valid:
            raise HTTPException(status_code=422, detail="Only photos of this deal can be linked.")
        it.attachment_ids = ids
    db.add(it)
    service.touch(db, cl)
    db.commit()
    return _envelope(service.checklist_dict(db, cl))


@router.post("/inspection/items", status_code=201)
def add_item(
    deal_id: str, body: ItemCreate, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    deal, _ = _deal(db, deal_id, user, write=True)
    cl = _checklist(db, deal)
    if not body.label.strip():
        raise HTTPException(status_code=422, detail="label must not be blank")
    last = db.exec(select(InspectionItem.position).where(InspectionItem.checklist_id == cl.id).order_by(InspectionItem.position.desc())).first()
    db.add(InspectionItem(
        checklist_id=cl.id, group_name=body.group_name.strip() or "Custom", label=body.label.strip(),
        position=(last if last is not None else -1) + 1, is_custom=True,
    ))
    service.touch(db, cl)
    db.commit()
    return _envelope(service.checklist_dict(db, cl))


@router.delete("/inspection/items/{item_id}", status_code=204)
def delete_item(deal_id: str, item_id: str, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> Response:
    deal, _ = _deal(db, deal_id, user, write=True)
    cl = _checklist(db, deal)
    db.delete(_item(db, cl, item_id))
    service.touch(db, cl)
    db.commit()
    return Response(status_code=204)
