import pytest
from streamlit.testing.v1 import AppTest

from rental_platform.models import BrrrrMetrics, DealProfile


def _page(deal):
    at = AppTest.from_file(__file__)
    at.session_state["deal_profile"] = deal
    return at


def _metrics(at):
    return {metric.label: metric.value for metric in at.metric}


def test_unknown_purchase_price_and_persisted_refi_ltv():
    deal = DealProfile()
    deal.acquisition_details.purchase_price = None
    deal.acquisition_details.refi_ltv_pct = 65
    at = _page(deal).run()
    assert not at.exception
    assert _metrics(at)["All-In Cost"] == "Unavailable"
    assert deal.acquisition_details.purchase_price is None
    assert at.slider(key="acquisition_refi_ltv_pct").value == 65
    at.slider(key="acquisition_refi_ltv_pct").set_value(70).run()
    assert not at.exception
    assert deal.acquisition_details.refi_ltv_pct == 70
    other_deal = DealProfile()
    other_deal.acquisition_details.refi_ltv_pct = 60
    at.session_state["deal_profile"] = other_deal
    at.run()
    assert not at.exception
    assert at.slider(key="acquisition_refi_ltv_pct").value == 60
    assert other_deal.acquisition_details.refi_ltv_pct == 60


@pytest.mark.parametrize(
    ("sq_ft", "message"),
    [(0, "unavailable"), (-1, "square footage cannot be negative")],
)
def test_missing_or_invalid_rehab_does_not_render_stale_brrrr(sq_ft, message):
    deal = DealProfile()
    at = _page(deal).run()
    assert not at.exception
    assert _metrics(at)["Total Rehab Budget"] == "$23,000"

    deal.property_details.sq_ft = sq_ft
    at.run()

    assert not at.exception
    assert any(message in item.value.lower() for item in [*at.warning, *at.error, *at.info])
    assert "Total Rehab Budget" not in _metrics(at)
    assert _metrics(at)["All-In Cost"] == "Unavailable"
    assert deal.acquisition_details.base_rehab_cost is None
    assert deal.acquisition_details.total_rehab_budget is None

    deal.property_details.sq_ft = 1000
    at.run()
    assert not at.exception
    assert _metrics(at)["Total Rehab Budget"] == "$23,000"
    assert _metrics(at)["All-In Cost"] == "$273,000"


def test_unknown_square_footage_is_shown_as_unavailable():
    deal = DealProfile()
    deal.property_details.sq_ft = None

    at = _page(deal).run()

    assert not at.exception
    assert any("Unknown sq ft" in item.value for item in at.caption)
    assert deal.property_details.sq_ft is None
    assert "Total Rehab Budget" not in _metrics(at)
    assert _metrics(at)["All-In Cost"] == "Unavailable"
    assert deal.acquisition_details.total_rehab_budget is None


def test_unknown_square_footage_still_refreshes_shared_acquisition_state():
    deal = DealProfile()
    deal.verdict_inputs.monthly_rent = 2500
    at = _page(deal).run()
    old_debt_service = deal.capital_markets_details.annual_debt_service
    old_cap_rate = deal.verdict_outputs.cap_rate
    deal.property_details.sq_ft = None

    at.number_input(key="acquisition_purchase_price").set_value(300000)
    at.number_input(key="acquisition_arv").set_value(400000).run()

    assert not at.exception
    assert deal.acquisition_details.purchase_price == 300000
    assert deal.acquisition_details.arv == 400000
    assert deal.acquisition_details.total_rehab_budget is None
    assert deal.property_details.sq_ft is None
    assert _metrics(at)["All-In Cost"] == "Unavailable"
    assert deal.capital_markets_details.loan_amount == 225000
    assert deal.capital_markets_details.annual_debt_service > old_debt_service
    assert deal.verdict_outputs.cap_rate != old_cap_rate
    assert deal.verdict_outputs.cap_rate == pytest.approx(old_cap_rate * 250000 / 300000)
    assert deal.underwriting_outputs.cap_rate_purchase == deal.verdict_outputs.cap_rate


