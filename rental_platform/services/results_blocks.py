"""Additive `market` and `value_add` results blocks shared by the API results and snapshots (REQ-001/002/007/008)."""
from dataclasses import asdict

from rental_platform.constants.real_estate import (
    LANDLORD_FLEXIBILITY_RISK,
    STATE_RISK_ASSUMPTION_AS_OF,
    STATE_RISK_ASSUMPTION_SOURCE,
)
from rental_platform.services.value_add_service import ValueAddResult, calculate_value_add
from rental_platform.services.verdict_service import build_assessment

_VA_KEYS = ("rehab_rate_per_sqft", "contingency_pct", "arv", "refinance_ltv_pct")


def build_market_block(deal) -> dict:
    """`deal` must be refreshed. vacancy_pct is the value the verdict inputs actually use."""
    prop = deal.property_details
    state = prop.state or None
    return {
        "market_phase": prop.market_phase or None,
        "state": state,
        "risk_label": LANDLORD_FLEXIBILITY_RISK.get(state, "Unknown"),
        "risk_as_of": STATE_RISK_ASSUMPTION_AS_OF,
        "risk_source": STATE_RISK_ASSUMPTION_SOURCE,
        "vacancy_pct": deal.verdict_inputs.vacancy_pct,
        "vacancy_is_override": bool(prop.vacancy_is_override),
    }


def build_value_add_block(deal) -> dict:
    """Only user-saved value_add inputs are used; no domain defaults for ARV, level, or contingency."""
    saved = deal.other_details.get("value_add") or {}
    a = build_assessment(deal)
    try:
        r = calculate_value_add(
            # the domain default sq_ft (1000) is not an entry; only a confirmed value counts
            deal.property_details.sq_ft if deal.other_details.get("sq_ft_explicit") else None,
            a.purchase_price,
            *(saved.get(k) for k in _VA_KEYS),
            a.purchase_mode, a.down_payment, a.closing_costs, a.rent_ready_repairs,
        )
    except ValueError as exc:
        r = ValueAddResult(warnings=[f"Saved value-add inputs are invalid: {exc}"])
    return asdict(r)
