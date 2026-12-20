"""Market-phase and state-risk assumptions."""

from rental_platform.constants.real_estate import (
    LANDLORD_FLEXIBILITY_RISK,
    MARKET_PHASE_VACANCY_DEFAULTS,
    STATE_RISK_ASSUMPTION_AS_OF,
    STATE_RISK_ASSUMPTION_SOURCE,
)
from rental_platform.models import MarketAssumptions, StateRiskAssumption


def get_market_assumptions(
    market_phase: str,
    state: str,
    vacancy_override: float | None = None,
) -> MarketAssumptions:
    """Resolve a phase vacancy default while preserving an explicit override."""
    try:
        default_vacancy = MARKET_PHASE_VACANCY_DEFAULTS[market_phase]
    except KeyError as exc:
        raise ValueError(f"Unsupported market phase: {market_phase}") from exc

    state_risk = StateRiskAssumption(
        risk_level=LANDLORD_FLEXIBILITY_RISK.get(state, "Unknown"),
        as_of_date=STATE_RISK_ASSUMPTION_AS_OF,
        source=STATE_RISK_ASSUMPTION_SOURCE,
    )
    return MarketAssumptions(
        market_phase=market_phase,
        state=state,
        vacancy_pct=default_vacancy if vacancy_override is None else vacancy_override,
        vacancy_is_override=vacancy_override is not None,
        state_risk=state_risk,
    )


def apply_market_assumptions(deal, *, sync_verdict: bool = True) -> MarketAssumptions:
    """Apply canonical market assumptions, optionally synchronizing the verdict."""
    prop = deal.property_details
    override = prop.vacancy_override
    if override is None:
        override = getattr(prop, "vacancy_override_pct", None)
    if override is None and prop.vacancy_is_override:
        override = (
            prop.vacancy_pct if prop.vacancy_pct is not None
            else deal.verdict_inputs.vacancy_pct
        )

    is_override = override is not None or bool(prop.vacancy_is_override)
    assumptions = get_market_assumptions(
        prop.market_phase,
        prop.state,
        vacancy_override=override if is_override else None,
    )

    prop.vacancy_pct = assumptions.vacancy_pct
    prop.vacancy_is_override = assumptions.vacancy_is_override
    if assumptions.vacancy_is_override:
        prop.vacancy_override = assumptions.vacancy_pct
        prop.vacancy_override_pct = assumptions.vacancy_pct
    else:
        prop.vacancy_override = None
        prop.vacancy_override_pct = None

    if sync_verdict:
        deal.verdict_inputs.vacancy_pct = assumptions.vacancy_pct
    deal.market_assumptions = assumptions
    prop.market_assumptions = assumptions
    return assumptions


def set_vacancy_override(deal, vacancy_pct: float) -> None:
    """Record an investor edit consistently across all shared vacancy fields."""
    prop = deal.property_details
    prop.vacancy_override = vacancy_pct
    prop.vacancy_override_pct = vacancy_pct
    prop.vacancy_is_override = True
    apply_market_assumptions(deal)
