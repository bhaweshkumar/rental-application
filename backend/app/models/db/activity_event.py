"""Immutable deal activity timeline records."""
import uuid
from datetime import datetime
from enum import Enum
from typing import Optional, TYPE_CHECKING

from sqlalchemy import CheckConstraint, Column, String, UniqueConstraint, event
from sqlmodel import Field, Relationship, SQLModel

from .analysis_snapshot import UTCDateTime, utc_now

if TYPE_CHECKING:
    from .deal import Deal


class ActivityEventType(str, Enum):
    analysis_saved = "analysis_saved"
    decision_recorded = "decision_recorded"
    status_changed = "status_changed"


class ActivityEvent(SQLModel, table=True):
    """One immutable, owner-scoped activity event for a deal."""

    __tablename__ = "activity_events"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('analysis_saved', 'decision_recorded', 'status_changed')",
            name="ck_activity_events_event_type",
        ),
        UniqueConstraint(
            "deal_id",
            "event_type",
            "source_record_id",
            name="uq_activity_events_source",
        ),
    )

    id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        primary_key=True,
    )
    deal_id: str = Field(foreign_key="deals.id", index=True)
    created_at: datetime = Field(
        default_factory=utc_now,
        sa_column=Column(UTCDateTime(), nullable=False),
    )
    event_type: ActivityEventType = Field(
        sa_column=Column(String(32), nullable=False, index=True)
    )
    source_record_id: Optional[str] = Field(default=None, max_length=36)
    old_status: Optional[str] = Field(default=None, max_length=30)
    new_status: Optional[str] = Field(default=None, max_length=30)
    # Null for imported events whose original concurrency token is unknown.
    expected_revision: Optional[int] = Field(default=None, ge=1)

    deal: Optional["Deal"] = Relationship(back_populates="activity_events")


def _reject_mutation(mapper, connection, target) -> None:
    raise ValueError("Activity events are immutable")


event.listen(ActivityEvent, "before_update", _reject_mutation)
event.listen(ActivityEvent, "before_delete", _reject_mutation)
