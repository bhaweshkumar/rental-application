"""Read-only comparison of saved CRM DealProfile snapshots."""
import json
import math
from dataclasses import dataclass, replace
from numbers import Real
from pathlib import Path
from typing import Optional, Sequence


METRIC_LABELS = {
    "all_in_cost": "All-In Cost",
    "equity_capture": "Equity Capture",
    "monthly_cash_flow": "Monthly Cash Flow",
    "cap_rate": "Cap Rate",
    "dscr": "DSCR",
}

_METRIC_DIRECTIONS = {
    "all_in_cost": "ascending",
    "equity_capture": "descending",
    "monthly_cash_flow": "descending",
    "cap_rate": "descending",
    "dscr": "descending",
}

_EXPENSE_FIELDS = (
    "annual_property_taxes",
    "annual_insurance",
    "monthly_hoa",
    "monthly_property_management",
    "monthly_maintenance_reserve",
    "monthly_owner_paid_utilities",
    "monthly_other_expenses",
)

_DICT_SECTIONS = (
    "property_details",
    "acquisition_details",
    "capital_markets_details",
    "verdict_inputs",
    "expense_line_items",
)


@dataclass(frozen=True)
class ComparisonRow:
    deal_id: str
    property_name: str
    status: str
    metrics: dict[str, Optional[float]]
    rank: Optional[int] = None
    source: str = "Local JSON"


@dataclass(frozen=True)
class ComparisonResult:
    rows: tuple[ComparisonRow, ...]
    malformed_count: int = 0
    duplicate_count: int = 0
    source_error: Optional[str] = None


def _number(value: object) -> Optional[float]:
    if isinstance(value, bool) or not isinstance(value, Real):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


def _valid_record(record: object) -> bool:
    if not isinstance(record, dict):
        return False
    record_id = record.get("id")
    if not isinstance(record_id, str) or not record_id.strip():
        return False
    if not isinstance(record.get("property_details"), dict):
        return False
    return all(
        key not in record or isinstance(record[key], dict)
        for key in _DICT_SECTIONS
    )


def _calculate_metrics(record: dict) -> dict[str, Optional[float]]:
    property_details = record["property_details"]
    acquisition = record.get("acquisition_details", {})
    capital = record.get("capital_markets_details", {})
    verdict = record.get("verdict_inputs", {})
    expenses = record.get("expense_line_items", {})

    purchase_price = _number(acquisition.get("purchase_price"))
    rehab_budget = _number(acquisition.get("total_rehab_budget"))
    arv = _number(acquisition.get("arv"))
    all_in_cost = None
    if (
        purchase_price is not None
        and purchase_price > 0
        and rehab_budget is not None
        and rehab_budget >= 0
    ):
        all_in_cost = _number(purchase_price + rehab_budget)
    equity_capture = (
        _number(arv - all_in_cost)
        if arv is not None and arv >= 0 and all_in_cost is not None
        else None
    )

    monthly_rent = _number(verdict.get("monthly_rent"))
    monthly_other_income = _number(verdict.get("monthly_other_income"))
    vacancy_pct = _number(verdict.get("vacancy_pct"))
    expense_values = [_number(expenses.get(field)) for field in _EXPENSE_FIELDS]
    annual_debt_service = _number(capital.get("annual_debt_service"))

    noi = None
    expenses_are_known = all(
        value is not None and value >= 0 for value in expense_values
    )
    if (
        monthly_rent is not None
        and monthly_rent >= 0
        and monthly_other_income is not None
        and monthly_other_income >= 0
        and vacancy_pct is not None
        and 0 <= vacancy_pct <= 100
        and expenses_are_known
    ):
        annual_operating_expenses = sum(expense_values[:2]) + sum(expense_values[2:]) * 12
        if math.isfinite(annual_operating_expenses):
            effective_gross_income = (
                (monthly_rent + monthly_other_income) * 12 * (1 - vacancy_pct / 100)
            )
            noi = _number(effective_gross_income - annual_operating_expenses)

    monthly_cash_flow = None
    if (
        purchase_price is not None and purchase_price > 0
        and noi is not None and annual_debt_service is not None and annual_debt_service >= 0
    ):
        monthly_cash_flow = _number((noi - annual_debt_service) / 12)

    cap_rate = (
        _number(noi / purchase_price * 100)
        if noi is not None and purchase_price is not None and purchase_price > 0
        else None
    )
    dscr = (
        _number(noi / annual_debt_service)
        if purchase_price is not None
        and purchase_price > 0
        and noi is not None
        and annual_debt_service is not None
        and annual_debt_service > 0
        else None
    )

    return {
        "all_in_cost": all_in_cost,
        "equity_capture": equity_capture,
        "monthly_cash_flow": monthly_cash_flow,
        "cap_rate": cap_rate,
        "dscr": dscr,
    }


