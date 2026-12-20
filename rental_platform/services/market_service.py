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
    vacancy_override: int | None = None,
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
