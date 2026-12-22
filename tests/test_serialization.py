"""dict -> DealProfile deserialization lives in the model layer, free of persistence code."""
from dataclasses import asdict

from rental_platform.models import DealProfile
from rental_platform.models.serialization import deal_from_record, normalize_deal_status
from rental_platform.services.market_service import apply_market_assumptions


def test_round_trip_preserves_all_sections():
    deal = DealProfile()
    deal.property_details.address = "1 Main St"
    deal.property_details.state = "TX"
    deal.verdict_inputs.monthly_rent = 2400.0
    deal.expense_line_items.annual_property_taxes = 3000.0
    deal.other_details["note"] = "kept"

    restored = deal_from_record(asdict(deal))

    assert asdict(restored) == asdict(deal)


def test_round_trip_preserves_market_assumptions():
    deal = DealProfile()
    deal.property_details.state = "TX"
    apply_market_assumptions(deal)
    assert deal.market_assumptions is not None

    restored = deal_from_record(asdict(deal))

    assert restored.market_assumptions == deal.market_assumptions
    assert restored.property_details.market_assumptions == deal.property_details.market_assumptions


def test_unknown_status_is_normalized_to_analysis():
    assert normalize_deal_status("Lost") == "Analysis"
    assert deal_from_record({"status": "Lost"}).status == "Analysis"
    assert normalize_deal_status("Closed") == "Closed"


def test_missing_sections_use_defaults():
    restored = deal_from_record({"id": "abc"})
    assert restored.id == "abc"
    assert restored.status == "Analysis"
    assert restored.market_assumptions is None
