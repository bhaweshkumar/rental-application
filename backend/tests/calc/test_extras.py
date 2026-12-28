"""Phase 28 financing extras (REQ-2901, REQ-2902): worked examples, unknown versus 0, golden no-extras."""
import pytest
from pydantic import ValidationError

from app.models.schemas.evaluations import EvaluationInputs
from app.services import evaluation_service as svc
from app.services.calc.dcf_service import _validate_holding_period
from app.services.calc.extras_service import CombinedLtvError, calculate_extras


def profile(ltv=90, mode="financed", **extras):
    base = {
        "property": {"state": "Texas", "sq_ft": 1500, "year_built": 1995, "market_phase": "Expansion"},
        "purchase_price": 250000,
        "financing": {"purchase_mode": mode, "ltv_pct": ltv, "closing_costs_pct": 3,
                      "interest_rate_pct": 7.5, "term_years": 30, **extras},
        "rent_ready_repairs": 0,
        "income": {"monthly_rent": 2000, "vacancy_pct": 5},
        "expenses": {"annual_property_taxes": 3000, "annual_insurance": 1200, "monthly_hoa": 0,
                     "monthly_property_management": 0, "monthly_maintenance_reserve": 100,
                     "monthly_owner_paid_utilities": 0, "monthly_other_expenses": 0},
    }
    return svc.apply_inputs(svc.build_new_profile("a", "b"), EvaluationInputs.model_validate(base))


def test_worked_example_3_all_extras_to_the_cent():
    r = svc.compute_results(profile(pmi_rate_pct=0.6, points_pct=1, heloc_amount=20000,
                                    heloc_rate_pct=9, capex_reserve_pct=5))
    o = r["outputs"]
    assert o["pmi_monthly"] == 112.50 and o["points_cost"] == 2250.00
    assert o["heloc_monthly_interest"] == 150.00 and o["capex_reserve_monthly"] == 95.00
    assert o["combined_ltv_pct"] == 98.00
    assert o["annual_debt_service_incl_extras"] == pytest.approx(22028.79, abs=0.005)
    assert o["noi"] == 16260.00
    assert o["monthly_cash_flow"] == -480.73
    assert o["dscr"] == pytest.approx(0.7381, abs=0.0001)
    assert o["total_cash_required"] == 14750.00
    assert set(r["extras_state"].values()) == {"set"} and r["extras_missing_fields"] == []


def test_golden_no_extras_equals_baseline():
    base = svc.compute_results(profile())
    o = base["outputs"]
    assert o["total_cash_required"] == 32500.00  # without extras, spec example 3
    assert o["noi"] == 1900 * 12 - 3000 - 1200 - 1200
    assert o["pmi_monthly"] is None and base["extras_state"]["pmi_monthly"] == "unknown"
    assert base["extras_missing_fields"] == ["pmi_rate_pct"]
    assert o["monthly_cash_flow"] is not None and o["dscr"] is not None  # unset PMI does not null results


def test_pmi_gate_at_80_and_81():
    at80 = svc.compute_results(profile(ltv=80, pmi_rate_pct=0.6))
    assert at80["outputs"]["pmi_monthly"] == 0.0 and at80["extras_state"]["pmi_monthly"] == "not_applicable"
    at81 = svc.compute_results(profile(ltv=81, pmi_rate_pct=0.6))
    assert at81["outputs"]["pmi_monthly"] == round(250000 * 0.81 * 0.6 / 100 / 12, 2)


def test_example_2_heloc_does_not_trigger_pmi():
    r = svc.compute_results(profile(ltv=75, pmi_rate_pct=0.6, heloc_amount=20000, heloc_rate_pct=9))
    assert r["outputs"]["combined_ltv_pct"] == 83.0 and r["outputs"]["pmi_monthly"] == 0.0
    assert r["extras_state"]["pmi_monthly"] == "not_applicable"


def test_explicit_zero_is_set_and_unknown_is_not_zero():
    zero = svc.compute_results(profile(pmi_rate_pct=0))
    assert zero["outputs"]["pmi_monthly"] == 0.0 and zero["extras_state"]["pmi_monthly"] == "set"
    zero_points = svc.compute_results(profile(points_pct=0))
    assert zero_points["extras_state"]["points_cost"] == "set"
    assert svc.compute_results(profile())["extras_state"]["points_cost"] == "not_applicable"


def test_heloc_without_rate_is_unknown_not_zero():
    r = svc.compute_results(profile(pmi_rate_pct=0.6, heloc_amount=20000))
    assert r["outputs"]["heloc_monthly_interest"] is None
    assert r["extras_state"]["heloc_monthly_interest"] == "unknown"
    assert "heloc_rate_pct" in r["extras_missing_fields"]
    assert r["outputs"]["monthly_cash_flow"] is None and r["outputs"]["dscr"] is None
    assert r["outputs"]["annual_debt_service_incl_extras"] is None


def test_combined_ltv_over_100_rejected_naming_heloc_amount():
    with pytest.raises(CombinedLtvError) as e:
        profile(ltv=90, heloc_amount=30000, heloc_rate_pct=9)
    assert e.value.args[0] == "heloc_amount"


def test_cash_purchase_and_zero_denominators():
    r = svc.compute_results(profile(mode="cash", pmi_rate_pct=0.6))
    assert r["outputs"]["pmi_monthly"] == 0.0 and r["outputs"]["combined_ltv_pct"] is None
    assert r["outputs"]["dscr"] is None
    x = calculate_extras(purchase_price=0, loan_amount=0, cash_purchase=False, pmi_rate_pct=None,
                         points_pct=None, heloc_amount=None, heloc_rate_pct=None,
                         capex_reserve_pct=None, annual_egi=None, annual_debt_service=None)
    assert x["values"]["combined_ltv_pct"] is None and x["active"] is False


def test_blank_clears_and_zero_round_trips():
    p = profile(pmi_rate_pct=0, capex_reserve_pct=5)
    assert p.verdict_inputs.pmi_rate_pct == 0
    p2 = svc.apply_inputs(p, EvaluationInputs.model_validate({"financing": {"pmi_rate_pct": None}}))
    assert p2.verdict_inputs.pmi_rate_pct is None and p2.verdict_inputs.capex_reserve_pct == 5


@pytest.mark.parametrize("bad", [{"pmi_rate_pct": 5.1}, {"points_pct": -1}, {"heloc_rate_pct": 26}, {"capex_reserve_pct": 31}])
def test_extras_bounds(bad):
    with pytest.raises(ValidationError):
        EvaluationInputs.model_validate({"financing": bad})


@pytest.mark.parametrize("years", [1, 10, 30])
def test_horizon_accepts_up_to_30(years):
    _validate_holding_period(years)


@pytest.mark.parametrize("years", [0, 31, True, 5.0])
def test_horizon_rejects(years):
    with pytest.raises(ValueError):
        _validate_holding_period(years)
