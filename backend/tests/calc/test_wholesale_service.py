"""Wholesale calculation (REQ-1003 to REQ-1006). The worked example is the spec fixture."""
import dataclasses

import pytest

from app.services.calc.wholesale_service import (
    WholesaleInputs, _judge_ge, calculate_wholesale, missing_fields, warnings,
)

FULL = WholesaleInputs(
    address="1 Main St", purchase_price=150000, arv=300000, repair_estimate=40000,
    assignment_fee=12000, marketing_cost=500, closing_costs=1000,
)


def calc(**kw):
    return calculate_wholesale(dataclasses.replace(FULL, **kw), "t")


def test_worked_example_exact():
    r = calc()
    assert r["end_buyer_max_price"] == 170000 and r["max_contract_price"] == 158000
    assert r["end_buyer_price"] == 162000 and r["spread"] == 20000 and r["fee_achievable"] is True
    assert r["net_wholesale_profit"] == 10500 and r["end_buyer_profit_estimate"] == 98000
    assert r["costs"] == {"assignment_fee": 12000, "marketing": 500, "closing": 1000, "total": 1500}
    assert r["complete"] and r["verdict"]["status"] == "meets_criteria"
    assert all(v["is_default"] for v in r["criteria"].values())
    assert r["criteria"]["investor_target_pct"]["value"] == 70 and r["criteria"]["min_net_profit"]["value"] == 10000


@pytest.mark.parametrize("field,figures", [
    ("arv", ["end_buyer_max_price", "max_contract_price", "spread", "end_buyer_profit_estimate"]),
    ("repair_estimate", ["end_buyer_max_price", "max_contract_price", "spread", "end_buyer_profit_estimate"]),
    ("assignment_fee", ["max_contract_price", "end_buyer_price", "net_wholesale_profit", "end_buyer_profit_estimate", "fee_achievable"]),
    ("purchase_price", ["end_buyer_price", "spread", "end_buyer_profit_estimate"]),
    ("marketing_cost", ["net_wholesale_profit"]),
    ("closing_costs", ["net_wholesale_profit"]),
])
def test_unknown_input_gives_none_not_zero(field, figures):
    r = calc(**{field: None})
    assert field in r["missing_fields"] and r["verdict"]["status"] == "incomplete"
    assert all(r[f] is None for f in figures)


def test_zero_arv_is_missing_and_none():
    r = calc(arv=0)
    assert "arv" in r["missing_fields"] and r["end_buyer_max_price"] is None


REQUIRED = {  # field: (unknown, zero, present)
    "address": ("", " ", "x"), "purchase_price": (None, 0, 1), "arv": (None, 0, 1),
    "repair_estimate": (None, 0, 5), "assignment_fee": (None, 0, 5), "marketing_cost": (None, 0, 5),
    "closing_costs": (None, 0, 5),
}
ZERO_IS_MISSING = {"address", "purchase_price", "arv"}


@pytest.mark.parametrize("field", REQUIRED)
def test_required_field_missing_zero_present(field):
    unknown, zero, present = REQUIRED[field]
    assert field in missing_fields(dataclasses.replace(FULL, **{field: None}))
    assert field in missing_fields(dataclasses.replace(FULL, **{field: unknown}))
    assert (field in missing_fields(dataclasses.replace(FULL, **{field: zero}))) == (field in ZERO_IS_MISSING)
    assert field not in missing_fields(dataclasses.replace(FULL, **{field: present}))


def test_sqft_state_financing_never_required():
    assert missing_fields(FULL) == []
    assert not hasattr(FULL, "sq_ft") and not hasattr(FULL, "state")


def test_missing_by_step():
    r = calc(purchase_price=None, arv=None, assignment_fee=None, address="")
    assert r["missing_fields_by_step"] == {"property": ["address", "purchase_price"], "wholesale": ["arv", "assignment_fee"]}


