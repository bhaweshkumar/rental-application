"""Actual monthly income and expenses per deal (Phase 24). Money is integer cents; NULL = not recorded."""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import CheckConstraint, Column, ForeignKeyConstraint
from sqlmodel import Field, SQLModel, UniqueConstraint

from .analysis_snapshot import UTCDateTime, utc_now

LINE_COLUMNS = (
    "rent_cents", "other_income_cents", "property_taxes_cents", "insurance_cents", "hoa_cents",
    "property_management_cents", "maintenance_cents", "utilities_cents", "other_expenses_cents",
    "debt_service_cents",
)


class DealActuals(SQLModel, table=True):
    """Header: one per deal. Holds the optimistic-lock revision and the pinned baseline snapshot."""

    __tablename__ = "deal_actuals"
    __table_args__ = (
        UniqueConstraint("deal_id", name="uq_deal_actuals_deal_id"),
        ForeignKeyConstraint(
            ["deal_id", "baseline_snapshot_id"],
            ["analysis_snapshots.deal_id", "analysis_snapshots.id"],
            name="fk_deal_actuals_baseline_snapshot",
        ),
        CheckConstraint("revision >= 1", name="ck_deal_actuals_revision"),
    )

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    deal_id: str = Field(foreign_key="deals.id")
    baseline_snapshot_id: str = Field(foreign_key="analysis_snapshots.id")
    revision: int = Field(default=1)
    created_at: datetime = Field(default_factory=utc_now, sa_column=Column(UTCDateTime(), nullable=False))
    updated_at: datetime = Field(default_factory=utc_now, sa_column=Column(UTCDateTime(), nullable=False))


class DealActualMonth(SQLModel, table=True):
    """One calendar month (`YYYY-MM`) of actuals for a deal."""

    __tablename__ = "deal_actual_months"
    __table_args__ = (
        UniqueConstraint("deal_id", "period", name="uq_deal_actual_months_deal_id_period"),
        *(
            CheckConstraint(f"{c} IS NULL OR ({c} >= 0 AND {c} <= 9999999999)", name=f"ck_deal_actual_months_{c}")
            for c in LINE_COLUMNS
        ),
    )

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    deal_id: str = Field(foreign_key="deals.id", index=True)
    period: str = Field(max_length=7)
    rent_cents: Optional[int] = None
    other_income_cents: Optional[int] = None
    property_taxes_cents: Optional[int] = None
    insurance_cents: Optional[int] = None
    hoa_cents: Optional[int] = None
    property_management_cents: Optional[int] = None
    maintenance_cents: Optional[int] = None
    utilities_cents: Optional[int] = None
    other_expenses_cents: Optional[int] = None
    debt_service_cents: Optional[int] = None
    created_at: datetime = Field(default_factory=utc_now, sa_column=Column(UTCDateTime(), nullable=False))
    updated_at: datetime = Field(default_factory=utc_now, sa_column=Column(UTCDateTime(), nullable=False))
