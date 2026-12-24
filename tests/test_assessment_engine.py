"""Slice 2 single engine: evaluate_deal_assessment, D-1, D-5, D-6, parity (ADR-2, ADR-8, REQ-DEC-02)."""
import pytest

from rental_platform.models import DealProfile, VersionedAssessment
from rental_platform.services.verdict_service import (
    CANONICAL_FIELD_STEPS,
    evaluate_assessment,
    evaluate_deal_assessment,
    evaluate_deal_verdict,
    get_missing_fields_for_step,
    get_warnings,
    refresh_deal_calculations,
)


def base_deal(**overrides) -> DealProfile:
    """Fixture 'base' from the slice 2 spec: price 300000, rent 3000/month."""
    deal = DealProfile()
    deal.property_details.address = "1 Main St"
    deal.property_details.state = "TX"
    deal.property_details.sq_ft = 1500
    deal.property_details.year_built = 1990
    deal.acquisition_details.purchase_price = 300000
    deal.verdict_inputs.monthly_rent = 3000
    deal.verdict_inputs.vacancy_pct = 5.0
    deal.verdict_inputs.rent_ready_repairs = 0
    deal.expense_line_items.annual_property_taxes = 3000
    deal.expense_line_items.annual_insurance = 1200
    deal.expense_line_items.monthly_property_management = 200
    deal.expense_line_items.monthly_maintenance_reserve = 150
    deal.capital_markets_details.ltv_pct = 75
    deal.capital_markets_details.closing_costs_pct = 3
    deal.capital_markets_details.interest_rate_pct = 7.5
    deal.capital_markets_details.term_years = 30
    for flag in ("closing_costs", "interest_rate", "term_years"):
        setattr(deal.capital_markets_details, f"{flag}_explicit", True)
    deal.other_details["wizard_financing_mode"] = "LTV %"
    deal.other_details["wizard_purchase_mode"] = "financed"
    for key, value in overrides.items():
        target, field = key.split("__")
        setattr(getattr(deal, target), field, value)
    refresh_deal_calculations(deal)
    return deal


# D-1: step-level missing fields gate status
@pytest.mark.parametrize(
    "overrides",
    [
        {"property_details__address": ""},
        {"property_details__state": ""},
        {"property_details__sq_ft": None},
        {"property_details__year_built": 0},
        {"expense_line_items__annual_insurance": None},
    ],
)
def test_status_investigate_when_step_fields_missing(overrides):
    result = evaluate_deal_assessment(base_deal(**overrides))

    assert result.status == "investigate"
    assert result.missing_fields
    assert result.reasons[0].startswith("Missing or invalid inputs: ")


def test_base_deal_has_no_missing_fields():
    assert evaluate_deal_assessment(base_deal()).missing_fields == []


# D-5 (ADR-8): None rent is missing; explicit zero is entered and warns
def test_none_rent_is_missing():
    deal = base_deal(verdict_inputs__monthly_rent=None)

    assert "monthly_rent" in get_missing_fields_for_step("rent", deal)
    assert evaluate_deal_assessment(deal).status == "investigate"


def test_zero_rent_warns_not_missing():
    deal = base_deal(verdict_inputs__monthly_rent=0)

    result = evaluate_deal_assessment(deal)

    assert "monthly_rent" not in result.missing_fields
    assert result.status == "fail"
    assert "RENT_ZERO" in [w["code"] for w in get_warnings(deal)]


# D-6: rent-ready repairs None is missing and makes total cash unavailable
def test_missing_repairs_makes_total_cash_unavailable():
    deal = base_deal(verdict_inputs__rent_ready_repairs=None)

    outputs = evaluate_deal_verdict(deal)

    assert outputs.total_cash_required is None
    assert outputs.cash_on_cash_return is None
    assert "rent_ready_repairs" in get_missing_fields_for_step("property", deal)
    assert evaluate_deal_assessment(deal).status == "investigate"


def test_repairs_zero_is_entered_and_warns():
    deal = base_deal(verdict_inputs__rent_ready_repairs=0)

    assert "rent_ready_repairs" not in evaluate_deal_assessment(deal).missing_fields
    assert "REPAIRS_ZERO" in [w["code"] for w in get_warnings(deal)]


# ADR-2 status boundaries: cash flow and DSCR equal to target pass, just below investigates
def _assessment_for(deal: DealProfile, **targets) -> VersionedAssessment:
    capital = deal.capital_markets_details
    return VersionedAssessment(
        purchase_mode="financed",
        purchase_price=deal.acquisition_details.purchase_price,
        monthly_rent=deal.verdict_inputs.monthly_rent,
        vacancy_pct=deal.verdict_inputs.vacancy_pct,
        expense_mode="itemized",
        expense_items=deal.expense_line_items,
        down_payment=capital.down_payment,
        loan_amount=capital.loan_amount,
        annual_interest_rate_pct=capital.interest_rate_pct,
        term_years=capital.term_years,
        closing_costs=capital.closing_costs,
        rent_ready_repairs=deal.verdict_inputs.rent_ready_repairs,
        **targets,
    )


