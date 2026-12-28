"""Request models for save analysis and record decision (REQ-DEC-01, REQ-DEC-04)."""
import uuid
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, UUID4, field_validator

WarningCode = Literal[
    "RENT_ZERO", "VACANCY_ZERO", "REPAIRS_ZERO", "REQUIRED_EXPENSE_ZERO", "OPTIONAL_EXPENSES_ZERO",
    "FLIP_REHAB_ZERO", "FLIP_HOLDING_COSTS_ZERO", "FLIP_SELLING_COSTS_ZERO",
    "WHOLESALE_REPAIRS_ZERO", "WHOLESALE_COSTS_ZERO", "STR_REVENUE_ZERO", "STR_COSTS_ZERO",
    "MF_RENT_ZERO", "MF_VACANCY_ZERO", "MF_EXPENSES_ZERO", "MF_VACANCY_HIGH",
]
DecisionType = Literal["pursue", "pass", "investigate_further"]
Revision = Field(ge=1, le=2147483647)


class SaveAnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Revision
    operation_id: UUID4


class DecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision_type: DecisionType
    expected_revision: int = Revision
    operation_id: UUID4
    notes: Optional[str] = Field(default=None, max_length=2000)
    acknowledged_warnings: list[WarningCode] = Field(default_factory=list, max_length=10)

    @field_validator("notes")
    @classmethod
    def _no_control_characters(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        for char in value:
            if ord(char) < 32 and char not in "\n\t":
                raise ValueError("control characters are not allowed in notes")
        return value
