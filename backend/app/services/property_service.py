"""Unit status rules and listing lifecycle (Phase 31, D5/D10/D11). The only place unit status changes.

Status model: vacant <-> offline by the owner; listed only by creating a listing; leased only by ending a
listing as `rented` (owner's explicit choice until Leasing exists); leased -> vacant by the owner.
"""
from datetime import date
from typing import Optional

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.models.db.listing import Listing, ListingRentChange
from app.repositories.property_repo import property_repo as repo

END_REASONS = ("rented", "withdrawn", "expired")
OWNER_STATUSES = {("vacant", "offline"), ("offline", "vacant"), ("leased", "vacant")}


class NotFound(Exception):
    pass


class InvalidInput(Exception):
    pass


class InvalidState(Exception):
    pass


class ListingConflict(Exception):
    pass


class ListingNotActive(Exception):
    pass


def days_on_market(started_on: date, ended_on: Optional[date], today: date) -> int:
    """Whole days from start to end (or today while active); never negative."""
    return max(0, ((ended_on or today) - started_on).days)


def _unit(db: Session, user_id: str, unit_id: str):
    unit = repo.get_unit(db, user_id=user_id, unit_id=unit_id)
    if unit is None:
        raise NotFound(unit_id)
    return unit


def _listing(db: Session, user_id: str, listing_id: str) -> Listing:
    row = repo.get_listing(db, user_id=user_id, listing_id=listing_id)
    if row is None:
        raise NotFound(listing_id)
    return row


def _rent(value: float) -> float:
    if not value > 0 or value > 1e12:
        raise InvalidInput("asking rent must be greater than zero")
    return value


def create_listing(db: Session, *, user_id: str, unit_id: str, asking_rent: float, available_on: date,
                   channels: list[str], description: Optional[str], today: date) -> Listing:
    unit = _unit(db, user_id, unit_id)
    _rent(asking_rent)
    if unit.archived or unit.status in ("leased", "offline"):
        raise InvalidState(f"unit is {unit.status}")
    if repo.active_listing(db, user_id=user_id, unit_id=unit_id) is not None:
        raise ListingConflict(unit_id)
    listing = Listing(unit_id=unit_id, user_id=user_id, asking_rent=asking_rent, available_on=available_on,
                      channels=list(channels), description=description, started_on=today)
    unit.status = "listed"
    db.add(unit)
    try:
        repo.add_listing(db, listing=listing, first_rent_date=today)
        db.commit()
    except IntegrityError:  # two creates raced; the partial unique index rejected the second
        db.rollback()
        raise ListingConflict(unit_id)
    db.refresh(listing)
    return listing


def end_listing(db: Session, *, user_id: str, listing_id: str, reason: str, today: date) -> Listing:
    listing = _listing(db, user_id, listing_id)
    if reason not in END_REASONS:
        raise InvalidInput(f"end reason must be one of {', '.join(END_REASONS)}")
    if listing.status != "active":
        raise ListingNotActive(listing_id)
    unit = _unit(db, user_id, listing.unit_id)
    listing.status, listing.ended_on, listing.end_reason = "ended", max(today, listing.started_on), reason
    unit.status = "leased" if reason == "rented" else "vacant"
    db.add(listing)
    db.add(unit)
    db.commit()
    db.refresh(listing)
    return listing


def change_asking_rent(db: Session, *, user_id: str, listing_id: str, asking_rent: float, today: date) -> Listing:
    listing = _listing(db, user_id, listing_id)
    _rent(asking_rent)
    if listing.status != "active":
        raise ListingNotActive(listing_id)
    listing.asking_rent = asking_rent
    db.add(ListingRentChange(listing_id=listing.id, asking_rent=asking_rent, changed_on=today))
    db.add(listing)
    db.commit()
    db.refresh(listing)
    return listing


def set_unit_status(db: Session, *, user_id: str, unit_id: str, status: str):
    unit = _unit(db, user_id, unit_id)
    if (unit.status, status) not in OWNER_STATUSES:
        raise InvalidState(f"cannot change a {unit.status} unit to {status} directly")
    return repo.set_unit_status(db, unit=unit, status=status)