def load_saved_comparisons(filepath: str | Path) -> ComparisonResult:
    """Load CRM snapshots for comparison without deserializing or rewriting them."""
    try:
        with open(filepath, "r", encoding="utf-8") as source:
            records = json.load(source)
    except FileNotFoundError:
        return ComparisonResult(rows=())
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return ComparisonResult(rows=(), malformed_count=1, source_error=str(exc))

    if not isinstance(records, list):
        return ComparisonResult(
            rows=(),
            malformed_count=1,
            source_error="Saved CRM data must contain a JSON list.",
        )

    rows: list[ComparisonRow] = []
    seen_ids: set[str] = set()
    malformed_count = 0
    duplicate_count = 0

    for record in records:
        if not _valid_record(record):
            malformed_count += 1
            continue

        deal_id = record["id"].strip()
        if deal_id in seen_ids:
            duplicate_count += 1
            continue
        seen_ids.add(deal_id)

        address = record["property_details"].get("address")
        property_name = (
            address.strip()
            if isinstance(address, str) and address.strip()
            else "Unknown address"
        )
        status = record.get("status")
        rows.append(
            ComparisonRow(
                deal_id=deal_id,
                property_name=property_name,
                status=status if isinstance(status, str) and status else "Unknown",
                metrics=_calculate_metrics(record),
            )
        )

    return ComparisonResult(
        rows=tuple(rows),
        malformed_count=malformed_count,
        duplicate_count=duplicate_count,
    )


def rank_comparisons(
    rows: Sequence[ComparisonRow], metric: str
) -> tuple[ComparisonRow, ...]:
    """Rank known values only; rows with an unknown metric remain unranked."""
    if metric not in _METRIC_DIRECTIONS:
        raise ValueError(f"Unknown comparison metric: {metric}")

    known = [row for row in rows if row.metrics.get(metric) is not None]
    unknown = [row for row in rows if row.metrics.get(metric) is None]
    reverse = _METRIC_DIRECTIONS[metric] == "descending"
    ordered = sorted(known, key=lambda row: row.metrics[metric], reverse=reverse)

    ranked: list[ComparisonRow] = []
    prior_value = None
    prior_rank = 0
    for index, row in enumerate(ordered, start=1):
        value = row.metrics[metric]
        rank = prior_rank if value == prior_value else index
        ranked.append(replace(row, rank=rank))
        prior_value = value
        prior_rank = rank
    ranked.extend(replace(row, rank=None) for row in unknown)
    return tuple(ranked)


def rank_metric_values(
    values: Sequence[Optional[float]], metric: str
) -> list[tuple[int, Optional[int]]]:
    """Rank plain metric values; returns (input_index, rank) in display order.

    Known values first (direction per metric, ties stable by input order, standard
    competition ranking: 1,1,3). Unknown (None) values follow in input order with rank None.
    A known 0 is ranked, never treated as unknown.
    """
    if metric not in _METRIC_DIRECTIONS:
        raise ValueError(f"Unknown comparison metric: {metric}")
    known = [i for i, v in enumerate(values) if v is not None]
    # sorted() is stable, so equal values keep input order (also under reverse=True)
    known.sort(key=lambda i: values[i], reverse=_METRIC_DIRECTIONS[metric] == "descending")
    out: list[tuple[int, Optional[int]]] = []
    rank = 0
    for pos, i in enumerate(known, start=1):
        if pos == 1 or values[i] != values[known[pos - 2]]:
            rank = pos
        out.append((i, rank))
    out.extend((i, None) for i, v in enumerate(values) if v is None)
    return out
