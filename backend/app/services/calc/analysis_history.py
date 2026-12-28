"""Immutable wizard snapshot serialization and guarded draft restoration."""
import copy
from dataclasses import asdict
from typing import Optional

from app.constants.criteria_defaults import BUILT_IN_DSCR_TARGET, BUILT_IN_MONTHLY_CASH_FLOW_TARGET
from app.models.domain import DealProfile, VersionedAssessment
from app.models.domain.serialization import deal_from_record as _deal_from_record
from app.services.calc.flip_service import calculate_flip, flip_inputs_from_profile
from app.services.calc.multifamily_service import calculate_multifamily, multifamily_inputs_from_profile
from app.services.calc.str_service import calculate_str, str_inputs_from_profile
from app.services.calc.wholesale_service import calculate_wholesale, wholesale_inputs_from_profile
from app.services.calc.results_blocks import (
    build_depreciation_block, build_market_block, build_profit_first_block, build_projection_block, build_refinance_block,
    build_value_add_block,
)
from app.services.calc.verdict_service import (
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
# Versions readers and the save path accept; add the new version here when SNAPSHOT_SCHEMA_VERSION bumps.
SUPPORTED_SNAPSHOT_SCHEMA_VERSIONS = frozenset({1, 2})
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
    comps: Optional[dict] = None,
    *, default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET, default_dscr_target: float = BUILT_IN_DSCR_TARGET,
) -> dict:
    """Adds the optional `comps` evidence block (D14, additive key); see `_build_snapshot_core`."""
    payload = _build_snapshot_core(
        deal, origin, revision, engine_version, evaluation_inputs, strategy, default_monthly_cash_flow_target=default_monthly_cash_flow_target, default_dscr_target=default_dscr_target,
    )
    if comps is not None:
        payload["comps"] = comps
    return payload


def _build_snapshot_core(
    deal: DealProfile,
    origin: str,
    revision: int,
    engine_version: str,
    evaluation_inputs: Optional[dict] = None,
    strategy: str = "ltr",
    *, default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET, default_dscr_target: float = BUILT_IN_DSCR_TARGET,
) -> dict:
    """Schema v2 payload (ADR-6): deterministic for one deal_data, engine version, and revision.

    No wall-clock value is included; timestamps live on the stored row. `evaluation_inputs`
    is the API-level inputs view, supplied by the caller (it is not a calc-package concept).
    """
    if origin not in {"save", "decision"}:
        raise ValueError("origin must be 'save' or 'decision'.")
    if strategy == "flip":
        return _flip_snapshot_payload(deal, origin, revision, engine_version, evaluation_inputs)
    if strategy == "wholesale":
        return _wholesale_snapshot_payload(deal, origin, revision, engine_version, evaluation_inputs)
    if strategy == "str":
        return _str_snapshot_payload(deal, origin, revision, engine_version, evaluation_inputs, default_monthly_cash_flow_target=default_monthly_cash_flow_target, default_dscr_target=default_dscr_target)
    if strategy == "multifamily":
        return _multifamily_snapshot_payload(deal, origin, revision, engine_version, evaluation_inputs, default_monthly_cash_flow_target=default_monthly_cash_flow_target, default_dscr_target=default_dscr_target)
    working = copy.deepcopy(deal)
    refresh_deal_calculations(working)
    assessment = build_assessment(working, default_monthly_cash_flow_target=default_monthly_cash_flow_target, default_dscr_target=default_dscr_target)
    evaluation = evaluate_deal_assessment(working, default_monthly_cash_flow_target=default_monthly_cash_flow_target, default_dscr_target=default_dscr_target)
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


def _flip_snapshot_payload(deal: DealProfile, origin: str, revision: int, engine_version: str, evaluation_inputs: Optional[dict]) -> dict:
    """Schema v2 payload for a Flip evaluation (REQ-910): inputs, criteria, the Flip block and Flip's own missing list."""
    block = calculate_flip(flip_inputs_from_profile(deal), engine_version)
    return {
        "schema_version": SNAPSHOT_SCHEMA_VERSION,
        "engine_version": engine_version,
        "origin": origin,
        "strategy": "flip",
        "source_revision": revision,
        "inputs": {"evaluation": evaluation_inputs},
        "assumptions": {
            "criteria": {name: c["value"] for name, c in block["criteria"].items()},
            "purchase_mode": deal.other_details.get("wizard_purchase_mode"),
        },
        "results": {
            # status/reasons/missing_fields/criteria_results keep the key History reads for every strategy
            "evaluation": {
                "status": block["verdict"]["status"], "reasons": block["verdict"]["reasons"],
                "missing_fields": block["missing_fields"], "criteria_results": block["criteria_results"],
            },
            "flip": block,
        },
        "availability": {},
        "warnings": block["warnings"],
        "missing_fields": list(block["missing_fields"]),
    }


