"""Lease history rows (Phase 32). One active lease per unit, enforced by a partial unique index."""
import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import CheckConstraint, Index, text
from sqlmodel import Field, SQLModel


class Lease(SQLModel, table=True):
    __tablename__ = "leases"
    __table_args__ = (
        CheckConstraint("status IN ('active','ended')", name="ck_leases_status"),
        CheckConstraint("(status = 'ended') = (ended_on IS NOT NULL)", name="ck_leases_ended"),
        CheckConstraint("end_reason IS NULL OR end_reason IN ('completed','terminated')", name="ck_leases_end_reason"),
        Index("ux_leases_one_active", "unit_id", unique=True, sqlite_where=text("status = 'active'"), postgresql_where=text("status = 'active'")),
        Index("ix_leases_user_id", "user_id"),
    )

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True, max_length=36)
    unit_id: str = Field(foreign_key="units.id", index=True, max_length=36)
    user_id: str = Field(foreign_key="users.id", max_length=36)
    tenant_name: str = Field(max_length=200)
    tenant_email: Optional[str] = Field(default=None, max_length=254)
    tenant_phone: Optional[str] = Field(default=None, max_length=40)
    start_on: date = Field()
    end_on: Optional[date] = Field(default=None)
    month_to_month: bool = Field(default=False)
    monthly_rent: float = Field()  # dollars per month
    security_deposit: float = Field(default=0)  # one-time dollars
    status: str = Field(default="active", max_length=16)
    ended_on: Optional[date] = Field(default=None)
    end_reason: Optional[str] = Field(default=None, max_length=16)
    notes: Optional[str] = Field(default=None, max_length=2000)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)


class LeaseRentChange(SQLModel, table=True):
    __tablename__ = "lease_rent_changes"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True, max_length=36)
    lease_id: str = Field(foreign_key="leases.id", index=True, max_length=36)
    old_rent: float = Field()
    new_rent: float = Field()
    changed_on: date = Field()
