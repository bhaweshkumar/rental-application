"""Property-data provider settings and lookup preview (REQ-511 to REQ-518). Local mode only; saves nothing."""
import re
from dataclasses import asdict

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, field_validator

from app.auth.dependencies import get_current_user
from app.config import get_settings
from app.routers.v1.deals import _envelope
from app.services.providers.market_cache import market_cache
from app.services.providers.base import ERROR_MESSAGES, ProviderError
from app.services.providers.rentcast import RentCastProvider
from app.services.providers.settings_store import KEY_RE, ProviderSettingsStore, StoreUnsafeError, config_dir


STOP_CODES = {"auth", "forbidden_or_billing", "rate_limited", "network", "timeout"}


def _local_only() -> None:
    if get_settings().deployment_mode.lower() != "local":
        _fail(status.HTTP_403_FORBIDDEN, "PROVIDER_LOCAL_ONLY", "Provider settings are available only in local mode.")


def _fail(http_status: int, code: str, message: str):
    raise HTTPException(http_status, detail={"code": code, "message": message})


# The local-mode check runs before authentication so hosted mode never reaches provider code.
router = APIRouter(prefix="/providers/rentcast", tags=["providers"], dependencies=[Depends(_local_only), Depends(get_current_user)])


def _write(fn, *args) -> None:
    try:
        fn(*args)
    except StoreUnsafeError as e:
        _fail(status.HTTP_500_INTERNAL_SERVER_ERROR, "PROVIDER_STORE_UNSAFE", str(e))


def get_store() -> ProviderSettingsStore:
    return ProviderSettingsStore(config_dir(get_settings().provider_config_dir))


def get_client_factory():
    return httpx.Client


class KeyBody(BaseModel):
    api_key: str

    @field_validator("api_key")
    @classmethod
    def _printable_ascii(cls, v: str) -> str:
        if not KEY_RE.fullmatch(v):
            raise ValueError("must be 8 to 200 printable ASCII characters without spaces")
        return v


class ConsentBody(BaseModel):
    allowed: bool


class LookupBody(BaseModel):
    address: str

    @field_validator("address")
    @classmethod
    def _clean(cls, v: str) -> str:
        v = v.strip()
        if not 5 <= len(v) <= 300 or re.search(r"[\x00-\x1f\x7f]", v):
            raise ValueError("address must be 5 to 300 characters without control characters")
        return v


def _state(store: ProviderSettingsStore) -> dict:
    key = store.read_key()
    consent, updated = store.read_consent()
    return {"configured": key is not None, "key_hint": (key[-4:] if len(key) >= 16 else key[-2:]) if key else None, "consent": consent, "consent_updated_at": updated}


def _gated_provider(store: ProviderSettingsStore, factory) -> RentCastProvider:
    key = store.read_key()
    if key is None:
        _fail(status.HTTP_409_CONFLICT, "PROVIDER_NOT_CONFIGURED", "Save an API key first.")
    if not store.read_consent()[0]:
        _fail(status.HTTP_409_CONFLICT, "PROVIDER_CONSENT_REQUIRED", "Allow sending property addresses to RentCast first.")
    return RentCastProvider(key, factory)


@router.get("")
def get_state(store: ProviderSettingsStore = Depends(get_store)) -> dict:
    return _envelope(_state(store))


@router.put("/key")
def put_key(body: KeyBody, store: ProviderSettingsStore = Depends(get_store)) -> dict:
    _write(store.save_key, body.api_key)
    market_cache.clear()  # the account may differ (Phase 27)
    return _envelope(_state(store))


@router.delete("/key")
def delete_key(store: ProviderSettingsStore = Depends(get_store)) -> dict:
    store.delete_key()
    market_cache.clear()
    return _envelope(_state(store))


@router.put("/consent")
def put_consent(body: ConsentBody, store: ProviderSettingsStore = Depends(get_store)) -> dict:
    _write(store.set_consent, body.allowed)
    if not body.allowed:
        market_cache.clear()
    return _envelope(_state(store))


@router.post("/test")
def test_connection(store: ProviderSettingsStore = Depends(get_store), factory=Depends(get_client_factory)) -> dict:
    ok, code = _gated_provider(store, factory).check_connection()
    return _envelope({"ok": ok, "code": code})


@router.post("/lookup")
def lookup(body: LookupBody, store: ProviderSettingsStore = Depends(get_store), factory=Depends(get_client_factory)) -> dict:
    provider = _gated_provider(store, factory)
    out = {}
    stop = None
    for name, call in (("property", provider.property_facts), ("rent", provider.rent_estimate), ("value", provider.value_estimate)):
        if stop:
            out[name] = {"status": "unavailable", "code": stop, "message": ERROR_MESSAGES[stop]}
            continue
        try:
            data = asdict(call(body.address))
            data["retrieved_at"] = data["retrieved_at"].isoformat()
            out[name] = {"status": "available", "data": data}
        except ProviderError as e:
            out[name] = {"status": "unavailable", "code": e.code, "message": e.message}
            if e.code in STOP_CODES:
                stop = e.code  # the same failure would repeat and spend quota
    return _envelope(out)
