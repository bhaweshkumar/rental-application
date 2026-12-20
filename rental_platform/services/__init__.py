"""Service layer — all domain business logic."""
from .verdict_service import (
    evaluate_assessment,
    evaluate_deal_verdict,
    get_missing_fields_for_step,
    refresh_deal_calculations,
)
from .api_client import AssessmentApiClient
from .financing_service import calculate_loan_details, calculate_monthly_payment
from .underwriting_service import calculate_noi, calculate_cap_rate, calculate_dscr, calculate_cash_on_cash
from .market_service import apply_market_assumptions, get_market_assumptions
from .dcf_service import calculate_dcf
from .refinance_service import calculate_refinance_outputs
from .tax_service import calculate_depreciation, calculate_depreciation_from_purchase

__all__ = [
    "refresh_deal_calculations",
    "evaluate_assessment",
    "evaluate_deal_verdict",
    "get_missing_fields_for_step",
    "calculate_loan_details",
    "calculate_monthly_payment",
    "calculate_noi",
    "calculate_cap_rate",
    "calculate_dscr",
    "calculate_cash_on_cash",
    "AssessmentApiClient",
    "apply_market_assumptions",
    "get_market_assumptions",
    "calculate_dcf",
    "calculate_refinance_outputs",
    "calculate_depreciation",
    "calculate_depreciation_from_purchase",
]
