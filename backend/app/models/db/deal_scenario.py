"""Named what-if override sets for a deal (Phase 28). Results are computed on read, never stored."""
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Column, DateTime, Index, JSON, String, func, text
from sqlmodel import Field, SQLModel


class DealScenario(SQLModel, table=True):
    __tablename__ = "deal_scenarios"
    __table_args__ = (
        Index("ux_deal_scenarios_deal_name", "deal_id", text("lower(name)"), unique=True),
    )

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    # No ON DELETE action: deals are only soft-deleted and SQLite does not enforce it here (spec D16).
    deal_id: str = Field(foreign_key="deals.id", index=True)
    user_id: str = Field(foreign_key="users.id", index=True)
    name: str = Field(sa_column=Column(String(60), nullable=False))
    overrides: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False, server_default="{}"))
    created_at: datetime = Field(sa_column=Column(DateTime, nullable=False, server_default=func.now()), default_factory=datetime.utcnow)
    updated_at: datetime = Field(sa_column=Column(DateTime, nullable=False, server_default=func.now()), default_factory=datetime.utcnow)
