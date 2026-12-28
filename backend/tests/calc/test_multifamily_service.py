"""Multifamily calculation (REQ-1903 to REQ-1906, NFR-1904). The worked example is the spec fixture."""
import dataclasses

import pytest

from app.services.calc.multifamily_service import (
    MultifamilyInputs, _judge_ge, calculate_multifamily, missing_fields, missing_fields_by_step, warnings,
)

ROWS = [{"label": "1BR", "count": 2, "monthly_rent": 1100, "vacancy_pct": None},
        {"label": "2BR", "count": 2, "monthly_rent": 1400, "vacancy_pct": None}]
FULL = MultifamilyInputs(
    address="1 Main St", state="Texas", purchase_price=500000, purchase_mode="cash", closing_costs=10000,
    down_payment=500000, annual_debt_service=0.0, units=ROWS, other_monthly_income=200, vacancy_pct=5,
    expense_method="ratio", expense_ratio_pct=40,
)


def calc(**kw):
    return calculate_multifamily(dataclasses.replace(FULL, **kw), "t")


def test_worked_example_exact():
    r = calc()
    assert (r["gross_potential_rent"], r["vacancy_loss"], r["effective_gross_income"]) == (60000, 3000, 59400)
    assert (r["operating_expenses"], r["noi"], r["cap_rate_pct"], r["grm"]) == (23760, 35640, 7.13, 8.33)
    assert (r["price_per_unit"], r["noi_per_unit"], r["avg_rent_per_unit"], r["unit_count"]) == (125000, 8910, 1250, 4)
    assert (r["total_cash_needed"], r["cash_on_cash_pct"], r["dscr"], r["break_even_occupancy_pct"]) == (510000, 6.99, None, 38.08)
    assert r["expense_ratio_pct"] == 40 and r["complete"] and r["verdict"]["status"] == "meets_criteria"
    assert all(v["is_default"] for v in r["criteria"].values())
    assert r["by_unit_type"][0] == {"label": "1BR", "count": 2, "monthly_rent": 1100, "annual_gross": 26400, "vacancy_pct": 5, "vacancy_loss": 1320, "effective_rent": 25080}


def test_total_method_and_row_vacancy_override():
    rows = [dict(ROWS[0], vacancy_pct=10), ROWS[1]]
    r = calc(units=rows, expense_method="total", monthly_operating_expenses=2000, expense_ratio_pct=None)
    assert r["vacancy_loss"] == pytest.approx(26400 * .10 + 33600 * .05) and r["operating_expenses"] == 24000
    assert r["by_unit_type"][0]["vacancy_pct"] == 10 and r["by_unit_type"][1]["vacancy_pct"] == 5


def test_financed_dscr_and_cash_flow():
    r = calc(purchase_mode="financed", down_payment=100000, annual_debt_service=20000)
    assert r["dscr"] == 1.78 and r["annual_cash_flow"] == 15640 and r["monthly_cash_flow"] == 1303.33
    assert r["total_cash_needed"] == 110000 and r["break_even_occupancy_pct"] == round(43760 / 62400 * 100, 2)


@pytest.mark.parametrize("kw,fields", [
    ({"address": None}, ["address"]), ({"state": None}, ["state"]), ({"purchase_price": None}, ["purchase_price"]),
    ({"purchase_price": 0}, ["purchase_price"]), ({"purchase_mode": None}, ["purchase_mode"]),
    ({"units": []}, ["units"]),
    ({"units": [dict(ROWS[0], count=None)]}, ["units[0].count"]),
    ({"units": [ROWS[0], dict(ROWS[1], monthly_rent=None)]}, ["units[1].monthly_rent"]),
    ({"vacancy_pct": None}, ["vacancy_pct"]),
    ({"other_monthly_income": None}, ["other_monthly_income"]),
    ({"expense_method": None}, ["expense_method"]),
    ({"expense_ratio_pct": None}, ["expense_ratio_pct"]),
    ({"expense_method": "total"}, ["monthly_operating_expenses"]),
])
def test_each_missing_field(kw, fields):
    assert missing_fields(dataclasses.replace(FULL, **kw)) == fields


def test_vacancy_fallback_cases():
    both_rows = [dict(r, vacancy_pct=3) for r in ROWS]
    assert missing_fields(dataclasses.replace(FULL, units=both_rows, vacancy_pct=None)) == []  # row set
    assert missing_fields(FULL) == []  # flat only
    assert missing_fields(dataclasses.replace(FULL, vacancy_pct=None)) == ["vacancy_pct"]  # neither
    mixed = [both_rows[0], ROWS[1]]
    assert missing_fields(dataclasses.replace(FULL, units=mixed, vacancy_pct=None)) == ["vacancy_pct"]


def test_zero_is_present_not_missing():
    z = dataclasses.replace(FULL, other_monthly_income=0, vacancy_pct=0, expense_ratio_pct=0, units=[dict(ROWS[0], monthly_rent=0)])
    assert missing_fields(z) == []


