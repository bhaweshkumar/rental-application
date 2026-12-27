"""STR calculation (REQ-1203 to REQ-1206). The worked example is the spec fixture."""
import dataclasses

import pytest

from app.services.calc.str_service import StrInputs, _judge_ge, calculate_str, missing_fields, warnings

# Spec worked example: cash purchase, flat rates. closing 3% of 300,000 = 9,000.
FULL = StrInputs(
    address="1 Main St", state="Texas", purchase_price=300000, purchase_mode="cash", closing_costs=9000,
    down_payment=300000, annual_debt_service=0.0, adr=200, occupancy_pct=65, avg_stay_nights=3,
    cleaning_cost_per_turn=80, platform_fee_pct=3, management_pct=20, str_tax_pct=8, monthly_supplies=150,
    monthly_utilities=300, monthly_insurance=200, monthly_property_taxes=350, monthly_hoa=0, monthly_software=40,
    monthly_other_fixed=0, furnishing_cost=25000,
)


def calc(**kw):
    return calculate_str(dataclasses.replace(FULL, **kw), "t")


def test_worked_example_exact():
    r = calc()
    assert r["nights_booked"] == 237.25 and r["revenue"] == 47450.00 and r["turnovers"] == 79.0833
    c = r["costs"]
    assert (c["platform_fees"], c["management"], c["str_tax"], c["cleaning"]) == (1423.50, 9490.00, 3796.00, 6326.67)
    assert c["fixed_total"] == 12480.00 and c["operating_expenses"] == 33516.17
    assert r["noi"] == 13933.83 and r["annual_cash_flow"] == 13933.83 and r["monthly_cash_flow"] == 1161.15
    assert r["total_cash_needed"] == 334000.00 and r["cash_on_cash_pct"] == 4.17 and r["cap_rate_pct"] == 4.64
    assert r["dscr"] is None and r["break_even_occupancy_pct"] == 30.71
    assert r["complete"] and r["verdict"]["status"] == "meets_criteria"
    assert all(v["is_default"] for v in r["criteria"].values())
    assert r["criteria"]["monthly_cash_flow_target"]["value"] == 300 and r["criteria"]["dscr_target"]["value"] == 1.2


def test_furnishing_in_cash_needed_not_in_noi():
    a, b = calc(furnishing_cost=0), calc(furnishing_cost=25000)
    assert b["total_cash_needed"] - a["total_cash_needed"] == 25000 and a["noi"] == b["noi"]


def test_monthly_table_with_flat_fallback():
    occ = [None] * 12
    occ[6] = 100  # July at 100%, other months fall back to the flat 65
    r = calc(occupancy_by_month=occ)
    assert r["nights_booked"] == pytest.approx(237.25 + 31 * 0.35, abs=0.01)
    adr = [None] * 12
    adr[0] = 300
    assert calc(adr_by_month=adr)["revenue"] == pytest.approx(47450 + 100 * 31 * 0.65, abs=0.01)


def test_all_months_known_without_flat_values():
    r = calc(adr=None, occupancy_pct=None, adr_by_month=[200] * 12, occupancy_by_month=[65] * 12)
    assert "adr" not in r["missing_fields"] and r["revenue"] == 47450.00


def test_blank_month_without_flat_value_is_missing_not_zero():
    occ = [65] * 12
    occ[3] = None
    r = calc(adr=None, occupancy_pct=None, adr_by_month=[200] * 12, occupancy_by_month=occ)
    assert r["missing_fields"][:0] == [] and {"adr", "occupancy_pct"} <= set(r["missing_fields"])
    assert r["revenue"] is None and r["noi"] is None and r["verdict"]["status"] == "incomplete"


@pytest.mark.parametrize("field,figures", [
    ("adr", ["revenue", "noi", "monthly_cash_flow", "cap_rate_pct", "break_even_occupancy_pct"]),
    ("occupancy_pct", ["revenue", "noi", "nights_booked", "turnovers"]),
    ("avg_stay_nights", ["turnovers", "noi", "monthly_cash_flow"]),
    ("cleaning_cost_per_turn", ["noi", "break_even_occupancy_pct"]),
    ("platform_fee_pct", ["noi", "break_even_occupancy_pct"]),
    ("monthly_hoa", ["noi"]),
    ("furnishing_cost", ["total_cash_needed", "cash_on_cash_pct"]),
])
def test_unknown_input_gives_none_not_zero(field, figures):
    r = calc(**{field: None})
    assert field in r["missing_fields"] or field in ("adr", "occupancy_pct") and field in r["missing_fields"]
    assert r["verdict"]["status"] == "incomplete" and all(r[f] is None for f in figures)


def test_zero_cash_invested_gives_none_coc():
    r = calc(down_payment=0, closing_costs=0, furnishing_cost=0)
    assert r["total_cash_needed"] == 0 and r["cash_on_cash_pct"] is None


def test_zero_contribution_gives_none_break_even():
    r = calc(platform_fee_pct=50, management_pct=50)
    assert r["break_even_occupancy_pct"] is None
    assert calc(occupancy_pct=0)["break_even_occupancy_pct"] is None  # no nights booked
    assert calc(occupancy_pct=0)["cash_on_cash_pct"] < 0


