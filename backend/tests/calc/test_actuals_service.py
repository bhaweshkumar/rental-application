"""REQ-2503: baseline mapping and variance math for estimated vs actual (Phase 24)."""
import ast
from pathlib import Path

import pytest

from app.services.calc import actuals_service as svc
from app.services.calc.actuals_service import Baseline, baseline_from_payload, compare_month, compare_ytd

NONE_LINES = {n: None for n in svc.LINES}


def payload(income=None, expenses=None, noi=19536.0, cash=630.0462572312266):
    inc = {"monthly_rent": 2400.0, "monthly_other_income": 50.0, "vacancy_pct": 6.0} | (income or {})
    exp = {
        "annual_property_taxes": 3000.0, "annual_insurance": 1200.0, "monthly_hoa": 0.0,
        "monthly_property_management": 200.0, "monthly_maintenance_reserve": 100.0,
        "monthly_owner_paid_utilities": None, "monthly_other_expenses": 25.0, "mode": "itemized",
    } | (expenses or {})
    metric = lambda v: {"state": "available", "value": v} if v is not None else {"state": "unavailable", "value": None}  # noqa: E731
    return {
        "inputs": {"evaluation": {"income": inc, "expenses": exp}},
        "results": {"evaluation": {"metrics": {"noi": metric(noi), "monthly_cash_flow": metric(cash)}}},
    }


def test_baseline_real_shape():
    b = baseline_from_payload(payload())
    assert b.lines["rent"] == 225600 and b.lines["other_income"] == 4700  # vacancy applies to both
    assert b.lines["property_taxes"] == 25000 and b.lines["insurance"] == 10000
    assert b.lines["hoa"] == 0  # explicit 0 is a known baseline
    assert b.lines["utilities"] is None  # null key is unknown
    assert b.lines["maintenance"] == 10000
    assert b.lines["debt_service"] == 99795  # 19536/12 - 630.0462... = 997.9537
    assert b.itemized and b.expense_total is None


def test_baseline_null_vacancy_and_unavailable_metric():
    b = baseline_from_payload(payload(income={"vacancy_pct": None}, noi=None))
    assert b.lines["rent"] is None and b.lines["other_income"] is None
    assert b.lines["debt_service"] is None


@pytest.mark.parametrize("mode,total,cents", [("monthly_total", 900.0, 90000), ("annual_total", 12000.0, 100000)])
def test_baseline_non_itemized(mode, total, cents):
    b = baseline_from_payload(payload(expenses={"mode": mode, "total_amount": total, "totals": {mode: total}}))
    assert not b.itemized and b.expense_total == cents
    assert all(b.lines[n] is None for n in svc.EXPENSE_LINES)


def test_rounding_half_even_once_at_the_end():
    b = baseline_from_payload(payload(expenses={"monthly_hoa": 1234.565}))
    assert b.lines["hoa"] == 123456  # exact half cent goes to even
    row = compare_month({**NONE_LINES, "hoa": 123500}, b)["lines"]["hoa"]
    assert row["variance"] == 0.44 and row["baseline"] == 1234.56


def base(**lines):
    return Baseline({**NONE_LINES, **lines}, True, None)


def test_negative_baseline_cash_flow():
    b = base(rent=0, debt_service=0)
    # NOI/cash baseline -500 via rent 0 and expenses unknown is awkward; use a line with negative-sense math directly.
    row = svc._row("cash_flow", -20000, -50000)
    assert row["variance"] == 300.0 and row["variance_pct"] == 60.0 and row["favorable"] is True
    assert b.lines["rent"] == 0


def test_null_and_zero_denominators_and_actual_zero():
    b = base(rent=100000, hoa=0)
    lines = compare_month({**NONE_LINES, "rent": 0, "hoa": 5000, "utilities": 7000}, b)["lines"]
    assert lines["rent"]["variance"] == -1000.0 and lines["rent"]["variance_pct"] == -100.0
    assert lines["hoa"]["variance"] == 50.0 and lines["hoa"]["variance_pct"] is None  # zero baseline
    assert lines["utilities"]["baseline"] is None and lines["utilities"]["variance"] is None
    assert lines["insurance"]["variance"] is None and lines["insurance"]["variance_pct"] is None  # not recorded


def test_unrecorded_line_still_shows_its_underwritten_amount():
    b = base(rent=100000, hoa=10000)
    m = compare_month({**NONE_LINES, "rent": 100000}, b)
    assert m["lines"]["hoa"]["baseline"] == 100.0
    assert m["lines"]["hoa"]["actual"] is None and m["lines"]["hoa"]["variance"] is None
    assert m["totals"]["total_expenses"]["baseline"] is None  # no recorded expense line: totals stay like-for-like (D9)


