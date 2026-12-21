import pytest
from streamlit.testing.v1 import AppTest

from rental_platform.models import DealProfile


@pytest.mark.parametrize(
    ("module", "function"),
    [
        ("capital_markets_simulator", "show_capital_markets_simulator"),
        ("tax_optimizer", "show_tax_optimizer"),
    ],
)
def test_missing_purchase_price_shows_unavailable_without_mutating_profile(module, function):
    deal = DealProfile()
    deal.acquisition_details.purchase_price = None
    at = AppTest.from_string(
        f"from rental_platform.pages.{module} import {function}\n{function}()"
    )
    at.session_state["deal_profile"] = deal

    at.run()

    assert not at.exception
    assert any("unavailable" in warning.value.lower() for warning in at.warning)
    assert deal.acquisition_details.purchase_price is None


@pytest.mark.parametrize("address", ["", "123 Main Street"])
def test_summary_shows_purchase_and_financing_unavailable_when_price_missing(address):
    deal = DealProfile()
    deal.property_details.address = address
    deal.acquisition_details.purchase_price = None
    at = AppTest.from_string(
        "from rental_platform.pages.deal_summary_report import show_deal_summary_report\n"
        "show_deal_summary_report()"
    )
    at.session_state["deal_profile"] = deal

    at.run()

    assert not at.exception
    metrics = {metric.label: metric.value for metric in at.metric}
    for label in ("Purchase Price", "Loan Amount", "Monthly P&I", "Cash to Close"):
        assert metrics[label] == "Unavailable"
    assert deal.acquisition_details.purchase_price is None


def test_summary_identifies_current_draft_and_how_to_edit_it():
    deal = DealProfile()
    deal.property_details.address = "123 Main Street"
    page = AppTest.from_string(
        "from rental_platform.pages.deal_summary_report import show_deal_summary_report\n"
        "show_deal_summary_report()"
    )
    page.session_state["deal_profile"] = deal

    page.run()

    assert not page.exception
    context = " ".join(item.value for item in page.caption)
    assert "123 Main Street" in context
    assert "current draft" in context.lower()
    assert "Guided analysis" in context


@pytest.mark.parametrize(
    ("module", "function"),
    [
        ("rental_platform.pages.deal_verdict_wizard", "_render_live_verdict_preview"),
        ("rental_platform.pages.components.verdict_summary", "render_verdict_summary"),
    ],
)
def test_unknown_repairs_do_not_display_precise_cash_required(module, function):
    deal = DealProfile()
    deal.verdict_inputs.rent_ready_repairs = None
    page = AppTest.from_string(
        "import streamlit as st\n"
        "from rental_platform.services.verdict_service import refresh_deal_calculations\n"
        f"from {module} import {function}\n"
        "deal = st.session_state['deal_profile']\n"
        "refresh_deal_calculations(deal)\n"
        f"{function}(deal)"
    )
    page.session_state["deal_profile"] = deal

    page.run()

    assert not page.exception
    metrics = {metric.label: metric.value for metric in page.metric}
    assert metrics["Cash Required"] == "Unavailable"
    if "Cash-on-Cash" in metrics:
        assert metrics["Cash-on-Cash"] == "Unavailable"
