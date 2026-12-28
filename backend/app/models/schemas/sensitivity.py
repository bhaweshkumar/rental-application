"""Request model for the read-only sensitivity grid (Phase 16, REQ-1702)."""
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

SensitivityInput = Literal["purchase_price", "monthly_rent", "interest_rate_pct", "vacancy_pct"]


class SensitivityAxis(BaseModel):
    model_config = ConfigDict(extra="forbid")
    input: SensitivityInput
    steps: Optional[list[float]] = Field(default=None, min_length=1, max_length=9)


class SensitivityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    axes: list[SensitivityAxis] = Field(min_length=1, max_length=2)
    metric: Optional[Literal["monthly_cash_flow", "dscr", "cap_rate"]] = None

    @model_validator(mode="after")
    def _check(self):
        if len({a.input for a in self.axes}) != len(self.axes):
            raise ValueError("axes must be different inputs")
        if len(self.axes) == 2 and self.metric is None:
            raise ValueError("metric is required for a two-way grid")
        return self
