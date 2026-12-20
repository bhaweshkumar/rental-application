from dataclasses import asdict, replace

import pytest
from streamlit.testing.v1 import AppTest

from rental_platform.models import DealProfile, RefinanceAssumptions
from rental_platform.services.crm_service import _deal_from_record
from rental_platform.pages.deal_verdict_wizard import _seed_draft_values


def page(deal):
    app = AppTest.from_file(__file__)
    app.session_state["deal_profile"] = deal
    return app.run()


def deal_with_refinance(**changes):
    deal = DealProfile()
    assumptions = RefinanceAssumptions(
        arv=300_000, refinance_ltv_pct=75, refinance_interest_rate_pct=7,
        stabilization_months=12, original_loan_payoff=150_000,
        closing_costs=5_000, initial_cash_invested=100_000,
    )
    deal.refinance_assumptions = replace(assumptions, **changes)
    return deal


@pytest.mark.parametrize(
    ("field", "unavailable"),
    [
        ("arv", ("New Loan Amount", "Cash Pulled Out", "Capital Remaining")),
        ("original_loan_payoff", ("Cash Pulled Out", "Capital Remaining")),
        ("closing_costs", ("Cash Pulled Out", "Capital Remaining")),
        ("initial_cash_invested", ("Capital Remaining",)),
    ],
)
def test_missing_inputs_render_dependent_results_unavailable(field, unavailable):
    app = page(deal_with_refinance(**{field: None}))
    assert not app.exception
    metrics = {m.label: m.value for m in app.metric}
    for label in unavailable:
        assert metrics[label] == "Unavailable"
    assert app.warning


def test_explicit_zeros_are_known_and_saved():
    deal = deal_with_refinance(
        arv=0, original_loan_payoff=0, closing_costs=0, initial_cash_invested=0
    )
    app = page(deal)
    assert not app.exception
    metrics = {m.label: m.value for m in app.metric}
    assert metrics["New Loan Amount"] == "$0.00"
    assert metrics["Cash Pulled Out"] == "$0.00"
    assert metrics["Capital Remaining"] == "No capital remaining"
    assert deal.refinance_outputs.capital_remaining == 0


@pytest.mark.parametrize(
    ("total", "closing", "repairs", "expected"),
    [
        (None, 0, 0, None),
        (100_000, None, 0, None),
        (100_000, 0, None, None),
        (0, 0, 0, 0),
        (100_000, 5_000, 10_000, 100_000),
    ],
)
def test_initial_cash_seed_requires_known_verdict_and_explicit_acquisition_costs(
    total, closing, repairs, expected
):
    deal = DealProfile()
    deal.verdict_outputs.total_cash_required = total
    deal.capital_markets_details.closing_costs = closing
    deal.capital_markets_details.closing_costs_explicit = closing is not None
    deal.verdict_inputs.rent_ready_repairs = repairs
    deal.underwriting_outputs.total_cash_invested = 999_999
    app = page(deal)
    assert not app.exception
    assert next(w for w in app.number_input if w.label == "Initial Cash Invested ($)").value == expected


def test_fresh_deal_initial_cash_is_unavailable():
    app = page(DealProfile())
    assert not app.exception
    assert next(w for w in app.number_input if w.label == "Initial Cash Invested ($)").value is None
    assert {m.label: m.value for m in app.metric}["Capital Remaining"] == "Unavailable"


def test_derived_initial_cash_tracks_verdict_and_missing_evidence_on_rerun():
    deal = deal_with_refinance(initial_cash_invested_explicit=False)
    deal.verdict_outputs.total_cash_required = 100_000
    deal.capital_markets_details.closing_costs = 0
    deal.capital_markets_details.closing_costs_explicit = True
    deal.verdict_inputs.rent_ready_repairs = 0
    app = page(deal)
    assert {m.label: m.value for m in app.metric}["Capital Remaining"] == "$30,000.00"
    deal.verdict_outputs.total_cash_required = 120_000
    app.run()
    cash = next(w for w in app.number_input if w.label == "Initial Cash Invested ($)")
    assert cash.value == 120_000
    assert deal.refinance_assumptions.initial_cash_invested == 120_000
    assert {m.label: m.value for m in app.metric}["Capital Remaining"] == "$50,000.00"
    deal.verdict_inputs.rent_ready_repairs = None
    app.run()
    assert next(w for w in app.number_input if w.label == "Initial Cash Invested ($)").value is None
    assert deal.refinance_assumptions.initial_cash_invested is None
    assert {m.label: m.value for m in app.metric}["Capital Remaining"] == "Unavailable"
    deal.verdict_inputs.rent_ready_repairs = 0
    deal.verdict_outputs.total_cash_required = 0
    app.run()
    assert next(w for w in app.number_input if w.label == "Initial Cash Invested ($)").value == 0


