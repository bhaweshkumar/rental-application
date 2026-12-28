"""Per-deal inspection checklist and its items (Phase 29)."""
import uuid
from datetime import datetime
from typing import Optional

from sqlmodel import Column, Field, JSON, SQLModel


class InspectionChecklist(SQLModel, table=True):
    __tablename__ = "inspection_checklists"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True, max_length=36)
    deal_id: str = Field(foreign_key="deals.id", max_length=36, unique=True)
    user_id: str = Field(foreign_key="users.id", max_length=36)
    template_version: str = Field(max_length=20)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default=None)


class InspectionItem(SQLModel, table=True):
    __tablename__ = "inspection_items"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True, max_length=36)
    checklist_id: str = Field(foreign_key="inspection_checklists.id", max_length=36)
    group_name: str = Field(max_length=40)
    label: str = Field(max_length=200)
    position: int
    state: str = Field(default="unknown", max_length=10, sa_column_kwargs={"server_default": "unknown"})
    note: Optional[str] = Field(default=None, max_length=1000)
    # Up to 5 attachment ids; validated in the service, not by foreign key.
    attachment_ids: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False, server_default="[]"))
    is_custom: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})
