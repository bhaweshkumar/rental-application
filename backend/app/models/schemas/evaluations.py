"""Request and response models for /api/v1/evaluations.

Bounds mirror the former verdict wizard, except where the API contract is
narrower or wider (see the per-field constraints below).
"""
from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.constants import ASSET_TYPE_OPTIONS, MARKET_PHASE_OPTIONS, US_STATES

STEPS = ("property", "income", "expenses", "financing", "value_add", "flip", "wholesale", "str", "multifamily", "analysis", "decision")
Step = Literal["property", "income", "expenses", "financing", "value_add", "flip", "wholesale", "str", "multifamily", "analysis", "decision"]

# Finite only; 1e12 cap keeps sums finite and JSON-storable.
Money = Annotated[float, Field(ge=0, le=1e12, allow_inf_nan=False)]
Pct = Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]
IntPct = Annotated[int, Field(ge=0, le=100)]
# Mortgage-only: a zero loan is reported as incomplete by the existing missing-field rules.
LtvPct = Annotated[int, Field(ge=1, le=100)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


StrategyName = Literal["ltr", "flip", "wholesale", "str", "multifamily"]


class EvaluationCreate(_Strict):
    name: str = Field(min_length=1, max_length=120)
    address: str = Field(min_length=1, max_length=300)
    strategy: Optional[StrategyName] = None  # None reads as ltr; optional keeps the generated client type optional


class EvaluationStatusUpdate(_Strict):
    status: Literal["analysis", "under_contract", "closed", "rejected"]
    operation_id: str = Field(min_length=1, max_length=36)


class PropertyInputs(_Strict):
    address: Optional[str] = Field(default=None, min_length=1, max_length=300)
    asset_type: Optional[str] = None
    state: Optional[str] = None
    sq_ft: Optional[int] = Field(default=None, ge=0, le=10_000_000)
    year_built: Optional[int] = Field(default=None, ge=1800)
    market_phase: Optional[str] = None
    unit_count: Optional[int] = Field(default=None, ge=1, le=10_000)

    @field_validator("asset_type")
    @classmethod
    def _asset(cls, v):
        if v is not None and v not in ASSET_TYPE_OPTIONS:
            raise ValueError(f"must be one of {ASSET_TYPE_OPTIONS}")
        return v

    @field_validator("state")
    @classmethod
    def _state(cls, v):
        if v is not None and v not in US_STATES:
            raise ValueError("must be a US state name")
        return v

    @field_validator("market_phase")
    @classmethod
    def _phase(cls, v):
        if v is not None and v not in MARKET_PHASE_OPTIONS:
            raise ValueError(f"must be one of {MARKET_PHASE_OPTIONS}")
        return v

    @field_validator("year_built")
    @classmethod
    def _year(cls, v):
        if v is not None and v > date.today().year + 1:
            raise ValueError("must not be later than next year")
        return v


class FinancingInputs(_Strict):
    purchase_mode: Optional[Literal["cash", "financed"]] = None
    mode: Optional[Literal["LTV %", "Down Payment $"]] = None
    ltv_pct: Optional[LtvPct] = None
    down_payment: Optional[Money] = None
    interest_rate_pct: Optional[Pct] = None
    term_years: Optional[int] = Field(default=None, ge=1, le=100)
    closing_costs_pct: Optional[IntPct] = None
    # Phase 28 extras: only sent values are stored; an explicit null clears (not set), 0 is a real value.
    pmi_rate_pct: Optional[Annotated[float, Field(ge=0, le=5, allow_inf_nan=False)]] = None
    points_pct: Optional[Annotated[float, Field(ge=0, le=5, allow_inf_nan=False)]] = None
    heloc_amount: Optional[Money] = None
    heloc_rate_pct: Optional[Annotated[float, Field(ge=0, le=25, allow_inf_nan=False)]] = None
    capex_reserve_pct: Optional[Annotated[float, Field(ge=0, le=30, allow_inf_nan=False)]] = None


class IncomeInputs(_Strict):
    monthly_rent: Optional[Money] = None
    monthly_other_income: Optional[Money] = None
    vacancy_pct: Optional[Pct] = None
    vacancy_is_override: Optional[bool] = None


class ExpenseInputs(_Strict):
    mode: Optional[Literal["itemized", "monthly_total", "annual_total"]] = None
    total_amount: Optional[Money] = None
    annual_property_taxes: Optional[Money] = None
    annual_insurance: Optional[Money] = None
    monthly_hoa: Optional[Money] = None
    monthly_property_management: Optional[Money] = None
    monthly_maintenance_reserve: Optional[Money] = None
    monthly_owner_paid_utilities: Optional[Money] = None
    monthly_other_expenses: Optional[Money] = None


class CriteriaInputs(_Strict):
    """Investor benchmarks. Explicit 0 is valid; explicit null reverts to the default."""

    monthly_cash_flow_target: Optional[Money] = None
    dscr_target: Optional[Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]] = None


