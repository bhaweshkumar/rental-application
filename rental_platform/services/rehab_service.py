"""Rehab cost estimation service."""
from typing import Optional, Tuple

from rental_platform.constants import REHAB_COSTS_PER_SQFT


def calculate_rehab_costs(
    sq_ft: Optional[int],
    rehab_level: Optional[str],
    contingency_pct: Optional[int],
) -> Optional[Tuple[float, float, float]]:
    """Calculates rehab costs based on property size and selected level."""
    if sq_ft is None or rehab_level is None or contingency_pct is None or sq_ft == 0:
        return None
    if sq_ft < 0:
        raise ValueError("square footage cannot be negative")
    if not 0 <= contingency_pct <= 100:
        raise ValueError("contingency must be between 0 and 100 percent")
    if rehab_level not in REHAB_COSTS_PER_SQFT:
        raise ValueError(f"unknown rehab level: {rehab_level}")

    rehab_cost_per_sqft = REHAB_COSTS_PER_SQFT[rehab_level]
    if rehab_cost_per_sqft < 0:
        raise ValueError("rehab cost per square foot cannot be negative")
    base_rehab_cost = sq_ft * rehab_cost_per_sqft
    contingency_amount = base_rehab_cost * (contingency_pct / 100.0)
    total_rehab_budget = base_rehab_cost + contingency_amount
    return base_rehab_cost, contingency_amount, total_rehab_budget