@pytest.mark.parametrize("cash", [0.0, 50_000.0])
def test_manual_initial_cash_survives_verdict_and_evidence_changes(cash):
    deal = DealProfile()
    deal.verdict_outputs.total_cash_required = 100_000
    deal.capital_markets_details.closing_costs = 0
    deal.capital_markets_details.closing_costs_explicit = True
    deal.verdict_inputs.rent_ready_repairs = 0
    app = page(deal)
    next(w for w in app.number_input if w.label == "Initial Cash Invested ($)").set_value(cash).run()
    deal.verdict_outputs.total_cash_required = 110_000
    app.run()
    assert next(w for w in app.number_input if w.label == "Initial Cash Invested ($)").value == cash
    restored = _deal_from_record(asdict(deal))
    restored.verdict_outputs.total_cash_required = 120_000
    restored.verdict_inputs.rent_ready_repairs = None
    reopened = page(restored)
    assert next(w for w in reopened.number_input if w.label == "Initial Cash Invested ($)").value == cash
    assert restored.refinance_assumptions.initial_cash_invested_explicit


@pytest.mark.parametrize("saved_cash", [0.0, 100_000.0])
@pytest.mark.parametrize("navigate_away", [False, True])
def test_same_deal_crm_reload_restores_explicit_initial_cash(saved_cash, navigate_away):
    deal = deal_with_refinance(initial_cash_invested=saved_cash)
    saved = _deal_from_record(asdict(deal))
    app = page(deal)
    next(w for w in app.number_input if w.label == "Initial Cash Invested ($)").set_value(250_000.0).run()
    app.run()
    assert next(w for w in app.number_input if w.label == "Initial Cash Invested ($)").value == 250_000
    if navigate_away:
        app.session_state["test_page"] = "elsewhere"
        app.run()
    app.session_state["deal_profile"] = saved
    app.session_state["profile_version"] += 1
    app.session_state["test_page"] = "refinance"
    app.run()
    assert not app.exception
    assert next(w for w in app.number_input if w.label == "Initial Cash Invested ($)").value == saved_cash
    assert saved.refinance_assumptions.initial_cash_invested == saved_cash
    assert saved.refinance_assumptions.initial_cash_invested_explicit
    assert {m.label: m.value for m in app.metric}["Capital Remaining"] == (
        "No capital remaining" if saved_cash == 0 else "$30,000.00"
    )


@pytest.mark.parametrize("change", ["profile", "deal_id", "version"])
def test_explicit_cash_reseeds_for_profile_id_or_version_changes(change):
    deal = deal_with_refinance(initial_cash_invested=100_000)
    app = page(deal)
    if change == "profile":
        deal = _deal_from_record(asdict(deal))
        app.session_state["deal_profile"] = deal
    elif change == "deal_id":
        deal.id = "different-deal"
    else:
        app.session_state["profile_version"] += 1
    assumptions = deal.refinance_assumptions
    assumptions.initial_cash_invested = 50_000
    deal.refinance_assumptions = assumptions
    app.run()
    assert not app.exception
    assert next(w for w in app.number_input if w.label == "Initial Cash Invested ($)").value == 50_000
    assert deal.refinance_assumptions.initial_cash_invested == 50_000


def test_clearing_manual_cash_restores_derived_cash():
    deal = DealProfile()
    deal.verdict_outputs.total_cash_required = 100_000
    deal.capital_markets_details.closing_costs = 0
    deal.capital_markets_details.closing_costs_explicit = True
    deal.verdict_inputs.rent_ready_repairs = 0
    app = page(deal)
    next(w for w in app.number_input if w.label == "Initial Cash Invested ($)").set_value(50_000.0).run()
    next(w for w in app.number_input if w.label == "Initial Cash Invested ($)").set_value(None).run()
    assert next(w for w in app.number_input if w.label == "Initial Cash Invested ($)").value == 100_000
    assert not deal.refinance_assumptions.initial_cash_invested_explicit


