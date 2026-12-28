"""Manual comps to ARV suggestion (Phase 17, REQ-1801). Pure: no framework imports.

Money math runs on Decimal built from stored floats via str(); every output money value is converted once to a
float rounded half up to cents (D12).
"""
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Optional

MIN_COMPS = 3
MAX_COMPS = 12
HIGH_MIN_COMPS = 5
HIGH_MAX_SPREAD = Decimal("0.10")
MEDIUM_MAX_SPREAD = Decimal("0.20")
_CENT = Decimal("0.01")


def _d(value: Any) -> Decimal:
    return Decimal(str(value))


def _cents(value: Decimal) -> Decimal:
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def _out(value: Decimal) -> float:
    return float(_cents(value))


def _percentile(sorted_values: list[Decimal], p: Decimal) -> Decimal:
    """Type 7: linear interpolation between closest ranks at h = (n - 1) * p."""
    h = (len(sorted_values) - 1) * p
    lo = int(h)  # h >= 0, so int() is floor
    if lo + 1 >= len(sorted_values):
        return sorted_values[lo]
    return sorted_values[lo] + (h - lo) * (sorted_values[lo + 1] - sorted_values[lo])


def _confidence(count: int, spread: Decimal) -> str:
    if count >= HIGH_MIN_COMPS and spread <= HIGH_MAX_SPREAD:
        return "high"
    if count >= MIN_COMPS and spread <= MEDIUM_MAX_SPREAD:
        return "medium"
    return "low"


def calculate_comps(items: list[dict]) -> dict:
    """items: dicts with sale_price, sq_ft, adjustments [{amount}] and optional id. Order does not matter."""
    comps = []
    prices: list[Decimal] = []
    for item in items:
        adjusted = _d(item["sale_price"]) + sum((_d(a["amount"]) for a in item.get("adjustments") or []), Decimal(0))
        excluded = "non_positive_adjusted_price" if adjusted <= 0 else None
        comps.append({
            "id": item.get("id"),
            "adjusted_price": _out(adjusted),
            "adjusted_ppsf": _out(adjusted / _d(item["sq_ft"])),
            "excluded": excluded,
        })
        if excluded is None:
            prices.append(adjusted)
    result: dict = {
        "comps": comps, "included_count": len(prices), "arv_suggestion": None, "range_low": None,
        "range_high": None, "confidence": None, "spread_pct": None, "reason": None,
    }
    if len(prices) < MIN_COMPS:
        result["reason"] = f"Add at least {MIN_COMPS} comps for an ARV suggestion"
        return result
    prices.sort()
    arv = _cents(_percentile(prices, Decimal("0.5")))
    low = _cents(_percentile(prices, Decimal("0.25")))
    high = _cents(_percentile(prices, Decimal("0.75")))
    spread = (high - low) / arv
    result.update(
        arv_suggestion=float(arv), range_low=float(low), range_high=float(high),
        confidence=_confidence(len(prices), spread), spread_pct=float(spread.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)),
    )
    return result


def suggestion_or_none(result: dict) -> Optional[dict]:
    return None if result["arv_suggestion"] is None else {
        "arv": result["arv_suggestion"], "low": result["range_low"], "high": result["range_high"],
        "confidence": result["confidence"], "comp_count": result["included_count"],
    }
