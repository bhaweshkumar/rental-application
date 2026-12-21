"""DealVerdict ORM model — immutable snapshot of a computed verdict."""
import uuid
from datetime import datetime
from typing import Any, Optional, TYPE_CHECKING

from sqlmodel import Column, Field, JSON, Relationship, SQLModel

if TYPE_CHECKING:
    from .deal import Deal
    from .analysis_snapshot import AnalysisSnapshot


class DealVerdict(SQLModel, table=True):
    """
    Each time a user requests a verdict computation the result is snapshotted
    here, providing a full audit history of how a deal's analysis evolved.
    """
    __tablename__ = "deal_verdicts"

    id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        primary_key=True,
        index=True,
    )
    deal_id: str = Field(foreign_key="deals.id", index=True)

    # Verdict classification
    verdict_status: str = Field(max_length=20)  # "Pass" | "Caution" | "Fail"

    # Key financial metrics at the time of computation
    monthly_cash_flow: Optional[float] = Field(default=None)
    dscr: Optional[float] = Field(default=None)
    cap_rate: Optional[float] = Field(default=None)
    cash_on_cash_return: Optional[float] = Field(default=None)
    total_cash_required: Optional[float] = Field(default=None)
    noi: Optional[float] = Field(default=None)
    decision_type: Optional[str] = Field(default=None, max_length=30)
    assessment_revision: int = Field(default=1)
    snapshot_payload: Optional[dict[str, Any]] = Field(default=None, sa_column=Column(JSON))
    missing_fields: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    outdated: bool = Field(default=False, index=True)
    analysis_snapshot_id: Optional[str] = Field(
        default=None,
        foreign_key="analysis_snapshots.id",
        index=True,
    )

    computed_at: datetime = Field(default_factory=datetime.utcnow)

    # ── relationships ─────────────────────────────────────────────────────
    deal: Optional["Deal"] = Relationship(back_populates="verdicts")
    analysis_snapshot: Optional["AnalysisSnapshot"] = Relationship()
