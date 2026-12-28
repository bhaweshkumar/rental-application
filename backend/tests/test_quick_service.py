"""Quick mode service tests (REQ-1603 to REQ-1608, REQ-1613)."""
import pytest

from app.models.schemas.evaluations import EvaluationInputs
from app.models.schemas.quick import QuickRequest
from app.services import evaluation_service as svc
from app.services.quick_defaults import QUICK_DEFAULTS, default_value
from app.services.quick_service import build_quick_profile, compute_quick_results

BASE = {"mode": "QUICK", "strategy": "ltr", "use_suggestions": True, "purchase_price": 200000,
        "monthly_rent": 2400, "monthly_expenses": 900, "purchase_mode": "financed", "down_payment": 50000}


def req(**kw):
    return QuickRequest(**{**BASE, **kw})


def sources(result):
    return {a["key"]: a["source"] for a in result["assumptions"]}


def test_defaults_table():
    assert {d.key: (d.value, d.req) for d in QUICK_DEFAULTS} == {
        "vacancy_pct": (5, "REQ-1604"), "closing_costs_pct": (3, "REQ-1605"), "interest_rate_pct": (7.5, "REQ-1606"),
        "term_years": (30, "REQ-1607"), "rent_ready_repairs": (0.0, "REQ-1608")}
    assert default_value("term_years") == 30


def test_five_inputs_with_suggestions_complete():
    r = compute_quick_results(req())
    assert r["complete"] is True and r["missing_fields"] == []
    assert r["mode"] == r["scope"] == "QUICK"
    assert r["verdict"]["status"] != "investigate"
    assert set(r["deferred_fields"]) >= {"address", "state", "sq_ft", "year_built"}
    assert set(sources(r).values()) == {"suggestion"} and len(r["assumptions"]) == 5
    assert all(a["req"].startswith("REQ-16") for a in r["assumptions"])


def test_cash_lists_three_assumptions():
    r = compute_quick_results(req(purchase_mode="cash", down_payment=None))
    assert sorted(sources(r)) == ["closing_costs_pct", "rent_ready_repairs", "vacancy_pct"]
    assert r["complete"] is True


def test_suggestions_off_leaves_defaults_unknown():
    r = compute_quick_results(req(use_suggestions=False))
    assert not r["complete"] and r["assumptions"] == []
    assert set(r["missing_fields"]) == {"vacancy_pct", "closing_costs", "rent_ready_repairs", "annual_interest_rate_pct", "term_years"}
    assert r["verdict"]["status"] == "investigate"


def test_user_values_and_explicit_zero_kept():
    r = compute_quick_results(req(vacancy_pct=0, rent_ready_repairs=0, interest_rate_pct=6.0, term_years=15, closing_costs_pct=0))
    assert set(sources(r).values()) == {"user"}
    v = {a["key"]: a["value"] for a in r["assumptions"]}
    assert v["vacancy_pct"] == 0 and v["rent_ready_repairs"] == 0 and v["interest_rate_pct"] == 6.0 and v["closing_costs_pct"] == 0


def test_vacancy_blank_in_profile_when_suggestions_off():
    p = build_quick_profile(req(use_suggestions=False))
    assert p.verdict_inputs.vacancy_pct is None and p.property_details.vacancy_is_override is False


def test_missing_price_stays_unknown():
    r = compute_quick_results(QuickRequest.model_construct(**{**BASE, "purchase_price": None}))
    assert not r["complete"] and "purchase_price" in r["missing_fields"]
    assert r["verdict"]["status"] == "investigate"
    assert set(r["financing"].values()) == {None}


def test_matches_wizard_profile():
    q = compute_quick_results(req())
    w = svc.apply_inputs(svc.build_new_profile("", "1 Oak St"), EvaluationInputs(**{
        "property": {"state": "Texas", "asset_type": "Single-Family", "sq_ft": 1500, "year_built": 1995, "market_phase": "Expansion"},
        "purchase_price": 200000, "rent_ready_repairs": 0,
        "financing": {"purchase_mode": "financed", "mode": "Down Payment $", "down_payment": 50000,
                      "interest_rate_pct": 7.5, "term_years": 30, "closing_costs_pct": 3},
        "income": {"monthly_rent": 2400, "vacancy_pct": 5},
        "expenses": {"mode": "monthly_total", "total_amount": 900}}))
    wr = svc.compute_ltr_results(w)
    for k in ("outputs", "output_states", "criteria", "criteria_results", "financing", "verdict"):
        if k == "criteria":  # `*_source` is added by compute_results, not compute_ltr_results (REQ-2606)
            assert q[k] == wr[k] | {"monthly_cash_flow_target_source": "built_in", "dscr_target_source": "built_in"}
            continue
        assert q[k] == wr[k], k


def test_request_validation():
    with pytest.raises(ValueError):
        req(purchase_mode="financed", down_payment=None)
    with pytest.raises(ValueError):
        req(purchase_mode="cash", down_payment=1000)
    with pytest.raises(ValueError):
        req(purchase_mode="cash", down_payment=None, interest_rate_pct=5)
    with pytest.raises(ValueError):
        req(purchase_price=0)
    with pytest.raises(ValueError):
        QuickRequest(**{k: v for k, v in BASE.items() if k != "use_suggestions"})
