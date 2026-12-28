"""Strategy registry (Phase 6 foundation, REQ-703).

Each entry says whether a strategy is enabled, which fields it requires, and how its
results are computed. All five strategies (`ltr`, `flip`, `wholesale`, `str`, `multifamily`) are enabled. There is no runtime registration API: tests swap entries with monkeypatch.
"""
from dataclasses import dataclass
from typing import Callable, Optional

from app.constants.criteria_defaults import BUILT_IN_DSCR_TARGET, BUILT_IN_MONTHLY_CASH_FLOW_TARGET

from app.models.domain.domain import DealProfile


@dataclass(frozen=True)
class Strategy:
    name: str
    label: str
    enabled: bool
    missing_fields: Optional[Callable[[DealProfile], list[str]]] = None
    compute_results: Optional[Callable[..., dict]] = None  # (profile, *, default_monthly_cash_flow_target, default_dscr_target)
    missing_by_step: Optional[Callable[[list[str]], dict]] = None  # None = the LTR step grouping


def _ltr_missing_fields(profile: DealProfile) -> list[str]:
    import copy
    from app.services.calc.verdict_service import evaluate_deal_assessment, refresh_deal_calculations

    p = copy.deepcopy(profile)
    refresh_deal_calculations(p)
    return list(evaluate_deal_assessment(p).missing_fields)


def _ltr_compute_results(profile: DealProfile, *, default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET, default_dscr_target: float = BUILT_IN_DSCR_TARGET) -> dict:
    from app.services.evaluation_service import compute_ltr_results  # lazy: evaluation_service imports this module

    return compute_ltr_results(profile, default_monthly_cash_flow_target=default_monthly_cash_flow_target, default_dscr_target=default_dscr_target)


def _flip_missing_fields(profile: DealProfile) -> list[str]:
    from app.services.calc.flip_service import flip_inputs_from_profile, missing_fields

    return missing_fields(flip_inputs_from_profile(profile))


def _flip_by_step(names: list[str]) -> dict:
    from app.services.calc.flip_service import missing_fields_by_step

    return missing_fields_by_step(names)


def _flip_compute_results(profile: DealProfile, *, default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET, default_dscr_target: float = BUILT_IN_DSCR_TARGET) -> dict:
    from app.services.evaluation_service import compute_flip_results

    return compute_flip_results(profile)


def _wholesale_missing_fields(profile: DealProfile) -> list[str]:
    from app.services.calc.wholesale_service import missing_fields, wholesale_inputs_from_profile

    return missing_fields(wholesale_inputs_from_profile(profile))


def _wholesale_by_step(names: list[str]) -> dict:
    from app.services.calc.wholesale_service import missing_fields_by_step

    return missing_fields_by_step(names)


def _wholesale_compute_results(profile: DealProfile, *, default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET, default_dscr_target: float = BUILT_IN_DSCR_TARGET) -> dict:
    from app.services.evaluation_service import compute_wholesale_results

    return compute_wholesale_results(profile)


def _str_missing_fields(profile: DealProfile) -> list[str]:
    from app.services.calc.str_service import missing_fields, str_inputs_from_profile

    return missing_fields(str_inputs_from_profile(profile))


def _str_by_step(names: list[str]) -> dict:
    from app.services.calc.str_service import missing_fields_by_step

    return missing_fields_by_step(names)


def _str_compute_results(profile: DealProfile, *, default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET, default_dscr_target: float = BUILT_IN_DSCR_TARGET) -> dict:
    from app.services.evaluation_service import compute_str_results

    return compute_str_results(profile, default_monthly_cash_flow_target=default_monthly_cash_flow_target, default_dscr_target=default_dscr_target)


def _mf_missing_fields(profile: DealProfile) -> list[str]:
    from app.services.calc.multifamily_service import missing_fields, multifamily_inputs_from_profile

    return missing_fields(multifamily_inputs_from_profile(profile))


def _mf_by_step(names: list[str]) -> dict:
    from app.services.calc.multifamily_service import missing_fields_by_step

    return missing_fields_by_step(names)


def _mf_compute_results(profile: DealProfile, *, default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET, default_dscr_target: float = BUILT_IN_DSCR_TARGET) -> dict:
    from app.services.evaluation_service import compute_multifamily_results

    return compute_multifamily_results(profile, default_monthly_cash_flow_target=default_monthly_cash_flow_target, default_dscr_target=default_dscr_target)


STRATEGIES: dict[str, Strategy] = {
    s.name: s for s in (
        Strategy("ltr", "Long-term rental", True, _ltr_missing_fields, _ltr_compute_results),
        Strategy("flip", "Flip", True, _flip_missing_fields, _flip_compute_results, _flip_by_step),
        Strategy("wholesale", "Wholesale", True, _wholesale_missing_fields, _wholesale_compute_results, _wholesale_by_step),
        Strategy("str", "Short-term rental", True, _str_missing_fields, _str_compute_results, _str_by_step),
        Strategy("multifamily", "Multifamily", True, _mf_missing_fields, _mf_compute_results, _mf_by_step),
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