def test_favorable_flags():
    b = base(rent=100000, hoa=10000, debt_service=50000)
    a = {**NONE_LINES, "rent": 110000, "hoa": 12000, "debt_service": 40000}
    c = compare_month(a, b)
    assert c["lines"]["rent"]["favorable"] is True
    assert c["lines"]["hoa"]["favorable"] is False
    assert c["lines"]["debt_service"]["favorable"] is True
    assert compare_month({**NONE_LINES, "rent": 100000}, b)["lines"]["rent"]["favorable"] is None
    t = compare_month({**NONE_LINES, "rent": 90000, "debt_service": 0}, base(rent=100000, debt_service=0))["totals"]
    assert t["cash_flow"]["variance"] == -100.0 and t["cash_flow"]["favorable"] is False
    assert t["noi"]["favorable"] is False


def test_partial_totals_are_like_for_like():
    b = base(rent=100000, other_income=5000, property_taxes=25000, insurance=10000)
    t = compare_month({**NONE_LINES, "rent": 100000, "property_taxes": 30000}, b)["totals"]
    assert t["total_income"] == {**t["total_income"], "actual": 1000.0, "baseline": 1000.0, "complete": False, "variance": 0.0}
    assert t["total_expenses"]["baseline"] == 250.0 and t["total_expenses"]["variance"] == 50.0
    assert t["total_expenses"]["complete"] is False
    assert t["noi"]["baseline"] == 750.0 and t["noi"]["actual"] == 700.0
    assert compare_month(NONE_LINES, b)["totals"]["noi"]["actual"] is None


def test_total_baseline_unknown_when_a_recorded_line_has_unknown_baseline():
    t = compare_month({**NONE_LINES, "rent": 1, "utilities": 1}, base(rent=1))["totals"]
    assert t["total_expenses"]["baseline"] is None and t["total_expenses"]["variance"] is None
    assert t["total_income"]["baseline"] == 0.01


def test_complete_month():
    full = {n: 100 for n in svc.LINES}
    c = compare_month(full, Baseline({n: 100 for n in svc.LINES}, True, None))["totals"]
    assert all(c[k]["complete"] for k in c)
    assert c["noi"]["actual"] == -5.0 and c["cash_flow"]["actual"] == -6.0


def test_non_itemized_totals_gate_variance_until_complete():
    b = Baseline({**NONE_LINES, "rent": 100000, "other_income": 0, "debt_service": 20000}, False, 60000)
    partial = compare_month({**NONE_LINES, "rent": 100000, "property_taxes": 5000}, b)["totals"]
    assert partial["total_expenses"]["baseline"] == 600.0 and partial["total_expenses"]["variance"] is None
    assert partial["noi"]["variance"] is None and partial["noi"]["baseline"] == 400.0
    full = {**{n: 0 for n in svc.LINES}, "rent": 100000, "property_taxes": 70000}
    t = compare_month(full, b)["totals"]
    assert t["total_expenses"]["variance"] == 100.0 and t["noi"]["variance"] == -100.0
    assert t["cash_flow"]["baseline"] == 200.0 and t["cash_flow"]["variance"] == 100.0


def test_ytd_like_for_like():
    b = base(rent=100000, hoa=10000)
    months = [
        {**NONE_LINES, "rent": 100000, "hoa": 10000},
        {**NONE_LINES, "rent": 110000},
        {**NONE_LINES, "rent": 90000, "hoa": 20000},
    ]
    y = compare_ytd(months, b)
    assert y["months_recorded"] == 3
    assert y["lines"]["rent"]["actual"] == 3000.0 and y["lines"]["rent"]["baseline"] == 3000.0
    assert y["lines"]["hoa"]["actual"] == 300.0 and y["lines"]["hoa"]["baseline"] == 200.0  # 2 months recorded
    assert y["totals"]["total_expenses"]["baseline"] == 200.0 and y["totals"]["total_expenses"]["complete"] is False
    assert y["totals"]["total_income"]["complete"] is False  # other_income never recorded


def test_no_float_residue():
    b = baseline_from_payload(payload(income={"monthly_rent": 0.1 + 0.2, "vacancy_pct": 0.0}))
    assert b.lines["rent"] == 30
    assert compare_month({**NONE_LINES, "rent": 31}, b)["lines"]["rent"]["variance"] == 0.01


def test_module_is_framework_free():
    tree = ast.parse(Path(svc.__file__).read_text())
    mods = {n.module if isinstance(n, ast.ImportFrom) else a.name
            for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))
            for a in (n.names if isinstance(n, ast.Import) else [None])}
    assert not [m for m in mods if m and m.split(".")[0] in {"fastapi", "sqlmodel", "sqlalchemy", "starlette"}]
