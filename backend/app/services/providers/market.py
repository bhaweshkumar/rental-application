"""MarketDataProvider interface and the RentCast adapter (Phase 27, REQ-2801, REQ-2803).

Every figure carries kind, unit, period, source and as-of. Unknown is None, never 0.
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

from .base import Estimate, ProviderError, PropertyFacts

SECTIONS = ("property", "rent", "value")
STOP_CODES = {"auth", "forbidden_or_billing", "rate_limited", "network", "timeout"}


@dataclass
class MarketFigure:
    key: str
    label: str
    value: float | None
    unit: str  # usd, usd_per_month, sqft, count, year
    period: str | None  # monthly, annual, point_in_time or None
    as_of: datetime
    source: str
    kind: str  # provider_estimate or provider_record
    range_low: float | None = None
    range_high: float | None = None


@dataclass
class Section:
    figures: list[MarketFigure]
    retrieved_at: datetime
    address_used: str | None = None


@dataclass
class MarketSnapshot:
    address_used: str
    figures: list[MarketFigure]
    retrieved_at: datetime | None
    source: str = "RentCast"
    unavailable: dict[str, str] = field(default_factory=dict)  # section -> code


class MarketDataProvider(Protocol):
    def market_figures(self, address: str) -> MarketSnapshot: ...


def oldest_as_of(figures: list[MarketFigure]) -> datetime | None:
    return min((f.as_of for f in figures), default=None)


class RentCastMarketAdapter:
    """Wraps the existing RentCastProvider (one HTTP client, Phase 5 security posture)."""

    def __init__(self, provider):
        self._p = provider

    def fetch_section(self, name: str, address: str) -> Section:
        if name == "property":
            f: PropertyFacts = self._p.property_facts(address)
            at, src = f.retrieved_at, f.source

            def rec(key, label, value, unit, kind="provider_record", period=None):
                return MarketFigure(key, label, value, unit, period, at, src, kind)

            tax_label = f"Latest annual property tax (tax year {f.tax_year})" if f.tax_year else "Latest annual property tax"
            figures = [
                rec("bedrooms", "Bedrooms", f.bedrooms, "count"),
                rec("bathrooms", "Bathrooms", f.bathrooms, "count"),
                rec("square_feet", "Square feet", f.square_feet, "sqft"),
                rec("year_built", "Year built", f.year_built, "year"),
                rec("lot_size", "Lot size", f.lot_size, "sqft"),
                rec("property_tax", tax_label, f.latest_annual_property_tax, "usd", period="annual"),
            ]
            return Section(figures, at, f.formatted_address)
        est: Estimate = self._p.rent_estimate(address) if name == "rent" else self._p.value_estimate(address)
        rent = name == "rent"
        fig = MarketFigure(
            "rent_estimate" if rent else "value_estimate",
            "Rent estimate" if rent else "Value estimate",
            est.estimate, "usd_per_month" if rent else "usd", "monthly" if rent else "point_in_time",
            est.retrieved_at, est.source, "provider_estimate", est.range_low, est.range_high,
        )
        return Section([fig], est.retrieved_at)

    def market_figures(self, address: str) -> MarketSnapshot:
        figures: list[MarketFigure] = []
        unavailable: dict[str, str] = {}
        used = None
        stop = None
        first = None
        for name in SECTIONS:
            if stop:
                unavailable[name] = stop
                continue
            try:
                sec = self.fetch_section(name, address)
            except ProviderError as e:
                unavailable[name] = e.code
                first = first or e.code
                stop = e.code if e.code in STOP_CODES else None  # the same failure would repeat and spend quota
                continue
            figures += sec.figures
            used = used or sec.address_used
        if not figures and first:
            raise ProviderError(first)
        return MarketSnapshot(used or address, figures, oldest_as_of(figures), "RentCast", unavailable)
