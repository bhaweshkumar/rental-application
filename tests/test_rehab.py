import pytest
from rental_platform.services.rehab_service import calculate_rehab_costs

# To run these tests, install pytest (`pip install pytest`) and run `pytest` from the root directory.

@pytest.mark.parametrize(
    "sq_ft, rehab_level, contingency_pct, expected_base, expected_contingency, expected_total",
    [
        (1000, "Light (Cosmetic/Paint)", 10, 20000, 2000, 22000),
        (2000, "Medium (Systems/Plumbing)", 15, 75000, 11250, 86250),
        (1500, "Heavy (Gut/Studs)", 20, 97500, 19500, 117000),
        (1000, "None", 10, 0, 0, 0),
    ],
)
def test_calculate_rehab_costs(sq_ft, rehab_level, contingency_pct, expected_base, expected_contingency, expected_total):
    """Tests the calculate_rehab_costs function with various inputs."""
    base_cost, contingency_amt, total_budget = calculate_rehab_costs(sq_ft, rehab_level, contingency_pct)

    assert base_cost == pytest.approx(expected_base)
    assert contingency_amt == pytest.approx(expected_contingency)
    assert total_budget == pytest.approx(expected_total)


def test_zero_square_footage_is_unavailable():
    assert calculate_rehab_costs(0, "Light (Cosmetic/Paint)", 10) is None


def test_missing_rehab_level_is_unavailable():
    assert calculate_rehab_costs(1000, None, 10) is None


def test_negative_square_footage_is_invalid():
    with pytest.raises(ValueError, match="square footage cannot be negative"):
        calculate_rehab_costs(-1, "Light (Cosmetic/Paint)", 10)


@pytest.mark.parametrize("contingency_pct", [-1, 101])
def test_contingency_outside_zero_to_one_hundred_percent_is_invalid(contingency_pct):
    with pytest.raises(ValueError, match="contingency must be between 0 and 100"):
        calculate_rehab_costs(1000, "Light (Cosmetic/Paint)", contingency_pct)


def test_one_hundred_percent_contingency_is_valid():
    assert calculate_rehab_costs(1000, "Light (Cosmetic/Paint)", 100) == (
        20000,
        20000,
        40000,
    )


def test_unknown_rehab_level_is_invalid():
    with pytest.raises(ValueError, match="unknown rehab level"):
        calculate_rehab_costs(1200, "Invalid Level", 10)


def test_explicit_zero_rehab_level_is_a_valid_zero_cost():
    assert calculate_rehab_costs(1200, "None", 10) == (0, 0, 0)