def test_unknown_rehab_level_is_not_replaced_with_a_default():
    deal = DealProfile()
    deal.acquisition_details.rehab_level = "Unrecognized rehab"

    at = _page(deal).run()

    assert not at.exception
    assert at.selectbox(key="acquisition_rehab_level").value is None
    assert any("Unknown rehab level" in item.value for item in at.caption)
    assert "Total Rehab Budget" not in _metrics(at)
    assert _metrics(at)["All-In Cost"] == "Unavailable"
    assert deal.acquisition_details.rehab_level is None
    assert deal.acquisition_details.rehab_cost_per_sqft is None
    assert deal.acquisition_details.base_rehab_cost is None
    assert deal.acquisition_details.total_rehab_budget is None


def test_selecting_unknown_clears_canonical_rehab_values_across_reruns():
    deal = DealProfile()
    at = _page(deal).run()
    assert deal.acquisition_details.total_rehab_budget == 23000

    at.selectbox(key="acquisition_rehab_level").select_index(0).run()
    for _ in range(2):
        assert not at.exception
        assert at.selectbox(key="acquisition_rehab_level").value is None
        assert deal.acquisition_details.rehab_level is None
        assert deal.acquisition_details.rehab_cost_per_sqft is None
        assert deal.acquisition_details.base_rehab_cost is None
        assert deal.acquisition_details.total_rehab_budget is None
        assert _metrics(at)["All-In Cost"] == "Unavailable"
        at.run()

    at.selectbox(key="acquisition_rehab_level").select("None").run()
    assert not at.exception
    assert deal.acquisition_details.rehab_level == "None"
    assert deal.acquisition_details.rehab_cost_per_sqft == 0
    assert deal.acquisition_details.base_rehab_cost == 0
    assert deal.acquisition_details.total_rehab_budget == 0


@pytest.mark.parametrize(
    ("sq_ft", "rehab_level", "arv", "expected_refi"),
    [
        (None, "Light (Cosmetic/Paint)", 400000, "$300,000"),
        (0, "Light (Cosmetic/Paint)", 400000, "$300,000"),
        (-1, "Light (Cosmetic/Paint)", 400000, "$300,000"),
        (1000, "Unrecognized rehab", 400000, "$300,000"),
        (None, "Light (Cosmetic/Paint)", None, "Unavailable"),
        (None, "Light (Cosmetic/Paint)", 0, "$0"),
    ],
)
def test_unknown_rehab_keeps_independent_refinance_loan(sq_ft, rehab_level, arv, expected_refi):
    deal = DealProfile()
    deal.property_details.sq_ft = sq_ft
    deal.acquisition_details.rehab_level = rehab_level
    deal.acquisition_details.arv = arv
    at = _page(deal).run()

    assert not at.exception
    metrics = _metrics(at)
    assert metrics["Refi Loan Amount"] == expected_refi
    for label in ("All-In Cost", "Equity Captured", "Cash Out"):
        assert metrics[label] == "Unavailable"
    assert not next(metric for metric in at.metric if metric.label == "Cash Out").delta

    if arv == 400000:
        at.slider(key="acquisition_refi_ltv_pct").set_value(65).run()
        assert not at.exception
        assert _metrics(at)["Refi Loan Amount"] == "$260,000"


def test_explicit_zero_rehab_remains_a_valid_estimate():
    deal = DealProfile()
    deal.acquisition_details.rehab_level = "None"
    at = _page(deal).run()
    assert not at.exception
    assert _metrics(at)["Total Rehab Budget"] == "$0"
    assert _metrics(at)["All-In Cost"] == "$250,000"


def test_zero_purchase_shows_validation_and_recovers():
    deal = DealProfile()
    at = _page(deal).run()
    at.number_input(key="acquisition_purchase_price").set_value(0).run()

    assert not at.exception
    assert any("purchase_price must be greater than zero" in item.value for item in at.error)
    assert "All-In Cost" not in _metrics(at)
    assert deal.acquisition_details.purchase_price == 0

    at.run()
    at.number_input(key="acquisition_purchase_price").set_value(250000).run()
    assert not at.exception
    assert _metrics(at)["All-In Cost"] == "$273,000"


