"""Per-deal follow-up task (Phase 26). Instants are naive UTC (D14); due_on is a calendar date (D2)."""
import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import CheckConstraint, Index
from sqlmodel import Field, SQLModel


class DealTask(SQLModel, table=True):
    __tablename__ = "deal_tasks"
    __table_args__ = (
        CheckConstraint("status IN ('open','done')", name="ck_deal_tasks_status"),
        CheckConstraint("(status = 'done') = (completed_at IS NOT NULL)", name="ck_deal_tasks_completed"),
        Index("ix_deal_tasks_user_status_due", "user_id", "status", "due_on"),
    )

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True, max_length=36)
    deal_id: str = Field(foreign_key="deals.id", index=True, max_length=36)
    user_id: str = Field(foreign_key="users.id", max_length=36)
    title: str = Field(max_length=200)
    due_on: Optional[date] = Field(default=None)
    status: str = Field(default="open", max_length=16)
    snoozed_until: Optional[datetime] = Field(default=None)
    completed_at: Optional[datetime] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)
