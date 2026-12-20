import pytest
from streamlit.testing.v1 import AppTest

from rental_platform.models import DcfAssumptions, DealProfile
from rental_platform.services.dcf_service import calculate_dcf
from rental_platform.services.proforma_service import generate_proforma


def page(deal):
    app = AppTest.from_file(__file__)
    app.session_state["deal_profile"] = deal
    return app.run()


def available_deal():
    deal = DealProfile()
    deal.underwriting_outputs.noi = 13680
    deal.underwriting_outputs.total_cash_invested = 100000
    deal.capital_markets_details.loan_amount = 120000
    deal.capital_markets_details.interest_rate_pct = 0
    deal.capital_markets_details.term_years = 10
    deal.capital_markets_details.annual_debt_service = 12000
    return deal


def test_dcf_controls_defaults_and_financed_results():
    deal = available_deal()
    app = page(deal)
    assert not app.exception
    sliders = {widget.label: widget for widget in app.slider}
    assert next(w for w in app.number_input if w.label == "Discount Rate (%)").value == 5.0
    assert next(w for w in app.number_input if w.label == "Exit Cap Rate (%)").value == 5.0
    assert sliders["Holding Period (Years)"].min == 1
    assert sliders["Holding Period (Years)"].max == 10

    years = generate_proforma(24000, 9120, 5, 12000, deal.proforma_assumptions)
    result = calculate_dcf(years, DcfAssumptions(), 100000, 120000, 0, 10)
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Terminal Sale Value"] == f"${result.terminal_sale_value:,.2f}"
    assert metrics["Outstanding Loan Principal"] == f"${result.outstanding_loan_principal:,.2f}"
    assert metrics["Terminal Proceeds"] == f"${result.terminal_proceeds:,.2f}"
    assert metrics["Net Present Value (NPV)"] == f"${result.net_present_value:,.2f}"
    assert metrics["Internal Rate of Return (IRR)"] == f"{result.irr_pct:,.2f}%"
    assert len(app.dataframe) == 2
    assert len(app.dataframe[1].value) == 5


def test_dcf_assumptions_load_from_and_update_deal_profile():
    deal = available_deal()
    deal.dcf_assumptions = DcfAssumptions(
        holding_period_years=7,
        discount_rate_pct=6.25,
        exit_cap_rate_pct=7.5,
    )

    app = page(deal)
    assert next(w for w in app.slider if w.label == "Holding Period (Years)").value == 7
    assert next(w for w in app.number_input if w.label == "Discount Rate (%)").value == 6.25
    assert next(w for w in app.number_input if w.label == "Exit Cap Rate (%)").value == 7.5

    next(w for w in app.number_input if w.label == "Discount Rate (%)").set_value(8.25).run()
    assert deal.dcf_assumptions.discount_rate_pct == 8.25
    next(w for w in app.number_input if w.label == "Exit Cap Rate (%)").set_value(9.5).run()
    assert deal.dcf_assumptions.exit_cap_rate_pct == 9.5
    next(w for w in app.slider if w.label == "Holding Period (Years)").set_value(4).run()
    assert deal.dcf_assumptions.holding_period_years == 4
    assert deal.proforma_assumptions.holding_period_years == 4


def test_existing_proforma_holding_period_seeds_dcf_control():
    deal = available_deal()
    deal.proforma_assumptions.holding_period_years = 8

    app = page(deal)

    assert next(w for w in app.slider if w.label == "Holding Period (Years)").value == 8


def test_dcf_assumptions_reseed_after_navigation():
    deal = available_deal()
    deal.dcf_assumptions = DcfAssumptions(
        holding_period_years=6,
        discount_rate_pct=6.75,
        exit_cap_rate_pct=7.25,
    )
    app = page(deal)

    next(w for w in app.number_input if w.label == "Discount Rate (%)").set_value(8.5).run()
    assert deal.dcf_assumptions.discount_rate_pct == 8.5

    app.session_state["test_page"] = "elsewhere"
    app.run()
    deal.dcf_assumptions = DcfAssumptions(
        holding_period_years=3,
        discount_rate_pct=4.75,
        exit_cap_rate_pct=8.25,
    )
    app.session_state["test_page"] = "proforma"
    app.run()

    assert not app.exception
    assert next(w for w in app.slider if w.label == "Holding Period (Years)").value == 3
    assert next(w for w in app.number_input if w.label == "Discount Rate (%)").value == 4.75
    assert next(w for w in app.number_input if w.label == "Exit Cap Rate (%)").value == 8.25


