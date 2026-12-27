"""Deal ORM model."""
import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Optional, TYPE_CHECKING

from sqlmodel import Column, Field, JSON, Relationship, SQLModel

if TYPE_CHECKING:
    from .user import User
    from .deal_verdict import DealVerdict
    from .report import Report
    from .analysis_snapshot import AnalysisSnapshot
    from .activity_event import ActivityEvent


class DealStatus(str, Enum):
    """Lifecycle status of a deal."""
    analysis = "analysis"
    under_contract = "under_contract"
    closed = "closed"
    rejected = "rejected"
    deleted = "deleted"  # soft-delete sentinel


class Deal(SQLModel, table=True):
    """
    Persists a single rental deal analysis.

    deal_data (JSON) stores the full DealProfile payload from
    backend/app/models/domain/domain.py, enabling zero-schema-migration during
    the move to the Vue frontend.
    """
    __tablename__ = "deals"

    id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        primary_key=True,
        index=True,
    )
    user_id: str = Field(foreign_key="users.id", index=True)

    # Quick-access columns for listing/filtering (denormalised from deal_data)
    address: Optional[str] = Field(default=None, max_length=500)
    asset_type: Optional[str] = Field(default=None, max_length=100)
    status: DealStatus = Field(default=DealStatus.analysis, index=True)
    # ltr | flip | wholesale | str; the registry in app/services/strategies.py says which are enabled.
    strategy: str = Field(default="ltr", sa_column_kwargs={"server_default": "ltr"})

    # Full DealProfile payload serialised to JSON
    deal_data: Optional[dict[str, Any]] = Field(default=None, sa_column=Column(JSON))
    revision: int = Field(default=1, ge=1)
    archived: bool = Field(default=False, index=True)

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)

    # ── relationships ─────────────────────────────────────────────────────
    user: Optional["User"] = Relationship(back_populates="deals")
    verdicts: list["DealVerdict"] = Relationship(back_populates="deal")
    reports: list["Report"] = Relationship(back_populates="deal")
    analysis_snapshots: list["AnalysisSnapshot"] = Relationship(
        back_populates="deal"
    )
    activity_events: list["ActivityEvent"] = Relationship(back_populates="deal")
