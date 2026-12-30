"""Lease routes (Phase 32, REQ-3201 to 3204). Record only, not a legal lease. Owner-scoped via the repository."""
from datetime import date, datetime
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from fastapi.exceptions import RequestValidationError
from pydantic import AfterValidator, BaseModel, ValidationError, ConfigDict, Field, StringConstraints, field_validator, model_validator
from sqlmodel import Session

from app.auth.dependencies import LocalPrincipal, get_current_user
from app.database import get_db
from app.models.db.lease import Lease
from app.models.db.user import User
from app.repositories.lease_repo import lease_repo as repo
from app.routers.v1.deals import _deal_owner_id, _envelope
from app.routers.v1.properties import _unit, conflict, not_found, owner_of
from app.services import lease_service as svc
from app.services.property_service import InvalidInput, NotFound

router = APIRouter(tags=["leases"])

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Rent = Annotated[float, Field(gt=0, le=1e12, allow_inf_nan=False)]
Deposit = Annotated[float, Field(ge=0, le=1e12, allow_inf_nan=False)]


def _window(v: Optional[int]) -> Optional[int]:
    if v not in (None, 30, 60, 90):
        raise ValueError("expiring_within must be 30, 60, or 90")
    return v


Window = Annotated[int, AfterValidator(_window)]


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _blank_to_none(v: Optional[str]) -> Optional[str]:
    return (v.strip() or None) if isinstance(v, str) else v


class LeaseCreate(_Body):
    tenant_name: Text
    tenant_email: Optional[str] = Field(default=None, max_length=254)
    tenant_phone: Optional[str] = Field(default=None, max_length=40)
    start_on: date
    end_on: Optional[date] = None
    month_to_month: bool = False
    monthly_rent: Rent
    security_deposit: Deposit = 0
    notes: Optional[str] = Field(default=None, max_length=2000)

    _t = field_validator("tenant_email", "tenant_phone", "notes", mode="before")(_blank_to_none)

    @model_validator(mode="after")
    def _term(self):
        try:
            svc.validate_term(self.start_on, self.end_on, self.month_to_month)
        except InvalidInput as exc:
            raise ValueError(str(exc))
        return self


class LeasePatch(_Body):
    tenant_name: Optional[Text] = None
    tenant_email: Optional[str] = Field(default=None, max_length=254)
    tenant_phone: Optional[str] = Field(default=None, max_length=40)
    start_on: Optional[date] = None
    end_on: Optional[date] = None
    month_to_month: Optional[bool] = None
    monthly_rent: Optional[Rent] = None
    security_deposit: Optional[Deposit] = None
    notes: Optional[str] = Field(default=None, max_length=2000)

    _t = field_validator("tenant_email", "tenant_phone", "notes", mode="before")(_blank_to_none)

    @model_validator(mode="after")
    def _not_null(self):
        for k in ("tenant_name", "start_on", "month_to_month", "monthly_rent", "security_deposit"):
            if k in self.model_fields_set and getattr(self, k) is None:
                raise ValueError(f"{k} must not be null")
        return self


class EndBody(_Body):
    reason: str


def _today() -> date:
    """Calendar date for rent changes and end (naive UTC date); tests patch this."""
    return datetime.utcnow().date()


def lease_out(row: Lease, today: date, changes: dict) -> dict:
    return {
        "id": row.id, "unit_id": row.unit_id, "tenant_name": row.tenant_name, "tenant_email": row.tenant_email,
        "tenant_phone": row.tenant_phone, "start_on": row.start_on.isoformat(),
        "end_on": row.end_on.isoformat() if row.end_on else None, "month_to_month": row.month_to_month,
        "monthly_rent": row.monthly_rent, "security_deposit": row.security_deposit, "status": row.status,
        "ended_on": row.ended_on.isoformat() if row.ended_on else None, "end_reason": row.end_reason, "notes": row.notes,
        "days_remaining": svc.days_remaining(row.month_to_month, row.end_on, today),
        "rent_changes": [{"old_rent": c.old_rent, "new_rent": c.new_rent, "changed_on": c.changed_on.isoformat()} for c in changes.get(row.id, [])],
        "created_at": row.created_at.isoformat() + "Z",
    }


def _one(db: Session, row: Lease, today: date) -> dict:
    return lease_out(row, today, repo.rent_changes_for(db, lease_ids=[row.id]))


