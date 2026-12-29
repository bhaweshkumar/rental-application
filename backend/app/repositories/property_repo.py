"""Owner-scoped data access for properties, units and listings (Phase 31).

Every read filters by user_id. NFR-3102: when owners or organizations arrive, the owner filter is
added here, in `_owned`, and nowhere else.
"""
from datetime import datetime
from typing import Optional, Sequence

from sqlalchemy import exists, func, update
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.models.db.lease import Lease
from app.models.db.listing import Listing, ListingRentChange
from app.models.db.property import Property
from app.models.db.unit import Unit


class UnitLabelTaken(Exception):
    pass


def _owned(stmt, model, user_id: str):
    return stmt.where(model.user_id == user_id)


def _save(db: Session, row):
    row.updated_at = datetime.utcnow()
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


class PropertyRepository:
    # properties
    def create_property(self, db: Session, *, user_id: str, name: str, address: str, deal_id: Optional[str] = None,
                        property_type: Optional[str] = None, notes: Optional[str] = None, commit: bool = True) -> Property:
        row = Property(user_id=user_id, name=name, address=address, deal_id=deal_id, property_type=property_type, notes=notes)
        db.add(row)
        if commit:
            db.commit()
            db.refresh(row)
        else:
            db.flush()  # assigns nothing new (ids are client-side) but surfaces the deal_id unique index now
        return row

    def get_property(self, db: Session, *, user_id: str, property_id: str) -> Optional[Property]:
        return db.exec(_owned(select(Property).where(Property.id == property_id), Property, user_id)).first()

    def get_property_for_deal(self, db: Session, *, user_id: str, deal_id: str) -> Optional[Property]:
        return db.exec(_owned(select(Property).where(Property.deal_id == deal_id), Property, user_id)).first()

    def list_properties(self, db: Session, *, user_id: str, archived: bool = False, offset: int = 0, limit: int = 50) -> Sequence[Property]:
        stmt = _owned(select(Property).where(Property.archived == archived), Property, user_id)
        return db.exec(stmt.order_by(Property.created_at.desc(), Property.id).offset(offset).limit(limit)).all()

    def update_property(self, db: Session, *, row: Property, **fields) -> Property:
        for k, v in fields.items():
            setattr(row, k, v)
        return _save(db, row)

    # units
    def create_unit(self, db: Session, *, user_id: str, property_id: str, label: str, commit: bool = True, **fields) -> Unit:
        """commit=False only adds the row (caller owns the transaction, as in deal conversion)."""
        row = Unit(user_id=user_id, property_id=property_id, label=label, **fields)
        db.add(row)
        if not commit:
            return row
        try:
            db.commit()
        except IntegrityError:  # ux_units_property_label won
            db.rollback()
            raise UnitLabelTaken(label)
        db.refresh(row)
        return row

    def get_unit(self, db: Session, *, user_id: str, unit_id: str) -> Optional[Unit]:
        return db.exec(_owned(select(Unit).where(Unit.id == unit_id), Unit, user_id)).first()

    def list_units(self, db: Session, *, user_id: str, property_id: str, include_archived: bool = False) -> Sequence[Unit]:
        stmt = _owned(select(Unit).where(Unit.property_id == property_id), Unit, user_id)
        if not include_archived:
            stmt = stmt.where(Unit.archived == False)  # noqa: E712
        return db.exec(stmt.order_by(Unit.created_at, Unit.id)).all()

    def update_unit(self, db: Session, *, row: Unit, **fields) -> Unit:
        for k, v in fields.items():
            setattr(row, k, v)
        try:
            return _save(db, row)
        except IntegrityError:
            db.rollback()
            raise UnitLabelTaken(row.label)

    def set_unit_status(self, db: Session, *, unit: Unit, status: str) -> Unit:
        """Raw write. Transition rules live in property_service."""
        unit.status = status
        return _save(db, unit)

    def active_listing_unit_ids(self, db: Session, *, user_id: str, property_id: str) -> list[str]:
        stmt = select(Listing.unit_id).join(Unit, Unit.id == Listing.unit_id).where(
            Unit.property_id == property_id, Listing.user_id == user_id, Listing.status == "active")
        return list(db.exec(stmt).all())

    # listings
    def get_listing(self, db: Session, *, user_id: str, listing_id: str) -> Optional[Listing]:
        return db.exec(_owned(select(Listing).where(Listing.id == listing_id), Listing, user_id)).first()

    def active_listing(self, db: Session, *, user_id: str, unit_id: str) -> Optional[Listing]:
        return db.exec(_owned(select(Listing).where(Listing.unit_id == unit_id, Listing.status == "active"), Listing, user_id)).first()

    def list_listings(self, db: Session, *, user_id: str, unit_id: str) -> Sequence[Listing]:
        stmt = _owned(select(Listing).where(Listing.unit_id == unit_id), Listing, user_id)
        return db.exec(stmt.order_by(Listing.started_on.desc(), Listing.created_at.desc())).all()

    def add_listing(self, db: Session, *, listing: Listing, first_rent_date) -> Listing:
        """Insert the listing and its opening rent row atomically; the partial unique index rejects a second active one."""
        db.add(listing)
        db.flush()
        db.add(ListingRentChange(listing_id=listing.id, asking_rent=listing.asking_rent, changed_on=first_rent_date))
        return listing

    def update_listing(self, db: Session, *, row: Listing, commit: bool = True, **fields) -> Listing:
        for k, v in fields.items():
            setattr(row, k, v)
        if not commit:
            row.updated_at = datetime.utcnow()
            db.add(row)
            return row
        return _save(db, row)

    def rent_changes_for(self, db: Session, *, listing_ids: Sequence[str]) -> dict[str, list[ListingRentChange]]:
        """One query for any number of listings (no N+1), grouped by listing."""
        out: dict[str, list[ListingRentChange]] = {i: [] for i in listing_ids}
        if not listing_ids:
            return out
        rows = db.exec(select(ListingRentChange).where(ListingRentChange.listing_id.in_(list(listing_ids)))
                       .order_by(ListingRentChange.changed_on, ListingRentChange.id)).all()
        for r in rows:
            out[r.listing_id].append(r)
        return out

    def active_lease_unit_ids(self, db: Session, *, user_id: str, property_id: str) -> list[str]:
        stmt = select(Lease.unit_id).join(Unit, Unit.id == Lease.unit_id).where(
            Unit.property_id == property_id, Lease.user_id == user_id, Lease.status == "active")
        return list(db.exec(stmt).all())

    def has_active_lease(self, db: Session, *, user_id: str, unit_id: str) -> bool:
        return db.exec(_owned(select(Lease.id).where(Lease.unit_id == unit_id, Lease.status == "active"), Lease, user_id)).first() is not None

    def archive_unit_unless_listed(self, db: Session, *, unit_id: str) -> bool:
        """Conditional archive: a unit with an active listing (status 'listed') or active lease is never archived, even under a race."""
        res = db.exec(update(Unit).where(Unit.id == unit_id, Unit.status != "listed",
                                                  ~exists().where(Lease.unit_id == Unit.id, Lease.status == "active")).values(archived=True, updated_at=datetime.utcnow()))
        db.commit()
        return res.rowcount == 1

    def rent_changes(self, db: Session, *, listing_id: str) -> Sequence[ListingRentChange]:
        return db.exec(select(ListingRentChange).where(ListingRentChange.listing_id == listing_id)
                       .order_by(ListingRentChange.changed_on, ListingRentChange.id)).all()

    def count_properties(self, db: Session, *, user_id: str, archived: bool = False) -> int:
        return db.exec(_owned(select(func.count()).select_from(Property).where(Property.archived == archived), Property, user_id)).one()


property_repo = PropertyRepository()
