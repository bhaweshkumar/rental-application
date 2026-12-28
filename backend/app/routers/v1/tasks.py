"""Follow-up tasks and the Inbox (Phase 26). Titles are never logged. No scheduler: state is derived per request."""
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, field_validator
from sqlmodel import Session, select

from app.auth.dependencies import LocalPrincipal, get_current_user
from app.database import get_db
from app.models.db.deal import Deal, DealStatus
from app.models.db.deal_task import DealTask
from app.models.db.user import User
from app.repositories.deal_repo import deal_repo
from app.routers.v1.deals import _deal_owner_id, _envelope
from app.routers.v1.evaluations import _unread_leads
from app.services.task_service import group_for, iso_z, to_naive_utc

router = APIRouter(tags=["tasks"])


def _now() -> datetime:
    """Naive UTC clock; tests patch this."""
    return datetime.utcnow()


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")


def _title(v: str) -> str:
    v = v.strip()
    if not v or len(v) > 200:
        raise ValueError("title must be 1 to 200 characters")
    return v


class TaskCreate(BaseModel):
    title: str
    due_on: date | None = None

    _t = field_validator("title")(_title)


class TaskPatch(BaseModel):
    title: str | None = None
    due_on: date | None = None

    @field_validator("title")
    @classmethod
    def _t(cls, v: str | None) -> str | None:
        return None if v is None else _title(v)


class SnoozeBody(BaseModel):
    until: datetime

    @field_validator("until")
    @classmethod
    def _u(cls, v: datetime) -> datetime:
        return to_naive_utc(v)


def _out(t: DealTask) -> dict:
    return {
        "id": t.id, "deal_id": t.deal_id, "title": t.title,
        "due_on": t.due_on.isoformat() if t.due_on else None, "status": t.status,
        "snoozed_until": iso_z(t.snoozed_until), "completed_at": iso_z(t.completed_at),
        "created_at": iso_z(t.created_at), "updated_at": iso_z(t.updated_at),
    }


def _owner(db: Session, user: User | LocalPrincipal) -> str:
    owner = _deal_owner_id(db, user, create=False)
    if not owner:
        raise _not_found()
    return owner


def _deal(db: Session, deal_id: str, owner: str) -> Deal:
    deal = deal_repo.get_by_id_for_user(db, deal_id=deal_id, user_id=owner)  # excludes deleted (D11)
    if deal is None:
        raise _not_found()
    return deal


def _task(db: Session, task_id: str, owner: str) -> DealTask:
    t = db.get(DealTask, task_id)
    if t is None or t.user_id != owner:
        raise _not_found()
    _deal(db, t.deal_id, owner)  # 404 when the deal is soft-deleted
    return t


def _save(db: Session, t: DealTask) -> dict:
    t.updated_at = _now()
    db.add(t)
    db.commit()
    db.refresh(t)
    return _envelope(_out(t))


@router.post("/deals/{deal_id}/tasks", status_code=status.HTTP_201_CREATED)
def create_task(deal_id: str, body: TaskCreate, db: Session = Depends(get_db),
                user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = _owner(db, user)
    _deal(db, deal_id, owner)
    t = DealTask(deal_id=deal_id, user_id=owner, title=body.title, due_on=body.due_on, created_at=_now())
    db.add(t)
    db.commit()
    db.refresh(t)
    return _envelope(_out(t))


@router.get("/deals/{deal_id}/tasks")
def list_tasks(deal_id: str, db: Session = Depends(get_db),
               user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = _owner(db, user)
    _deal(db, deal_id, owner)
    rows = db.exec(select(DealTask).where(DealTask.deal_id == deal_id, DealTask.user_id == owner)).all()
    rows.sort(key=lambda t: (t.status == "done", t.due_on is None, t.due_on or date.max, t.created_at))
    return _envelope({"items": [_out(t) for t in rows]})


@router.patch("/tasks/{task_id}")
def patch_task(task_id: str, body: TaskPatch, db: Session = Depends(get_db),
               user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    t = _task(db, task_id, _owner(db, user))
    sent = body.model_fields_set
    if "title" in sent:
        if body.title is None:
            raise HTTPException(status_code=422, detail="title cannot be null")
        t.title = body.title
    if "due_on" in sent:
        t.due_on = body.due_on
    return _save(db, t)


@router.post("/tasks/{task_id}/complete")
def complete_task(task_id: str, db: Session = Depends(get_db),
                  user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    t = _task(db, task_id, _owner(db, user))
    if t.status != "done":
        t.status, t.completed_at, t.snoozed_until = "done", _now(), None
        return _save(db, t)
    return _envelope(_out(t))


@router.post("/tasks/{task_id}/reopen")
def reopen_task(task_id: str, db: Session = Depends(get_db),
                user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    t = _task(db, task_id, _owner(db, user))
    if t.status != "open":
        t.status, t.completed_at = "open", None
        return _save(db, t)
    return _envelope(_out(t))


@router.post("/tasks/{task_id}/snooze")
def snooze_task(task_id: str, body: SnoozeBody, db: Session = Depends(get_db),
                user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    t = _task(db, task_id, _owner(db, user))
    if t.status == "done":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot snooze a done task")
    if body.until <= _now():
        raise HTTPException(status_code=422, detail="until must be in the future")
    t.snoozed_until = body.until
    return _save(db, t)


@router.delete("/tasks/{task_id}/snooze")
def unsnooze_task(task_id: str, db: Session = Depends(get_db),
                  user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    t = _task(db, task_id, _owner(db, user))
    t.snoozed_until = None
    return _save(db, t)


@router.delete("/tasks/{task_id}")
def delete_task(task_id: str, db: Session = Depends(get_db),
                user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    t = _task(db, task_id, _owner(db, user))
    db.delete(t)
    db.commit()
    return _envelope({"deleted": True})


@router.get("/inbox")
def inbox(today: date = Query(...), db: Session = Depends(get_db),
          user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    """Open tasks of active, owned deals grouped by derived state; a fixed number of queries (NFR-2701)."""
    groups: dict[str, list] = {"overdue": [], "due_today": [], "upcoming": [], "snoozed": []}
    owner = _deal_owner_id(db, user, create=False)
    if not owner:
        return _envelope({**groups, "leads": {"unread": 0}})
    now = _now()
    rows = db.exec(
        select(DealTask, Deal.address, Deal.deal_data)
        .join(Deal, Deal.id == DealTask.deal_id)
        .where(DealTask.user_id == owner, DealTask.status == "open", Deal.user_id == owner,
               Deal.archived == False, Deal.status != DealStatus.deleted)  # noqa: E712
        .order_by(DealTask.due_on, DealTask.created_at)
    ).all()
    for t, address, deal_data in rows:
        g = group_for(t.due_on, t.snoozed_until, today, now)
        if g is None:
            continue
        name = (((deal_data or {}).get("other_details") or {}).get("evaluation") or {}).get("name")
        groups[g].append({
            "id": t.id, "title": t.title, "due_on": t.due_on.isoformat() if t.due_on else None,
            "deal_id": t.deal_id, "deal_label": name or address or "Untitled deal",
            "snoozed_until": iso_z(t.snoozed_until),
        })
    return _envelope({**groups, "leads": {"unread": len(_unread_leads(db, owner))}})
