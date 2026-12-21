"""Request contracts for deal history and explicit legacy imports."""
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class AnalysisSnapshotPayload(BaseModel):
    """Versioned, JSON-compatible immutable analysis content."""

    model_config = ConfigDict(extra="allow")

    schema_version: Literal[1]
    inputs: dict[str, Any]
    assumptions: dict[str, Any]
    results: dict[str, Any]
    availability: dict[str, Any]
    warnings: list[Any]
    missing_fields: list[str]


class AnalysisCreate(BaseModel):
    expected_revision: int = Field(ge=1)
    operation_id: str = Field(min_length=1, max_length=36)
    payload: AnalysisSnapshotPayload


class DecisionCreate(BaseModel):
    """Accept the legacy decision body and the new optional snapshot link."""

    expected_revision: int = Field(ge=1)
    decision_type: str = Field(min_length=1, max_length=30)
    snapshot_payload: dict[str, Any]
    missing_fields: list[str] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)
    analysis_snapshot_id: str | None = Field(
        default=None, min_length=1, max_length=36
    )
    operation_id: str | None = Field(default=None, min_length=1, max_length=36)
    allow_historical: bool = False


class DealStatusUpdate(BaseModel):
    status: Literal["analysis", "under_contract", "closed", "rejected"]
    expected_revision: int = Field(ge=1)
    operation_id: str = Field(min_length=1, max_length=36)


class LegacyImportRecord(BaseModel):
    """One explicitly selected legacy record; validation is reported per item."""

    model_config = ConfigDict(extra="allow")

    legacy_id: Any = None
    record: Any = None
    events: Any = Field(default_factory=list)


class DealImportRequest(BaseModel):
    records: list[LegacyImportRecord]
    source_path: str | None = None


