"""Explicit provenance; never infer import identities from arbitrary deal JSON."""
from typing import Any

from sqlmodel import Column, Field, ForeignKeyConstraint, JSON, SQLModel, UniqueConstraint


class LegacyDealImport(SQLModel, table=True):
    __tablename__ = "legacy_deal_imports"
    __table_args__ = (
        UniqueConstraint("deal_id", name="uq_legacy_deal_import_backend"),
    )

    user_id: str = Field(primary_key=True, foreign_key="users.id")
    legacy_id: str = Field(primary_key=True, max_length=255)
    deal_id: str = Field(foreign_key="deals.id")
    # Original source content, not the current editable backend assessment.
    source_record: dict[str, Any] = Field(sa_column=Column(JSON, nullable=False))


class LegacyEventImport(SQLModel, table=True):
    __tablename__ = "legacy_event_imports"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id", "legacy_id"],
            ["legacy_deal_imports.user_id", "legacy_deal_imports.legacy_id"],
        ),
        UniqueConstraint("activity_event_id", name="uq_legacy_event_import_backend"),
    )

    user_id: str = Field(primary_key=True, foreign_key="users.id")
    legacy_event_id: str = Field(primary_key=True, max_length=36)
    legacy_id: str = Field(max_length=255)
    activity_event_id: str = Field(foreign_key="activity_events.id")
