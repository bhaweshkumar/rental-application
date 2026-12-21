"""Durable idempotency records for atomic wizard saves."""
from typing import Any
from sqlmodel import Column, Field, JSON, SQLModel


class WizardCreateOperation(SQLModel, table=True):
    __tablename__ = "wizard_create_operations"

    id: str = Field(primary_key=True, max_length=36)
    user_id: str = Field(foreign_key="users.id")
    deal_id: str = Field(foreign_key="deals.id")
    kind: str = Field(max_length=16)
    request: dict[str, Any] = Field(sa_column=Column(JSON, nullable=False))
