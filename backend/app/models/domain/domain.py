"""
Authoritative domain models for the rental underwriting platform.

All application code should import from this module (or from app.models.domain).
Do NOT import from src.logic.models, src.shared.models, or the root models.py.
"""
from app.constants.criteria_defaults import BUILT_IN_DSCR_TARGET, BUILT_IN_MONTHLY_CASH_FLOW_TARGET
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class PropertyDetails:
    address: str = ""
    asset_type: str = "Single-Family"
    sq_ft: int = 1000
    year_built: int = 2000
    market_phase: str = "Expansion"
    state: str = ""
    vacancy_pct: Optional[float] = None
    vacancy_override: Optional[float] = None
    vacancy_override_pct: Optional[float] = None
    vacancy_is_override: bool = False
    market_assumptions: Optional["MarketAssumptions"] = None


@dataclass(frozen=True)
class StateRiskAssumption:
    risk_level: str
    as_of_date: str
    source: str


@dataclass(frozen=True)
class MarketAssumptions:
    market_phase: str
    state: str
    vacancy_pct: float
    vacancy_is_override: bool
    state_risk: StateRiskAssumption


@dataclass
class AcquisitionDetails:
    purchase_price: Optional[int] = 250000
    rehab_level: Optional[str] = "Light (Cosmetic/Paint)"
    rehab_cost_per_sqft: Optional[float] = 20.0
    base_rehab_cost: Optional[float] = 0.0
    contingency_pct: int = 15
    total_rehab_budget: Optional[float] = 0.0
    arv: int = 350000
    refi_ltv_pct: int = 75


@dataclass
class BrrrrMetrics:
    all_in_cost: Optional[float] = None
    equity_capture: Optional[float] = None
    refi_loan_amount: Optional[float] = None
    cash_out_proceeds: Optional[float] = None


@dataclass
class CapitalMarketsDetails:
    loan_type: str = "DSCR"
    ltv_pct: int = 75
    interest_rate_pct: float = 7.5
    term_years: int = 30
    closing_costs_pct: int = 3
    loan_amount: float = 0.0
    down_payment: float = 0.0
    closing_costs: Optional[float] = None
    monthly_payment: float = 0.0
    annual_debt_service: float = 0.0
    closing_costs_explicit: bool = False
    interest_rate_explicit: bool = False
    term_years_explicit: bool = False
    # Phase 28 financing extras: None means not set, an explicit 0 is a real value.
    points_pct: Optional[float] = None
    heloc_amount: Optional[float] = None
    heloc_rate_pct: Optional[float] = None


@dataclass
class UnderwritingInputs:
    monthly_gross_rent: int = 2000
    vacancy_pct: int = 5
    opex_pct: Optional[float] = 40  # As a percentage of Effective Gross Income (EGI)


@dataclass
class UnderwritingOutputs:
    noi: Optional[float] = 0.0
    cap_rate_purchase: Optional[float] = 0.0
    dscr: Optional[float] = 0.0
    cash_on_cash_return: Optional[float] = 0.0
    total_cash_invested: Optional[float] = 0.0


@dataclass
class ExpenseLineItems:
    annual_property_taxes: float = 0.0
    annual_insurance: float = 0.0
    monthly_hoa: float = 0.0
    monthly_property_management: float = 0.0
    monthly_maintenance_reserve: float = 0.0
    monthly_owner_paid_utilities: float = 0.0
    monthly_other_expenses: float = 0.0


@dataclass
class VerdictInputs:
    monthly_rent: float = 0.0
    monthly_other_income: float = 0.0
    vacancy_pct: float = 5.0
    rent_ready_repairs: Optional[float] = None
    pmi_rate_pct: Optional[float] = None  # Phase 28 extras; None means not set
    capex_reserve_pct: Optional[float] = None


@dataclass
class VerdictOutputs:
    annual_operating_expenses: Optional[float] = 0.0
    effective_gross_income: float = 0.0
    noi: Optional[float] = 0.0
    monthly_cash_flow: Optional[float] = 0.0
    dscr: Optional[float] = 0.0
    cap_rate: Optional[float] = 0.0
    cash_on_cash_return: Optional[float] = 0.0
    total_cash_required: Optional[float] = None
    verdict_status: str = "Fail"
    verdict_reasons: List[str] = field(default_factory=list)


@dataclass
class EvaluationValue:
    state: str
    value: Optional[float] = None
    unit: str = ""
    reasons: List[str] = field(default_factory=list)


