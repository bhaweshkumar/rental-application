from rental_platform.models import DealProfile
from rental_platform.services.results_blocks import build_market_block, build_value_add_block


def test_blocks_without_saved_value_add_or_state():
    d = DealProfile()
    d.property_details.state = ""
    m = build_market_block(d)
    assert m["state"] is None and m["risk_label"] == "Unknown"
    v = build_value_add_block(d)
    assert v["status"] == "unavailable" and v["total_rehab"] is None


def test_invalid_saved_value_add_returns_unavailable_with_warning():
    d = DealProfile()
    d.other_details["value_add"] = {"contingency_pct": 500}
    v = build_value_add_block(d)
    assert v["status"] == "unavailable" and v["warnings"]
