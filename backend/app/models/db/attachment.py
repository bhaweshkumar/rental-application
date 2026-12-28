"""Attachment metadata row; the bytes live on local disk at <attachments_dir>/<deal_id>/<id> (Phase 29)."""
import uuid
from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel


class Attachment(SQLModel, table=True):
    __tablename__ = "attachments"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True, max_length=36)
    deal_id: str = Field(foreign_key="deals.id", max_length=36)
    user_id: str = Field(foreign_key="users.id", max_length=36)
    original_name: str = Field(max_length=120)
    content_type: str = Field(max_length=50)
    kind: str = Field(max_length=10)  # photo | document
    size_bytes: int
    caption: Optional[str] = Field(default=None, max_length=250)
    alt_text: Optional[str] = Field(default=None, max_length=250)
    orientation: Optional[int] = Field(default=None)
    metadata_stripped: bool = Field(default=False)
    created_at: datetime = Field(default_factory=datetime.utcnow)