def test_financed_uses_debt_service_and_dscr():
    r = calc(purchase_mode="financed", down_payment=60000, annual_debt_service=12000.0)
    assert r["annual_debt_service"] == 12000 and r["annual_cash_flow"] == 1933.83
    assert r["dscr"] == 1.16 and r["total_cash_needed"] == 94000
    assert r["verdict"]["status"] == "near"  # cash flow 161.15 < 300 and DSCR 1.16 < 1.20
    assert r["break_even_occupancy_pct"] == pytest.approx((12480 + 12000) / (200 * 0.69 - 80 / 3) / 365 * 100, abs=0.01)


def test_financed_unknown_terms_is_none():
    r = calc(purchase_mode="financed", down_payment=None, annual_debt_service=None, financing_missing=["interest_rate_pct"])
    assert "interest_rate_pct" in r["missing_fields"] and r["dscr"] is None and r["monthly_cash_flow"] is None
    assert r["missing_fields_by_step"]["financing"] == ["interest_rate_pct"]


def test_verdict_boundaries():
    # Choose a target equal to the cents-rounded cash flow: exactly at target passes.
    assert calc(monthly_cash_flow_target=1161.15)["verdict"]["status"] == "meets_criteria"
    assert calc(monthly_cash_flow_target=1161.16)["verdict"]["status"] == "near"
    assert calc(monthly_cash_flow_target=0)["criteria"]["monthly_cash_flow_target"]["is_default"] is False
    # financed: DSCR exactly at target (rounded to 2 decimals)
    fin = dict(purchase_mode="financed", down_payment=60000, annual_debt_service=13933.83 / 1.2, monthly_cash_flow_target=0)
    assert calc(**fin)["verdict"]["status"] == "meets_criteria"
    assert calc(**fin, dscr_target=1.21)["verdict"]["status"] == "near"


def test_cash_flow_exactly_zero_is_near_and_negative_misses():
    zero = calc(furnishing_cost=0, annual_debt_service=13933.83, purchase_mode="financed", down_payment=0)
    assert zero["monthly_cash_flow"] == 0 and zero["verdict"]["status"] == "near"
    neg = calc(monthly_other_fixed=2000)
    assert neg["monthly_cash_flow"] < 0 and neg["verdict"]["status"] == "misses_criteria"


def test_judge_ge_float_noise():
    assert _judge_ge(300.00000000000006, 300) and _judge_ge(299.999999999, 300)
    assert not _judge_ge(299.99, 300)


REQUIRED = {  # field: (unknown, zero, present)
    "address": ("", " ", "x"), "state": ("", None, "Texas"), "purchase_price": (None, 0, 1),
    "avg_stay_nights": (None, 0, 3),
    **{f: (None, 0, 5) for f in (
        "cleaning_cost_per_turn", "platform_fee_pct", "management_pct", "str_tax_pct", "monthly_supplies", "monthly_utilities",
        "monthly_insurance", "monthly_property_taxes", "monthly_hoa", "monthly_software", "monthly_other_fixed", "furnishing_cost",
        "adr", "occupancy_pct")},
}
ZERO_IS_MISSING = {"address", "state", "purchase_price", "avg_stay_nights"}


@pytest.mark.parametrize("field", REQUIRED)
def test_required_field_missing_zero_present(field):
    unknown, zero, present = REQUIRED[field]
    assert field in missing_fields(dataclasses.replace(FULL, **{field: unknown}))
    assert (field in missing_fields(dataclasses.replace(FULL, **{field: zero}))) == (field in ZERO_IS_MISSING)
    assert field not in missing_fields(dataclasses.replace(FULL, **{field: present}))


def test_purchase_mode_required_and_by_step():
    r = calc(purchase_mode=None)
    assert r["missing_fields"] == ["purchase_mode"] and r["missing_fields_by_step"] == {"property": [], "financing": ["purchase_mode"], "str": []}
    r = calc(address="", adr=None, occupancy_pct=None)
    assert r["missing_fields_by_step"] == {"property": ["address"], "financing": [], "str": ["adr", "occupancy_pct"]}


def test_warnings_for_explicit_zero_only():
    assert warnings(FULL) == []
    assert warnings(dataclasses.replace(FULL, adr=None, platform_fee_pct=None)) == []
    assert [w["code"] for w in warnings(dataclasses.replace(FULL, adr=0))] == ["STR_REVENUE_ZERO"]
    assert [w["code"] for w in warnings(dataclasses.replace(FULL, occupancy_pct=0))] == ["STR_REVENUE_ZERO"]
    occ = [None] * 12
    occ[2] = 0
    assert [w["code"] for w in warnings(dataclasses.replace(FULL, occupancy_by_month=occ))] == ["STR_REVENUE_ZERO"]
    for f in ("platform_fee_pct", "management_pct", "cleaning_cost_per_turn", "monthly_supplies", "monthly_utilities"):
        assert [w["code"] for w in warnings(dataclasses.replace(FULL, **{f: 0}))] == ["STR_COSTS_ZERO"]
    assert warnings(dataclasses.replace(FULL, str_tax_pct=0, monthly_hoa=0)) == []
