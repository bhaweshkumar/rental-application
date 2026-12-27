"""Schema v2 snapshot builder: determinism, isolation, origin, flat missing list (ADR-6, D-2)."""
import copy
import json

import pytest

from app.models.domain import DealProfile
from app.services.calc.analysis_history import build_snapshot_payload, restore_snapshot
from app.services.calc.verdict_service import (
    CANONICAL_FIELD_STEPS,
    missing_fields_by_step,
    refresh_deal_calculations,
)


def _deal() -> DealProfile:
    deal = DealProfile()
    deal.property_details.address = "1 Main St"
    deal.property_details.state = "TX"
    deal.acquisition_details.purchase_price = 300000
    deal.verdict_inputs.monthly_rent = 3000
    deal.verdict_inputs.rent_ready_repairs = 0
    deal.expense_line_items.annual_property_taxes = 3000
    deal.expense_line_items.annual_insurance = 1200
    deal.expense_line_items.monthly_property_management = 200
    deal.expense_line_items.monthly_maintenance_reserve = 150
    deal.capital_markets_details.closing_costs_explicit = True
    deal.capital_markets_details.interest_rate_explicit = True
    deal.capital_markets_details.term_years_explicit = True
    deal.other_details["wizard_purchase_mode"] = "financed"
    refresh_deal_calculations(deal)
    return deal


def test_payload_is_schema_v2_with_origin_and_engine_version():
    payload = build_snapshot_payload(_deal(), origin="save", revision=7, engine_version="2026.12.3")

    assert payload["schema_version"] == 2
    assert payload["origin"] == "save"
    assert payload["source_revision"] == 7
    assert payload["engine_version"] == "2026.12.3"


def test_builder_is_deterministic_for_same_input():
    deal = _deal()
    first = build_snapshot_payload(deal, origin="save", revision=1, engine_version="2026.12.3")
    second = build_snapshot_payload(deal, origin="save", revision=1, engine_version="2026.12.3")

    assert first == second


def test_payload_is_isolated_from_later_mutation():
    deal = _deal()
    payload = build_snapshot_payload(deal, origin="save", revision=1, engine_version="2026.12.3")
    frozen = copy.deepcopy(payload)

    deal.verdict_inputs.monthly_rent = 9999
    deal.expense_line_items.annual_insurance = 0

    assert payload == frozen


def test_payload_has_no_legacy_verdict_outputs_or_title_case_status():
    payload = build_snapshot_payload(_deal(), origin="save", revision=1, engine_version="2026.12.3")
    text = json.dumps(payload)

    assert "verdict_outputs" not in text
    assert payload["results"]["evaluation"]["status"] in {"pass", "fail", "investigate"}
    assert "Pass" not in text and "Caution" not in text


def test_criteria_list_every_target_the_engine_used():
    payload = build_snapshot_payload(_deal(), origin="save", revision=1, engine_version="2026.12.3")

    assert payload["assumptions"]["criteria"] == {
        "monthly_cash_flow_target": 300.0,
        "dscr_target": 1.2,
    }


def test_missing_fields_are_flat_and_derive_by_step():
    deal = _deal()
    deal.property_details.address = ""
    deal.verdict_inputs.monthly_rent = None
    payload = build_snapshot_payload(deal, origin="save", revision=1, engine_version="2026.12.3")

    flat = payload["missing_fields"]
    assert flat == payload["results"]["evaluation"]["missing_fields"]
    assert flat == ["address", "monthly_rent"]
    assert missing_fields_by_step(flat) == {
        "property": ["address"],
        "income": ["monthly_rent"],
        "expenses": [],
        "financing": [],
    }


def test_by_step_mapping_covers_every_canonical_name():
    assert set(missing_fields_by_step(list(CANONICAL_FIELD_STEPS))) == {"property", "income", "expenses", "financing"}
    assert sum(len(v) for v in missing_fields_by_step(list(CANONICAL_FIELD_STEPS)).values()) == len(CANONICAL_FIELD_STEPS)


def test_unknown_metric_values_are_null_not_zero():
    deal = _deal()
    deal.acquisition_details.purchase_price = 0
    refresh_deal_calculations(deal)
    payload = build_snapshot_payload(deal, origin="save", revision=1, engine_version="2026.12.3")

    metrics = payload["results"]["evaluation"]["metrics"]
    assert metrics["cap_rate"]["value"] is None
    assert metrics["cap_rate"]["state"] == "unavailable"


def test_invalid_origin_is_rejected():
    with pytest.raises(ValueError):
        build_snapshot_payload(_deal(), origin="client", revision=1, engine_version="2026.12.3")


def test_restore_snapshot_rejects_v2_payloads():
    payload = build_snapshot_payload(_deal(), origin="save", revision=1, engine_version="2026.12.3")

    with pytest.raises(ValueError):
        restore_snapshot(payload)


def test_payload_records_strategy_additively_and_keeps_schema_v2():
    default = build_snapshot_payload(_deal(), origin="save", revision=1, engine_version="e")
    flip = build_snapshot_payload(_deal(), origin="save", revision=1, engine_version="e", strategy="future")  # flip, wholesale and str have their own payloads
    assert default["strategy"] == "ltr" and flip["strategy"] == "future"
    assert default["schema_version"] == flip["schema_version"] == 2
    assert {k: v for k, v in flip.items() if k != "strategy"} == {k: v for k, v in default.items() if k != "strategy"}
