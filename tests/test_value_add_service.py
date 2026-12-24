import pytest

from rental_platform.services.value_add_service import calculate_value_add as calc


def run(**kw):
    base = dict(sq_ft=1500, purchase_price=200000, rehab_rate_per_sqft=20, contingency_pct=10,
                arv=250000, refinance_ltv_pct=75, purchase_mode="financed",
                down_payment=40000, closing_costs=5000, rent_ready_repairs=None)
    base.update(kw)
    return calc(**base)


def test_light():
    r = run()
    assert (r.base_rehab, r.contingency, r.total_rehab) == (30000, 3000, 33000)
    assert (r.all_in_cost, r.equity_capture) == (233000, 17000)
    assert r.refi_loan == 187500 and r.cash_out == -45500
    assert r.total_capital_needed == 40000 + 5000 + 33000
    assert r.status == "available" and r.missing == []


def test_heavy():
    r = run(sq_ft=2000, purchase_price=150000, rehab_rate_per_sqft=70, contingency_pct=15, arv=300000)
    assert (r.total_rehab, r.all_in_cost, r.equity_capture) == (161000, 311000, -11000)


def test_custom_rate():
    assert run(rehab_rate_per_sqft=37.5, contingency_pct=0).total_rehab == 56250


def test_explicit_zero_rehab():
    r = run(rehab_rate_per_sqft=0)
    assert r.total_rehab == 0 and r.all_in_cost == 200000


def test_sq_ft_unknown():
    r = run(sq_ft=None)
    assert r.total_rehab is None and r.all_in_cost is None and r.equity_capture is None
    assert r.refi_loan == 187500 and "sq_ft" in r.missing and r.status == "partial"


def test_arv_unknown_vs_zero():
    r = run(arv=None)
    assert r.equity_capture is None and r.refi_loan is None and r.all_in_cost == 233000
    assert "arv" in r.missing and not r.warnings
    z = run(arv=0)
    assert z.equity_capture == -233000 and z.refi_loan == 0 and z.warnings


@pytest.mark.parametrize("ltv", [0, 100])
def test_ltv_valid(ltv):
    assert run(refinance_ltv_pct=ltv).refi_loan == 250000 * ltv / 100


@pytest.mark.parametrize("kw", [{"refinance_ltv_pct": 101}, {"refinance_ltv_pct": -1},
                                {"sq_ft": -1}, {"rehab_rate_per_sqft": -1},
                                {"contingency_pct": 101}, {"contingency_pct": -1}, {"arv": -1}])
def test_invalid(kw):
    with pytest.raises(ValueError):
        run(**kw)


def test_cash_capital():
    assert run(purchase_mode="cash").total_capital_needed == 200000 + 5000 + 33000


def test_closing_unknown_only_capital():
    r = run(closing_costs=None)
    assert r.total_capital_needed is None and r.equity_capture == 17000
    assert "closing_costs" in r.missing


def test_overlap_warning():
    assert run(rent_ready_repairs=1000).warnings
    assert not run(rent_ready_repairs=0).warnings
    assert not run(rent_ready_repairs=1000, rehab_rate_per_sqft=0).warnings


@pytest.mark.parametrize("price", [0, None])
@pytest.mark.parametrize("mode", ["cash", "financed"])
def test_price_unknown_or_zero(price, mode):
    r = run(purchase_price=price, purchase_mode=mode)
    assert "purchase_price" in r.missing
    assert (r.all_in_cost, r.equity_capture, r.refi_loan, r.cash_out) == (None,) * 4
    assert r.total_rehab == 33000
    assert r.total_capital_needed is None  # unknown price: unavailable in either mode, never a partial sum


def test_all_unknown_unavailable():
    r = calc(None, None, None, None, None, None, "financed", None, None, None)
    assert r.status == "unavailable" and r.total_rehab is None


def test_financed_unknown_price_capital_unavailable():
    r = run(purchase_price=None, down_payment=0.0, closing_costs=3000)
    assert r.total_capital_needed is None and "purchase_price" in r.missing
