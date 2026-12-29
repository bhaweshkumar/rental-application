"""Unit status rules and listing lifecycle (Phase 31, D5/D10/D11). The only place unit status changes.

Status model: vacant <-> offline by the owner; listed only by creating a listing; leased only by ending a
listing as `rented` (owner's explicit choice until Leasing exists); leased -> vacant by the owner.
"""
from datetime import date, datetime
from typing import Optional

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.models.db.deal import DealStatus
from app.models.db.listing import Listing, ListingRentChange
from app.models.db.unit import Unit
from app.models.domain.serialization import deal_from_record
from app.repositories.deal_repo import deal_repo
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


def _require_active_property(db: Session, user_id: str, property_id: str) -> None:
    prop = repo.get_property(db, user_id=user_id, property_id=property_id)
    if prop is None:
        raise NotFound(property_id)
    if prop.archived:
        raise InvalidState("property is archived")


def create_listing(db: Session, *, user_id: str, unit_id: str, asking_rent: float, available_on: date,
                   channels: list[str], description: Optional[str], today: date) -> Listing:
    unit = _unit(db, user_id, unit_id)
    _rent(asking_rent)
    if unit.archived or unit.status in ("leased", "offline"):
        raise InvalidState(f"unit is {unit.status}")
    _require_active_property(db, user_id, unit.property_id)
    if repo.active_listing(db, user_id=user_id, unit_id=unit_id) is not None:
        raise ListingConflict(unit_id)
    listing = Listing(unit_id=unit_id, user_id=user_id, asking_rent=asking_rent, available_on=available_on,
                      channels=list(channels), description=description, started_on=today)
    # Conditional write: only a unit that is still vacant and unarchived becomes listed, even if another tab raced us.
    flipped = db.exec(update(Unit).where(Unit.id == unit_id, Unit.status == "vacant", Unit.archived == False)  # noqa: E712
                      .values(status="listed", updated_at=datetime.utcnow()))
    if flipped.rowcount == 0:
        db.rollback()
        raise InvalidState("unit is no longer vacant")
    try:
        repo.add_listing(db, listing=listing, first_rent_date=today)
        db.commit()
    except IntegrityError:  # two creates raced; the partial unique index rejected the second
        db.rollback()
        raise ListingConflict(unit_id)
    db.refresh(listing)
    return listing


def _end_conditionally(db: Session, listing: Listing, reason: str, today: date) -> None:
    """End only a still-active listing (UPDATE ... WHERE status='active'); the loser of a race gets ListingNotActive."""
    listing_id, unit_id, started = listing.id, listing.unit_id, listing.started_on
    ended = db.exec(update(Listing).where(Listing.id == listing_id, Listing.status == "active")
                    .values(status="ended", ended_on=max(today, started), end_reason=reason, updated_at=datetime.utcnow()))
    if ended.rowcount == 0:
        db.rollback()
        raise ListingNotActive(listing_id)
    db.exec(update(Unit).where(Unit.id == unit_id).values(status="leased" if reason == "rented" else "vacant", updated_at=datetime.utcnow()))
    db.commit()


def end_listing(db: Session, *, user_id: str, listing_id: str, reason: str, today: date) -> Listing:
    listing = _listing(db, user_id, listing_id)
    if reason not in END_REASONS:
        raise InvalidInput(f"end reason must be one of {', '.join(END_REASONS)}")
    _unit(db, user_id, listing.unit_id)
    _end_conditionally(db, listing, reason, today)
    db.refresh(listing)
    return listing


def update_listing(db: Session, *, user_id: str, listing_id: str, asking_rent: Optional[float], fields: dict, today: date) -> Listing:
    """One transaction: the rent change, its history row and the other fields commit together or not at all."""
    listing = _listing(db, user_id, listing_id)
    if asking_rent is not None:
        _rent(asking_rent)
    # Touch the row conditionally first: an ended (or racing-to-end) listing cannot be edited.
    touched = db.exec(update(Listing).where(Listing.id == listing_id, Listing.status == "active").values(updated_at=datetime.utcnow()))
    if touched.rowcount == 0:
        db.rollback()
        raise ListingNotActive(listing_id)
    if asking_rent is not None and asking_rent != listing.asking_rent:
        listing.asking_rent = asking_rent
        db.add(ListingRentChange(listing_id=listing.id, asking_rent=asking_rent, changed_on=today))
    if fields:
        repo.update_listing(db, row=listing, commit=False, **fields)
    db.add(listing)
    db.commit()
    db.refresh(listing)
    return listing


