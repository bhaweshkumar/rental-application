"""Lease lifecycle (Phase 32, D3/D4/D6/D7). Creating or ending a lease is the only way a unit becomes leased or frees up."""
from datetime import date, datetime
from typing import Optional

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.models.db.lease import Lease, LeaseRentChange
from app.models.db.listing import Listing
from app.models.db.unit import Unit
from app.repositories.lease_repo import lease_repo
from app.repositories.property_repo import property_repo as repo
from app.services.property_service import InvalidInput, NotFound, _require_active_property, _unit

END_REASONS = ("completed", "terminated")


class UnitNotAvailable(Exception):
    pass


class PropertyArchived(Exception):
    pass


class LeaseActive(Exception):
    pass


class LeaseNotActive(Exception):
    pass


def days_remaining(month_to_month: bool, end_on: Optional[date], today: date) -> Optional[int]:
    """Null for month-to-month; never negative (0 after expiry). Expiry never ends a lease."""
    return None if month_to_month or end_on is None else max(0, (end_on - today).days)


def validate_term(start_on: date, end_on: Optional[date], month_to_month: bool) -> None:
    if month_to_month:
        if end_on is not None:
            raise InvalidInput("month-to-month leases have no end date")
    elif end_on is None or end_on <= start_on:
        raise InvalidInput("end date is required and must be after the start date")


def _lease(db: Session, user_id: str, lease_id: str) -> Lease:
    row = lease_repo.get_lease(db, user_id=user_id, lease_id=lease_id)
    if row is None:
        raise NotFound(lease_id)
    return row


def create_lease(db: Session, *, user_id: str, unit_id: str, fields: dict, today: date) -> Lease:
    """One transaction: end an active listing as rented, mark the unit leased, insert the lease."""
    unit = _unit(db, user_id, unit_id)
    validate_term(fields["start_on"], fields["end_on"], fields["month_to_month"])
    try:
        _require_active_property(db, user_id, unit.property_id)
    except NotFound:
        raise
    except Exception:
        raise PropertyArchived(unit.property_id)
    if lease_repo.active_lease(db, user_id=user_id, unit_id=unit_id) is not None:
        raise LeaseActive(unit_id)
    if unit.archived or unit.status not in ("vacant", "listed"):
        raise UnitNotAvailable(unit.status)
    now = datetime.utcnow()
    # Conditional write: only a unit still vacant/listed and unarchived becomes leased, even under a race.
    flipped = db.exec(update(Unit).where(Unit.id == unit_id, Unit.status.in_(("vacant", "listed")), Unit.archived == False)  # noqa: E712
                      .values(status="leased", updated_at=now))
    if flipped.rowcount == 0:
        db.rollback()
        if lease_repo.active_lease(db, user_id=user_id, unit_id=unit_id) is not None:
            raise LeaseActive(unit_id)  # the racing winner left an active lease: report the real cause
        raise UnitNotAvailable("unit is no longer available")
    listing = repo.active_listing(db, user_id=user_id, unit_id=unit_id)
    if listing is not None:
        db.exec(update(Listing).where(Listing.id == listing.id, Listing.status == "active")
                .values(status="ended", ended_on=max(today, listing.started_on), end_reason="rented", updated_at=now))
    lease = Lease(unit_id=unit_id, user_id=user_id, **fields)
    try:
        db.add(lease)
        db.commit()
    except IntegrityError:  # the partial unique index rejected a racing second create
        db.rollback()
        if lease_repo.active_lease(db, user_id=user_id, unit_id=unit_id) is None:
            raise  # some other integrity failure: do not mislabel it
        raise LeaseActive(unit_id)
    db.refresh(lease)
    return lease


def update_lease(db: Session, *, user_id: str, lease_id: str, fields: dict, today: date) -> Lease:
    """One transaction: the rent change, its history row and the other fields commit together or not at all."""
    lease = _lease(db, user_id, lease_id)
    start = fields.get("start_on", lease.start_on)
    m2m = fields.get("month_to_month", lease.month_to_month)
    end = fields["end_on"] if "end_on" in fields else (None if m2m else lease.end_on)
    validate_term(start, end, m2m)
    fields = fields | {"end_on": end, "month_to_month": m2m}
    # Touch conditionally first: an ended (or racing-to-end) lease cannot be edited.
    touched = db.exec(update(Lease).where(Lease.id == lease_id, Lease.status == "active").values(updated_at=datetime.utcnow()))
    if touched.rowcount == 0:
        db.rollback()
        raise LeaseNotActive(lease_id)
    rent = fields.pop("monthly_rent", None)
    if rent is not None and rent != lease.monthly_rent:
        db.add(LeaseRentChange(lease_id=lease.id, old_rent=lease.monthly_rent, new_rent=rent, changed_on=today))
        lease.monthly_rent = rent
    for k, v in fields.items():
        setattr(lease, k, v)
    db.add(lease)
    db.commit()
    db.refresh(lease)
    return lease


def end_lease(db: Session, *, user_id: str, lease_id: str, reason: str, today: date) -> Lease:
    lease = _lease(db, user_id, lease_id)
    if reason not in END_REASONS:
        raise InvalidInput(f"end reason must be one of {', '.join(END_REASONS)}")
    unit_id, start = lease.unit_id, lease.start_on
    now = datetime.utcnow()
    ended = db.exec(update(Lease).where(Lease.id == lease_id, Lease.status == "active")
                    .values(status="ended", ended_on=max(today, start), end_reason=reason, updated_at=now))
    if ended.rowcount == 0:
        db.rollback()
        raise LeaseNotActive(lease_id)
    db.exec(update(Unit).where(Unit.id == unit_id).values(status="vacant", updated_at=now))
    db.commit()
    db.refresh(lease)
    return lease