def test_empty_inputs_complete_assessment_set_a1():
    """Amendment A1 item 6: the required set the spec states, labeled defaults, strategy recorded."""
    r = calculate_multifamily(MultifamilyInputs(), "t")
    assert r["missing_fields"] == ["address", "state", "purchase_price", "purchase_mode", "units", "other_monthly_income", "expense_method"]
    assert r["missing_fields_by_step"] == {"property": ["address", "state", "purchase_price"], "financing": ["purchase_mode"],
                                           "multifamily": ["units", "other_monthly_income", "expense_method"]}
    assert r["verdict"]["status"] == "incomplete" and all(v["is_default"] for v in r["criteria"].values())
    assert r["noi"] is None and r["unit_count"] is None and r["by_unit_type"] == []


def test_row_fields_group_to_multifamily_step():
    g = missing_fields_by_step(["address", "units[0].count"])
    assert g["multifamily"] == ["units[0].count"] and g["property"] == ["address"]


@pytest.mark.parametrize("kw,none_keys", [
    ({"purchase_price": 0}, ["cap_rate_pct", "grm", "price_per_unit"]),
    ({"units": [dict(ROWS[0], monthly_rent=0)] , "other_monthly_income": 0}, ["expense_ratio_pct", "grm"]),
    ({"down_payment": 0, "closing_costs": 0}, ["cash_on_cash_pct"]),
    ({"vacancy_pct": None}, ["vacancy_loss", "noi", "monthly_cash_flow"]),
])
def test_zero_denominators_and_missing_give_none(kw, none_keys):
    r = calc(**kw)
    for k in none_keys:
        assert r[k] is None, k


def test_zero_ds_financed_dscr_none_and_break_even_ok():
    r = calc(purchase_mode="financed", annual_debt_service=0.0)
    assert r["dscr"] is None and r["break_even_occupancy_pct"] == 38.08


@pytest.mark.parametrize("cf_target,expected", [(300, "meets_criteria"), (0, "meets_criteria")])
def test_verdict_at_boundary(cf_target, expected):
    r = calc(monthly_cash_flow_target=2970)  # monthly cash flow is exactly 2,970.00
    assert r["verdict"]["status"] == "meets_criteria" and not r["criteria"]["monthly_cash_flow_target"]["is_default"]
    assert calc(monthly_cash_flow_target=2970.01)["verdict"]["status"] == "near"
    assert calc(monthly_cash_flow_target=cf_target)["verdict"]["status"] == expected


def test_zero_cash_flow_is_near_and_negative_misses():
    z = calc(expense_method="total", monthly_operating_expenses=59400 / 12, monthly_cash_flow_target=300)
    assert z["monthly_cash_flow"] == 0 and z["verdict"]["status"] == "near"
    n = calc(expense_method="total", monthly_operating_expenses=6000)
    assert n["monthly_cash_flow"] < 0 and n["verdict"]["status"] == "misses_criteria"


def test_dscr_target_and_explicit_zero_criterion():
    r = calc(purchase_mode="financed", down_payment=100000, annual_debt_service=20000, dscr_target=1.78)
    assert r["verdict"]["status"] == "meets_criteria"
    r = calc(purchase_mode="financed", down_payment=100000, annual_debt_service=20000, dscr_target=1.79)
    assert r["verdict"]["status"] == "near"
    r = calc(monthly_cash_flow_target=0, dscr_target=0)
    assert r["criteria"]["dscr_target"] == {"value": 0, "is_default": False}


def test_warnings_each_code_and_none_for_unknown():
    assert warnings(FULL) == []
    assert [w["code"] for w in warnings(dataclasses.replace(FULL, units=[dict(ROWS[0], monthly_rent=0)]))] == ["MF_RENT_ZERO"]
    assert [w["code"] for w in warnings(dataclasses.replace(FULL, vacancy_pct=0))] == ["MF_VACANCY_ZERO"]
    assert [w["code"] for w in warnings(dataclasses.replace(FULL, units=[dict(ROWS[0], vacancy_pct=0)]))] == ["MF_VACANCY_ZERO"]
    assert [w["code"] for w in warnings(dataclasses.replace(FULL, expense_ratio_pct=0))] == ["MF_EXPENSES_ZERO"]
    t = dataclasses.replace(FULL, expense_method="total", monthly_operating_expenses=0)
    assert [w["code"] for w in warnings(t)] == ["MF_EXPENSES_ZERO"]
    assert [w["code"] for w in warnings(dataclasses.replace(FULL, vacancy_pct=31))] == ["MF_VACANCY_HIGH"]
    assert warnings(dataclasses.replace(FULL, vacancy_pct=30)) == []
    assert warnings(MultifamilyInputs()) == []


def test_totals_from_unrounded_values():
    rows = [{"label": None, "count": 3, "monthly_rent": 333.333, "vacancy_pct": 7.77}] * 7
    r = calc(units=rows)
    exact = 12 * 21 * 333.333
    assert r["gross_potential_rent"] == round(exact, 2)
    assert r["vacancy_loss"] == round(exact * 0.0777, 2)


def test_25_rows_compute():
    r = calc(units=[dict(ROWS[0], count=500)] * 25)
    assert r["unit_count"] == 12500 and len(r["by_unit_type"]) == 25


def test_judge_ge_cents():
    assert _judge_ge(300.004, 300.0) and not _judge_ge(299.99, 300.0)
