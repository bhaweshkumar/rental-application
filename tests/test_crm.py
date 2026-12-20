import json

import pytest
from rental_platform.services.crm_service import (
    import_legacy_deals,
    save_deals,
    load_deals,
)
from rental_platform.models import DealProfile, PropertyDetails
from rental_platform.services.market_service import apply_market_assumptions

def test_save_and_load_deals(tmp_path):
    """Tests that deals can be saved to and loaded from a JSON file."""
    # 1. Create some sample deals
    deal1 = DealProfile(property_details=PropertyDetails(address="123 Main St"))
    deal2 = DealProfile(property_details=PropertyDetails(address="456 Oak Ave"))
    deals_to_save = [deal1, deal2]

    filepath = tmp_path / "deals.json"

    # 2. Save the deals
    save_deals(deals_to_save, str(filepath))

    # 3. Check if file was created and has content
    assert filepath.exists()
    assert filepath.read_text() != ""

    # 4. Load the deals back
    loaded_deals = load_deals(str(filepath))

    # 5. Assert the loaded deals match the original ones
    assert len(loaded_deals) == 2
    assert loaded_deals[0].property_details.address == "123 Main St"
    assert loaded_deals[1].property_details.address == "456 Oak Ave"
    assert loaded_deals[0].id == deal1.id

def test_load_deals_non_existent_file():
    """Tests that loading from a non-existent file returns an empty list."""
    loaded_deals = load_deals("non_existent_file.json")
    assert loaded_deals == []


def test_round_trip_restores_verdict_expenses_and_nested_market(tmp_path):
    deal = DealProfile()
    deal.verdict_inputs.monthly_rent = 2300
    deal.expense_line_items.annual_insurance = 1234
    deal.verdict_outputs.noi = -50
    deal.property_details.vacancy_override = 9.5
    apply_market_assumptions(deal)
    deal.acquisition_details.refi_ltv_pct = 65
    path = tmp_path / "deals.json"
    save_deals([deal], str(path))
    loaded = load_deals(str(path))[0]
    assert loaded == deal
    assert loaded.market_assumptions.state_risk.risk_level == "Unknown"
    imported = import_legacy_deals(str(path)).deals[0]
    assert imported == deal


def test_import_legacy_deals_preserves_source_and_reports_mixed_results(tmp_path):
    source = tmp_path / "legacy.json"
    source.write_text(
        json.dumps(
            [
                {"id": "deal-new", "property_details": {"address": "123 Main St"}, "unknown_field": "keep"},
                {"id": "deal-existing", "property_details": {"address": "456 Oak Ave"}},
                {"id": "deal-bad"},
                "not-a-record",
            ]
        ),
        encoding="utf-8",
    )
    original = source.read_bytes()

    result = import_legacy_deals(
        str(source),
        existing_ids={"deal-existing"},
    )

    assert source.read_bytes() == original
    assert result.imported == 1
    assert result.skipped == 1
    assert result.failed == 2
    assert result.deals[0].other_details["unknown_field"] == "keep"