@dataclass
class VersionedAssessment:
    version: int = 1
    purchase_mode: Optional[str] = None
    purchase_price: Optional[float] = None
    monthly_rent: Optional[float] = None
    monthly_other_income: float = 0.0
    vacancy_pct: Optional[float] = 5.0
    expense_mode: str = "annual_total"
    monthly_expenses: Optional[float] = None
    annual_expenses: Optional[float] = None
    expense_items: Optional["ExpenseLineItems"] = None
    down_payment: Optional[float] = None
    loan_amount: Optional[float] = None
    annual_interest_rate_pct: Optional[float] = None
    term_years: Optional[int] = None
    closing_costs: Optional[float] = None
    rent_ready_repairs: Optional[float] = None
    monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET
    dscr_target: float = BUILT_IN_DSCR_TARGET
    pmi_rate_pct: Optional[float] = None  # Phase 28 extras; None means not set
    points_pct: Optional[float] = None
    heloc_amount: Optional[float] = None
    heloc_rate_pct: Optional[float] = None
    capex_reserve_pct: Optional[float] = None


@dataclass
class VersionedEvaluation:
    noi: EvaluationValue
    effective_gross_income: EvaluationValue
    monthly_cash_flow: EvaluationValue
    dscr: EvaluationValue
    cap_rate: EvaluationValue
    cash_on_cash: EvaluationValue
    total_cash_required: EvaluationValue
    missing_fields: List[str] = field(default_factory=list)
    status: str = "investigate"
    reasons: List[str] = field(default_factory=list)
    extras: Optional[dict] = None  # calculate_extras result (Phase 28)


@dataclass
class ProformaAssumptions:
    holding_period_years: int = 5
    rent_growth_pct: float = 3.0
    expense_growth_pct: float = 2.0


@dataclass
class ProformaYear:
    year: int
    gross_potential_rent: float
    vacancy_loss: float
    effective_gross_income: float
    operating_expenses: float
    noi: float
    debt_service: float
    cash_flow_before_tax: float


@dataclass
class DcfAssumptions:
    holding_period_years: Optional[int] = 5
    discount_rate_pct: Optional[float] = 5.0
    exit_cap_rate_pct: Optional[float] = 5.0


@dataclass
class DcfYear:
    year: int
    cash_flow_before_tax: Optional[float] = None
    terminal_proceeds: Optional[float] = None
    present_value: Optional[float] = None


@dataclass
class DcfOutputs:
    years: List[DcfYear] = field(default_factory=list)
    terminal_sale_value: Optional[float] = None
    outstanding_loan_principal: Optional[float] = None
    terminal_proceeds: Optional[float] = None
    net_present_value: Optional[float] = None
    irr_pct: Optional[float] = None
    status: str = "unavailable"
    reasons: List[str] = field(default_factory=list)


@dataclass
class RefinanceAssumptions:
    arv: Optional[float] = None
    refinance_ltv_pct: Optional[float] = None
    refinance_interest_rate_pct: Optional[float] = None
    stabilization_months: Optional[int] = None
    original_loan_payoff: Optional[float] = None
    closing_costs: Optional[float] = None
    initial_cash_invested: Optional[float] = None
    initial_cash_invested_explicit: bool = True


@dataclass
class RefinanceOutputs:
    new_loan_amount: Optional[float] = None
    cash_pulled_out: Optional[float] = None
    capital_remaining: Optional[float] = None
    new_loan_state: str = "unavailable"
    cash_pulled_out_state: str = "unavailable"
    capital_remaining_state: str = "unavailable"
    capital_remaining_status: Optional[str] = None
    status: str = "unavailable"
    reasons: List[str] = field(default_factory=list)


@dataclass
class TaxOptimizationInputs:
    enable_cost_segregation: bool = False
    cost_seg_5_year_pct: Optional[float] = 15
    cost_seg_15_year_pct: Optional[float] = 10


@dataclass
class TaxOptimizationOutputs:
    year_1_bonus_depreciation: float = 0.0
    year_1_standard_depreciation: float = 0.0
    total_year_1_depreciation: float = 0.0
    remaining_basis_for_std_dep: float = 0.0
    annual_std_depreciation_after_y1: float = 0.0


@dataclass
class ProfitFirstInputs:
    profit_tap_pct: int = 5
    owners_pay_tap_pct: int = 15
    tax_tap_pct: int = 10
    opex_tap_pct: int = 70


