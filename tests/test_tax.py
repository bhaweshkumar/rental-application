from dataclasses import asdict

import pytest
from rental_platform.services.tax_service import calculate_depreciation
from rental_platform.models import TaxOptimizationInputs, TaxOptimizationOutputs

# Depreciable basis (Purchase Price - Land Value). Assume 80% for this test.
PURCHASE_PRICE = 500000
IMPROVEMENT_BASIS = PURCHASE_PRICE * 0.8 # A common rule of thumb is 80% improvement, 20% land.
RESIDENTIAL_DEPRECIATION_YEARS = 27.5

def test_calculate_standard_depreciation():
    """Tests depreciation without cost segregation."""
    inputs = TaxOptimizationInputs(enable_cost_segregation=False)
    outputs = calculate_depreciation(IMPROVEMENT_BASIS, RESIDENTIAL_DEPRECIATION_YEARS, inputs)

    assert outputs.year_1_bonus_depreciation == 0
    # Standard SL depreciation for year 1
    expected_std_dep = IMPROVEMENT_BASIS / RESIDENTIAL_DEPRECIATION_YEARS
    assert outputs.total_year_1_depreciation == pytest.approx(expected_std_dep)
    assert outputs.annual_std_depreciation_after_y1 == pytest.approx(expected_std_dep)

def test_calculate_accelerated_depreciation_with_cost_seg():
    """Tests depreciation with cost segregation and 100% bonus depreciation."""
    inputs = TaxOptimizationInputs(
        enable_cost_segregation=True,
        cost_seg_5_year_pct=20, # 20% of basis is 5-year property
        cost_seg_15_year_pct=10, # 10% of basis is 15-year property
    )
    outputs = calculate_depreciation(IMPROVEMENT_BASIS, RESIDENTIAL_DEPRECIATION_YEARS, inputs)

    # Calculate expected bonus depreciation
    cost_seg_5_year_value = IMPROVEMENT_BASIS * (inputs.cost_seg_5_year_pct / 100.0)
    cost_seg_15_year_value = IMPROVEMENT_BASIS * (inputs.cost_seg_15_year_pct / 100.0)
    expected_bonus_depreciation = cost_seg_5_year_value + cost_seg_15_year_value
    assert outputs.year_1_bonus_depreciation == pytest.approx(expected_bonus_depreciation)

    # Calculate remaining basis and its depreciation
    remaining_basis = IMPROVEMENT_BASIS - expected_bonus_depreciation
    expected_std_dep_on_remainder = remaining_basis / RESIDENTIAL_DEPRECIATION_YEARS
    assert outputs.year_1_standard_depreciation == pytest.approx(expected_std_dep_on_remainder)
    
    # Total Y1 depreciation
    expected_total_y1_dep = expected_bonus_depreciation + expected_std_dep_on_remainder
    assert outputs.total_year_1_depreciation == pytest.approx(expected_total_y1_dep)

    # Ongoing depreciation for years 2+
    assert outputs.annual_std_depreciation_after_y1 == pytest.approx(expected_std_dep_on_remainder)
    assert outputs.remaining_basis_for_std_dep == pytest.approx(remaining_basis)


@pytest.mark.parametrize("basis", [None, 0, -1])
def test_missing_or_nonpositive_improvement_basis_is_unavailable(basis):
    result = calculate_depreciation(basis, 27.5, TaxOptimizationInputs())
    assert result.status == "unavailable"
    assert result.total_year_1_depreciation is None
    assert any("improvement_basis" in reason for reason in result.reasons)


@pytest.mark.parametrize("basis", [float("nan"), float("inf"), True, "100"])
def test_invalid_improvement_basis_is_rejected(basis):
    result = calculate_depreciation(basis, 27.5, TaxOptimizationInputs())
    assert result.status == "invalid"
    assert result.total_year_1_depreciation is None
    assert any("improvement_basis" in reason for reason in result.reasons)


@pytest.mark.parametrize("period", [0, -1, float("nan"), float("inf")])
def test_invalid_depreciation_period_is_rejected(period):
    result = calculate_depreciation(IMPROVEMENT_BASIS, period, TaxOptimizationInputs())
    assert result.status == "invalid"
    assert result.total_year_1_depreciation is None
    assert any("depreciation_period_years" in reason for reason in result.reasons)


@pytest.mark.parametrize("purchase_price", [None, 0, -1])
def test_missing_or_nonpositive_purchase_basis_is_unavailable(purchase_price):
    from rental_platform.services.tax_service import calculate_depreciation_from_purchase

    result = calculate_depreciation_from_purchase(
        purchase_price, 20, 27.5, TaxOptimizationInputs()
    )
    assert result.status == "unavailable"
    assert result.total_year_1_depreciation is None
    assert any("purchase_price" in reason for reason in result.reasons)


