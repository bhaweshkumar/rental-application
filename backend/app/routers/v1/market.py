"""Market lookup (Phase 27, REQ-2802 to REQ-2807). Local mode only, read-only: no deal is read or written."""
import re

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, field_validator

from app.auth.dependencies import get_current_user
from app.routers.v1.deals import _envelope
from app.routers.v1.providers import _fail, _local_only, get_client_factory, get_store
from app.services.providers.base import ERROR_MESSAGES, ProviderError
from app.services.providers.market import SECTIONS, STOP_CODES, RentCastMarketAdapter, oldest_as_of
from app.services.providers.market_cache import market_cache, normalize
from app.services.providers.rentcast import RentCastProvider
from app.services.providers.settings_store import ProviderSettingsStore

# The local-mode check runs before authentication so hosted mode never reaches provider code.
router = APIRouter(prefix="/market", tags=["market"], dependencies=[Depends(_local_only), Depends(get_current_user)])

_HTTP = {"not_found": 404, "invalid_address": 422, "rate_limited": 429, "timeout": 504}
_STALE_OK = {"network", "timeout"}


class MarketLookupBody(BaseModel):
    address: str
    refresh: bool = False

    @field_validator("address")
    @classmethod
    def _clean(cls, v: str) -> str:
        v = v.strip()
        if not 5 <= len(v) <= 300 or re.search(r"[\x00-\x1f\x7f]", v):
            raise ValueError("address must be 5 to 300 characters without control characters")
        return v


def _iso(d):
    return d.isoformat() if d else None


def _error(code: str):
    _fail(_HTTP.get(code, status.HTTP_502_BAD_GATEWAY), code, ERROR_MESSAGES[code])


def _fig(f) -> dict:
    return {
        "key": f.key, "label": f.label, "value": f.value, "unit": f.unit, "period": f.period,
        "range_low": f.range_low, "range_high": f.range_high, "as_of": _iso(f.as_of), "source": f.source, "kind": f.kind,
    }


@router.post("/lookup")
def lookup(body: MarketLookupBody, store: ProviderSettingsStore = Depends(get_store), factory=Depends(get_client_factory)) -> dict:
    key = store.read_key()
    if key is None:
        _fail(status.HTTP_409_CONFLICT, "PROVIDER_NOT_CONFIGURED", "Save an API key first.")
    if not store.read_consent()[0]:
        _fail(status.HTTP_409_CONFLICT, "PROVIDER_CONSENT_REQUIRED", "Allow sending property addresses to RentCast first.")
    ck = normalize(body.address)
    with market_cache.address_lock(ck):  # identical concurrent lookups: the second waits, then hits the cache
        cached = {} if body.refresh else market_cache.get(ck)
        fresh: dict = {}
        failed: dict[str, str] = {}
        missing = [n for n in SECTIONS if n not in cached]
        if missing:
            if not market_cache.take_slot():
                _fail(status.HTTP_429_TOO_MANY_REQUESTS, "MARKET_LOCAL_LIMIT", "Too many market lookups this hour. Try again later.")
            adapter = RentCastMarketAdapter(RentCastProvider(key, factory))
            stop = None
            for name in missing:
                if stop:
                    failed[name] = stop
                    continue
                try:
                    fresh[name] = adapter.fetch_section(name, body.address)
                except ProviderError as e:
                    failed[name] = e.code
                    if e.code in STOP_CODES:
                        stop = e.code
            market_cache.put(ck, fresh)  # a failed lookup caches nothing; successful sections are kept
        served = dict(cached)
        stale = None
        if failed and not fresh:
            first = next(iter(failed.values()))
            if first in _STALE_OK:
                # Provider unreachable: unexpired cached sections (also those a refresh bypassed) are served.
                old = market_cache.get(ck)
                served.update({n: old[n] for n in failed if n in old})
                stale = first if served else None
            elif first in STOP_CODES:
                _error(first)  # auth, billing and rate limits never serve stale; the cache is kept
        sections = {**served, **fresh}
        if not sections:
            _error(next(iter(failed.values())))
    figures = [f for n in SECTIONS if n in sections for f in sections[n].figures]
    used = next((sections[n].address_used for n in SECTIONS if n in sections and sections[n].address_used), body.address)
    return _envelope({
        "address_used": used,
        "cached": not fresh,
        "stale_reason": stale,
        "as_of": _iso(oldest_as_of(figures)),
        "source": "RentCast",
        "figures": [_fig(f) for f in figures],
        "sections": [
            {"name": n, "status": "available" if n in sections else "unavailable", "code": None if n in sections else failed.get(n)}
            for n in SECTIONS
        ],
    })