@dataclass
class ProfitFirstOutputs:
    profit_allocation: Optional[float] = None
    owners_pay_allocation: Optional[float] = None
    tax_allocation: Optional[float] = None
    opex_allocation: Optional[float] = None
    opex_limit: Optional[float] = None
    opex_status: str = "unavailable"
    monthly_sweeps: Optional[Dict[str, float]] = None
    twice_monthly_sweeps: Optional[Dict[str, Dict[str, float]]] = None


@dataclass
class DealProfile:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    status: str = "Analysis"  # "Analysis", "Under Contract", "Closed", "Rejected"
    property_details: PropertyDetails = field(default_factory=PropertyDetails)
    acquisition_details: AcquisitionDetails = field(default_factory=AcquisitionDetails)
    capital_markets_details: CapitalMarketsDetails = field(default_factory=CapitalMarketsDetails)
    underwriting_inputs: UnderwritingInputs = field(default_factory=UnderwritingInputs)
    underwriting_outputs: UnderwritingOutputs = field(default_factory=UnderwritingOutputs)
    expense_line_items: ExpenseLineItems = field(default_factory=ExpenseLineItems)
    verdict_inputs: VerdictInputs = field(default_factory=VerdictInputs)
    verdict_outputs: VerdictOutputs = field(default_factory=VerdictOutputs)
    proforma_assumptions: ProformaAssumptions = field(default_factory=ProformaAssumptions)
    tax_optimization_inputs: TaxOptimizationInputs = field(default_factory=TaxOptimizationInputs)
    tax_optimization_outputs: TaxOptimizationOutputs = field(default_factory=TaxOptimizationOutputs)
    profit_first_inputs: ProfitFirstInputs = field(default_factory=ProfitFirstInputs)
    profit_first_outputs: ProfitFirstOutputs = field(default_factory=ProfitFirstOutputs)
    other_details: Dict[str, Any] = field(default_factory=dict)
    market_assumptions: Optional["MarketAssumptions"] = None

    @property
    def refinance_assumptions(self) -> RefinanceAssumptions:
        stored = self.other_details.get("refinance_assumptions")
        if isinstance(stored, RefinanceAssumptions):
            assumptions = RefinanceAssumptions(**asdict(stored))
        elif isinstance(stored, dict):
            assumptions = RefinanceAssumptions(
                **{"initial_cash_invested_explicit": False, **stored}
            )
        else:
            assumptions = RefinanceAssumptions(
                arv=self.acquisition_details.arv,
                refinance_ltv_pct=self.acquisition_details.refi_ltv_pct,
                initial_cash_invested_explicit=False,
            )
        if not assumptions.initial_cash_invested_explicit:
            assumptions.initial_cash_invested = (
                self.verdict_outputs.total_cash_required
                if self.capital_markets_details.closing_costs_explicit
                and self.capital_markets_details.closing_costs is not None
                and self.verdict_inputs.rent_ready_repairs is not None
                else None
            )
        return assumptions

    @refinance_assumptions.setter
    def refinance_assumptions(self, value: RefinanceAssumptions) -> None:
        self.other_details["refinance_assumptions"] = asdict(value)

    @property
    def refinance_outputs(self) -> RefinanceOutputs:
        stored = self.other_details.get("refinance_outputs")
        if isinstance(stored, RefinanceOutputs):
            return stored
        if isinstance(stored, dict):
            return RefinanceOutputs(**stored)
        return RefinanceOutputs()

    @refinance_outputs.setter
    def refinance_outputs(self, value: RefinanceOutputs) -> None:
        self.other_details["refinance_outputs"] = asdict(value)

    @property
    def dcf_assumptions(self) -> DcfAssumptions:
        # Keep this in the existing extensible payload for CRM round-trip compatibility.
        stored = self.other_details.get("dcf_assumptions")
        if isinstance(stored, DcfAssumptions):
            return stored
        if isinstance(stored, dict):
            return DcfAssumptions(**stored)
        return DcfAssumptions(
            holding_period_years=self.proforma_assumptions.holding_period_years
        )

    @dcf_assumptions.setter
    def dcf_assumptions(self, value: DcfAssumptions) -> None:
        self.other_details["dcf_assumptions"] = {
            "holding_period_years": value.holding_period_years,
            "discount_rate_pct": value.discount_rate_pct,
            "exit_cap_rate_pct": value.exit_cap_rate_pct,
        }
