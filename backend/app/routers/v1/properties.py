"""Property and unit routes (Phase 31, REQ-3101/3102). Record only: no public surface. Owner-scoped via the repository."""
from datetime import date, datetime
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from sqlmodel import Session

from app.auth.dependencies import LocalPrincipal, get_current_user
from app.database import get_db
from app.models.db.listing import Listing
from app.models.db.property import Property
from app.models.db.unit import Unit
from app.models.db.user import User
from app.models.schemas.evaluations import Money
from app.repositories.property_repo import UnitLabelTaken, property_repo as repo
from app.routers.v1.deals import _deal_owner_id, _envelope
from app.services import property_service as svc

router = APIRouter(tags=["properties"])

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _blank_to_none(v: Optional[str]) -> Optional[str]:
    return (v.strip() or None) if isinstance(v, str) else v


class PropertyCreate(_Body):
    name: Text = Field(max_length=200)
    address: Text = Field(max_length=500)
    property_type: Optional[str] = Field(default=None, max_length=100)
    notes: Optional[str] = Field(default=None, max_length=2000)

    _t = field_validator("property_type", "notes")(_blank_to_none)


class PropertyPatch(_Body):
    name: Optional[Text] = Field(default=None, max_length=200)
    address: Optional[Text] = Field(default=None, max_length=500)
    property_type: Optional[str] = Field(default=None, max_length=100)
    notes: Optional[str] = Field(default=None, max_length=2000)

    _t = field_validator("property_type", "notes")(_blank_to_none)

    @field_validator("name", "address")
    @classmethod
    def _not_null(cls, v):
        if v is None:
            raise ValueError("must not be null")
        return v


class _UnitFields(_Body):
    beds: Optional[int] = Field(default=None, ge=0, le=100)
    baths: Optional[float] = Field(default=None, ge=0, le=100)
    sq_ft: Optional[int] = Field(default=None, gt=0, le=10_000_000)
    target_rent: Optional[Money] = None
    notes: Optional[str] = Field(default=None, max_length=2000)


class UnitCreate(_UnitFields):
    label: Text = Field(max_length=60)


class UnitPatch(_UnitFields):
    label: Optional[Text] = Field(default=None, max_length=60)

    @field_validator("label")
    @classmethod
    def _not_null(cls, v):
        if v is None:
            raise ValueError("must not be null")
        return v


class StatusBody(_Body):
    status: str


def _today() -> date:
    """Calendar date for listing start, end and rent changes (naive UTC date); tests patch this."""
    return datetime.utcnow().date()


def _iso(dt) -> Optional[str]:
    return dt.isoformat() + "Z" if dt else None


def property_out(p: Property) -> dict:
    return {"id": p.id, "deal_id": p.deal_id, "name": p.name, "address": p.address, "property_type": p.property_type,
            "notes": p.notes, "archived": p.archived, "created_at": _iso(p.created_at), "updated_at": _iso(p.updated_at)}


def unit_out(u: Unit) -> dict:
    return {"id": u.id, "property_id": u.property_id, "label": u.label, "beds": u.beds, "baths": u.baths, "sq_ft": u.sq_ft,
            "status": u.status, "target_rent": u.target_rent, "notes": u.notes, "archived": u.archived,
            "created_at": _iso(u.created_at), "updated_at": _iso(u.updated_at)}


def not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")


def conflict(detail) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def owner_of(db: Session, user: User | LocalPrincipal) -> str:
    owner = _deal_owner_id(db, user, create=False)
    if not owner:
        raise not_found()
    return owner


def _property(db: Session, owner: str, property_id: str) -> Property:
    row = repo.get_property(db, user_id=owner, property_id=property_id)
    if row is None:
        raise not_found()
    return row


def _unit(db: Session, owner: str, unit_id: str) -> Unit:
    row = repo.get_unit(db, user_id=owner, unit_id=unit_id)
    if row is None:
        raise not_found()
    return row


