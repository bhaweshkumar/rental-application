"""RentCast client (GET only, fixed base URL, X-Api-Key). Only 200 responses are billed."""
from collections.abc import Callable
import json
from datetime import datetime, timezone

import httpx

from .base import Estimate, asset_type_suggestion, ProviderError, PropertyFacts

BASE_URL = "https://api.rentcast.io/v1"
TIMEOUT_SECONDS = 10.0
MAX_BODY_BYTES = 1024 * 1024
COMP_COUNT = 5  # the docs disagree on the default (15 vs 5); set explicitly
SAMPLE_ADDRESS = "350 5th Ave, New York, NY 10118"  # public landmark, used only by check_connection

_STATUS_CODES = {400: "invalid_address", 401: "auth", 403: "forbidden_or_billing", 404: "not_found", 429: "rate_limited", 504: "timeout"}


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _int(v):
    n = _num(v)
    return int(n) if n is not None else None


def _text(v):
    return v if isinstance(v, str) and v else None


class RentCastProvider:
    def __init__(self, api_key: str, client_factory: Callable[..., httpx.Client] = httpx.Client):
        self._key = api_key
        self._factory = client_factory

    @staticmethod
    def _bounded(response: httpx.Response) -> bytes:
        declared = response.headers.get("content-length", "")
        if declared.isdigit() and int(declared) > MAX_BODY_BYTES:
            raise ProviderError("unexpected_response")
        buf = bytearray()
        for chunk in response.iter_bytes():
            buf += chunk
            if len(buf) > MAX_BODY_BYTES:
                raise ProviderError("unexpected_response")
        return bytes(buf)

    def _get(self, path: str, params: dict):
        try:
            with self._factory(base_url=BASE_URL, timeout=TIMEOUT_SECONDS, follow_redirects=False, headers={"X-Api-Key": self._key}) as client:
                with client.stream("GET", path, params=params) as response:
                    status_code = response.status_code
                    raw = self._bounded(response) if status_code == 200 else b""
        except httpx.TimeoutException:
            raise ProviderError("timeout") from None
        except httpx.HTTPError:
            raise ProviderError("network") from None
        if status_code == 200:
            try:
                return json.loads(raw)
            except ValueError:
                raise ProviderError("unexpected_response") from None
        code = _STATUS_CODES.get(status_code)
        if code is None:
            code = "provider_error" if status_code >= 500 else "unexpected_response"
        raise ProviderError(code)

    def property_facts(self, address: str) -> PropertyFacts:
        body = self._get("/properties", {"address": address, "limit": 1})
        if not isinstance(body, list) or (body and not isinstance(body[0], dict)):
            raise ProviderError("unexpected_response")
        if not body:
            raise ProviderError("not_found")
        rec = body[0]
        tax, year = None, None
        taxes = rec.get("propertyTaxes")
        if isinstance(taxes, dict):
            for entry in taxes.values():
                y, t = (_int(entry.get("year")), _num(entry.get("total"))) if isinstance(entry, dict) else (None, None)
                if y is not None and t is not None and (year is None or y > year):
                    year, tax = y, t
        return PropertyFacts(
            retrieved_at=datetime.now(timezone.utc),
            formatted_address=_text(rec.get("formattedAddress")),
            property_type=_text(rec.get("propertyType")),
            bedrooms=_num(rec.get("bedrooms")),
            bathrooms=_num(rec.get("bathrooms")),
            square_feet=_num(rec.get("squareFootage")),
            year_built=_int(rec.get("yearBuilt")),
            lot_size=_num(rec.get("lotSize")),
            latest_annual_property_tax=tax,
            tax_year=year,
            asset_type_suggestion=asset_type_suggestion(_text(rec.get("propertyType"))),
        )

    def _estimate(self, path: str, field: str, address: str) -> Estimate:
        body = self._get(path, {"address": address, "compCount": COMP_COUNT})
        if not isinstance(body, dict):
            raise ProviderError("unexpected_response")
        comps = body.get("comparables")
        return Estimate(
            retrieved_at=datetime.now(timezone.utc),
            estimate=_num(body.get(field)),
            range_low=_num(body.get(f"{field}RangeLow")),
            range_high=_num(body.get(f"{field}RangeHigh")),
            comparable_count=len(comps) if isinstance(comps, list) else None,
        )

    def rent_estimate(self, address: str) -> Estimate:
        return self._estimate("/avm/rent/long-term", "rent", address)

    def value_estimate(self, address: str) -> Estimate:
        return self._estimate("/avm/value", "price", address)

    def check_connection(self) -> tuple[bool, str | None]:
        """One request. A 404 for the sample address still means the key was accepted, so it counts as ok."""
        try:
            self.property_facts(SAMPLE_ADDRESS)
        except ProviderError as e:
            return (e.code == "not_found", e.code)
        return (True, None)
