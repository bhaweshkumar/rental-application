"""Request model for POST /api/v1/evaluations/quick-analyze (REQ-1603)."""
from typing import Annotated, Literal, Optional

from pydantic import Field, model_validator

from app.models.schemas.evaluations import IntPct, Money, Pct, StrategyName, _Strict


class QuickRequest(_Strict):
    mode: str  # only QUICK is served; the route answers 422 mode_not_supported otherwise (D12)
    strategy: StrategyName  # only ltr is served; the route answers 422 strategy_not_available
    use_suggestions: bool = Field(strict=True)  # never inferred (D8)
    purchase_price: Annotated[float, Field(gt=0, le=1e12, allow_inf_nan=False)]
    monthly_rent: Money
    monthly_expenses: Money
    purchase_mode: Literal["cash", "financed"]
    down_payment: Optional[Money] = None
    vacancy_pct: Optional[Pct] = None
    closing_costs_pct: Optional[IntPct] = None
    interest_rate_pct: Optional[Pct] = None
    term_years: Optional[int] = Field(default=None, ge=1, le=100)
    rent_ready_repairs: Optional[Money] = None
    name: Optional[str] = Field(default=None, max_length=120)
    address: Optional[str] = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def _financing_fields(self):
        if self.purchase_mode == "financed" and self.down_payment is None:
            raise ValueError("down_payment is required when financed")
        if self.purchase_mode == "cash" and (
            self.down_payment is not None or self.interest_rate_pct is not None or self.term_years is not None
        ):
            raise ValueError("down_payment, interest_rate_pct and term_years are not allowed for cash")
        return self
