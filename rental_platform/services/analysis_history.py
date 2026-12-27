"""Immutable wizard snapshot serialization and guarded draft restoration."""
import copy
from dataclasses import asdict
from typing import Optional

from rental_platform.models import DealProfile, VersionedAssessment
from rental_platform.models.serialization import deal_from_record as _deal_from_record
from rental_platform.services.results_blocks import (
    build_depreciation_block, build_market_block, build_profit_first_block, build_projection_block, build_refinance_block,
    build_value_add_block,
)
from rental_platform.services.verdict_service import (
    build_assessment,
    evaluate_criteria,
    evaluate_assessment,
    evaluate_deal_assessment,
    get_missing_fields_for_step,
    get_warnings,
    missing_fields_by_step,
    refresh_deal_calculations,
)

SNAPSHOT_SCHEMA_VERSION = 2
_METRIC_FIELDS = (
    "noi", "effective_gross_income", "monthly_cash_flow", "dscr",
    "cap_rate", "cash_on_cash", "total_cash_required",
)


def build_snapshot_payload(
    deal: DealProfile,
    origin: str,
    revision: int,
    engine_version: str,
    evaluation_inputs: Optional[dict] = None,
    strategy: str = "ltr",
) -> dict:
    """Schema v2 payload (ADR-6): deterministic for one deal_data, engine version, and revision.

    No wall-clock value is included; timestamps live on the stored row. `evaluation_inputs`
    is the API-level inputs view, supplied by the caller (it is not a rental_platform concept).
    """
    if origin not in {"save", "decision"}:
        raise ValueError("origin must be 'save' or 'decision'.")
    working = copy.deepcopy(deal)
    refresh_deal_calculations(working)
    assessment = build_assessment(working)
    evaluation = evaluate_deal_assessment(working)
    metrics = {name: asdict(getattr(evaluation, name)) for name in _METRIC_FIELDS}
    return {
        "schema_version": SNAPSHOT_SCHEMA_VERSION,
        "engine_version": engine_version,
        "origin": origin,
        "strategy": strategy,  # additive; a payload without it reads as "ltr"
        "source_revision": revision,
        "inputs": {"evaluation": evaluation_inputs, "assessment": asdict(assessment)},
        "assumptions": {
            "criteria": {
                "monthly_cash_flow_target": assessment.monthly_cash_flow_target,
                "dscr_target": assessment.dscr_target,
            },
            "purchase_mode": assessment.purchase_mode,
            "expense_mode": assessment.expense_mode,
            "financing_mode": working.other_details.get("wizard_financing_mode", "LTV %"),
            "vacancy_is_override": working.property_details.vacancy_is_override,
        },
        "results": {
            "evaluation": {
                "status": evaluation.status,
                "reasons": list(evaluation.reasons),
                "missing_fields": list(evaluation.missing_fields),
                "metrics": metrics,
                "criteria_results": evaluate_criteria(assessment, evaluation),
            },
            "market": build_market_block(working),
            "value_add": build_value_add_block(working),
            "projection": build_projection_block(working),
            "refinance": build_refinance_block(working),
            "depreciation": build_depreciation_block(working),
            "profit_first": build_profit_first_block(working),
        },
        "availability": {name: metric["state"] for name, metric in metrics.items()},
        "warnings": get_warnings(working),
        "missing_fields": list(evaluation.missing_fields),
    }


def make_snapshot(profile: DealProfile) -> dict:
    """Legacy schema v1 writer. Retained only for restore fixtures; production writes use build_snapshot_payload."""
    deal = copy.deepcopy(profile)
    refresh_deal_calculations(deal)
    capital = deal.capital_markets_details
    inputs = deal.verdict_inputs
    assessment = VersionedAssessment(
        purchase_mode="financed",
        purchase_price=deal.acquisition_details.purchase_price,
        monthly_rent=inputs.monthly_rent,
        monthly_other_income=inputs.monthly_other_income,
        vacancy_pct=inputs.vacancy_pct,
        expense_mode="itemized",
        expense_items=copy.deepcopy(deal.expense_line_items),
        down_payment=capital.down_payment,
        loan_amount=capital.loan_amount,
        annual_interest_rate_pct=capital.interest_rate_pct,
        term_years=capital.term_years,
        closing_costs=capital.closing_costs,
        rent_ready_repairs=inputs.rent_ready_repairs,
    )
    evaluation = evaluate_assessment(assessment)
    evaluation_data = asdict(evaluation)
    missing = list(dict.fromkeys(
        field
        for field in [
            *evaluation.missing_fields,
            *(field for step in ("property", "rent", "financing", "expenses")
              for field in get_missing_fields_for_step(step, deal)),
        ]
    ))
    values = {
        name: value for name, value in evaluation_data.items()
        if isinstance(value, dict) and "state" in value
    }
    return {
        "schema_version": 1,
        "inputs": {"profile": asdict(deal), "assessment": asdict(assessment)},
        "assumptions": {
            "monthly_cash_flow_target": assessment.monthly_cash_flow_target,
            "dscr_target": assessment.dscr_target,
        },
        "results": {"evaluation": evaluation_data, "verdict_outputs": asdict(deal.verdict_outputs)},
        "availability": {name: value["state"] for name, value in values.items()},
        "warnings": list(evaluation.reasons),
        "missing_fields": missing,
    }


def _contains_shape(value, expected) -> bool:
    if isinstance(expected, dict):
        return isinstance(value, dict) and all(
            key in value and _contains_shape(value[key], item)
            for key, item in expected.items()
        )
    return True


def restore_snapshot(payload: dict) -> DealProfile:
    """Reject incomplete history instead of filling absent values with defaults."""
    try:
        profile = payload["inputs"]["profile"]
        if payload["schema_version"] != 1 or not _contains_shape(profile, asdict(DealProfile())):
            raise ValueError
        return _deal_from_record(copy.deepcopy(profile))
    except (KeyError, TypeError, ValueError):
        raise ValueError("This historical analysis lacks a complete editable draft.") from None
