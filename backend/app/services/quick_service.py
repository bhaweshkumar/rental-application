"""Quick mode (Phase 15): a stateless verdict from about five inputs plus visible suggested defaults.

Reuses the one verdict engine (evaluate_assessment). Nothing here is stored, and the Full wizard
builders (build_new_profile, apply_inputs, compute_ltr_results) are called unchanged (REQ-1612).
"""
import copy
from dataclasses import replace

from app.constants.criteria_defaults import BUILT_IN_DSCR_TARGET, BUILT_IN_MONTHLY_CASH_FLOW_TARGET
from app.models.domain.domain import DealProfile
from app.models.schemas.evaluations import EvaluationInputs
from app.models.schemas.quick import QuickRequest
from app.services.calc.verdict_service import (
    CANONICAL_FIELD_STEPS,
    build_assessment,
    evaluate_assessment,
    evaluate_criteria,
    get_missing_fields_for_step,
    refresh_deal_calculations,
)
from app.services.evaluation_service import ENGINE_VERSION, _OUTPUT_METRICS, _num, apply_inputs, build_new_profile
from app.services.quick_defaults import QUICK_DEFAULTS, default_value

# Property-step fields the Full wizard needs but Quick does not (D14).
DEFERRED_FIELDS = ["address", "state", "sq_ft", "year_built", "market_phase"]


def _assumptions(req: QuickRequest) -> list[dict]:
    """Applied values only: typed ones are `user`, filled ones are `suggestion` (D8, D11)."""
    items = []
    for d in QUICK_DEFAULTS:
        if req.purchase_mode == "cash" and d.key in ("interest_rate_pct", "term_years"):
            continue
        given = getattr(req, d.key)
        if given is None and not req.use_suggestions:
            continue
        items.append({
            "key": d.key, "label": d.label, "value": d.value if given is None else given, "unit": d.unit,
            "source": "suggestion" if given is None else "user", "req": d.req,
        })
    return items


def build_quick_profile(req: QuickRequest) -> DealProfile:
    """A throwaway profile: typed values go through apply_inputs; suggestions exist only on this copy."""
    financed = req.purchase_mode == "financed"
    inputs = {
        "financing": {"purchase_mode": req.purchase_mode, **({"mode": "Down Payment $"} if financed else {}),
                      **{k: v for k in ("down_payment", "interest_rate_pct", "term_years", "closing_costs_pct")
                         if (v := getattr(req, k)) is not None}},
        "income": {"monthly_rent": req.monthly_rent, **({"vacancy_pct": req.vacancy_pct} if req.vacancy_pct is not None else {})},
        "expenses": {"mode": "monthly_total", "total_amount": req.monthly_expenses},
    }
    if req.purchase_price is not None:
        inputs["purchase_price"] = req.purchase_price
    if req.rent_ready_repairs is not None:
        inputs["rent_ready_repairs"] = req.rent_ready_repairs
    p = apply_inputs(build_new_profile(req.name or "Quick analysis", req.address or ""), EvaluationInputs(**inputs))
    cap, vi = p.capital_markets_details, p.verdict_inputs
    if req.vacancy_pct is None:  # unknown unless suggested; the domain default is never trusted (D13)
        vi.vacancy_pct = float(default_value("vacancy_pct")) if req.use_suggestions else None
    if req.use_suggestions:
        if req.closing_costs_pct is None:
            cap.closing_costs_pct, cap.closing_costs_explicit = int(default_value("closing_costs_pct")), True
        if financed and req.interest_rate_pct is None:
            cap.interest_rate_pct, cap.interest_rate_explicit = float(default_value("interest_rate_pct")), True
        if financed and req.term_years is None:
            cap.term_years, cap.term_years_explicit = int(default_value("term_years")), True
        if req.rent_ready_repairs is None:
            vi.rent_ready_repairs = float(default_value("rent_ready_repairs"))
    return p


def compute_quick_results(
    req: QuickRequest,
    *, default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET, default_dscr_target: float = BUILT_IN_DSCR_TARGET,
    default_sources: tuple[str, str] = ("built_in", "built_in"),
) -> dict:
    p = copy.deepcopy(build_quick_profile(req))
    blank_vacancy = p.verdict_inputs.vacancy_pct is None
    if blank_vacancy:
        p.verdict_inputs.vacancy_pct = 0.0  # placeholder: refresh does arithmetic on it; re-blanked below
    refresh_deal_calculations(p)
    if blank_vacancy:
        p.verdict_inputs.vacancy_pct = None
    vo, cap = p.verdict_outputs, p.capital_markets_details
    assessment = build_assessment(p, default_monthly_cash_flow_target=default_monthly_cash_flow_target, default_dscr_target=default_dscr_target)
    evaluation = evaluate_assessment(assessment)
    names = [*evaluation.missing_fields,
             *(n for step in ("rent", "expenses", "financing") for n in get_missing_fields_for_step(step, p))]
    order = {n: i for i, n in enumerate(CANONICAL_FIELD_STEPS)}
    missing = sorted(dict.fromkeys(names), key=lambda n: order.get(n, len(order)))
    if missing:
        evaluation = replace(evaluation, missing_fields=missing, status="investigate",
                             reasons=["Missing or invalid inputs: " + ", ".join(missing)])
    has_price = (p.acquisition_details.purchase_price or 0) > 0
    return {
        "mode": "QUICK",
        "scope": "QUICK",
        "use_suggestions": req.use_suggestions,
        "engine_version": ENGINE_VERSION,
        "complete": not missing,
        "missing_fields": missing,
        "deferred_fields": DEFERRED_FIELDS,
        "criteria": {
            "monthly_cash_flow_target": assessment.monthly_cash_flow_target,
            "dscr_target": assessment.dscr_target,
            "monthly_cash_flow_target_is_default": True,
            "dscr_target_is_default": True,
            "monthly_cash_flow_target_source": default_sources[0],
            "dscr_target_source": default_sources[1],
        },
        "criteria_results": evaluate_criteria(assessment, evaluation),
        "verdict": {"status": evaluation.status, "reasons": list(evaluation.reasons)},
        "outputs": {
            "annual_operating_expenses": vo.annual_operating_expenses,
            **{o: (getattr(evaluation, m).value if getattr(evaluation, m).state == "available" else None)
               for o, m in _OUTPUT_METRICS.items()},
        },
        "output_states": {o: getattr(evaluation, m).state for o, m in _OUTPUT_METRICS.items()},
        "financing": {
            "loan_amount": _num(cap.loan_amount, has_price),
            "down_payment": _num(cap.down_payment, has_price),
            "closing_costs": _num(cap.closing_costs, has_price),
            "monthly_payment": _num(cap.monthly_payment, has_price),
            "annual_debt_service": _num(cap.annual_debt_service, has_price),
        },
        "assumptions": _assumptions(req),
    }