@pytest.mark.parametrize("missing", ["closing", "closing_explicit", "verdict"])
def test_stored_derived_cash_becomes_unavailable_when_evidence_is_lost(missing):
    deal = deal_with_refinance(initial_cash_invested_explicit=False)
    deal.capital_markets_details.closing_costs = 0
    deal.capital_markets_details.closing_costs_explicit = True
    deal.verdict_inputs.rent_ready_repairs = 0
    deal.verdict_outputs.total_cash_required = 100_000
    app = page(deal)
    if missing == "closing":
        deal.capital_markets_details.closing_costs = None
    elif missing == "closing_explicit":
        deal.capital_markets_details.closing_costs_explicit = False
    else:
        deal.verdict_outputs.total_cash_required = None
    app.run()
    assert next(w for w in app.number_input if w.label == "Initial Cash Invested ($)").value is None
    assert {m.label: m.value for m in app.metric}["Capital Remaining"] == "Unavailable"


def test_legacy_cached_cash_is_not_assumed_explicit():
    deal = DealProfile()
    deal.other_details["refinance_assumptions"] = {"initial_cash_invested": 100_000}
    deal.verdict_outputs.total_cash_required = 120_000
    deal.capital_markets_details.closing_costs = 0
    deal.capital_markets_details.closing_costs_explicit = True
    deal.verdict_inputs.rent_ready_repairs = 0
    assert deal.refinance_assumptions.initial_cash_invested == 120_000


def test_wizard_draft_does_not_convert_unknown_repairs_to_zero():
    assert _seed_draft_values(DealProfile())["rent_ready_repairs"] is None


def test_default_closing_cost_assumption_is_not_an_explicit_input():
    deal = DealProfile()
    deal.verdict_outputs.total_cash_required = 70_000
    deal.capital_markets_details.closing_costs = 7_500
    deal.verdict_inputs.rent_ready_repairs = 0
    app = page(deal)
    assert not app.exception
    assert next(w for w in app.number_input if w.label == "Initial Cash Invested ($)").value is None


def test_capital_page_records_explicit_closing_cost_and_crm_round_trip():
    deal = DealProfile()
    app = AppTest.from_file(__file__)
    app.session_state["deal_profile"] = deal
    app.session_state["test_page"] = "capital"
    app.run()
    assert not deal.capital_markets_details.closing_costs_explicit
    next(w for w in app.slider if w.label == "Closing Costs (%)").set_value(0).run()
    assert not app.exception
    restored = _deal_from_record(asdict(deal))
    assert restored.capital_markets_details.closing_costs_explicit
    assert restored.capital_markets_details.closing_costs == 0


def test_inputs_outputs_and_crm_round_trip():
    deal = deal_with_refinance()
    app = page(deal)
    assert not app.exception
    metrics = {m.label: m.value for m in app.metric}
    assert metrics["New Loan Amount"] == "$225,000.00"
    assert metrics["Cash Pulled Out"] == "$70,000.00"
    assert metrics["Capital Remaining"] == "$30,000.00"
    next(w for w in app.number_input if w.label == "Refinance Closing Costs ($)").set_value(0.0).run()
    assert deal.refinance_assumptions.closing_costs == 0
    assert deal.refinance_outputs.cash_pulled_out == 75_000
    restored = _deal_from_record(asdict(deal))
    assert restored.refinance_assumptions == deal.refinance_assumptions
    assert restored.refinance_outputs == deal.refinance_outputs
    reopened = page(restored)
    assert next(w for w in reopened.number_input if w.label == "Refinance Closing Costs ($)").value == 0


@pytest.mark.parametrize("cash", [70_000, 55_000])
def test_no_capital_remaining_for_zero_or_negative(cash):
    app = page(deal_with_refinance(initial_cash_invested=cash))
    assert {m.label: m.value for m in app.metric}["Capital Remaining"] == "No capital remaining"


