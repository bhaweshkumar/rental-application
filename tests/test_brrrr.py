import pytest
from dataclasses import asdict
from rental_platform.services.brrrr_service import calculate_brrrr_metrics
from rental_platform.models import BrrrrMetrics

# Test cases: (purchase_price, total_rehab_budget, arv, refi_ltv_pct, expected_metrics)
test_cases = [
    (200000, 50000, 350000, 75, BrrrrMetrics(all_in_cost=250000, equity_capture=100000, refi_loan_amount=262500, cash_out_proceeds=12500)),
    (200000, 50000, 300000, 75, BrrrrMetrics(all_in_cost=250000, equity_capture=50000, refi_loan_amount=225000, cash_out_proceeds=-25000)),
    (250000, 50000, 300000, 80, BrrrrMetrics(all_in_cost=300000, equity_capture=0, refi_loan_amount=240000, cash_out_proceeds=-60000)),
    (250000, 0, 300000, 75, BrrrrMetrics(all_in_cost=250000, equity_capture=50000, refi_loan_amount=225000, cash_out_proceeds=-25000)),
    (200000, 50000, 225000, 75, BrrrrMetrics(all_in_cost=250000, equity_capture=-25000, refi_loan_amount=168750, cash_out_proceeds=-81250)),
]

@pytest.mark.parametrize("purchase_price, total_rehab_budget, arv, refi_ltv_pct, expected", test_cases)
def test_calculate_brrrr_metrics(purchase_price, total_rehab_budget, arv, refi_ltv_pct, expected):
    """Tests the calculate_brrrr_metrics function for various scenarios."""
    result = calculate_brrrr_metrics(purchase_price, total_rehab_budget, arv, refi_ltv_pct)
    
    assert asdict(result) == pytest.approx(asdict(expected))


def test_unknown_arv_leaves_arv_dependent_metrics_unavailable():
    result = calculate_brrrr_metrics(100000, 20000, None, 75)

    assert result == BrrrrMetrics(
        all_in_cost=120000,
        equity_capture=None,
        refi_loan_amount=None,
        cash_out_proceeds=None,
    )


def test_explicit_zero_arv_is_retained_and_calculated():
    result = calculate_brrrr_metrics(100000, 20000, 0, 75)

    assert result == BrrrrMetrics(
        all_in_cost=120000,
        equity_capture=-120000,
        refi_loan_amount=0,
        cash_out_proceeds=-120000,
    )


@pytest.mark.parametrize(
    ("purchase_price", "total_rehab_budget"),
    [(None, 20000), (100000, None)],
)
def test_unknown_required_cost_inputs_make_dependent_results_unavailable(
    purchase_price, total_rehab_budget
):
    result = calculate_brrrr_metrics(purchase_price, total_rehab_budget, 300000, 75)

    assert result.all_in_cost is None
    assert result.equity_capture is None
    assert result.refi_loan_amount == 225000
    assert result.cash_out_proceeds is None


def test_unknown_ltv_leaves_refinance_results_unavailable():
    result = calculate_brrrr_metrics(100000, 20000, 300000, None)

    assert result.all_in_cost == 120000
    assert result.equity_capture == 180000
    assert result.refi_loan_amount is None
    assert result.cash_out_proceeds is None


@pytest.mark.parametrize(
    ("purchase_price", "total_rehab_budget", "arv", "ltv"),
    [
        (100000, 20000, 300000, -1),
        (100000, 20000, 300000, 101),
        (0, 20000, 300000, 75),
        (-1, 20000, 300000, 75),
        (100000, -1, 300000, 75),
        (100000, 20000, -1, 75),
    ],
)
def test_invalid_brrrr_inputs_are_rejected(
    purchase_price, total_rehab_budget, arv, ltv
):
    with pytest.raises(ValueError):
        calculate_brrrr_metrics(purchase_price, total_rehab_budget, arv, ltv)