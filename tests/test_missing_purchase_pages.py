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
