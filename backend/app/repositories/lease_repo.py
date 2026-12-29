"""Owner-scoped data access for leases (Phase 32). Every read filters by user_id through `_owned`."""
from typing import Optional, Sequence

from sqlmodel import Session, select

from app.models.db.lease import Lease, LeaseRentChange
from app.repositories.property_repo import _owned


class LeaseRepository:
    def get_lease(self, db: Session, *, user_id: str, lease_id: str) -> Optional[Lease]:
        return db.exec(_owned(select(Lease).where(Lease.id == lease_id), Lease, user_id)).first()

    def active_lease(self, db: Session, *, user_id: str, unit_id: str) -> Optional[Lease]:
        return db.exec(_owned(select(Lease).where(Lease.unit_id == unit_id, Lease.status == "active"), Lease, user_id)).first()

    def list_leases(self, db: Session, *, user_id: str, unit_id: str) -> Sequence[Lease]:
        stmt = _owned(select(Lease).where(Lease.unit_id == unit_id), Lease, user_id)
        return db.exec(stmt.order_by(Lease.start_on.desc(), Lease.created_at.desc(), Lease.id)).all()

    def rent_changes_for(self, db: Session, *, lease_ids: Sequence[str]) -> dict[str, list[LeaseRentChange]]:
        """One query for any number of leases (no N+1), grouped by lease."""
        out: dict[str, list[LeaseRentChange]] = {i: [] for i in lease_ids}
        if not lease_ids:
            return out
        rows = db.exec(select(LeaseRentChange).where(LeaseRentChange.lease_id.in_(list(lease_ids)))
                       .order_by(LeaseRentChange.changed_on, LeaseRentChange.id)).all()
        for r in rows:
            out[r.lease_id].append(r)
        return out


lease_repo = LeaseRepository()
