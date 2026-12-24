"""Pure-function tests for the evaluation service."""
import pytest
from pydantic import ValidationError

from app.models.schemas.evaluations import EvaluationInputs
from app.services import evaluation_service as svc


def _inputs(**kw) -> EvaluationInputs:
    return EvaluationInputs.model_validate(kw)


def test_new_profile_has_name_step_address_and_defaults():
    p = svc.build_new_profile("Oak", "1 Oak St")
    assert p.property_details.address == "1 Oak St"
    assert p.other_details["evaluation"] == {"name": "Oak", "current_step": "property"}


def test_apply_inputs_mutates_a_copy():
    p = svc.build_new_profile("Oak", "1 Oak St")
    out = svc.apply_inputs(p, _inputs(purchase_price=100000))
    assert p.acquisition_details.purchase_price is None
    assert out.acquisition_details.purchase_price == 100000


def test_vacancy_override_matches_wizard_semantics():
    p = svc.apply_inputs(
        svc.build_new_profile("a", "b"), _inputs(income={"vacancy_pct": 12.5})
    )
    assert p.property_details.vacancy_is_override is True
    assert p.property_details.vacancy_override == 12.5
    assert p.verdict_inputs.vacancy_pct == 12.5
    p2 = svc.apply_inputs(p, _inputs(income={"vacancy_is_override": False}))
    assert p2.property_details.vacancy_is_override is False
    assert p2.property_details.vacancy_override is None


def test_down_payment_mode_stored_in_other_details():
    p = svc.apply_inputs(
        svc.build_new_profile("a", "b"),
        _inputs(financing={"mode": "Down Payment $", "down_payment": 50000}),
    )
    assert p.other_details["wizard_financing_mode"] == "Down Payment $"
    assert p.capital_markets_details.down_payment == 50000


def test_closing_cost_edit_marks_explicit():
    p = svc.apply_inputs(
        svc.build_new_profile("a", "b"), _inputs(financing={"closing_costs_pct": 2})
    )
    assert p.capital_markets_details.closing_costs_explicit is True


def test_is_complete_false_for_new_profile_true_when_filled():
    p = svc.build_new_profile("a", "b")
    assert svc.is_complete(p) is False
    p = svc.apply_inputs(
        p,
        _inputs(
            property={"state": "Texas"},
            property={"state": "Texas", "sq_ft": 1500, "year_built": 1995, "market_phase": "Expansion"},
            financing={
                "purchase_mode": "financed", "closing_costs_pct": 3,
                "interest_rate_pct": 7.5, "term_years": 30,
            },
            rent_ready_repairs=0,
            income={"monthly_rent": 2500},
            expenses={
                "annual_property_taxes": 3000,
                "annual_insurance": 1200,
                "monthly_hoa": 0,
                "monthly_property_management": 200,
                "monthly_maintenance_reserve": 100,
                "monthly_owner_paid_utilities": 0,
                "monthly_other_expenses": 0,
            },
        ),
    )
    assert svc.is_complete(p) is True
    assert svc.compute_results(p)["complete"] is True


@pytest.mark.parametrize(
    "bad",
    [
        {"purchase_price": -1},
        {"purchase_price": float("nan")},
        {"purchase_price": float("inf")},
        {"income": {"vacancy_pct": 101}},
        {"financing": {"ltv_pct": -1}},
        {"financing": {"term_years": 0}},
        {"financing": {"term_years": 15.5}},
        {"financing": {"mode": "Cash"}},
        {"property": {"year_built": 1799}},
        {"property": {"year_built": 9999}},
        {"property": {"asset_type": "Castle"}},
        {"property": {"state": "Narnia"}},
        {"property": {"market_phase": "Boom"}},
        {"expenses": {"monthly_hoa": -5}},
        {"bogus": 1},
        {"income": {"bogus": 1}},
    ],
)
def test_inputs_reject_invalid(bad):
    with pytest.raises(ValidationError):
        EvaluationInputs.model_validate(bad)


def test_compute_results_does_not_mutate_profile():
    p = svc.build_new_profile("a", "b")
    before = p.verdict_outputs.noi
    svc.compute_results(p)
    assert p.verdict_outputs.noi == before


def test_financing_fields_mark_explicit_only_when_sent():
    p = svc.apply_inputs(svc.build_new_profile("a", "b"), _inputs(financing={"interest_rate_pct": 0}))
    cap = p.capital_markets_details
    assert (cap.interest_rate_explicit, cap.term_years_explicit) == (True, False)
    p = svc.apply_inputs(p, _inputs(financing={"term_years": 25}))
    assert p.capital_markets_details.term_years_explicit is True


def test_legacy_evaluation_reopens_with_financing_fields_missing():
    from rental_platform.models.serialization import deal_from_record
    legacy = {"capital_markets_details": {
        "ltv_pct": 75, "interest_rate_pct": 7.5, "term_years": 30,
        "closing_costs_pct": 3, "closing_costs_explicit": True,
    }}  # stored before the explicit rate/term flags existed
    p = deal_from_record(legacy)
    p.acquisition_details.purchase_price = 250000
    p.other_details["wizard_purchase_mode"] = "financed"
    missing = svc.compute_results(p)["missing_fields"]
    assert {"annual_interest_rate_pct", "term_years"} <= set(missing)
    assert "closing_costs" not in missing
