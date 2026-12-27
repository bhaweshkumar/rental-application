"""Flip calculation (REQ-903 to REQ-906). The worked example is the spec fixture."""
import dataclasses

import pytest

from app.services.calc.flip_service import FlipInputs, calculate_flip, missing_fields, warnings

FULL = FlipInputs(
    address="1 Main St", state="Texas", sq_ft=1500, purchase_price=200000, purchase_mode="financed",
    closing_costs_pct=3, rehab_rate_per_sqft=30, contingency_pct=10, arv=330000, hold_months=6,
    monthly_holding_costs=1500, selling_costs_pct=8, loan_mode="LTV %", loan_ltv_pct=80,
    loan_rate_pct=12, points_pct=2,
)


def calc(**kw):
    return calculate_flip(dataclasses.replace(FULL, **kw), "t")


def test_worked_example_exact():
    r = calc()
    assert r["costs"] == {
        "purchase": 200000, "closing": 6000, "rehab_base": 45000, "contingency": 4500, "rehab_total": 49500,
        "holding": 9000, "points": 3200, "interest": 9600, "financing_total": 12800, "selling": 26400,
        "all_in": 277300,
    }
    assert (r["net_profit"], r["total_cash_needed"], r["roi_pct"], r["annualized_roi_pct"], r["max_allowable_offer"]) == (
        26300, 117300, 22.42, 44.84, 181500)
    assert r["complete"] and r["hold_months"] == 6
    # net profit and ROI pass, price 200,000 is above MAO 181,500 -> near
    assert r["verdict"]["status"] == "near"
    assert {c["criterion"]: c["status"] for c in r["criteria_results"]} == {
        "min_net_profit": "pass", "min_roi_pct": "pass", "mao_pct": "fail"}
    assert all(v["is_default"] for v in r["criteria"].values())


def test_cash_has_zero_financing_not_none():
    r = calc(purchase_mode="cash", loan_mode=None, loan_ltv_pct=None, loan_rate_pct=None, points_pct=None)
    assert r["costs"]["points"] == 0 and r["costs"]["interest"] == 0 and r["costs"]["financing_total"] == 0
    assert r["total_cash_needed"] == r["costs"]["all_in"] == 200000 + 6000 + 49500 + 9000


def test_loan_amount_mode():
    r = calc(loan_mode="Loan amount $", loan_amount=100000, loan_ltv_pct=None)
    assert r["costs"]["points"] == 2000 and r["costs"]["interest"] == 6000


def test_rehab_level_preset_when_no_rate():
    r = calc(rehab_rate_per_sqft=None, rehab_level="Light")
    assert r["costs"]["rehab_base"] == 30000  # 1500 x 20
    assert calc(rehab_rate_per_sqft=5, rehab_level="Heavy")["costs"]["rehab_base"] == 7500


@pytest.mark.parametrize("field", [
    "sq_ft", "contingency_pct", "arv", "hold_months", "monthly_holding_costs", "selling_costs_pct",
    "purchase_price", "closing_costs_pct",
])
def test_unknown_input_gives_none_not_zero(field):
    r = calc(**{field: None})
    assert field in r["missing_fields"] and r["verdict"]["status"] == "incomplete"
    assert r["net_profit"] is None and r["roi_pct"] is None and r["annualized_roi_pct"] is None


def test_zero_arv_and_zero_cash_and_missing_hold():
    r = calc(arv=0)
    assert r["net_profit"] is None and r["max_allowable_offer"] is None and "arv" in r["missing_fields"]
    r = calc(hold_months=None)
    assert r["annualized_roi_pct"] is None and r["costs"]["holding"] is None
    # loan covers more than all-in cost: no cash invested -> ROI unknown, never inf
    r = calc(purchase_mode="financed", loan_mode="Loan amount $", loan_amount=10**7, loan_ltv_pct=None)
    assert r["total_cash_needed"] < 0 and r["roi_pct"] is None and r["annualized_roi_pct"] is None


# required fields: each one missing, as an entered 0, and present
REQUIRED = {
    "address": ("", " ", "x"), "state": (None, None, "Texas"), "sq_ft": (None, 0, 1500),
    "purchase_price": (None, 0, 1), "purchase_mode": (None, None, "cash"),
    "closing_costs_pct": (None, 0, 3), "rehab_rate_per_sqft": (None, 0, 30),
    "contingency_pct": (None, 0, 10), "arv": (None, 0, 1), "hold_months": (None, 0, 6),
    "monthly_holding_costs": (None, 0, 1500), "selling_costs_pct": (None, 0, 8),
}
ZERO_IS_MISSING = {"purchase_price", "arv", "hold_months", "address", "state", "purchase_mode"}


@pytest.mark.parametrize("field", REQUIRED)
def test_required_field_missing_zero_present(field):
    unknown, zero, present = REQUIRED[field]
    base = dataclasses.replace(FULL, rehab_level=None)
    assert field in missing_fields(dataclasses.replace(base, **{field: None if field != "address" else ""}))
    assert field in missing_fields(dataclasses.replace(base, **{field: unknown}))
    assert (field in missing_fields(dataclasses.replace(base, **{field: zero}))) == (field in ZERO_IS_MISSING)
    assert field not in missing_fields(dataclasses.replace(base, **{field: present}))


def test_rehab_missing_only_without_level_or_rate():
    assert missing_fields(dataclasses.replace(FULL, rehab_rate_per_sqft=None)) == ["rehab_rate_per_sqft"]
    assert missing_fields(dataclasses.replace(FULL, rehab_rate_per_sqft=None, rehab_level="Medium")) == []


