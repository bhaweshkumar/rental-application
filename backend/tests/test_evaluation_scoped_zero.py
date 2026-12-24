"""Amendment A2 REQ-011: scoped zero defaults."""
from rental_platform.services.verdict_service import _EXPENSE_FIELDS

from app.services.evaluation_service import apply_inputs, build_new_profile, compute_results
from app.models.schemas.evaluations import EvaluationInputs


def _apply(profile, **kw):
    return apply_inputs(profile, EvaluationInputs(**kw))


def _new():
    return build_new_profile("n", "1 Oak St")


def test_expenses_group_zero_fills_itemized():
    p = _apply(_new(), expenses={"annual_insurance": 900})
    assert p.expense_line_items.annual_insurance == 900
    assert all(getattr(p.expense_line_items, f) == 0.0 for f in _EXPENSE_FIELDS if f != "annual_insurance")
    assert compute_results(p)["missing_fields_by_step"]["expenses"] == []


def test_expenses_total_mode_does_not_fill_items():
    p = _apply(_new(), expenses={"mode": "monthly_total"})
    assert all(getattr(p.expense_line_items, f) is None for f in _EXPENSE_FIELDS)


def test_property_group_zero_fills_repairs_but_not_excluded():
    p = _apply(_new(), property={"state": "Texas"})
    assert p.verdict_inputs.rent_ready_repairs == 0.0
    assert p.acquisition_details.purchase_price is None
    assert p.verdict_inputs.monthly_rent is None
    assert all(getattr(p.expense_line_items, f) is None for f in _EXPENSE_FIELDS)


def test_explicit_repairs_not_overwritten_and_null_clear_stays():
    p = _apply(_new(), property={"state": "Texas"}, rent_ready_repairs=500)
    assert p.verdict_inputs.rent_ready_repairs == 500
    p = _apply(_new(), property={"state": "Texas"}, rent_ready_repairs=None)
    assert p.verdict_inputs.rent_ready_repairs is None


def test_other_groups_do_not_fill():
    p = _apply(_new(), income={"monthly_rent": 1000}, financing={"purchase_mode": "cash"})
    assert p.verdict_inputs.rent_ready_repairs is None
    assert all(getattr(p.expense_line_items, f) is None for f in _EXPENSE_FIELDS)


# REQ-012: property defaults unconfirmed for new evaluations only.
def _prop_missing(p):
    return set(compute_results(p)["missing_fields_by_step"]["property"])


def test_new_evaluation_property_defaults_missing_until_saved():
    p = _new()
    assert {"sq_ft", "year_built", "market_phase"} <= _prop_missing(p)
    p = _apply(p, property={"sq_ft": 1200})
    assert {"year_built", "market_phase"} <= _prop_missing(p) and "sq_ft" not in _prop_missing(p)
    p = _apply(p, property={"year_built": 1990, "market_phase": "Expansion"})
    assert not {"sq_ft", "year_built", "market_phase"} & _prop_missing(p)


def test_legacy_evaluation_property_completeness_unchanged():
    p = _new()
    p.other_details.pop("property_defaults_unconfirmed")
    assert not {"sq_ft", "year_built", "market_phase"} & _prop_missing(p)
