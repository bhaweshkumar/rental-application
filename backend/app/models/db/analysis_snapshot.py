"""Immutable, versioned analysis snapshots."""
import uuid
from datetime import datetime, timezone
from typing import Any, Optional, TYPE_CHECKING

from sqlalchemy import DateTime, event
from sqlalchemy.types import TypeDecorator
from sqlmodel import Column, Field, JSON, Relationship, SQLModel, UniqueConstraint

if TYPE_CHECKING:
    from .deal import Deal


def utc_now() -> datetime:
    """Return an aware UTC timestamp."""
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator):
    """Persist UTC datetimes and restore the UTC zone for SQLite results."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: Optional[datetime], dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def process_result_value(self, value: Optional[datetime], dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class AnalysisSnapshot(SQLModel, table=True):
    """Historical analysis payload tied to one immutable assessment revision."""

    __tablename__ = "analysis_snapshots"
    __table_args__ = (
        UniqueConstraint("deal_id", "id", name="uq_analysis_snapshots_deal_id_id"),
        UniqueConstraint(
            "deal_id",
            "assessment_revision",
            "id",
            name="uq_analysis_snapshots_revision_operation",
        ),
    )

    id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        primary_key=True,
    )
    deal_id: str = Field(foreign_key="deals.id", index=True)
    assessment_revision: int = Field(ge=1)
    created_at: datetime = Field(
        default_factory=utc_now,
        sa_column=Column(UTCDateTime(), nullable=False),
    )
    payload: dict[str, Any] = Field(sa_column=Column(JSON, nullable=False))

    deal: Optional["Deal"] = Relationship(back_populates="analysis_snapshots")


def _reject_mutation(mapper, connection, target) -> None:
    raise ValueError("Analysis snapshots are immutable")


event.listen(AnalysisSnapshot, "before_update", _reject_mutation)
event.listen(AnalysisSnapshot, "before_delete", _reject_mutation)
