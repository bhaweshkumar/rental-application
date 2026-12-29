"""Rentable unit of a property (Phase 31). Status changes go through property_service only."""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import CheckConstraint, Index, text
from sqlmodel import Field, SQLModel


class Unit(SQLModel, table=True):
    __tablename__ = "units"
    __table_args__ = (
        CheckConstraint("status IN ('vacant','listed','leased','offline')", name="ck_units_status"),
        Index("ux_units_property_label", "property_id", text("lower(label)"), unique=True, sqlite_where=text("archived = 0"), postgresql_where=text("archived = false")),  # an archived unit frees its label
        Index("ix_units_user_id", "user_id"),
    )

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True, max_length=36)
    property_id: str = Field(foreign_key="properties.id", index=True, max_length=36)
    user_id: str = Field(foreign_key="users.id", max_length=36)
    label: str = Field(max_length=60)
    beds: Optional[int] = Field(default=None)
    baths: Optional[float] = Field(default=None)
    sq_ft: Optional[int] = Field(default=None)
    status: str = Field(default="vacant", max_length=16)
    target_rent: Optional[float] = Field(default=None)  # dollars per month (spec D6)
    notes: Optional[str] = Field(default=None, max_length=2000)
    archived: bool = Field(default=False)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
