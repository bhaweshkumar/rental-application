import pytest

from rental_platform.models import ProfitFirstInputs, ProfitFirstOutputs
from rental_platform.services.profit_first_service import (
    calculate_profit_first_allocations,
)


def _taps(
    *,
    profit: int = 10,
    owners_pay: int = 20,
    tax: int = 15,
    opex: int = 55,
) -> ProfitFirstInputs:
    return ProfitFirstInputs(
        profit_tap_pct=profit,
        owners_pay_tap_pct=owners_pay,
        tax_tap_pct=tax,
        opex_tap_pct=opex,
    )


def test_allocates_gross_income_exactly_by_all_four_taps():
    result = calculate_profit_first_allocations(60_000, _taps())

    assert result.profit_allocation == 6_000
    assert result.owners_pay_allocation == 12_000
    assert result.tax_allocation == 9_000
    assert result.opex_allocation == 33_000
    assert sum(
        (
            result.profit_allocation,
            result.owners_pay_allocation,
            result.tax_allocation,
            result.opex_allocation,
        )
    ) == 60_000


@pytest.mark.parametrize(
    "taps",
    [
        _taps(profit=10, owners_pay=20, tax=15, opex=54),
        _taps(profit=10, owners_pay=20, tax=15, opex=56),
    ],
)
def test_rejects_tap_totals_other_than_100(taps):
    with pytest.raises(ValueError, match="100"):
        calculate_profit_first_allocations(60_000, taps)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("profit_tap_pct", -1),
        ("profit_tap_pct", 101),
        ("owners_pay_tap_pct", -1),
        ("owners_pay_tap_pct", 101),
        ("tax_tap_pct", -1),
        ("tax_tap_pct", 101),
        ("opex_tap_pct", -1),
        ("opex_tap_pct", 101),
    ],
)
def test_rejects_taps_outside_zero_to_100_with_field_specific_error(field, value):
    percentages = {
        "profit_tap_pct": 10,
        "owners_pay_tap_pct": 20,
        "tax_tap_pct": 15,
        "opex_tap_pct": 55,
    }
    percentages[field] = value
    with pytest.raises(ValueError, match=field):
        calculate_profit_first_allocations(
            60_000,
            ProfitFirstInputs(**percentages),
        )


@pytest.mark.parametrize("field", [
    "profit_tap_pct", "owners_pay_tap_pct", "tax_tap_pct", "opex_tap_pct",
])
@pytest.mark.parametrize("value", [True, False])
def test_rejects_boolean_taps(field, value):
    taps = _taps()
    setattr(taps, field, value)
    if field == "opex_tap_pct":
        taps.profit_tap_pct = 100 - taps.owners_pay_tap_pct - taps.tax_tap_pct - value
    else:
        taps.opex_tap_pct = 100 - taps.profit_tap_pct - taps.owners_pay_tap_pct - taps.tax_tap_pct
    with pytest.raises(ValueError, match=field):
        calculate_profit_first_allocations(60_000, taps)


@pytest.mark.parametrize(
    "taps",
    [
        _taps(profit=100, owners_pay=0, tax=0, opex=0),
        _taps(profit=0, owners_pay=0, tax=0, opex=100),
    ],
)
def test_accepts_tap_boundaries_when_total_is_100(taps):
    result = calculate_profit_first_allocations(60_000, taps)

    assert sum(
        (
            result.profit_allocation,
            result.owners_pay_allocation,
            result.tax_allocation,
            result.opex_allocation,
        )
    ) == 60_000


def test_accepts_decimal_taps_that_total_exactly_100():
    taps = _taps(profit=10.98, owners_pay=1.47, tax=1.12, opex=86.43)
    assert calculate_profit_first_allocations(60_000, taps).opex_allocation == pytest.approx(51_858)


def test_unknown_gross_income_makes_all_allocation_guidance_unavailable():
    result = calculate_profit_first_allocations(None, _taps(), true_opex=20_000)

    assert result.profit_allocation is None
    assert result.owners_pay_allocation is None
    assert result.tax_allocation is None
    assert result.opex_allocation is None
    assert result.opex_limit is None
    assert result.opex_status == "unavailable"
    assert result.monthly_sweeps is None
    assert result.twice_monthly_sweeps is None


def test_zero_gross_income_produces_zero_allocations():
    result = calculate_profit_first_allocations(0, _taps(), true_opex=0)

    assert result.profit_allocation == 0
    assert result.owners_pay_allocation == 0
    assert result.tax_allocation == 0
    assert result.opex_allocation == 0
    assert result.opex_limit == 0
    assert result.opex_status == "Within modeled limit"


def test_profit_first_output_amounts_default_to_unavailable():
    result = ProfitFirstOutputs()

    assert result.profit_allocation is None
    assert result.owners_pay_allocation is None
    assert result.tax_allocation is None
    assert result.opex_allocation is None
    assert result.opex_limit is None
    assert result.opex_status == "unavailable"


@pytest.mark.parametrize(
    "gross_income",
    [True, False, -1, float("inf"), float("-inf"), float("nan")],
)
def test_rejects_boolean_negative_or_non_finite_gross_income(gross_income):
    with pytest.raises(ValueError, match="gross_income"):
        calculate_profit_first_allocations(gross_income, _taps())


@pytest.mark.parametrize(
    "true_opex",
    [True, False, -1, float("inf"), float("-inf"), float("nan")],
)
def test_rejects_boolean_negative_or_non_finite_true_opex(true_opex):
    with pytest.raises(ValueError, match="true_opex"):
        calculate_profit_first_allocations(60_000, _taps(), true_opex=true_opex)


@pytest.mark.parametrize(
    ("true_opex", "expected_status"),
    [
        (25_000, "Within modeled limit"),
        (33_000, "Within modeled limit"),
        (33_001, "Operationally Bloated"),
    ],
)
def test_compares_true_opex_to_annual_tap_limit(true_opex, expected_status):
    result = calculate_profit_first_allocations(
        60_000, _taps(), true_opex=true_opex
    )

    assert result.opex_limit == 33_000
    assert result.opex_status == expected_status


def test_unknown_true_opex_keeps_limit_but_marks_status_unavailable():
    result = calculate_profit_first_allocations(60_000, _taps())

    assert result.opex_limit == 33_000
    assert result.opex_status == "unavailable"


def test_monthly_and_twice_monthly_sweep_totals_match_annual_allocations():
    result = calculate_profit_first_allocations(60_000, _taps(), true_opex=25_000)
    annual_allocations = {
        "profit": result.profit_allocation,
        "owners_pay": result.owners_pay_allocation,
        "tax": result.tax_allocation,
        "opex": result.opex_allocation,
    }

    assert set(result.monthly_sweeps) == set(annual_allocations)
    assert set(result.twice_monthly_sweeps) == {"10th", "25th"}
    for bucket, annual_amount in annual_allocations.items():
        assert result.monthly_sweeps[bucket] == pytest.approx(annual_amount / 12)
        assert (
            result.twice_monthly_sweeps["10th"][bucket]
            + result.twice_monthly_sweeps["25th"][bucket]
        ) == pytest.approx(result.monthly_sweeps[bucket])
