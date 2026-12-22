"""Cent rounding and allocation moved from the Profit First page into the service."""
import pytest

from rental_platform.models import ProfitFirstInputs
from rental_platform.services.profit_first_service import (
    allocate_cents,
    round_to_cents,
    split_sweep_cents,
)


@pytest.mark.parametrize(
    "monthly, expected",
    [(250.01, (25001, 12500, 12501)), (250.0, (25000, 12500, 12500)), (0, (0, 0, 0))],
)
def test_split_sweep_cents_gives_extra_cent_to_the_25th(monthly, expected):
    assert split_sweep_cents(monthly) == expected


@pytest.mark.parametrize(
    "amount, expected",
    [(0, 0), (0.125, 12), (0.135, 14), (1.005, 100), (60002.4, 6000240), (0.03, 3)],
)
def test_round_to_cents_uses_half_even_on_decimal_text(amount, expected):
    assert round_to_cents(amount) == expected


def test_allocate_cents_gives_remainder_to_largest_fraction():
    taps = ProfitFirstInputs(
        profit_tap_pct=40, owners_pay_tap_pct=30, tax_tap_pct=20, opex_tap_pct=10
    )
    assert allocate_cents(3, taps) == [1, 1, 1, 0]


def test_allocate_cents_ties_go_to_profit_owner_pay_tax_then_opex():
    taps = ProfitFirstInputs(
        profit_tap_pct=25, owners_pay_tap_pct=25, tax_tap_pct=25, opex_tap_pct=25
    )
    assert allocate_cents(1, taps) == [1, 0, 0, 0]
    assert allocate_cents(2, taps) == [1, 1, 0, 0]
    assert allocate_cents(3, taps) == [1, 1, 1, 0]


@pytest.mark.parametrize("gross_cents", [0, 1, 7, 99, 100, 6000240, 123456789])
def test_allocate_cents_always_sums_to_gross(gross_cents):
    taps = ProfitFirstInputs(
        profit_tap_pct=5, owners_pay_tap_pct=15, tax_tap_pct=10, opex_tap_pct=70
    )
    assert sum(allocate_cents(gross_cents, taps)) == gross_cents


def test_allocate_cents_supports_fractional_tap_percentages():
    taps = ProfitFirstInputs(
        profit_tap_pct=0.01, owners_pay_tap_pct=0.01, tax_tap_pct=0.01, opex_tap_pct=99.97
    )
    result = allocate_cents(1000000, taps)
    assert result == [100, 100, 100, 999700]
    assert sum(result) == 1000000