@pytest.mark.parametrize("years", [1, 10])
def test_holding_period_boundaries_update_both_tables(years):
    app = page(available_deal())
    next(w for w in app.slider if w.label == "Holding Period (Years)").set_value(years).run()
    assert not app.exception
    assert len(app.dataframe[0].value) == years
    assert len(app.dataframe[1].value) == years


def test_missing_initial_cash_has_unavailable_npv_and_irr_without_success():
    deal = available_deal()
    deal.underwriting_outputs.total_cash_invested = None
    app = page(deal)
    assert not app.exception
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Net Present Value (NPV)"] == "Unavailable"
    assert metrics["Internal Rate of Return (IRR)"] == "Unavailable"
    assert any("initial_cash_required" in warning.value for warning in app.warning)
    assert not app.success


def test_unavailable_irr_is_not_reported_as_success():
    deal = available_deal()
    deal.underwriting_outputs.total_cash_invested = 0
    app = page(deal)
    assert not app.exception
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Internal Rate of Return (IRR)"] == "Unavailable"
    assert any("IRR is unavailable" in warning.value for warning in app.warning)
    assert not app.success


def test_discount_rate_above_100_percent_is_editable():
    app = page(available_deal())
    discount = next(w for w in app.number_input if w.label == "Discount Rate (%)")
    discount.set_value(125.0).run()
    assert not app.exception
    assert next(w for w in app.number_input if w.label == "Discount Rate (%)").value == 125.0
    assert {m.label: m.value for m in app.metric}["Net Present Value (NPV)"] != "Unavailable"


def test_exit_cap_accepts_small_positive_rate_and_rejects_zero():
    app = page(available_deal())
    exit_cap = next(w for w in app.number_input if w.label == "Exit Cap Rate (%)")
    exit_cap.set_value(0.001).run()
    assert not app.exception
    assert {m.label: m.value for m in app.metric}["Terminal Sale Value"] != "Unavailable"
    next(w for w in app.number_input if w.label == "Exit Cap Rate (%)").set_value(0.0).run()
    assert not app.exception
    assert {m.label: m.value for m in app.metric}["Terminal Sale Value"] == "Unavailable"
    assert any("exit_cap_rate_pct" in warning.value for warning in app.warning)
    assert not app.success


def test_changed_rates_and_cash_purchase_update_values():
    deal = available_deal()
    deal.capital_markets_details.loan_amount = 0
    deal.capital_markets_details.annual_debt_service = 0
    app = page(deal)
    next(w for w in app.number_input if w.label == "Discount Rate (%)").set_value(10.0)
    next(w for w in app.number_input if w.label == "Exit Cap Rate (%)").set_value(8.0).run()
    years = generate_proforma(24000, 9120, 5, 0, deal.proforma_assumptions)
    result = calculate_dcf(years, DcfAssumptions(5, 10, 8), 100000, 0, 0, 10)
    metrics = {m.label: m.value for m in app.metric}
    assert metrics["Outstanding Loan Principal"] == "$0.00"
    assert metrics["Terminal Sale Value"] == f"${result.terminal_sale_value:,.2f}"
    assert metrics["Net Present Value (NPV)"] == f"${result.net_present_value:,.2f}"
    assert list(app.dataframe[1].value["present_value"]) == pytest.approx(
        [year.present_value for year in result.years]
    )


@pytest.mark.parametrize("loan", [None, -1])
def test_unknown_or_invalid_loan_is_explicitly_unavailable(loan):
    deal = available_deal()
    deal.capital_markets_details.loan_amount = loan
    app = page(deal)
    assert not app.exception
    metrics = {m.label: m.value for m in app.metric}
    assert metrics["Terminal Proceeds"] == "Unavailable"
    assert metrics["Net Present Value (NPV)"] == "Unavailable"
    assert metrics["Internal Rate of Return (IRR)"] == "Unavailable"
    assert app.warning
    assert not app.success


@pytest.mark.parametrize("rent", [0, 2000])
def test_nonpositive_noi_does_not_hide_projection(rent):
    deal = available_deal()
    deal.underwriting_outputs.noi = 0 if rent == 0 else -100
    deal.underwriting_inputs.monthly_gross_rent = rent
    deal.underwriting_inputs.opex_pct = 120
    app = page(deal)
    assert not app.exception
    assert app.dataframe
    assert all(value <= 0 for value in app.dataframe[0].value["noi"])


if __name__ == "__main__":
    import streamlit as st

    from rental_platform.pages.proforma_generator import show_proforma_generator

    if st.session_state.get("test_page") == "elsewhere":
        st.write("Another page")
    else:
        show_proforma_generator()
