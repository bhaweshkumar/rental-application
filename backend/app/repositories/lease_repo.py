"""Owner-scoped data access for leases (Phase 32). Every read filters by user_id through `_owned`."""
from datetime import date, timedelta
from typing import Optional, Sequence

from sqlalchemy import case, func
from sqlmodel import Session, select

from app.models.db.lease import Lease, LeaseRentChange
from app.models.db.property import Property
from app.models.db.unit import Unit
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

    def hub_page(self, db: Session, *, user_id: str, today: date, status: str, expiring_within: Optional[int],
                 q: Optional[str], limit: int, offset: int):
        """One joined page query plus one count: ([(Lease, Unit, Property)], total). Order per spec D4."""
        base = _owned(select(Lease, Unit, Property).join(Unit, Unit.id == Lease.unit_id).join(Property, Property.id == Unit.property_id),
                      Lease, user_id)
        if status != "all":
            base = base.where(Lease.status == status)
        if expiring_within is not None:
            base = base.where(Lease.status == "active", Lease.month_to_month == False,  # noqa: E712
                              Lease.end_on >= today, Lease.end_on <= today + timedelta(days=expiring_within))
        if q:
            like = f"%{q.lower()}%"
            base = base.where(func.lower(Lease.tenant_name).like(like) | func.lower(Property.name).like(like))
        total = db.exec(select(func.count()).select_from(base.order_by(None).subquery())).one()
        # active first (month-to-month last), then ended by ended_on desc; "all" lists active before ended
        order = (case((Lease.status == "active", 0), else_=1), case((Lease.status == "active", Lease.month_to_month), else_=False),
                 case((Lease.status == "active", Lease.end_on)), case((Lease.status == "ended", Lease.ended_on)).desc(),
                 case((Lease.status == "active", Lease.tenant_name)), Lease.id)
        return db.exec(base.order_by(*order).limit(limit).offset(offset)).all(), total

    def summary(self, db: Session, *, user_id: str, today: date) -> dict:
        def n(cond):
            return func.coalesce(func.sum(case((cond, 1), else_=0)), 0)

        fixed = (Lease.month_to_month == False) & (Lease.end_on != None)  # noqa: E711,E712

        def window(days):
            return n(fixed & (Lease.end_on >= today) & (Lease.end_on <= today + timedelta(days=days)))

        a = db.exec(_owned(select(func.count(), n(Lease.month_to_month == True), window(30), window(60), window(90),  # noqa: E712
                                  n(fixed & (Lease.end_on < today)), func.coalesce(func.sum(Lease.monthly_rent), 0),
                                  func.coalesce(func.sum(Lease.security_deposit), 0)).where(Lease.status == "active"), Lease, user_id)).one()
        vacant = db.exec(_owned(select(func.count()).select_from(Unit).join(Property, Property.id == Unit.property_id)
                                .where(Unit.status == "vacant", Unit.archived == False, Property.archived == False), Unit, user_id)).one()  # noqa: E712
        return {"active": a[0], "month_to_month": int(a[1]), "expiring_30": int(a[2]), "expiring_60": int(a[3]), "expiring_90": int(a[4]),
                "expired_active": int(a[5]), "vacant_units": vacant, "monthly_rent_total": round(float(a[6]), 2),
                "deposits_held_total": round(float(a[7]), 2)}


lease_repo = LeaseRepository()