def _errors(exc: Exception) -> HTTPException:
    if isinstance(exc, NotFound):
        return not_found()
    if isinstance(exc, InvalidInput):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    codes = {svc.UnitNotAvailable: "UNIT_NOT_AVAILABLE", svc.LeaseActive: "LEASE_ACTIVE",
             svc.PropertyArchived: "PROPERTY_ARCHIVED", svc.LeaseNotActive: "LEASE_NOT_ACTIVE"}
    return conflict({"code": codes[type(exc)]})


_HANDLED = (NotFound, InvalidInput, svc.UnitNotAvailable, svc.LeaseActive, svc.PropertyArchived, svc.LeaseNotActive)


@router.post("/units/{unit_id}/leases", status_code=status.HTTP_201_CREATED)
def create_lease(unit_id: str, body: LeaseCreate, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = owner_of(db, user)
    today = _today()
    try:
        row = svc.create_lease(db, user_id=owner, unit_id=unit_id, fields=body.model_dump(), today=today)
    except _HANDLED as exc:
        raise _errors(exc)
    return _envelope(_one(db, row, today))


@router.get("/units/{unit_id}/leases")
def list_leases(unit_id: str, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = owner_of(db, user)
    _unit(db, owner, unit_id)
    today = _today()
    rows = repo.list_leases(db, user_id=owner, unit_id=unit_id)
    changes = repo.rent_changes_for(db, lease_ids=[r.id for r in rows])  # one query, not one per lease
    return _envelope({"items": [lease_out(r, today, changes) for r in rows]})


@router.get("/leases")
def hub_list(status: Literal["active", "ended", "all"] = "active", expiring_within: Optional[Window] = None,
             q: Optional[str] = Query(default=None, max_length=100), limit: int = Query(default=50, ge=1, le=100),
             offset: int = Query(default=0, ge=0), db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = _deal_owner_id(db, user, create=False)
    if not owner:  # fresh install: no local user row yet, show the empty state rather than 404
        return _envelope({"items": [], "total": 0, "limit": limit, "offset": offset})
    today = _today()
    q = (q or "").strip()
    rows, total = repo.hub_page(db, user_id=owner, today=today, status=status, expiring_within=expiring_within, q=q or None,
                                limit=limit, offset=offset)
    changes = repo.rent_changes_for(db, lease_ids=[r[0].id for r in rows])
    items = [lease_out(le, today, changes) | {"unit": {"id": u.id, "name": u.label},
             "property": {"id": p.id, "name": p.name, "address": p.address, "archived": p.archived}} for le, u, p in rows]
    return _envelope({"items": items, "total": total, "limit": limit, "offset": offset})


# Declared before any /leases/{lease_id} route so "summary" is not captured as an id.
@router.get("/leases/summary")
def hub_summary(db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = _deal_owner_id(db, user, create=False)
    if not owner:
        return _envelope({k: 0 for k in ("active", "month_to_month", "expiring_30", "expiring_60", "expiring_90", "expired_active",
                                         "vacant_units", "monthly_rent_total", "deposits_held_total")})
    return _envelope(repo.summary(db, user_id=owner, today=_today()))


@router.patch("/leases/{lease_id}")
def patch_lease(lease_id: str, raw: dict = Body(...), db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = owner_of(db, user)
    today = _today()
    current = repo.get_lease(db, user_id=owner, lease_id=lease_id)
    if current is not None and current.status != "active":
        raise _errors(svc.LeaseNotActive(lease_id))  # an ended lease is 409 whatever the body says
    try:
        body = LeasePatch.model_validate(raw)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors(include_context=False))
    try:
        row = svc.update_lease(db, user_id=owner, lease_id=lease_id, fields=body.model_dump(exclude_unset=True), today=today)
    except _HANDLED as exc:
        raise _errors(exc)
    return _envelope(_one(db, row, today))


@router.post("/leases/{lease_id}/end")
def end_lease(lease_id: str, body: EndBody, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = owner_of(db, user)
    today = _today()
    try:
        row = svc.end_lease(db, user_id=owner, lease_id=lease_id, reason=body.reason, today=today)
    except _HANDLED as exc:
        raise _errors(exc)
    return _envelope(_one(db, row, today))
