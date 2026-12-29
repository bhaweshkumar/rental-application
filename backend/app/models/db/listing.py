"""Listing history rows (Phase 31). One active listing per unit, enforced by a partial unique index."""
import uuid
from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy import CheckConstraint, Column, Index, JSON, text
from sqlmodel import Field, SQLModel


class Listing(SQLModel, table=True):
    __tablename__ = "listings"
    __table_args__ = (
        CheckConstraint("status IN ('active','ended')", name="ck_listings_status"),
        CheckConstraint("(status = 'ended') = (ended_on IS NOT NULL)", name="ck_listings_ended"),
        CheckConstraint("end_reason IS NULL OR end_reason IN ('rented','withdrawn','expired')", name="ck_listings_end_reason"),
        Index("ux_listings_one_active", "unit_id", unique=True, sqlite_where=text("status = 'active'"), postgresql_where=text("status = 'active'")),
        Index("ix_listings_user_id", "user_id"),
    )

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True, max_length=36)
    unit_id: str = Field(foreign_key="units.id", index=True, max_length=36)
    user_id: str = Field(foreign_key="users.id", max_length=36)
    asking_rent: float = Field()  # dollars per month (spec D6)
    available_on: date = Field()
    channels: list[Any] = Field(default_factory=list, sa_column=Column(JSON, nullable=False, server_default="[]"))
    description: Optional[str] = Field(default=None, max_length=4000)
    status: str = Field(default="active", max_length=16)
    started_on: date = Field()
    ended_on: Optional[date] = Field(default=None)
    end_reason: Optional[str] = Field(default=None, max_length=16)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)


class ListingRentChange(SQLModel, table=True):
    __tablename__ = "listing_rent_changes"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True, max_length=36)
    listing_id: str = Field(foreign_key="listings.id", index=True, max_length=36)
    asking_rent: float = Field()
    changed_on: date = Field()
