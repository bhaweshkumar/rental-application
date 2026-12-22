import pytest

from rental_platform.models import DealProfile, PropertyDetails
from rental_platform.services.financing_service import (
    calculate_loan_details,
    calculate_monthly_payment,
)
from rental_platform.services.market_service import (
    apply_market_assumptions,
    get_market_assumptions,
    set_vacancy_override,
)
from rental_platform.services.underwriting_service import (
    calculate_cap_rate,
    calculate_cash_on_cash,
    calculate_dscr,
)


# --- market_service ---

def _deal(phase="Expansion", state="Texas"):
    return DealProfile(property_details=PropertyDetails(market_phase=phase, state=state))


def test_set_vacancy_override_sets_all_shared_fields():
    deal = _deal()
    set_vacancy_override(deal, 12.5)
    prop = deal.property_details

    assert prop.vacancy_pct == 12.5
    assert prop.vacancy_override == 12.5
    assert prop.vacancy_override_pct == 12.5
    assert prop.vacancy_is_override is True
    assert deal.verdict_inputs.vacancy_pct == 12.5
    assert deal.market_assumptions.vacancy_pct == 12.5
    assert deal.market_assumptions.vacancy_is_override is True


def test_set_vacancy_override_zero_is_a_real_override():
    deal = _deal()
    set_vacancy_override(deal, 0.0)

    assert deal.property_details.vacancy_pct == 0.0
    assert deal.property_details.vacancy_is_override is True
    assert deal.verdict_inputs.vacancy_pct == 0.0


def test_set_vacancy_override_survives_market_phase_change():
    deal = _deal("Expansion")
    set_vacancy_override(deal, 3)
    deal.property_details.market_phase = "Recession"
    apply_market_assumptions(deal)

    assert deal.property_details.vacancy_pct == 3
    assert deal.property_details.vacancy_is_override is True


def test_set_vacancy_override_replaces_previous_override():
    deal = _deal()
    set_vacancy_override(deal, 3)
    set_vacancy_override(deal, 9)

    assert deal.property_details.vacancy_pct == 9
    assert deal.verdict_inputs.vacancy_pct == 9


def test_apply_market_assumptions_clears_override_fields_when_implicit():
    deal = _deal("Recession")
    set_vacancy_override(deal, 3)
    deal.property_details.vacancy_is_override = False
    deal.property_details.vacancy_override = None
    deal.property_details.vacancy_override_pct = None
    apply_market_assumptions(deal)

    assert deal.property_details.vacancy_pct == 8
    assert deal.property_details.vacancy_override is None
    assert deal.property_details.vacancy_override_pct is None


def test_apply_market_assumptions_sync_verdict_false_leaves_verdict_untouched():
    deal = _deal("Recession")
    before = deal.verdict_inputs.vacancy_pct
    apply_market_assumptions(deal, sync_verdict=False)

    assert deal.property_details.vacancy_pct == 8
    assert deal.verdict_inputs.vacancy_pct == before


def test_apply_market_assumptions_stores_assumptions_on_deal_and_property():
    deal = _deal()
    result = apply_market_assumptions(deal)

    assert deal.market_assumptions is result
    assert deal.property_details.market_assumptions is result


def test_get_market_assumptions_rejects_unknown_phase():
    with pytest.raises(ValueError, match="Unsupported market phase"):
        get_market_assumptions("Boom", "Texas")


def test_get_market_assumptions_zero_override_is_not_treated_as_missing():
    result = get_market_assumptions("Recession", "Texas", vacancy_override=0)

    assert result.vacancy_pct == 0
    assert result.vacancy_is_override is True


# --- underwriting_service ---

@pytest.mark.parametrize("price", [0, -100000])
def test_cap_rate_non_positive_price_returns_none(price):
    assert calculate_cap_rate(20000, price) is None


def test_cap_rate_zero_noi_is_zero():
    assert calculate_cap_rate(0, 200000) == 0.0


def test_cap_rate_negative_noi_is_negative():
    assert calculate_cap_rate(-10000, 200000) == pytest.approx(-5.0)


@pytest.mark.parametrize("debt", [0, -1000])
def test_dscr_non_positive_debt_service_returns_none(debt):
    assert calculate_dscr(20000, debt) is None


def test_dscr_negative_noi_is_negative():
    assert calculate_dscr(-5000, 10000) == pytest.approx(-0.5)


def test_dscr_boundary_exactly_one():
    assert calculate_dscr(12000, 12000) == pytest.approx(1.0)


@pytest.mark.parametrize("cash", [0, -5000])
def test_cash_on_cash_non_positive_cash_returns_none(cash):
    assert calculate_cash_on_cash(20000, 10000, cash) is None


def test_cash_on_cash_negative_cash_flow_is_negative():
    assert calculate_cash_on_cash(8000, 10000, 50000) == pytest.approx(-4.0)


def test_cash_on_cash_zero_debt_service_is_noi_over_cash():
    assert calculate_cash_on_cash(10000, 0, 100000) == pytest.approx(10.0)


# --- financing_service ---

def test_loan_details_zero_ltv_means_all_cash():
    loan, down, closing = calculate_loan_details(200000, 0, 3)

    assert loan == 0
    assert down == pytest.approx(200000)
    assert closing == pytest.approx(6000)


def test_loan_details_full_ltv_has_no_down_payment():
    loan, down, _ = calculate_loan_details(200000, 100, 0)

    assert loan == pytest.approx(200000)
    assert down == pytest.approx(0)


def test_loan_details_negative_ltv_is_not_validated():
    loan, down, _ = calculate_loan_details(200000, -10, 0)

    assert loan == pytest.approx(-20000)
    assert down == pytest.approx(220000)


def test_loan_details_zero_price_is_all_zero():
    assert calculate_loan_details(0, 80, 3) == (0, 0, 0)


@pytest.mark.parametrize("loan", [0, -50000])
def test_monthly_payment_non_positive_loan_is_zero(loan):
    assert calculate_monthly_payment(loan, 6.0, 30) == 0.0


def test_monthly_payment_zero_rate_zero_term_returns_full_loan():
    assert calculate_monthly_payment(120000, 0.0, 0) == pytest.approx(120000)


def test_monthly_payment_zero_rate_negative_term_returns_full_loan():
    assert calculate_monthly_payment(120000, 0.0, -5) == pytest.approx(120000)


def test_monthly_payment_zero_term_with_rate_returns_full_loan():
    assert calculate_monthly_payment(120000, 6.0, 0) == pytest.approx(120000)


def test_monthly_payment_keyword_rate_overrides_positional():
    assert calculate_monthly_payment(
        100000, 0.0, 30, annual_interest_rate_pct=6.0
    ) == pytest.approx(calculate_monthly_payment(100000, 6.0, 30))


@pytest.mark.xfail(
    strict=True,
    reason="negative term with nonzero rate returns a negative payment (-1719.94), unvalidated",
)
def test_monthly_payment_negative_term_with_rate_is_not_negative():
    assert calculate_monthly_payment(120000, 6.0, -5) >= 0
