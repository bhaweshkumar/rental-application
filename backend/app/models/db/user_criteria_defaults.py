"""Owner default evaluation targets (Phase 25). NULL means unset: the built-in applies."""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import CheckConstraint, Column, UniqueConstraint
from sqlmodel import Field, SQLModel

from .analysis_snapshot import UTCDateTime, utc_now


class UserCriteriaDefaults(SQLModel, table=True):
    __tablename__ = "user_criteria_defaults"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_user_criteria_defaults_user_id"),
        CheckConstraint(
            "dscr_target IS NULL OR (dscr_target >= 0 AND dscr_target <= 100)",
            name="ck_user_criteria_defaults_dscr",
        ),
    )

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    user_id: str = Field(foreign_key="users.id")
    monthly_cash_flow_target: Optional[float] = Field(default=None)
    dscr_target: Optional[float] = Field(default=None)
    created_at: datetime = Field(default_factory=utc_now, sa_column=Column(UTCDateTime(), nullable=False))
    updated_at: datetime = Field(default_factory=utc_now, sa_column=Column(UTCDateTime(), nullable=False))