def _wholesale_snapshot_payload(deal: DealProfile, origin: str, revision: int, engine_version: str, evaluation_inputs: Optional[dict]) -> dict:
    """Schema v2 payload for a Wholesale evaluation (REQ-1010): inputs, criteria, the Wholesale block and its own missing list."""
    block = calculate_wholesale(wholesale_inputs_from_profile(deal), engine_version)
    return {
        "schema_version": SNAPSHOT_SCHEMA_VERSION,
        "engine_version": engine_version,
        "origin": origin,
        "strategy": "wholesale",
        "source_revision": revision,
        "inputs": {"evaluation": evaluation_inputs},
        "assumptions": {"criteria": {name: c["value"] for name, c in block["criteria"].items()}},
        "results": {
            "evaluation": {
                "status": block["verdict"]["status"], "reasons": block["verdict"]["reasons"],
                "missing_fields": block["missing_fields"], "criteria_results": block["criteria_results"],
            },
            "wholesale": block,
        },
        "availability": {},
        "warnings": block["warnings"],
        "missing_fields": list(block["missing_fields"]),
    }


def _str_snapshot_payload(deal: DealProfile, origin: str, revision: int, engine_version: str, evaluation_inputs: Optional[dict], *, default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET, default_dscr_target: float = BUILT_IN_DSCR_TARGET) -> dict:
    """Schema v2 payload for a Short-term rental evaluation (REQ-1210): inputs, criteria, the STR block and its own missing list."""
    block = calculate_str(str_inputs_from_profile(deal), engine_version, default_monthly_cash_flow_target=default_monthly_cash_flow_target, default_dscr_target=default_dscr_target)
    return {
        "schema_version": SNAPSHOT_SCHEMA_VERSION,
        "engine_version": engine_version,
        "origin": origin,
        "strategy": "str",
        "source_revision": revision,
        "inputs": {"evaluation": evaluation_inputs},
        "assumptions": {
            "criteria": {name: c["value"] for name, c in block["criteria"].items()},
            "purchase_mode": deal.other_details.get("wizard_purchase_mode"),
        },
        "results": {
            "evaluation": {
                "status": block["verdict"]["status"], "reasons": block["verdict"]["reasons"],
                "missing_fields": block["missing_fields"], "criteria_results": block["criteria_results"],
            },
            "str": block,
        },
        "availability": {},
        "warnings": block["warnings"],
        "missing_fields": list(block["missing_fields"]),
    }


def _multifamily_snapshot_payload(deal: DealProfile, origin: str, revision: int, engine_version: str, evaluation_inputs: Optional[dict], *, default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET, default_dscr_target: float = BUILT_IN_DSCR_TARGET) -> dict:
    """Schema v2 payload for a Multifamily evaluation (REQ-1910): inputs, criteria, the Multifamily block and its own missing list."""
    block = calculate_multifamily(multifamily_inputs_from_profile(deal), engine_version, default_monthly_cash_flow_target=default_monthly_cash_flow_target, default_dscr_target=default_dscr_target)
    return {
        "schema_version": SNAPSHOT_SCHEMA_VERSION,
        "engine_version": engine_version,
        "origin": origin,
        "strategy": "multifamily",
        "source_revision": revision,
        "inputs": {"evaluation": evaluation_inputs},
        "assumptions": {
            "criteria": {name: c["value"] for name, c in block["criteria"].items()},
            "purchase_mode": deal.other_details.get("wizard_purchase_mode"),
        },
        "results": {
            "evaluation": {
                "status": block["verdict"]["status"], "reasons": block["verdict"]["reasons"],
                "missing_fields": block["missing_fields"], "criteria_results": block["criteria_results"],
            },
            "multifamily": block,
        },
        "availability": {},
        "warnings": block["warnings"],
        "missing_fields": list(block["missing_fields"]),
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