@pytest.mark.parametrize("land_pct", [-1, 101, float("nan"), float("inf")])
def test_invalid_land_percentage_is_rejected(land_pct):
    from rental_platform.services.tax_service import calculate_depreciation_from_purchase

    result = calculate_depreciation_from_purchase(
        PURCHASE_PRICE, land_pct, 27.5, TaxOptimizationInputs()
    )
    assert result.status == "invalid"
    assert result.total_year_1_depreciation is None
    assert any("land_value_pct" in reason for reason in result.reasons)


@pytest.mark.parametrize("field", ["cost_seg_5_year_pct", "cost_seg_15_year_pct"])
@pytest.mark.parametrize("value", [-1, 101, float("nan"), float("inf")])
def test_invalid_cost_seg_percentage_is_rejected(field, value):
    inputs = TaxOptimizationInputs(enable_cost_segregation=True)
    setattr(inputs, field, value)
    result = calculate_depreciation(IMPROVEMENT_BASIS, 27.5, inputs)
    assert result.status == "invalid"
    assert result.total_year_1_depreciation is None
    assert any(field in reason for reason in result.reasons)


def test_cost_seg_allocation_sum_above_100_is_rejected():
    inputs = TaxOptimizationInputs(
        enable_cost_segregation=True, cost_seg_5_year_pct=60, cost_seg_15_year_pct=41
    )
    result = calculate_depreciation(IMPROVEMENT_BASIS, 27.5, inputs)
    assert result.status == "invalid"
    assert result.total_year_1_depreciation is None
    assert any("cost_seg_5_year_pct" in reason and "cost_seg_15_year_pct" in reason
               for reason in result.reasons)


@pytest.mark.parametrize("field", ["cost_seg_5_year_pct", "cost_seg_15_year_pct"])
def test_missing_cost_seg_allocation_is_unavailable(field):
    inputs = TaxOptimizationInputs(enable_cost_segregation=True)
    setattr(inputs, field, None)
    result = calculate_depreciation(IMPROVEMENT_BASIS, 27.5, inputs)
    assert result.status == "unavailable"
    assert result.total_year_1_depreciation is None
    assert any(field in reason for reason in result.reasons)


def test_cost_seg_boundary_is_labeled_as_estimate():
    inputs = TaxOptimizationInputs(
        enable_cost_segregation=True, cost_seg_5_year_pct=100, cost_seg_15_year_pct=0
    )
    result = calculate_depreciation(IMPROVEMENT_BASIS, 27.5, inputs)
    assert result.status == "available"
    assert result.total_year_1_depreciation == IMPROVEMENT_BASIS
    assert result.remaining_basis_for_std_dep == 0
    assert "estimat" in result.label.lower()
    assert "not tax" in result.label.lower()


def test_cost_seg_full_allocation_never_produces_negative_remaining_basis():
    inputs = TaxOptimizationInputs(
        enable_cost_segregation=True, cost_seg_5_year_pct=0.1, cost_seg_15_year_pct=99.9
    )
    result = calculate_depreciation(IMPROVEMENT_BASIS, 27.5, inputs)
    assert result.remaining_basis_for_std_dep == 0
    assert result.year_1_standard_depreciation == 0
    assert result.total_year_1_depreciation == IMPROVEMENT_BASIS


def test_result_remains_compatible_with_persisted_tax_output_model():
    result = calculate_depreciation(IMPROVEMENT_BASIS, 27.5, TaxOptimizationInputs())
    restored = TaxOptimizationOutputs(**asdict(result))
    assert restored.total_year_1_depreciation == pytest.approx(IMPROVEMENT_BASIS / 27.5)


@pytest.mark.parametrize(("land_pct", "expected_status", "expected_amount"), [
    (0, "available", PURCHASE_PRICE / 27.5),
    (100, "unavailable", None),
    (None, "unavailable", None),
])
def test_land_boundaries_and_unknown(land_pct, expected_status, expected_amount):
    from rental_platform.services.tax_service import calculate_depreciation_from_purchase

    result = calculate_depreciation_from_purchase(
        PURCHASE_PRICE, land_pct, 27.5, TaxOptimizationInputs()
    )
    assert result.status == expected_status
    if expected_amount is None:
        assert result.total_year_1_depreciation is None
    else:
        assert result.total_year_1_depreciation == pytest.approx(expected_amount)