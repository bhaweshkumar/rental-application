"""Financing extras (Phase 28): PMI, loan points, HELOC interest and CapEx reserve.

Framework-free and pure. Rates are percent per year; PMI, HELOC interest and CapEx are monthly dollars,
points are one-time dollars. Values are returned unrounded; the caller rounds once at the end.
Every extra defaults to None (not set); an explicit 0 is a real value (spec D11).
"""
from typing import Optional

PMI_LTV_GATE_PCT = 80.0
NEW_OUTPUTS = (
    "pmi_monthly", "points_cost", "heloc_monthly_interest", "capex_reserve_monthly",
    "combined_ltv_pct", "annual_debt_service_incl_extras",
)
SET, UNKNOWN, NOT_APPLICABLE = "set", "unknown", "not_applicable"


class CombinedLtvError(ValueError):
    """Combined LTV above 100; args[0] names the offending field. Raised by callers that validate input, never by compute."""


def calculate_extras(
    *,
    purchase_price: Optional[float],
    loan_amount: Optional[float],
    cash_purchase: bool,
    pmi_rate_pct: Optional[float],
    points_pct: Optional[float],
    heloc_amount: Optional[float],
    heloc_rate_pct: Optional[float],
    capex_reserve_pct: Optional[float],
    annual_egi: Optional[float],
    annual_debt_service: Optional[float],
) -> dict:
    """Returns values, per-output states, missing fields and `active` (any extra set)."""
    values: dict = {}
    states: dict = {}
    missing: list[str] = []
    loan = loan_amount or 0.0
    price = purchase_price or 0.0
    first_lien_ltv = round(loan / price * 100, 6) if price > 0 else None

    # PMI: gated on first-lien LTV only; the HELOC never triggers it.
    if cash_purchase or loan <= 0 or first_lien_ltv is None or first_lien_ltv <= PMI_LTV_GATE_PCT:
        values["pmi_monthly"], states["pmi_monthly"] = 0.0, NOT_APPLICABLE
    elif pmi_rate_pct is None:
        values["pmi_monthly"], states["pmi_monthly"] = None, UNKNOWN
        missing.append("pmi_rate_pct")
    else:
        values["pmi_monthly"], states["pmi_monthly"] = loan * pmi_rate_pct / 100 / 12, SET

    if points_pct is None:
        values["points_cost"], states["points_cost"] = 0.0, NOT_APPLICABLE
    else:
        values["points_cost"], states["points_cost"] = loan * points_pct / 100, SET

    if heloc_amount is None or (heloc_amount == 0 and heloc_rate_pct is None):
        values["heloc_monthly_interest"], states["heloc_monthly_interest"] = 0.0, NOT_APPLICABLE
        if heloc_amount == 0:
            states["heloc_monthly_interest"] = SET
    elif heloc_rate_pct is None:
        values["heloc_monthly_interest"], states["heloc_monthly_interest"] = None, UNKNOWN
        missing.append("heloc_rate_pct")
    else:
        values["heloc_monthly_interest"], states["heloc_monthly_interest"] = heloc_amount * heloc_rate_pct / 100 / 12, SET

    if capex_reserve_pct is None:
        values["capex_reserve_monthly"], states["capex_reserve_monthly"] = 0.0, NOT_APPLICABLE
    elif annual_egi is None:
        values["capex_reserve_monthly"], states["capex_reserve_monthly"] = None, UNKNOWN
    else:
        values["capex_reserve_monthly"], states["capex_reserve_monthly"] = annual_egi / 12 * capex_reserve_pct / 100, SET

    if loan <= 0 or price <= 0:
        values["combined_ltv_pct"], states["combined_ltv_pct"] = None, NOT_APPLICABLE
    else:
        combined = (loan + (heloc_amount or 0.0)) / price * 100
        values["combined_ltv_pct"], states["combined_ltv_pct"] = combined, SET

    pmi, heloc = values["pmi_monthly"], values["heloc_monthly_interest"]
    if annual_debt_service is None or pmi is None or heloc is None:
        values["annual_debt_service_incl_extras"], states["annual_debt_service_incl_extras"] = None, UNKNOWN
    else:
        values["annual_debt_service_incl_extras"] = annual_debt_service + 12 * pmi + 12 * heloc
        states["annual_debt_service_incl_extras"] = SET
    return {
        "values": values, "states": states, "missing_fields": missing,
        "active": any(x is not None for x in (pmi_rate_pct, points_pct, heloc_amount, heloc_rate_pct, capex_reserve_pct)),
    }


def check_combined_ltv(extras: dict) -> None:
    """Input validation: combined LTV above 100 is rejected naming `heloc_amount`."""
    combined = extras["values"]["combined_ltv_pct"]
    if combined is not None and combined > 100:
        raise CombinedLtvError("heloc_amount")
