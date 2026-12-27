"""Underwriting metrics calculation service."""
from typing import Optional


def calculate_total_cash_invested(
    down_payment: float, closing_costs: float, rehab_budget: float
) -> float:
    """Calculates the total cash required to close a deal."""
    return down_payment + closing_costs + rehab_budget


def calculate_noi(
    annual_gross_rent: float, vacancy_pct: int, operating_expenses: float
) -> float:
    """Calculates Net Operating Income (NOI)."""
    effective_gross_income = annual_gross_rent * (1 - (vacancy_pct / 100.0))
    return effective_gross_income - operating_expenses


def calculate_cap_rate(noi: float, purchase_price: float) -> Optional[float]:
    """Calculates the Capitalization Rate as a percentage; None when price is not positive."""
    if purchase_price <= 0:
        return None
    return (noi / purchase_price) * 100.0


def calculate_dscr(noi: float, annual_debt_service: float) -> Optional[float]:
    """Calculates the Debt Service Coverage Ratio; None when debt service is not positive."""
    if annual_debt_service <= 0:
        return None
    return noi / annual_debt_service


def calculate_cash_on_cash(
    noi: float, annual_debt_service: float, total_cash_invested: float
) -> Optional[float]:
    """Calculates the Cash-on-Cash Return as a percentage; None when invested cash is not positive."""
    if total_cash_invested <= 0:
        return None
    cash_flow_before_tax = noi - annual_debt_service
    return (cash_flow_before_tax / total_cash_invested) * 100.0
