"""Immutable wizard snapshot serialization and guarded draft restoration."""
import copy
from dataclasses import asdict

from rental_platform.models import DealProfile, VersionedAssessment
from rental_platform.models.serialization import deal_from_record as _deal_from_record
from rental_platform.services.verdict_service import (
    evaluate_assessment,
    get_missing_fields_for_step,
    refresh_deal_calculations,
)


def make_snapshot(profile: DealProfile) -> dict:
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
