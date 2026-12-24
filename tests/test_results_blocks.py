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


def test_projection_block_unknown_inputs_unavailable_and_defaults_labeled():
    from rental_platform.services.results_blocks import build_projection_block
    p = build_projection_block(DealProfile())
    assert p["status"] == "unavailable" and p["years"] == [] and p["reasons"]
    assert {v["source"] for v in p["assumptions"].values()} == {"default"}


def test_projection_block_invalid_saved_value():
    from rental_platform.services.results_blocks import build_projection_block
    d = DealProfile()
    d.other_details["projection"] = {"holding_period_years": 99}
    assert build_projection_block(d)["status"] == "invalid"


def _rich_deal(**over):
    d = DealProfile()
    d.acquisition_details.purchase_price = 200000
    d.verdict_inputs.monthly_rent = 2000
    d.other_details["wizard_purchase_mode"] = "cash"
    for k, v in over.items():
        setattr(d.verdict_inputs, k, v)
    return d


def test_projection_invalid_vacancy_is_unknown_not_invalid():
    from rental_platform.services.results_blocks import build_projection_block
    p = build_projection_block(_rich_deal(vacancy_pct=150))
    assert p["status"] == "unavailable" and any("vacancy" in r for r in p["reasons"])


def test_projection_overflow_has_reason():
    from rental_platform.services.results_blocks import build_projection_block
    d = _rich_deal()
    d.other_details["projection"] = {"rent_growth_pct": 100, "holding_period_years": 10}
    d.verdict_inputs.monthly_rent = 1e300
    p = build_projection_block(d)
    assert p["status"] != "available" and p["reasons"]