@pytest.mark.parametrize(
    ("missing_field", "label"),
    [
        ("all_in_cost", "All-In Cost"),
        ("equity_capture", "Equity Captured"),
        ("refi_loan_amount", "Refi Loan Amount"),
        ("cash_out_proceeds", "Cash Out"),
    ],
)
def test_optional_brrrr_metric_is_unavailable(monkeypatch, missing_field, label):
    from rental_platform.pages import acquisition_rehab_modeler

    values = dict(
        all_in_cost=273000, equity_capture=77000,
        refi_loan_amount=262500, cash_out_proceeds=-10500,
    )
    values[missing_field] = None
    monkeypatch.setattr(
        acquisition_rehab_modeler, "calculate_brrrr_metrics",
        lambda *args: BrrrrMetrics(**values),
    )
    at = _page(DealProfile()).run()

    assert not at.exception
    assert _metrics(at)[label] == "Unavailable"
    if missing_field == "cash_out_proceeds":
        assert not next(metric for metric in at.metric if metric.label == label).delta


def test_unknown_arv_leaves_dependent_metrics_unavailable():
    deal = DealProfile()
    deal.acquisition_details.arv = None
    at = _page(deal).run()

    assert not at.exception
    metrics = _metrics(at)
    assert metrics["All-In Cost"] == "$273,000"
    assert metrics["Equity Captured"] == "Unavailable"
    assert metrics["Refi Loan Amount"] == "Unavailable"
    assert metrics["Cash Out"] == "Unavailable"
    assert not any("arv" in item.value.lower() for item in at.warning)


def test_zero_arv_warns_and_is_retained_in_profile():
    deal = DealProfile()
    at = _page(deal).run()
    assert not any("arv" in item.value.lower() for item in at.warning)

    at.number_input(key="acquisition_arv").set_value(0).run()

    assert not at.exception
    assert any("arv" in item.value.lower() and "zero" in item.value.lower() for item in at.warning)
    assert deal.acquisition_details.arv == 0
    assert _metrics(at)["Refi Loan Amount"] == "$0"

    at.run()
    at.number_input(key="acquisition_arv").set_value(350000).run()
    assert not at.exception
    assert not any("arv" in item.value.lower() for item in at.warning)


def test_acquisition_widgets_have_stable_keys_and_explicit_units():
    at = _page(DealProfile()).run()

    assert not at.exception
    keyed_widgets = {
        widget.key: widget
        for widget in [*at.number_input, *at.selectbox, *at.slider]
    }
    assert set(keyed_widgets) >= {
        "acquisition_purchase_price",
        "acquisition_arv",
        "acquisition_rehab_level",
        "acquisition_contingency_pct",
        "acquisition_refi_ltv_pct",
    }
    assert "$" in keyed_widgets["acquisition_purchase_price"].label
    assert "$" in keyed_widgets["acquisition_arv"].label
    assert "%" in keyed_widgets["acquisition_contingency_pct"].label
    assert "%" in keyed_widgets["acquisition_refi_ltv_pct"].label
    assert any("1,000 sq ft" in caption.value and "$20/sq ft" in caption.value for caption in at.caption)
    assert _metrics(at) == {
        "Base Rehab Cost": "$20,000",
        "Contingency": "$3,000",
        "Total Rehab Budget": "$23,000",
        "All-In Cost": "$273,000",
        "Equity Captured": "$77,000",
        "Refi Loan Amount": "$262,500",
        "Cash Out": "$-10,500",
    }


@pytest.mark.parametrize(
    ("arv", "cash_out", "delta"),
    [(500000, "$102,000", "Positive = money back"),
     (350000, "$-10,500", "Negative = money left in"),
     (364000, "$0", None)],
)
def test_known_cash_out_values_keep_existing_display(arv, cash_out, delta):
    deal = DealProfile()
    deal.acquisition_details.arv = arv
    at = _page(deal).run()

    assert not at.exception
    metric = next(metric for metric in at.metric if metric.label == "Cash Out")
    assert metric.value == cash_out
    assert metric.delta == (delta or "")


if __name__ == "__main__":
    from rental_platform.pages.acquisition_rehab_modeler import show_acquisition_rehab_modeler

    show_acquisition_rehab_modeler()