def test_negative_cash_out_floor_and_missing_purchase_keep_refinance_visible():
    deal = deal_with_refinance(original_loan_payoff=300_000)
    deal.acquisition_details.purchase_price = None
    app = page(deal)
    assert not app.exception
    metrics = {m.label: m.value for m in app.metric}
    assert metrics["Cash Pulled Out"] == "$0.00"
    assert metrics["Total Year 1 Depreciation"] == "Unavailable"
    assert any("floored at zero" in w.value for w in app.warning)


def test_original_payoff_estimate_can_be_selected_and_is_persisted():
    deal = deal_with_refinance(original_loan_payoff=None)
    deal.capital_markets_details.loan_amount = 120_000
    deal.capital_markets_details.interest_rate_pct = 0
    deal.capital_markets_details.term_years = 10
    app = page(deal)
    assert any("$108,000.00" in caption.value for caption in app.caption)
    next(w for w in app.button if w.label == "Use Estimated Original Payoff").click().run()
    assert not app.exception
    assert deal.refinance_assumptions.original_loan_payoff == 108_000
    app.run()
    assert deal.refinance_assumptions.original_loan_payoff == 108_000


def test_fractional_year_payoff_estimate_is_not_silently_rounded():
    app = page(deal_with_refinance(stabilization_months=18, original_loan_payoff=None))
    assert next(w for w in app.button if w.label == "Use Estimated Original Payoff").disabled
    assert {m.label: m.value for m in app.metric}["Cash Pulled Out"] == "Unavailable"


def test_invalid_ltv_is_explained():
    app = page(deal_with_refinance(refinance_ltv_pct=101))
    assert not app.exception
    assert {m.label: m.value for m in app.metric}["New Loan Amount"] == "Invalid"
    assert any("refinance_ltv_pct" in w.value for w in app.warning)


def test_controls_survive_navigation_and_reseed_for_another_deal():
    deal = deal_with_refinance()
    app = page(deal)
    next(w for w in app.number_input if w.label == "Refinance LTV (%)").set_value(80.0).run()
    next(w for w in app.number_input if w.label == "Refinance Interest Rate (%)").set_value(8.0).run()
    next(w for w in app.number_input if w.label == "Stabilization Timeline (Months)").set_value(24).run()
    assert deal.refinance_assumptions.refinance_ltv_pct == 80
    assert deal.refinance_assumptions.refinance_interest_rate_pct == 8
    assert deal.refinance_assumptions.stabilization_months == 24
    app.session_state["test_page"] = "elsewhere"
    app.run()
    other_deal = deal_with_refinance(arv=100_000, closing_costs=None)
    app.session_state["deal_profile"] = other_deal
    app.session_state["test_page"] = "refinance"
    app.run()
    assert not app.exception
    assert next(w for w in app.number_input if w.label == "After Repair Value ($)").value == 100_000
    assert next(w for w in app.number_input if w.label == "Refinance Closing Costs ($)").value is None


def test_invalid_cost_seg_allocation_has_no_depreciation_values():
    app = page(deal_with_refinance())
    next(w for w in app.checkbox if w.label.startswith("Enable Cost Segregation")).check().run()
    next(w for w in app.slider if w.label == "5-Year Property (%)").set_value(90).run()
    next(w for w in app.slider if w.label == "15-Year Property (%)").set_value(20).run()
    assert not app.exception
    assert {m.label: m.value for m in app.metric}["Total Year 1 Depreciation"] == "Unavailable"
    assert any("must sum to at most 100" in w.value for w in app.warning)


def test_estimates_and_disclaimers_are_visible():
    app = page(deal_with_refinance())
    text = " ".join(x.value for xs in (app.markdown, app.caption, app.info, app.warning) for x in xs).lower()
    assert "estimate" in text
    assert "not tax advice" in text
    assert not any(word in text for word in ("infinite", "tax-free", "guarantee"))


if __name__ == "__main__":
    import streamlit as st
    from rental_platform.pages.tax_optimizer import show_tax_optimizer

    if st.session_state.get("test_page") == "elsewhere":
        st.write("Another page")
    elif st.session_state.get("test_page") == "capital":
        from rental_platform.pages.capital_markets_simulator import show_capital_markets_simulator
        show_capital_markets_simulator()
    else:
        show_tax_optimizer()