@router.post("/properties", status_code=status.HTTP_201_CREATED)
def create_property(body: PropertyCreate, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = _deal_owner_id(db, user)
    return _envelope(property_out(repo.create_property(db, user_id=owner, **body.model_dump())))


@router.get("/properties")
def list_properties(archived: bool = False, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100),
                    db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = _deal_owner_id(db, user, create=False)
    if not owner:
        return _envelope({"items": [], "total": 0})
    rows = repo.list_properties(db, user_id=owner, archived=archived, offset=offset, limit=limit)
    return _envelope({"items": [property_out(p) for p in rows], "total": repo.count_properties(db, user_id=owner, archived=archived)})


@router.get("/properties/{property_id}")
def get_property(property_id: str, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = owner_of(db, user)
    row = _property(db, owner, property_id)
    return _envelope(property_out(row) | {"units": [unit_out(u) for u in repo.list_units(db, user_id=owner, property_id=row.id)]})


@router.patch("/properties/{property_id}")
def patch_property(property_id: str, body: PropertyPatch, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = owner_of(db, user)
    row = _property(db, owner, property_id)
    return _envelope(property_out(repo.update_property(db, row=row, **body.model_dump(exclude_unset=True))))


@router.post("/properties/{property_id}/archive")
def archive_property(property_id: str, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = owner_of(db, user)
    row = _property(db, owner, property_id)
    blocking = repo.active_listing_unit_ids(db, user_id=owner, property_id=row.id)
    if blocking:  # D10: end the listing first
        raise conflict({"code": "ACTIVE_LISTING", "unit_ids": blocking})
    leased = repo.active_lease_unit_ids(db, user_id=owner, property_id=row.id)
    if leased:  # D8: end the lease first
        raise conflict({"code": "ACTIVE_LEASE", "unit_ids": leased})
    return _envelope(property_out(repo.update_property(db, row=row, archived=True)))


@router.post("/properties/{property_id}/restore")
def restore_property(property_id: str, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = owner_of(db, user)
    return _envelope(property_out(repo.update_property(db, row=_property(db, owner, property_id), archived=False)))


@router.post("/properties/{property_id}/units", status_code=status.HTTP_201_CREATED)
def create_unit(property_id: str, body: UnitCreate, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = owner_of(db, user)
    row = _property(db, owner, property_id)
    if row.archived:
        raise conflict({"code": "PROPERTY_ARCHIVED", "message": "Restore the property before adding units."})
    try:
        return _envelope(unit_out(repo.create_unit(db, user_id=owner, property_id=row.id, **body.model_dump())))
    except UnitLabelTaken:
        raise conflict({"code": "UNIT_LABEL_TAKEN"})


@router.patch("/units/{unit_id}")
def patch_unit(unit_id: str, body: UnitPatch, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = owner_of(db, user)
    row = _unit(db, owner, unit_id)
    try:
        return _envelope(unit_out(repo.update_unit(db, row=row, **body.model_dump(exclude_unset=True))))
    except UnitLabelTaken:
        raise conflict({"code": "UNIT_LABEL_TAKEN"})


@router.post("/units/{unit_id}/archive")
def archive_unit(unit_id: str, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = owner_of(db, user)
    row = _unit(db, owner, unit_id)
    if repo.has_active_lease(db, user_id=owner, unit_id=row.id):  # D8
        raise conflict({"code": "ACTIVE_LEASE", "unit_ids": [row.id]})
    if repo.active_listing(db, user_id=owner, unit_id=row.id) is not None:
        raise conflict({"code": "ACTIVE_LISTING", "unit_ids": [row.id]})
    if not repo.archive_unit_unless_listed(db, unit_id=row.id):
        if repo.has_active_lease(db, user_id=owner, unit_id=row.id):  # lost a race with create-lease
            raise conflict({"code": "ACTIVE_LEASE", "unit_ids": [row.id]})
        raise conflict({"code": "ACTIVE_LISTING", "unit_ids": [row.id]})
    db.refresh(row)
    return _envelope(unit_out(row))


@router.post("/units/{unit_id}/status")
def set_status(unit_id: str, body: StatusBody, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = owner_of(db, user)
    if body.status not in ("vacant", "listed", "leased", "offline"):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Unknown status")
    try:
        return _envelope(unit_out(svc.set_unit_status(db, user_id=owner, unit_id=unit_id, status=body.status)))
    except svc.NotFound:
        raise not_found()
    except svc.InvalidState as exc:
        raise conflict({"code": "INVALID_STATE", "message": str(exc)})


# ── listings (REQ-3104, REQ-3105) ───────────────────────────────────────────

def _channels(v: list[str]) -> list[str]:
    seen: dict[str, str] = {}
    for raw in v:
        c = raw.strip()
        if len(c) > 60:
            raise ValueError("channel names are at most 60 characters")
        if c:
            seen.setdefault(c.lower(), c)
    return list(seen.values())


class ListingCreate(_Body):
    asking_rent: float = Field(gt=0, le=1e12, allow_inf_nan=False)
    available_on: date
    channels: list[str] = Field(default_factory=list, max_length=20)
    description: Optional[str] = Field(default=None, max_length=4000)

    _ch = field_validator("channels")(_channels)


class ListingPatch(_Body):
    asking_rent: Optional[float] = Field(default=None, gt=0, le=1e12, allow_inf_nan=False)
    available_on: Optional[date] = None
    channels: Optional[list[str]] = Field(default=None, max_length=20)
    description: Optional[str] = Field(default=None, max_length=4000)

    @field_validator("channels")
    @classmethod
    def _ch(cls, v):
        return None if v is None else _channels(v)

    @field_validator("asking_rent", "available_on")
    @classmethod
    def _not_null(cls, v):
        if v is None:
            raise ValueError("must not be null")
        return v


class EndBody(_Body):
    reason: str


def listing_out(db: Session, row: Listing, today: date, changes: Optional[dict] = None) -> dict:
    changes = changes if changes is not None else repo.rent_changes_for(db, listing_ids=[row.id])
    return {
        "id": row.id, "unit_id": row.unit_id, "asking_rent": row.asking_rent, "available_on": row.available_on.isoformat(),
        "channels": row.channels, "description": row.description, "status": row.status,
        "started_on": row.started_on.isoformat(), "ended_on": row.ended_on.isoformat() if row.ended_on else None,
        "end_reason": row.end_reason, "days_on_market": svc.days_on_market(row.started_on, row.ended_on, today),
        "rent_changes": [{"asking_rent": c.asking_rent, "changed_on": c.changed_on.isoformat()} for c in changes.get(row.id, [])],
    }


def _service_errors(exc: Exception) -> HTTPException:
    if isinstance(exc, svc.NotFound):
        return not_found()
    if isinstance(exc, svc.InvalidInput):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    if isinstance(exc, svc.ListingConflict):
        return conflict({"code": "ACTIVE_LISTING_EXISTS"})
    if isinstance(exc, svc.ListingNotActive):
        return conflict({"code": "LISTING_NOT_ACTIVE"})
    return conflict({"code": "INVALID_STATE", "message": str(exc)})


@router.post("/units/{unit_id}/listings", status_code=status.HTTP_201_CREATED)
def create_listing(unit_id: str, body: ListingCreate, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = owner_of(db, user)
    today = _today()
    try:
        row = svc.create_listing(db, user_id=owner, unit_id=unit_id, today=today, **body.model_dump())
    except (svc.NotFound, svc.InvalidInput, svc.ListingConflict, svc.InvalidState) as exc:
        raise _service_errors(exc)
    return _envelope(listing_out(db, row, today))


@router.get("/units/{unit_id}/listings")
def list_listings(unit_id: str, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = owner_of(db, user)
    _unit(db, owner, unit_id)
    today = _today()
    rows = repo.list_listings(db, user_id=owner, unit_id=unit_id)
    changes = repo.rent_changes_for(db, listing_ids=[r.id for r in rows])  # one query, not one per listing
    return _envelope({"items": [listing_out(db, r, today, changes) for r in rows]})


@router.patch("/listings/{listing_id}")
def patch_listing(listing_id: str, body: ListingPatch, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = owner_of(db, user)
    today = _today()
    fields = body.model_dump(exclude_unset=True)
    rent = fields.pop("asking_rent", None)
    try:
        row = svc.update_listing(db, user_id=owner, listing_id=listing_id, asking_rent=rent, fields=fields, today=today)
    except (svc.NotFound, svc.InvalidInput, svc.ListingNotActive) as exc:
        raise _service_errors(exc)
    return _envelope(listing_out(db, row, today))


@router.post("/listings/{listing_id}/end")
def end_listing(listing_id: str, body: EndBody, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = owner_of(db, user)
    today = _today()
    try:
        row = svc.end_listing(db, user_id=owner, listing_id=listing_id, reason=body.reason, today=today)
    except (svc.NotFound, svc.InvalidInput, svc.ListingNotActive) as exc:
        raise _service_errors(exc)
    return _envelope(listing_out(db, row, today))


@router.post("/evaluations/{deal_id}/convert-to-property", status_code=status.HTTP_201_CREATED)
def convert_to_property(deal_id: str, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = owner_of(db, user)
    try:
        prop = svc.convert_deal(db, user_id=owner, deal_id=deal_id)
    except svc.NotFound:
        raise not_found()
    except svc.AlreadyConverted as exc:
        raise conflict({"code": "ALREADY_CONVERTED", "property_id": exc.property_id})
    except svc.DealNotClosed:
        raise conflict({"code": "DEAL_NOT_CLOSED", "message": "Only a closed deal can be converted."})
    except svc.TooManyUnits as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                            detail={"code": "TOO_MANY_UNITS", "message": f"{exc.args[0]} units exceeds the limit of {svc.MAX_CONVERTED_UNITS}."})
    return _envelope(property_out(prop) | {"units": [unit_out(u) for u in repo.list_units(db, user_id=owner, property_id=prop.id)]})
