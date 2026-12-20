from importlib import import_module

import pytest
from streamlit.testing.v1 import AppTest

from rental_platform.models import DealProfile, TaxOptimizationInputs
from rental_platform.services.tax_service import calculate_depreciation


@pytest.mark.parametrize(
    ("basis", "status"),
    [(None, "unavailable"), (float("inf"), "invalid")],
)
def test_depreciation_status_is_shown_when_result_has_no_values(monkeypatch, basis, status):
    result = calculate_depreciation(basis, 27.5, TaxOptimizationInputs())
    tax_optimizer = import_module("rental_platform.pages.tax_optimizer")
    monkeypatch.setattr(tax_optimizer, "calculate_depreciation", lambda *args: result)
    deal = DealProfile()
    deal.acquisition_details.purchase_price = 500_000
    app = AppTest.from_string(
        "from rental_platform.pages.tax_optimizer import show_tax_optimizer\n"
        "show_tax_optimizer()"
    )
    app.session_state["deal_profile"] = deal

    app.run()

    assert not app.exception
    metrics = {metric.label: metric.value for metric in app.metric}
    for label in (
        "Year 1 Bonus Depreciation",
        "Year 1 Standard Depreciation",
        "Total Year 1 Depreciation",
        "Annual Depreciation (Yr 2+)",
    ):
        assert metrics[label] == "Unavailable"
    assert any(status in warning.value.lower() and result.reasons[0] in warning.value
               for warning in app.warning)
    assert not app.success


def test_available_depreciation_preserves_zero_and_currency_formatting():
    deal = DealProfile()
    deal.acquisition_details.purchase_price = 500_000
    app = AppTest.from_string(
        "from rental_platform.pages.tax_optimizer import show_tax_optimizer\n"
        "show_tax_optimizer()"
    )
    app.session_state["deal_profile"] = deal

    app.run()

    assert not app.exception
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Year 1 Bonus Depreciation"] == "$0"
    assert metrics["Total Year 1 Depreciation"] == "$14,545"
    assert app.success


@pytest.mark.parametrize(
    ("field", "label", "value"),
    [
        ("cost_seg_5_year_pct", "5-Year Property (%)", 0),
        ("cost_seg_15_year_pct", "15-Year Property (%)", 25),
    ],
)
def test_missing_cost_seg_percentage_stays_unknown_until_entered(field, label, value):
    deal = DealProfile()
    deal.acquisition_details.purchase_price = 500_000
    deal.tax_optimization_inputs.enable_cost_segregation = True
    setattr(deal.tax_optimization_inputs, field, None)
    app = AppTest.from_string(
        "from rental_platform.pages.tax_optimizer import show_tax_optimizer\n"
        "show_tax_optimizer()"
    )
    app.session_state["deal_profile"] = deal

    app.run()
    assert not app.exception
    assert getattr(deal.tax_optimization_inputs, field) is None
    assert {m.label: m.value for m in app.metric}["Total Year 1 Depreciation"] == "Unavailable"
    assert any(field in warning.value for warning in app.warning)

    app.run()
    assert getattr(deal.tax_optimization_inputs, field) is None
    next(w for w in app.number_input if w.label == label).set_value(value).run()
    assert not app.exception
    assert getattr(deal.tax_optimization_inputs, field) == value
    assert deal.tax_optimization_outputs.total_year_1_depreciation is not None
    app.run()
    assert getattr(deal.tax_optimization_inputs, field) == value
