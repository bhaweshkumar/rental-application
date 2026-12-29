"""Managed property (Phase 31). Owner-scoped by user_id; one property per originating deal (D3)."""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Index, text
from sqlmodel import Field, SQLModel


class Property(SQLModel, table=True):
    __tablename__ = "properties"
    __table_args__ = (
        Index("ux_properties_deal_id", "deal_id", unique=True, sqlite_where=text("deal_id IS NOT NULL"), postgresql_where=text("deal_id IS NOT NULL")),
        Index("ix_properties_user_archived", "user_id", "archived"),
    )

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True, max_length=36)
    user_id: str = Field(foreign_key="users.id", max_length=36)
    # No ON DELETE action: deals are only soft-deleted.
    deal_id: Optional[str] = Field(default=None, foreign_key="deals.id", max_length=36)
    name: str = Field(max_length=200)
    address: str = Field(max_length=500)
    property_type: Optional[str] = Field(default=None, max_length=100)
    notes: Optional[str] = Field(default=None, max_length=2000)
    archived: bool = Field(default=False)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
