"""Strategy registry (Phase 6 foundation, REQ-703).

Each entry says whether a strategy is enabled, which fields it requires, and how its
results are computed. Only `ltr` is enabled; later strategy specs replace the other
entries. There is no runtime registration API: tests swap entries with monkeypatch.
"""
from dataclasses import dataclass
from typing import Callable, Optional

from rental_platform.models.domain import DealProfile


@dataclass(frozen=True)
class Strategy:
    name: str
    label: str
    enabled: bool
    missing_fields: Optional[Callable[[DealProfile], list[str]]] = None
    compute_results: Optional[Callable[[DealProfile], dict]] = None


def _ltr_missing_fields(profile: DealProfile) -> list[str]:
    import copy
    from rental_platform.services.verdict_service import evaluate_deal_assessment, refresh_deal_calculations

    p = copy.deepcopy(profile)
    refresh_deal_calculations(p)
    return list(evaluate_deal_assessment(p).missing_fields)


def _ltr_compute_results(profile: DealProfile) -> dict:
    from app.services.evaluation_service import compute_ltr_results  # lazy: evaluation_service imports this module

    return compute_ltr_results(profile)


STRATEGIES: dict[str, Strategy] = {
    s.name: s for s in (
        Strategy("ltr", "Long-term rental", True, _ltr_missing_fields, _ltr_compute_results),
        Strategy("flip", "Flip", False),
        Strategy("wholesale", "Wholesale", False),
        Strategy("str", "Short-term rental", False),
    )
}


class StrategyNotAvailable(KeyError):
    """A stored strategy that is unknown or not enabled; the API maps it to 409 `strategy_not_available`."""


def get(name: str) -> Strategy:
    """The enabled entry for `name`; raises StrategyNotAvailable otherwise."""
    entry = STRATEGIES.get(name)
    if entry is None or not entry.enabled:
        raise StrategyNotAvailable(name)
    return entry