def test_warnings_for_explicit_zero_only():
    assert warnings(FULL) == []
    assert warnings(dataclasses.replace(FULL, repair_estimate=None, marketing_cost=None, closing_costs=None)) == []
    assert [w["code"] for w in warnings(dataclasses.replace(FULL, repair_estimate=0))] == ["WHOLESALE_REPAIRS_ZERO"]
    assert [w["code"] for w in warnings(dataclasses.replace(FULL, marketing_cost=0))] == ["WHOLESALE_COSTS_ZERO"]
    both = warnings(dataclasses.replace(FULL, marketing_cost=0, closing_costs=0))
    assert [w["code"] for w in both] == ["WHOLESALE_COSTS_ZERO"] and both[0]["fields"] == ["marketing_cost", "closing_costs"]


def test_boundary_net_profit_exactly_min_passes():
    r = calc(min_net_profit=10500)
    assert r["net_wholesale_profit"] == 10500 and r["verdict"]["status"] == "meets_criteria"
    assert calc(min_net_profit=10500.01)["verdict"]["status"] == "misses_criteria"


def test_boundary_spread_exactly_fee_passes():
    # end-buyer max 170000, price 158000 -> spread 12000 == fee
    r = calc(purchase_price=158000)
    assert r["spread"] == 12000 and r["fee_achievable"] is True and r["verdict"]["status"] == "meets_criteria"
    r = calc(purchase_price=158000.01)
    assert r["fee_achievable"] is False and r["verdict"]["status"] == "misses_criteria"


def test_spread_below_fee_misses_even_when_profit_ok():
    r = calc(purchase_price=165000)
    assert r["net_wholesale_profit"] == 10500
    assert r["verdict"]["status"] == "misses_criteria"
    assert {c["criterion"]: c["status"] for c in r["criteria_results"]} == {"min_net_profit": "pass", "spread_covers_fee": "fail"}


def test_negative_profit_misses_with_criteria_unset():
    r = calc(assignment_fee=500, marketing_cost=1000, closing_costs=1000)
    assert r["net_wholesale_profit"] == -1500 and r["verdict"]["status"] == "misses_criteria"
    r = calc(assignment_fee=500, marketing_cost=1000, closing_costs=1000, min_net_profit=0)
    assert r["verdict"]["status"] == "misses_criteria"


def test_explicit_zero_criterion_is_not_default():
    r = calc(min_net_profit=0, investor_target_pct=100)
    assert r["criteria"]["min_net_profit"] == {"value": 0, "is_default": False}
    assert r["criteria"]["investor_target_pct"] == {"value": 100, "is_default": False}


def test_comparisons_use_cents_not_raw_floats():
    # 0.7 * 300000 style drift: 300000 * 70 / 100 is exact, but 0.1+0.2 style noise must not flip a boundary
    assert _judge_ge(12000.000000000002, 12000) and _judge_ge(12000 - 0.000000000002, 12000)
    assert not _judge_ge(11999.99, 12000)
    r = calc(arv=299999.99, investor_target_pct=70.1, repair_estimate=0.07, purchase_price=100000, assignment_fee=1.1)
    assert r["fee_achievable"] is True


def test_incomplete_is_incomplete_not_misses():
    r = calc(arv=None, assignment_fee=500, marketing_cost=1000, closing_costs=1000)
    assert r["verdict"]["status"] == "incomplete" and r["complete"] is False


LOSS = dict(assignment_fee=500, marketing_cost=1000, closing_costs=1000)  # net -1500


@pytest.mark.parametrize("min_profit", [None, 0, -50000])
def test_loss_misses_with_its_own_reason_whatever_the_minimum(min_profit):
    r = calc(**LOSS, min_net_profit=min_profit)
    assert r["verdict"] == {"status": "misses_criteria", "reasons": ["Net wholesale profit is negative."]}


def test_below_minimum_keeps_its_own_reason():
    r = calc(min_net_profit=20000)  # net 10500, not a loss
    assert r["verdict"]["status"] == "misses_criteria"
    assert r["verdict"]["reasons"] == ["Net wholesale profit is below the $20,000 minimum."]