def test_targets_equal_to_metrics_pass_and_just_above_investigates():
    deal = base_deal()
    measured = evaluate_assessment(_assessment_for(deal))
    cash_flow = measured.monthly_cash_flow.value
    dscr = measured.dscr.value

    at_target = evaluate_assessment(_assessment_for(
        deal, monthly_cash_flow_target=cash_flow, dscr_target=dscr,
    ))
    above_target = evaluate_assessment(_assessment_for(
        deal, monthly_cash_flow_target=cash_flow + 0.01, dscr_target=dscr,
    ))

    assert at_target.status == "pass"
    assert above_target.status == "investigate"
    assert any("target" in reason for reason in above_target.reasons)


# Zero price: metrics null, never 0.0
def test_zero_price_has_null_purchase_metrics():
    deal = base_deal(acquisition_details__purchase_price=0)

    outputs = evaluate_deal_verdict(deal)

    assert outputs.cap_rate is None
    assert outputs.total_cash_required is None
    assert "purchase_price" in evaluate_deal_assessment(deal).missing_fields


# Canonical names: every name the engine emits maps to a step (REQ-DEC-02)
def test_every_emitted_missing_name_has_a_canonical_step():
    deal = DealProfile()
    deal.verdict_inputs.monthly_rent = None
    deal.verdict_inputs.rent_ready_repairs = None
    deal.expense_line_items.annual_insurance = None
    result = evaluate_deal_assessment(deal)

    assert result.missing_fields
    assert [n for n in result.missing_fields if n not in CANONICAL_FIELD_STEPS] == []


# Parity (REQ-DEC-02): five complete fixtures match the legacy metrics within 1e-9
PARITY_FIXTURES = [
    {},  # house
    {"property_details__asset_type": "Condo", "expense_line_items__monthly_hoa": 250},
    {"verdict_inputs__vacancy_pct": 25.0},
    {"acquisition_details__purchase_price": 950000, "verdict_inputs__monthly_rent": 7000},
    {"verdict_inputs__monthly_rent": 2600},
]


@pytest.mark.parametrize("overrides", PARITY_FIXTURES)
def test_parity_metrics_match_legacy_engine(overrides):
    deal = base_deal(**overrides)
    legacy = evaluate_deal_verdict(deal)
    result = evaluate_deal_assessment(deal)

    pairs = [
        (legacy.noi, result.noi),
        (legacy.effective_gross_income, result.effective_gross_income),
        (legacy.monthly_cash_flow, result.monthly_cash_flow),
        (legacy.dscr, result.dscr),
        (legacy.cap_rate, result.cap_rate),
        (legacy.cash_on_cash_return, result.cash_on_cash),
        (legacy.total_cash_required, result.total_cash_required),
    ]
    for legacy_value, value in pairs:
        if legacy_value is None:
            assert value.value is None
        else:
            assert value.value == pytest.approx(legacy_value, abs=1e-9)


# FR-03: financing values are explicit, never implied by domain defaults.
def _unset(deal, *flags):
    for flag in flags:
        setattr(deal.capital_markets_details, f"{flag}_explicit", False)
    refresh_deal_calculations(deal)
    return deal


def test_zero_interest_rate_valid_payment_and_not_missing():
    deal = base_deal(capital_markets_details__interest_rate_pct=0.0)
    missing = evaluate_deal_assessment(deal).missing_fields
    assert "annual_interest_rate_pct" not in missing
    assert deal.capital_markets_details.monthly_payment == pytest.approx(
        deal.capital_markets_details.loan_amount / 360
    )


def test_unsaved_rate_term_closing_are_missing_in_financed_mode():
    deal = _unset(base_deal(), "interest_rate", "term_years", "closing_costs")
    missing = evaluate_deal_assessment(deal).missing_fields
    assert {"annual_interest_rate_pct", "term_years", "closing_costs"} <= set(missing)


def test_closing_costs_unset_blocks_cash_on_cash():
    deal = _unset(base_deal(), "closing_costs")
    ev = evaluate_deal_assessment(deal)
    assert "closing_costs" in ev.missing_fields
    assert ev.total_cash_required.state != "available"
    assert ev.cash_on_cash.state != "available"
    assert deal.verdict_outputs.total_cash_required is None


def test_closing_costs_explicit_zero_allows_cash_on_cash():
    deal = base_deal(capital_markets_details__closing_costs_pct=0)
    ev = evaluate_deal_assessment(deal)
    assert "closing_costs" not in ev.missing_fields
    assert ev.total_cash_required.state == "available"
    assert ev.cash_on_cash.state == "available"


def test_cash_purchase_pass_reasons_omit_dscr():
    result = evaluate_assessment(VersionedAssessment(
        purchase_mode="cash", purchase_price=300000, monthly_rent=2000, vacancy_pct=0,
        expense_mode="annual_total", annual_expenses=5000, rent_ready_repairs=0, closing_costs=0,
    ))
    assert result.status == "pass"
    assert not any("DSCR" in r for r in result.reasons)


@pytest.mark.parametrize("mode,field,other", [
    ("monthly_total", "monthly_expenses", "annual_expenses"),
    ("annual_total", "annual_expenses", "monthly_expenses"),
])
def test_build_assessment_sets_only_active_total(mode, field, other):
    from rental_platform.services.verdict_service import build_assessment
    deal = base_deal()
    deal.other_details["expense_entry"] = {"mode": mode, "totals": {mode: 1234}}
    a = build_assessment(deal)
    assert getattr(a, field) == 1234 and getattr(a, other) is None
