"""Estimated vs actual: baseline lines from a saved snapshot and variance math (Phase 24, REQ-2503).

Framework-free. Money enters and leaves as integer cents or dollars with two decimals.
`None` means not recorded (actual) or not underwritten (baseline); it is never treated as 0.
"""
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal
from typing import Optional

from app.services.calc.profit_first_service import round_to_cents

INCOME_LINES = ("rent", "other_income")
EXPENSE_LINES = (
    "property_taxes", "insurance", "hoa", "property_management",
    "maintenance", "utilities", "other_expenses",
)
LINES = INCOME_LINES + EXPENSE_LINES + ("debt_service",)

# Totals: (plus lines, minus lines). Favorable direction: income-like totals up, expense-like down.
TOTALS = {
    "total_income": (INCOME_LINES, ()),
    "total_expenses": (EXPENSE_LINES, ()),
    "noi": (INCOME_LINES, EXPENSE_LINES),
    "cash_flow": (INCOME_LINES, EXPENSE_LINES + ("debt_service",)),
}
_HIGHER_IS_BETTER = {"rent", "other_income", "total_income", "noi", "cash_flow"}

_EXPENSE_SOURCES = {
    "hoa": "monthly_hoa", "property_management": "monthly_property_management",
    "maintenance": "monthly_maintenance_reserve", "utilities": "monthly_owner_paid_utilities",
    "other_expenses": "monthly_other_expenses",
}
_CENT = Decimal("0.01")


@dataclass(frozen=True)
class Baseline:
    """Per-line baseline cents (None = unknown) pinned from one snapshot payload."""
    lines: dict
    itemized: bool
    expense_total: Optional[int]  # full monthly operating expenses, used when not itemized


def _dec(value) -> Optional[Decimal]:
    return None if value is None or isinstance(value, bool) else Decimal(str(value))


def _cents(value: Optional[Decimal]) -> Optional[int]:
    return None if value is None else int((value * 100).to_integral_value(rounding=ROUND_HALF_EVEN))


def _metric(metrics: dict, key: str) -> Optional[Decimal]:
    m = metrics.get(key) or {}
    return _dec(m.get("value")) if m.get("state") == "available" else None


def baseline_from_payload(payload: dict) -> Baseline:
    """D7 and D7a: every line baseline from the pinned snapshot payload, rounded once, last."""
    v = (payload.get("inputs") or {}).get("evaluation") or {}
    metrics = ((payload.get("results") or {}).get("evaluation") or {}).get("metrics") or {}
    income, exp = v.get("income") or {}, v.get("expenses") or {}
    vacancy = _dec(income.get("vacancy_pct"))
    keep = None if vacancy is None else (Decimal(100) - vacancy) / 100
    lines: dict = {}
    for name, key in (("rent", "monthly_rent"), ("other_income", "monthly_other_income")):
        amount = _dec(income.get(key))
        lines[name] = None if amount is None or keep is None else _cents(amount * keep)
    itemized = exp.get("mode", "itemized") == "itemized"
    for name in EXPENSE_LINES:
        if not itemized:
            lines[name] = None
        elif name in ("property_taxes", "insurance"):
            annual = _dec(exp.get("annual_" + ("property_taxes" if name == "property_taxes" else "insurance")))
            lines[name] = None if annual is None else _cents(annual / 12)
        else:
            lines[name] = _cents(_dec(exp.get(_EXPENSE_SOURCES[name])))
    noi, cash = _metric(metrics, "noi"), _metric(metrics, "monthly_cash_flow")
    lines["debt_service"] = None if noi is None or cash is None else _cents(noi / 12 - cash)
    expense_total = None
    if not itemized:
        mode = exp.get("mode")
        total = _dec((exp.get("totals") or {}).get(mode, exp.get("total_amount")))
        if total is not None:
            expense_total = _cents(total / 12 if mode == "annual_total" else total)
    return Baseline(lines, itemized, expense_total)


def to_dollars(cents: Optional[int]) -> Optional[float]:
    return None if cents is None else float(Decimal(cents) / 100)


def _variance_pct(variance: int, baseline: int) -> Optional[float]:
    if baseline == 0:
        return None
    return float((Decimal(variance) / abs(Decimal(baseline)) * 100).quantize(_CENT, rounding=ROUND_HALF_EVEN))


def _row(name: str, actual: Optional[int], baseline: Optional[int], *, complete: Optional[bool] = None,
         gate: bool = False) -> dict:
    """One comparison row. `gate` blanks the variance (baseline still shown), used for non-itemized totals."""
    variance = None if actual is None or baseline is None or gate else actual - baseline
    pct = None if variance is None else _variance_pct(variance, baseline)
    favorable = None
    if variance:
        favorable = (variance > 0) == (name in _HIGHER_IS_BETTER)
    row = {
        "actual": to_dollars(actual), "baseline": to_dollars(baseline), "variance": to_dollars(variance),
        "variance_pct": pct, "favorable": favorable,
    }
    if complete is not None:
        row["complete"] = complete
    return row


@dataclass(frozen=True)
class _Agg:
    actual: Optional[int]   # summed recorded actual, None if never recorded
    baseline: Optional[int]  # baseline summed over the periods where actual is recorded
    complete: bool          # recorded in every period of the aggregate


def _compare(aggs: dict, base: Baseline, periods: int) -> dict:
    lines = {n: _row(n, a.actual, a.baseline) for n, a in aggs.items()}
    totals = {}
    for name, (plus, minus) in TOTALS.items():
        recorded = [n for n in plus + minus if aggs[n].actual is not None]
        if not recorded:
            totals[name] = _row(name, None, None, complete=False)
            continue
        sign = lambda n: -1 if n in minus else 1  # noqa: E731
        actual = sum(sign(n) * aggs[n].actual for n in recorded)
        complete = all(aggs[n].complete for n in plus + minus)
        known = [n for n in recorded if not (n in EXPENSE_LINES and not base.itemized)]
        has_expense = any(n in EXPENSE_LINES for n in plus + minus)
        if any(aggs[n].baseline is None for n in known):
            baseline = None
        else:
            baseline = sum(sign(n) * aggs[n].baseline for n in known)
            if has_expense and not base.itemized:
                # Not itemized: only the full expense total is underwritten (D9).
                baseline = None if base.expense_total is None else baseline + sign(EXPENSE_LINES[0]) * base.expense_total * periods
        gate = not base.itemized and has_expense and not complete
        totals[name] = _row(name, actual, baseline, complete=complete, gate=gate)
    return {"lines": lines, "totals": totals}


def _month_aggs(actual: dict, base: Baseline) -> dict:
    return {
        # The line shows its underwritten amount even when not recorded; totals still sum recorded lines only (D9).
        n: _Agg(actual.get(n), base.lines.get(n), actual.get(n) is not None)
        for n in LINES
    }


def compare_month(actual: dict, base: Baseline) -> dict:
    """Comparison for one month. `actual` maps line name to cents or None."""
    return _compare(_month_aggs(actual, base), base, 1)


def compare_ytd(months: list, base: Baseline) -> dict:
    """Year to date over the recorded months of one year (D9), like-for-like per line."""
    aggs = {}
    for n in LINES:
        rec = [m for m in months if m.get(n) is not None]
        line_base = base.lines.get(n)
        baseline = None if not rec or line_base is None else line_base * len(rec)
        aggs[n] = _Agg(sum(m[n] for m in rec) if rec else None, baseline, len(rec) == len(months))
    return _compare(aggs, base, len(months)) | {"months_recorded": len(months)}
