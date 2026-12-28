"""Quick mode suggested defaults, one record per requirement (REQ-1604 to REQ-1608, D4/D5).

These are market guesses shown to the user as "Suggested"; the Full wizard never reads them.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class QuickDefault:
    key: str
    value: float
    unit: str
    req: str
    label: str


QUICK_DEFAULTS = (
    QuickDefault("vacancy_pct", 5, "percent", "REQ-1604", "Vacancy"),
    QuickDefault("closing_costs_pct", 3, "percent", "REQ-1605", "Closing costs"),
    QuickDefault("interest_rate_pct", 7.5, "percent", "REQ-1606", "Interest rate"),
    QuickDefault("term_years", 30, "years", "REQ-1607", "Loan term"),
    QuickDefault("rent_ready_repairs", 0.0, "usd", "REQ-1608", "Rent-ready repairs"),
)


def default_value(key: str) -> float:
    return next(d.value for d in QUICK_DEFAULTS if d.key == key)