class ValueAddInputs(_Strict):
    """Optional value-add group. Only sent values are stored; explicit null removes a value."""

    rehab_level: Optional[Literal["None", "Light", "Medium", "Heavy"]] = None
    rehab_rate_per_sqft: Optional[Money] = None
    contingency_pct: Optional[Pct] = None
    arv: Optional[Money] = None
    refinance_ltv_pct: Optional[Pct] = None


class FlipInputs(_Strict):
    """Flip hold, holding, selling and hard-money terms. Only sent values are stored; explicit null removes a value."""

    hold_months: Optional[int] = Field(default=None, ge=1, le=60)
    monthly_holding_costs: Optional[Money] = None
    selling_costs_pct: Optional[Pct] = None
    loan_mode: Optional[Literal["LTV %", "Loan amount $"]] = None
    loan_ltv_pct: Optional[float] = Field(default=None, ge=1, le=100, allow_inf_nan=False)
    loan_amount: Optional[Money] = None
    loan_rate_pct: Optional[Pct] = None
    points_pct: Optional[Pct] = None


class FlipCriteriaInputs(_Strict):
    """Flip benchmarks. Explicit 0 is valid and not a default; explicit null reverts to the default."""

    mao_pct: Optional[float] = Field(default=None, ge=1, le=100, allow_inf_nan=False)
    min_net_profit: Optional[Money] = None
    min_roi_pct: Optional[float] = Field(default=None, ge=-100, le=100_000, allow_inf_nan=False)


class WholesaleInputs(_Strict):
    """Wholesale plan inputs (dollars). Only sent values are stored; explicit null removes a value."""

    repair_estimate: Optional[Money] = None
    assignment_fee: Optional[Money] = None
    marketing_cost: Optional[Money] = None
    closing_costs: Optional[Money] = None


class WholesaleCriteriaInputs(_Strict):
    """Wholesale benchmarks. Explicit 0 is valid and not a default; explicit null reverts to the default."""

    investor_target_pct: Optional[float] = Field(default=None, ge=1, le=100, allow_inf_nan=False)
    min_net_profit: Optional[Money] = None


# Phase 11 12-month tables (REQ-1202): exactly 12 entries, each null (use the flat value) or in range.
_Months12 = dict(min_length=12, max_length=12)


class StrInputs(_Strict):
    """Short-term rental inputs. Only sent values are stored; explicit null removes a value."""

    adr: Optional[Money] = None
    occupancy_pct: Optional[Pct] = None
    avg_stay_nights: Optional[float] = Field(default=None, ge=0.5, le=365, allow_inf_nan=False)
    cleaning_cost_per_turn: Optional[Money] = None
    platform_fee_pct: Optional[Pct] = None
    management_pct: Optional[Pct] = None
    str_tax_pct: Optional[Pct] = None
    monthly_supplies: Optional[Money] = None
    monthly_utilities: Optional[Money] = None
    monthly_insurance: Optional[Money] = None
    monthly_property_taxes: Optional[Money] = None
    monthly_hoa: Optional[Money] = None
    monthly_software: Optional[Money] = None
    monthly_other_fixed: Optional[Money] = None
    furnishing_cost: Optional[Money] = None
    occupancy_by_month: Optional[Annotated[list[Optional[Pct]], Field(**_Months12)]] = None
    adr_by_month: Optional[Annotated[list[Optional[Money]], Field(**_Months12)]] = None


class StrCriteriaInputs(_Strict):
    """STR benchmarks. Explicit 0 is valid and not a default; explicit null reverts to the default."""

    monthly_cash_flow_target: Optional[Money] = None
    dscr_target: Optional[Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]] = None


class UnitMixRow(_Strict):
    """One unit type (REQ-1902). A null vacancy_pct falls back to the flat value."""

    label: Optional[Annotated[str, Field(max_length=40)]] = None
    count: Annotated[int, Field(strict=True, ge=1, le=500)]
    monthly_rent: Money
    vacancy_pct: Optional[Pct] = None