def test_loan_fields_only_when_financed():
    assert missing_fields(FULL) == []
    cash = dataclasses.replace(FULL, purchase_mode="cash", loan_mode=None, loan_rate_pct=None, points_pct=None, loan_ltv_pct=None)
    assert missing_fields(cash) == []
    f = dataclasses.replace(FULL, loan_mode=None, loan_ltv_pct=None, loan_rate_pct=None, points_pct=None)
    assert missing_fields(f) == ["loan_mode", "loan_rate_pct", "points_pct"]  # never guesses LTV
    assert missing_fields(dataclasses.replace(FULL, loan_ltv_pct=None)) == ["loan_ltv_pct"]
    amt = dataclasses.replace(FULL, loan_mode="Loan amount $", loan_ltv_pct=None)
    assert missing_fields(amt) == ["loan_amount"]
    assert missing_fields(dataclasses.replace(FULL, loan_rate_pct=0, points_pct=0)) == []  # 0 is present


def test_missing_by_step():
    r = calc(sq_ft=None, arv=None, hold_months=None, purchase_mode=None)
    assert r["missing_fields_by_step"] == {
        "property": ["sq_ft"], "financing": ["purchase_mode"], "value_add": ["arv"], "flip": ["hold_months"]}


def test_warnings_for_explicit_zero_only():
    assert warnings(FULL) == []
    assert warnings(dataclasses.replace(FULL, rehab_rate_per_sqft=None, monthly_holding_costs=None, selling_costs_pct=None)) == []
    z = dataclasses.replace(FULL, rehab_rate_per_sqft=0, monthly_holding_costs=0, selling_costs_pct=0)
    assert [w["code"] for w in warnings(z)] == ["FLIP_REHAB_ZERO", "FLIP_HOLDING_COSTS_ZERO", "FLIP_SELLING_COSTS_ZERO"]
    assert warnings(dataclasses.replace(FULL, rehab_rate_per_sqft=None, rehab_level="None")) == []  # a preset is not an entered 0
    assert [w["code"] for w in warnings(dataclasses.replace(FULL, sq_ft=0))] == ["FLIP_REHAB_ZERO"]


# cash flip, price 100000, closing 0, no rehab, no holding/selling: net = arv - 100000
CASHY = dict(purchase_mode="cash", closing_costs_pct=0, rehab_rate_per_sqft=0, contingency_pct=0,
             monthly_holding_costs=0, selling_costs_pct=0, loan_mode=None, loan_ltv_pct=None,
             loan_rate_pct=None, points_pct=None, purchase_price=100000)


def test_boundary_net_profit_exactly_min_passes():
    r = calc(**CASHY, arv=125000, mao_pct=100, min_roi_pct=0)  # net 25000 == default min
    assert r["net_profit"] == 25000 and r["verdict"]["status"] == "meets_criteria"
    r = calc(**CASHY, arv=124999, mao_pct=100, min_roi_pct=0)
    assert r["verdict"]["status"] == "misses_criteria"


def test_boundary_roi_exactly_min_passes():
    # net 25000 on cash 100000 = 25% ROI
    base = dict(CASHY, arv=125000, mao_pct=100)
    assert calc(**base, min_roi_pct=25)["verdict"]["status"] == "meets_criteria"
    assert calc(**base, min_roi_pct=25.01)["verdict"]["status"] == "near"


def test_boundary_price_exactly_mao_passes():
    # arv 142857.14..: use arv 200000 at 50% minus rehab 0 -> MAO 100000 == price
    base = dict(CASHY, arv=200000, min_net_profit=0, min_roi_pct=0)
    assert calc(**base, mao_pct=50)["verdict"]["status"] == "meets_criteria"
    assert calc(**base, mao_pct=49.9)["verdict"]["status"] == "near"


def test_negative_profit_misses_even_when_criteria_unset_or_zero():
    r = calc(**CASHY, arv=90000)
    assert r["net_profit"] == -10000 and r["verdict"]["status"] == "misses_criteria"
    r = calc(**CASHY, arv=90000, min_net_profit=-50000)  # criterion would pass, loss still misses
    assert r["verdict"]["status"] == "misses_criteria"


def test_explicit_zero_criterion_is_not_default():
    r = calc(min_net_profit=0, min_roi_pct=0, mao_pct=100)
    assert r["criteria"]["min_net_profit"] == {"value": 0, "is_default": False}
    assert r["criteria"]["min_roi_pct"]["is_default"] is False
    assert r["criteria"]["mao_pct"] == {"value": 100, "is_default": False}


def test_comparisons_use_cents_not_raw_floats():
    # selling = 330000 * 8 / 100 is 26400.000000000004 in floats; net profit 26300 is exact at cents
    r = calc(arv=330000, selling_costs_pct=8, min_net_profit=26300)
    assert r["net_profit"] == 26300 and r["criteria_results"][0]["status"] == "pass"
    # raw float noise above a threshold must not flip pass to fail: 0.1 + 0.2 style drift
    from app.services.calc.flip_service import _judge_ge
    assert _judge_ge(26400.000000000004 - 0.000000000004, 26400) and _judge_ge(26400.000000000004, 26400)
    assert not _judge_ge(26399.99, 26400)


def test_cannot_evaluate_criterion_on_complete_deal_is_near():
    from unittest import mock
    import app.services.calc.flip_service as fs
    with mock.patch.object(fs, "_roi", return_value=None):
        r = calc()
    assert r["complete"] and r["verdict"]["status"] == "near"
    assert any(c["status"] == "cannot_evaluate" for c in r["criteria_results"])
