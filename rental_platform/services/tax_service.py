"""Tax optimization and depreciation service."""
import math
from numbers import Real

from rental_platform.models import TaxOptimizationInputs, TaxOptimizationOutputs


_LABEL = (
    "Estimated depreciation for planning only; not tax advice or tax savings. "
    "Cost segregation assumes 100% first-year bonus depreciation where applicable."
)
_OUTPUT_FIELDS = (
    "year_1_bonus_depreciation",
    "year_1_standard_depreciation",
    "total_year_1_depreciation",
    "remaining_basis_for_std_dep",
    "annual_std_depreciation_after_y1",
)


class DepreciationResult(TaxOptimizationOutputs):
    status: str
    reasons: list[str]
    label: str


def _result(status: str, reasons: list[str], **values: float) -> DepreciationResult:
    # Keep metadata out of dataclass serialization until the domain model is extended.
    result = DepreciationResult(**{name: values.get(name) for name in _OUTPUT_FIELDS})
    result.status = status
    result.reasons = reasons
    result.label = _LABEL
    return result


def _finite_number(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, Real):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def calculate_depreciation_from_purchase(
    purchase_price: float | None,
    land_value_pct: float | None,
    depreciation_period_years: float | None,
    inputs: TaxOptimizationInputs,
) -> DepreciationResult:
    """Derive improvement basis from purchase price and an explicit land percentage."""
    if purchase_price is None:
        return _result("unavailable", ["purchase_price is required"])
    if not _finite_number(purchase_price):
        return _result("invalid", ["purchase_price must be a finite number"])
    if purchase_price <= 0:
        return _result("unavailable", ["purchase_price must be positive"])
    if land_value_pct is None:
        return _result("unavailable", ["land_value_pct is required"])
    if not _finite_number(land_value_pct) or not 0 <= land_value_pct <= 100:
        return _result("invalid", ["land_value_pct must be between 0 and 100"])
    improvement_basis = purchase_price * (1 - land_value_pct / 100.0)
    return calculate_depreciation(improvement_basis, depreciation_period_years, inputs)


def calculate_depreciation(
    improvement_basis: float | None,
    depreciation_period_years: float | None,
    inputs: TaxOptimizationInputs,
) -> DepreciationResult:
    """Estimate depreciation, distinguishing unavailable and invalid inputs."""
    if improvement_basis is None:
        return _result("unavailable", ["improvement_basis is required"])
    if not _finite_number(improvement_basis):
        return _result("invalid", ["improvement_basis must be a finite number"])
    if improvement_basis <= 0:
        return _result("unavailable", ["improvement_basis must be positive"])
    if depreciation_period_years is None:
        return _result("unavailable", ["depreciation_period_years is required"])
    if not _finite_number(depreciation_period_years) or depreciation_period_years <= 0:
        return _result("invalid", ["depreciation_period_years must be positive and finite"])

    if not inputs.enable_cost_segregation:
        annual_depreciation = improvement_basis / depreciation_period_years
        if not math.isfinite(annual_depreciation):
            return _result("invalid", ["inputs produce non-finite depreciation"])
        return _result(
            "available", [],
            year_1_bonus_depreciation=0,
            year_1_standard_depreciation=annual_depreciation,
            total_year_1_depreciation=annual_depreciation,
            remaining_basis_for_std_dep=improvement_basis,
            annual_std_depreciation_after_y1=annual_depreciation,
        )

    for field in ("cost_seg_5_year_pct", "cost_seg_15_year_pct"):
        value = getattr(inputs, field)
        if value is None:
            return _result("unavailable", [f"{field} is required"])
        if not _finite_number(value) or not 0 <= value <= 100:
            return _result("invalid", [f"{field} must be between 0 and 100"])
    if inputs.cost_seg_5_year_pct + inputs.cost_seg_15_year_pct > 100:
        return _result(
            "invalid", ["cost_seg_5_year_pct and cost_seg_15_year_pct must sum to at most 100"]
        )

    allocation = inputs.cost_seg_5_year_pct + inputs.cost_seg_15_year_pct
    bonus_depreciation = improvement_basis * (allocation / 100.0)
    remaining_basis = improvement_basis - bonus_depreciation
    std_dep_on_remainder = remaining_basis / depreciation_period_years

    if not all(math.isfinite(value) for value in (
        bonus_depreciation, remaining_basis, std_dep_on_remainder,
        bonus_depreciation + std_dep_on_remainder,
    )):
        return _result("invalid", ["inputs produce non-finite depreciation"])

    return _result(
        "available", [],
        year_1_bonus_depreciation=bonus_depreciation,
        year_1_standard_depreciation=std_dep_on_remainder,
        total_year_1_depreciation=bonus_depreciation + std_dep_on_remainder,
        remaining_basis_for_std_dep=remaining_basis,
        annual_std_depreciation_after_y1=std_dep_on_remainder,
    )