class MultifamilyInputs(_Strict):
    """Multifamily inputs. Only sent values are stored; explicit null removes a value; `units` is replaced whole."""

    units: Optional[Annotated[list[UnitMixRow], Field(min_length=1, max_length=25)]] = None
    other_monthly_income: Optional[Money] = None
    vacancy_pct: Optional[Pct] = None
    expense_method: Optional[Literal["ratio", "total"]] = None
    expense_ratio_pct: Optional[Pct] = None
    monthly_operating_expenses: Optional[Money] = None


class MultifamilyCriteriaInputs(_Strict):
    """Multifamily benchmarks. Explicit 0 is valid and not a default; explicit null reverts to the default."""

    monthly_cash_flow_target: Optional[Money] = None
    dscr_target: Optional[Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]] = None


class ProjectionInputs(_Strict):
    """Proforma/DCF assumptions. Only sent values are stored; explicit null reverts to the default."""

    holding_period_years: Optional[Annotated[int, Field(ge=1, le=30)]] = None
    rent_growth_pct: Optional[Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]] = None
    expense_growth_pct: Optional[Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]] = None
    discount_rate_pct: Optional[Pct] = None
    exit_cap_rate_pct: Optional[Annotated[float, Field(gt=0, le=100, allow_inf_nan=False)]] = None


class RefinanceInputs(_Strict):
    """Refinance assumptions. Only sent values are stored; explicit null removes a value (never zero-filled)."""

    refinance_interest_rate_pct: Optional[Pct] = None
    stabilization_months: Optional[Annotated[int, Field(ge=0, le=120)]] = None
    closing_costs: Optional[Money] = None


class DepreciationInputs(_Strict):
    """Depreciation assumptions. No land percentage default; cost segregation is off unless enabled."""

    land_value_pct: Optional[Pct] = None
    enable_cost_segregation: Optional[bool] = None
    cost_seg_5_year_pct: Optional[Pct] = None
    cost_seg_15_year_pct: Optional[Pct] = None


TapPct = Annotated[int, Field(strict=True, ge=0, le=100)]


class ProfitFirstTaps(_Strict):
    """Profit First TAPs (integers 0 to 100). Stored as typed; a sum off 100 is reported, never corrected."""

    profit_tap_pct: Optional[TapPct] = None
    owners_pay_tap_pct: Optional[TapPct] = None
    tax_tap_pct: Optional[TapPct] = None
    opex_tap_pct: Optional[TapPct] = None


class ProviderSourceEntry(_Strict):
    """Provenance of one applied provider value (REQ-522)."""

    provider: Literal["RentCast"]
    retrieved_at: datetime
    range_low: Optional[Money] = None
    range_high: Optional[Money] = None

    @field_validator("retrieved_at")
    @classmethod
    def _utc(cls, v):
        if v.tzinfo is None or v.utcoffset() != timedelta(0):
            raise ValueError("must be a UTC timestamp")
        if v > datetime.now(timezone.utc) + timedelta(minutes=5):
            raise ValueError("must not be in the future")
        return v

    @model_validator(mode="after")
    def _range(self):
        if self.range_low is not None and self.range_high is not None and self.range_low > self.range_high:
            raise ValueError("range_low must not exceed range_high")
        return self


class _IntSource(ProviderSourceEntry):
    value: Annotated[int, Field(strict=True, ge=0, le=10_000_000)]


class _StrSource(ProviderSourceEntry):
    value: str = Field(max_length=100)


class _MoneySource(ProviderSourceEntry):
    value: Annotated[float, Field(strict=True, ge=0, le=1e12, allow_inf_nan=False)]


class ProviderSourcesInputs(_Strict):
    """Per-field provenance; explicit null removes an entry."""

    sq_ft: Optional[_IntSource] = None
    year_built: Optional[_IntSource] = None
    asset_type: Optional[_StrSource] = None
    monthly_rent: Optional[_MoneySource] = None
    annual_property_taxes: Optional[_MoneySource] = None
    arv: Optional[_MoneySource] = None

    @model_validator(mode="after")
    def _range_fields(self):
        for name in self.model_fields_set - {"monthly_rent", "arv"}:
            e = getattr(self, name)
            if e is not None and (e.range_low is not None or e.range_high is not None):
                raise ValueError(f"{name} does not take a range")
        return self


