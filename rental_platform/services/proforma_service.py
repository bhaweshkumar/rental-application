"""Proforma projection service."""
import math
from numbers import Real
from typing import List, Optional

from rental_platform.models import ProformaAssumptions, ProformaYear


def generate_proforma(
    initial_gross_rent: Optional[float],
    initial_opex: Optional[float],
    vacancy_pct: Optional[float],
    annual_debt_service: Optional[float],
    assumptions: Optional[ProformaAssumptions],
) -> List[ProformaYear]:
    """Generate projections, or return an empty list when they are unavailable.

    Unknown or invalid holding-period and growth assumptions are rejected.
    """
    if not isinstance(assumptions, ProformaAssumptions):
        raise ValueError("assumptions must be provided")
    years = assumptions.holding_period_years
    if isinstance(years, bool) or not isinstance(years, int) or not 1 <= years <= 10:
        raise ValueError("holding_period_years must be an integer from 1 to 10")

    def validate_nonnegative(field: str, value: object, maximum: Optional[float] = None) -> None:
        if (
            isinstance(value, bool)
            or not isinstance(value, Real)
            or not math.isfinite(value)
            or value < 0
            or (maximum is not None and value > maximum)
        ):
            bounds = f" between 0 and {maximum}" if maximum is not None else " nonnegative"
            raise ValueError(f"{field} must be a finite{bounds} number")

    validate_nonnegative("rent_growth_pct", assumptions.rent_growth_pct)
    validate_nonnegative("expense_growth_pct", assumptions.expense_growth_pct)

    inputs = {
        "initial_gross_rent": initial_gross_rent,
        "initial_opex": initial_opex,
        "vacancy_pct": vacancy_pct,
        "annual_debt_service": annual_debt_service,
    }
    for field, value in inputs.items():
        if value is not None:
            validate_nonnegative(field, value, 100 if field == "vacancy_pct" else None)
    if (
        initial_gross_rent is None
        or initial_opex is None
        or vacancy_pct is None
        or annual_debt_service is None
    ):
        return []

    proforma_years = []
    current_gpr = initial_gross_rent
    current_opex = initial_opex

    for year in range(1, assumptions.holding_period_years + 1):
        if year > 1:
            current_gpr *= (1 + assumptions.rent_growth_pct / 100.0)
            current_opex *= (1 + assumptions.expense_growth_pct / 100.0)
            if not math.isfinite(current_gpr) or not math.isfinite(current_opex):
                return []

        vacancy_loss = current_gpr * (vacancy_pct / 100.0)
        egi = current_gpr - vacancy_loss
        noi = egi - current_opex
        if not all(math.isfinite(value) for value in (vacancy_loss, egi, noi)):
            return []
        cfbt = noi - annual_debt_service
        if not math.isfinite(cfbt):
            return []

        proforma_years.append(
            ProformaYear(
                year=year,
                gross_potential_rent=current_gpr,
                vacancy_loss=vacancy_loss,
                effective_gross_income=egi,
                operating_expenses=current_opex,
                noi=noi,
                debt_service=annual_debt_service,
                cash_flow_before_tax=cfbt,
            )
        )

    return proforma_years
