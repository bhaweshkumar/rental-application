"""Property and unit routes (Phase 31, REQ-3101/3102). Record only: no public surface. Owner-scoped via the repository."""
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from sqlmodel import Session

from app.auth.dependencies import LocalPrincipal, get_current_user
from app.database import get_db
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


class PropertyCreate(_Body):
    name: Text = Field(max_length=200)
    address: Text = Field(max_length=500)
    property_type: Optional[str] = Field(default=None, max_length=100)
    notes: Optional[str] = Field(default=None, max_length=2000)


class PropertyPatch(_Body):
    name: Optional[Text] = Field(default=None, max_length=200)
    address: Optional[Text] = Field(default=None, max_length=500)
    property_type: Optional[str] = Field(default=None, max_length=100)
    notes: Optional[str] = Field(default=None, max_length=2000)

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
    return _envelope(property_out(repo.update_property(db, row=row, archived=True)))


@router.post("/properties/{property_id}/restore")
def restore_property(property_id: str, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = owner_of(db, user)
    return _envelope(property_out(repo.update_property(db, row=_property(db, owner, property_id), archived=False)))


@router.post("/properties/{property_id}/units", status_code=status.HTTP_201_CREATED)
def create_unit(property_id: str, body: UnitCreate, db: Session = Depends(get_db), user: User | LocalPrincipal = Depends(get_current_user)) -> dict:
    owner = owner_of(db, user)
    row = _property(db, owner, property_id)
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
    if repo.active_listing(db, user_id=owner, unit_id=row.id) is not None:
        raise conflict({"code": "ACTIVE_LISTING", "unit_ids": [row.id]})
    return _envelope(unit_out(repo.update_unit(db, row=row, archived=True)))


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