class EvaluationInputs(_Strict):
    """Partial update; omitted fields are left unchanged. purchase_price and
    rent_ready_repairs accept an explicit null to clear the value."""

    property: Optional[PropertyInputs] = None
    purchase_price: Optional[Money] = None
    financing: Optional[FinancingInputs] = None
    income: Optional[IncomeInputs] = None
    expenses: Optional[ExpenseInputs] = None
    rent_ready_repairs: Optional[Money] = None
    criteria: Optional[CriteriaInputs] = None
    value_add: Optional[ValueAddInputs] = None
    flip: Optional[FlipInputs] = None
    flip_criteria: Optional[FlipCriteriaInputs] = None
    wholesale: Optional[WholesaleInputs] = None
    wholesale_criteria: Optional[WholesaleCriteriaInputs] = None
    projection: Optional[ProjectionInputs] = None
    refinance: Optional[RefinanceInputs] = None
    depreciation: Optional[DepreciationInputs] = None
    profit_first: Optional[ProfitFirstTaps] = None
    provider_sources: Optional[ProviderSourcesInputs] = None
    multifamily: Optional[MultifamilyInputs] = None
    multifamily_criteria: Optional[MultifamilyCriteriaInputs] = None
    str_criteria: Optional[StrCriteriaInputs] = None
    str: Optional[StrInputs] = None  # last: the name shadows the builtin inside this class body


class EvaluationUpdate(_Strict):
    expected_revision: int = Field(ge=1)
    current_step: Optional[Step] = None
    strategy: Optional[StrategyName] = None
    inputs: EvaluationInputs


class EvaluationSummary(BaseModel):
    id: str
    name: str
    address: Optional[str]
    current_step: str
    complete: bool
    updated_at: Optional[datetime]
    revision: int


class EvaluationCounts(BaseModel):
    total: int
    incomplete: int


class EvaluationList(BaseModel):
    items: list[EvaluationSummary]
    counts: EvaluationCounts


class EvaluationDetail(BaseModel):
    id: str
    name: str
    current_step: str
    revision: int
    strategy: str = "ltr"
    archived: bool = False
    status: str = "analysis"
    inputs: dict
    results: dict


class CompareRow(BaseModel):
    id: str
    name: str
    address: Optional[str]
    archived: bool
    complete: bool
    metrics: dict[str, Optional[float]]
    rank: Optional[int]
    status: Literal["ranked", "unknown"]


class CompareExcluded(BaseModel):
    id: str
    reason: Literal["not_found", "unsupported_strategy"]


class CompareResponse(BaseModel):
    metric: str
    direction: Literal["ascending", "descending"]
    rows: list[CompareRow]
    excluded: list[CompareExcluded]


# Phase 17 manual comps (D15). Money is signed only on adjustments; sale prices are positive.
CompCondition = Literal["poor", "fair", "average", "good", "renovated"]
SignedMoney = Annotated[float, Field(ge=-1e12, le=1e12, allow_inf_nan=False)]


class CompAdjustment(_Strict):
    label: str = Field(min_length=1, max_length=80)
    amount: SignedMoney

    @field_validator("amount")
    @classmethod
    def _nonzero(cls, v: float) -> float:
        if v == 0:
            raise ValueError("must not be zero")
        return v


class CompItem(_Strict):
    id: Optional[str] = Field(default=None, max_length=36)
    address: str = Field(min_length=1, max_length=300)
    sale_price: Annotated[float, Field(gt=0, le=1e12, allow_inf_nan=False)]
    sq_ft: int = Field(gt=0, le=10_000_000)
    sold_date: date
    distance_miles: Optional[Annotated[float, Field(ge=0, le=100_000, allow_inf_nan=False)]] = None
    condition: Optional[CompCondition] = None
    adjustments: list[CompAdjustment] = Field(default_factory=list, max_length=8)
    notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("address")
    @classmethod
    def _address_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("must not be blank")
        return v.strip()

    @field_validator("sold_date")
    @classmethod
    def _not_future(cls, v: date) -> date:
        if v > date.today():
            raise ValueError("must not be in the future")
        return v


class CompsPut(_Strict):
    items: list[CompItem] = Field(max_length=12)


class CompsAcceptRequest(_Strict):
    """Accept takes no client money: any field is a 422 (REQ-1803)."""


class CompResultRow(BaseModel):
    id: Optional[str] = None
    adjusted_price: float
    adjusted_ppsf: float
    excluded: Optional[str] = None


class CompsResult(BaseModel):
    comps: list[CompResultRow]
    included_count: int
    arv_suggestion: Optional[Money] = None
    range_low: Optional[Money] = None
    range_high: Optional[Money] = None
    confidence: Optional[Literal["high", "medium", "low"]] = None
    spread_pct: Optional[float] = None
    reason: Optional[str] = None


class CompsAccepted(BaseModel):
    arv: Money
    low: Money
    high: Money
    confidence: Literal["high", "medium", "low"]
    comp_count: int
    accepted_at: datetime


class CompsResponse(BaseModel):
    items: list[CompItem]
    result: CompsResult
    accepted: Optional[CompsAccepted] = None
