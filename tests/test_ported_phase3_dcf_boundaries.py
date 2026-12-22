import pytest

from rental_platform.models import DcfAssumptions, ProformaAssumptions
from rental_platform.services.dcf_service import calculate_dcf
from rental_platform.services.proforma_service import generate_proforma


def proforma(years=5, debt=12000, rent=24000, opex=9120, vacancy=5):
    return generate_proforma(rent, opex, vacancy, debt, ProformaAssumptions(holding_period_years=years))


def dcf(assumptions=None, cash=100000, loan=120000, rate=0, term=10, years=None, debt=12000):
    assumptions = assumptions or DcfAssumptions()
    years = years if years is not None else proforma(assumptions.holding_period_years, debt)
    return calculate_dcf(years, assumptions, cash, loan, rate, term)


def test_financed_defaults_available():
    result = dcf()
    final = proforma()[-1]
    assert result.status == "available"
    assert result.terminal_sale_value == pytest.approx(final.noi / 0.05)
    # 0% loan, 10y term, 5y held: half of principal remains
    assert result.outstanding_loan_principal == pytest.approx(60000)
    assert result.terminal_proceeds == pytest.approx(result.terminal_sale_value - 60000)
    assert result.net_present_value is not None
    assert result.irr_pct is not None
    assert len(result.years) == 5


@pytest.mark.parametrize("years", [1, 10])
def test_holding_period_boundaries(years):
    rows = proforma(years)
    result = dcf(DcfAssumptions(holding_period_years=years), years=rows)
    assert len(rows) == years
    assert len(result.years) == years
    assert result.years[-1].terminal_proceeds == result.terminal_proceeds


def test_missing_initial_cash_unavailable():
    result = dcf(cash=None)
    assert result.net_present_value is None
    assert result.irr_pct is None
    assert any("initial_cash_required" in r for r in result.reasons)
    assert result.status != "available"


def test_zero_initial_cash_irr_unavailable():
    result = dcf(cash=0)
    assert result.irr_pct is None
    assert any("IRR is unavailable" in r for r in result.reasons)
    assert result.status != "available"


def test_discount_rate_above_100_allowed():
    result = dcf(DcfAssumptions(5, 125.0, 5.0))
    assert result.net_present_value is not None


def test_exit_cap_small_positive_ok():
    result = dcf(DcfAssumptions(5, 5.0, 0.001))
    assert result.terminal_sale_value is not None


def test_exit_cap_zero_rejected():
    with pytest.raises(ValueError, match="exit_cap_rate_pct"):
        dcf(DcfAssumptions(5, 5.0, 0.0))


def test_cash_purchase_with_changed_rates():
    result = dcf(DcfAssumptions(5, 10, 8), loan=0, debt=0)
    final = proforma(debt=0)[-1]
    assert result.outstanding_loan_principal == 0
    assert result.terminal_sale_value == pytest.approx(final.noi / 0.08)
    assert result.net_present_value is not None
    assert all(y.present_value is not None for y in result.years)


@pytest.mark.parametrize("loan", [None, -1])
def test_unknown_or_invalid_loan(loan):
    if loan is None:
        result = dcf(loan=None)
        assert result.terminal_proceeds is None
        assert result.net_present_value is None
        assert result.irr_pct is None
        assert result.reasons
        assert result.status != "available"
    else:
        with pytest.raises(ValueError, match="loan_amount"):
            dcf(loan=loan)


@pytest.mark.parametrize("opex", [28800, 40000])
def test_nonpositive_noi_still_projects(opex):
    rows = proforma(opex=opex, vacancy=0)
    assert len(rows) == 5
    assert all(r.noi <= 0 for r in rows)