def change_asking_rent(db: Session, *, user_id: str, listing_id: str, asking_rent: float, today: date) -> Listing:
    return update_listing(db, user_id=user_id, listing_id=listing_id, asking_rent=asking_rent, fields={}, today=today)


def set_unit_status(db: Session, *, user_id: str, unit_id: str, status: str):
    unit = _unit(db, user_id, unit_id)
    if unit.archived:
        raise InvalidState("unit is archived")
    if (unit.status, status) not in OWNER_STATUSES:
        raise InvalidState(f"cannot change a {unit.status} unit to {status} directly")
    # Conditional on the status we validated, so a listing created in another tab is not clobbered.
    moved = db.exec(update(Unit).where(Unit.id == unit_id, Unit.status == unit.status, Unit.archived == False)  # noqa: E712
                    .values(status=status, updated_at=datetime.utcnow()))
    if moved.rowcount == 0:
        db.rollback()
        raise InvalidState("unit status changed; reload and try again")
    db.commit()
    db.refresh(unit)
    return unit


MAX_CONVERTED_UNITS = 500


class DealNotClosed(Exception):
    pass


class AlreadyConverted(Exception):
    def __init__(self, property_id: str):
        super().__init__(property_id)
        self.property_id = property_id


class TooManyUnits(Exception):
    pass


def _unit_specs(profile, strategy: str) -> list[dict]:
    """Unit rows for a deal (D4, D12): multifamily expands the unit mix, everything else is one unit."""
    rows = ((profile.other_details.get("multifamily") or {}).get("units") or []) if strategy == "multifamily" else []
    if rows:
        total = sum(int(r.get("count", 1)) for r in rows)
        if total > MAX_CONVERTED_UNITS:
            raise TooManyUnits(total)
        counters: dict[str, int] = {}
        specs = []
        for r in rows:
            base = (r.get("label") or "").strip() or "Unit"
            for _ in range(int(r.get("count", 1))):
                n = counters[base.lower()] = counters.get(base.lower(), 0) + 1
                specs.append({"label": f"{base} {n}", "target_rent": r.get("monthly_rent")})
        return specs
    # The 1000 sq ft default is not a confirmed value; copy it only when the user saved it.
    sq_ft = (profile.property_details.sq_ft or None) if profile.other_details.get("sq_ft_explicit") else None  # 0 is not a size
    return [{"label": "Unit 1", "sq_ft": sq_ft}]


def convert_deal(db: Session, *, user_id: str, deal_id: str):
    """Create a property and its units from a closed deal in one transaction. The deal is never modified."""
    deal = deal_repo.get_by_id_for_user(db, deal_id=deal_id, user_id=user_id)
    if deal is None or deal.status == DealStatus.deleted:
        raise NotFound(deal_id)
    existing = repo.get_property_for_deal(db, user_id=user_id, deal_id=deal_id)
    if existing is not None:
        raise AlreadyConverted(existing.id)
    if deal.status != DealStatus.closed:
        raise DealNotClosed(deal_id)
    profile = deal_from_record(deal.deal_data or {})
    specs = _unit_specs(profile, deal.strategy)
    raw = (profile.other_details.get("evaluation") or {}).get("name")  # legacy deal_data is unvalidated
    address = (deal.address or "").strip()[:500]
    name = ((raw.strip() if isinstance(raw, str) else "") or address or "Property")[:200]
    try:
        prop = repo.create_property(db, user_id=user_id, name=name,
                                    address=address or name, deal_id=deal_id,
                                    property_type=deal.asset_type, commit=False)
        for spec in specs:
            repo.create_unit(db, user_id=user_id, property_id=prop.id, commit=False, **spec)
        db.commit()
    except IntegrityError:  # a concurrent conversion of the same deal won the unique index
        db.rollback()
        again = repo.get_property_for_deal(db, user_id=user_id, deal_id=deal_id)
        if again is None:  # some other integrity failure: do not mislabel it
            raise
        raise AlreadyConverted(again.id)
    except Exception:
        db.rollback()
        raise
    db.refresh(prop)
    return prop
