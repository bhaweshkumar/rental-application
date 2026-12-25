"""Provider interface, standardized results and mapped error codes (REQ-514 to REQ-516)."""
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

# Fixed messages: provider bodies, keys and addresses never reach an error text (REQ-516).
ERROR_MESSAGES = {
    "not_found": "The provider has no result for this address.",
    "invalid_address": "The provider could not use this address.",
    "auth": "The provider rejected the API key.",
    "forbidden_or_billing": "The provider refused the request (access or billing).",
    "rate_limited": "The provider rate limit was reached. Try again later.",
    "timeout": "The provider did not answer in time.",
    "provider_error": "The provider reported an error.",
    "network": "The provider could not be reached.",
    "unexpected_response": "The provider returned a response that could not be read.",
}


class ProviderError(Exception):
    def __init__(self, code: str):
        super().__init__(ERROR_MESSAGES[code])
        self.code = code
        self.message = ERROR_MESSAGES[code]


_ASSET_TYPES = {"Single Family": "Single-Family", "Condo": "Condo", "Townhouse": "Townhome"}


def asset_type_suggestion(property_type: str | None) -> str | None:
    """Only unambiguous provider types map to the app's asset types (REQ-521)."""
    return _ASSET_TYPES.get(property_type) if property_type else None


@dataclass
class PropertyFacts:
    retrieved_at: datetime
    source: str = "RentCast"
    formatted_address: str | None = None
    property_type: str | None = None
    bedrooms: float | None = None
    bathrooms: float | None = None
    square_feet: float | None = None
    year_built: int | None = None
    lot_size: float | None = None
    latest_annual_property_tax: float | None = None
    tax_year: int | None = None
    asset_type_suggestion: str | None = None


@dataclass
class Estimate:
    """Rent or value estimate; the range is the provider's stated confidence interval."""

    retrieved_at: datetime
    source: str = "RentCast"
    estimate: float | None = None
    range_low: float | None = None
    range_high: float | None = None
    comparable_count: int | None = None


class PropertyDataProvider(Protocol):
    def property_facts(self, address: str) -> PropertyFacts: ...
    def rent_estimate(self, address: str) -> Estimate: ...
    def value_estimate(self, address: str) -> Estimate: ...
