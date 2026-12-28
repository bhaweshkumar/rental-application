"""Phase 27 market lookup: adapter, gates, cache, stale serving, limit, concurrency (REQ-2801 to REQ-2808, NFR-2801)."""
import logging
import re
import threading
from pathlib import Path

import httpx
import pytest
from sqlalchemy import inspect

from app.config import get_settings
from app.routers.v1.providers import get_client_factory
from app.services.providers import market_cache as mc
from app.services.providers.market_cache import MarketCache, market_cache

URL = "/api/v1/market/lookup"
PURL = "/api/v1/providers/rentcast"
KEY = "test-key-0000"
ADDR = "1 Test Way, Nowhere, ZZ 00000"
PROP = [{"formattedAddress": ADDR, "bedrooms": 3, "propertyTaxes": {"2023": {"year": 2023, "total": 3000}}}]
RENT = {"rent": 2000, "rentRangeLow": 1800, "rentRangeHigh": 2200}
VALUE = {"price": 300000, "priceRangeLow": 280000, "priceRangeHigh": 320000}


NOW = {"t": 0.0}


@pytest.fixture(name="cfg")
def cfg_fixture(tmp_path, monkeypatch):
    d = tmp_path / "prov"
    monkeypatch.setenv("DEPLOYMENT_MODE", "local")
    monkeypatch.setenv("LOCAL_AUTH_DISABLED", "true")
    monkeypatch.setenv("PROVIDER_CONFIG_DIR", str(d))
    get_settings.cache_clear()
    market_cache.clear()
    market_cache._uses.clear()
    NOW["t"] = 1_000_000.0
    monkeypatch.setattr(market_cache, "clock", lambda: NOW["t"])
    yield d
    market_cache.clear()
    market_cache._uses.clear()
    get_settings.cache_clear()


@pytest.fixture(name="calls")
def calls_fixture(client, cfg):
    calls = type("Calls", (list,), {})()
    calls.routes = {"/properties": lambda: httpx.Response(200, json=PROP), "/avm/rent/long-term": lambda: httpx.Response(200, json=RENT), "/avm/value": lambda: httpx.Response(200, json=VALUE)}

    def handler(req):
        calls.append(req.url.path.removeprefix("/v1"))
        return calls.routes[calls[-1]]()

    client.app.dependency_overrides[get_client_factory] = lambda: (lambda **kw: httpx.Client(transport=httpx.MockTransport(handler), **kw))
    yield calls
    client.app.dependency_overrides.pop(get_client_factory, None)


def _setup(client, consent=True):
    client.put(f"{PURL}/key", json={"api_key": KEY})
    if consent:
        client.put(f"{PURL}/consent", json={"allowed": True})


def _fail_with(status=None, exc=None):
    def f():
        if exc:
            raise exc
        return httpx.Response(status)

    return f


def test_figures_have_all_fields_and_top_as_of_is_minimum(client, calls):
    _setup(client)
    d = client.post(URL, json={"address": ADDR}).json()["data"]
    assert len(calls) == 3 and d["cached"] is False and d["stale_reason"] is None
    by = {f["key"]: f for f in d["figures"]}
    assert by["rent_estimate"]["unit"] == "usd_per_month" and by["rent_estimate"]["period"] == "monthly"
    assert (by["rent_estimate"]["range_low"], by["rent_estimate"]["range_high"]) == (1800, 2200)
    assert by["value_estimate"]["period"] == "point_in_time" and by["property_tax"]["period"] == "annual"
    assert "2023" in by["property_tax"]["label"] and by["bathrooms"]["value"] is None  # unknown is null, never 0
    assert all(f["as_of"] and f["source"] == "RentCast" and f["kind"] for f in d["figures"])
    assert d["as_of"] == min(f["as_of"] for f in d["figures"]) and d["address_used"] == ADDR
    assert [s["status"] for s in d["sections"]] == ["available"] * 3


def test_missing_value_field_is_null_not_zero(client, calls):
    calls.routes["/avm/value"] = lambda: httpx.Response(200, json={})
    _setup(client)
    by = {f["key"]: f for f in client.post(URL, json={"address": ADDR}).json()["data"]["figures"]}
    assert by["rent_estimate"]["value"] == 2000 and by["value_estimate"]["value"] is None


@pytest.mark.parametrize("setup,code,status", [(None, "PROVIDER_NOT_CONFIGURED", 409), ("key", "PROVIDER_CONSENT_REQUIRED", 409)])
def test_gates_make_no_provider_call(client, calls, setup, code, status):
    if setup:
        client.put(f"{PURL}/key", json={"api_key": KEY})
    r = client.post(URL, json={"address": ADDR})
    assert (r.status_code, r.json()["error"]["code"]) == (status, code) and not calls
    assert client.post(URL, json={"address": "x"}).status_code == 422 and not calls


def test_hosted_mode_is_forbidden(client, calls, monkeypatch):
    monkeypatch.setenv("DEPLOYMENT_MODE", "hosted")
    monkeypatch.delenv("LOCAL_AUTH_DISABLED")
    get_settings.cache_clear()
    r = client.post(URL, json={"address": ADDR})
    assert r.status_code == 403 and r.json()["error"]["code"] == "PROVIDER_LOCAL_ONLY" and not calls


def test_cache_hit_normalization_refresh_and_ttl(client, calls, cfg):
    _setup(client)
    client.post(URL, json={"address": ADDR})
    r = client.post(URL, json={"address": "  " + ADDR.upper().replace(" ", "   ")}).json()["data"]
    assert len(calls) == 3 and r["cached"] is True
    client.post(URL, json={"address": ADDR, "refresh": True})
    assert len(calls) == 6
    NOW["t"] += 24 * 3600 + 1
    assert client.post(URL, json={"address": ADDR}).json()["data"]["cached"] is False and len(calls) == 9


def test_eviction_keeps_fifty(client, calls, monkeypatch):
    monkeypatch.setattr(mc, "HOURLY_LIMIT", 1000)
    _setup(client)
    for i in range(51):
        client.post(URL, json={"address": f"{i} Test Way, Nowhere"})
        client.post(URL, json={"address": f"{i} Test Way, Nowhere"})
        calls.clear()
    assert len(market_cache._entries) == 50
    client.post(URL, json={"address": "0 Test Way, Nowhere"})
    assert len(calls) == 3  # the oldest was evicted


def test_cache_cleared_on_key_replace_delete_and_consent_off(client, calls):
    _setup(client)
    for action in (lambda: client.put(f"{PURL}/key", json={"api_key": "other-key-0000"}), lambda: client.delete(f"{PURL}/key"), lambda: client.put(f"{PURL}/consent", json={"allowed": False})):
        client.put(f"{PURL}/key", json={"api_key": KEY})
        client.put(f"{PURL}/consent", json={"allowed": True})
        client.post(URL, json={"address": ADDR})
        assert market_cache._entries
        action()
        assert not market_cache._entries


def test_partial_failure_and_stop_codes(client, calls):
    calls.routes["/avm/rent/long-term"] = _fail_with(404)
    _setup(client)
    d = client.post(URL, json={"address": ADDR}).json()["data"]
    assert [(s["name"], s["code"]) for s in d["sections"]] == [("property", None), ("rent", "not_found"), ("value", None)]
    assert "rent_estimate" not in {f["key"] for f in d["figures"]}
    market_cache.clear()
    calls.clear()
    calls.routes["/properties"] = _fail_with(429)
    r = client.post(URL, json={"address": ADDR})
    assert r.status_code == 429 and r.json()["error"]["code"] == "rate_limited" and len(calls) == 1
    assert not market_cache._entries  # a fully failed lookup is never cached


@pytest.mark.parametrize("exc,code", [(httpx.ConnectError("x"), "network"), (httpx.ReadTimeout("x"), "timeout")])
def test_offline_serves_stale_only_for_network_and_timeout(client, calls, exc, code):
    _setup(client)
    client.post(URL, json={"address": ADDR})
    calls.routes["/properties"] = _fail_with(exc=exc)
    d = client.post(URL, json={"address": ADDR, "refresh": True}).json()["data"]
    assert d["cached"] is True and d["stale_reason"] == code and len(d["figures"]) == 8
    calls.routes["/properties"] = _fail_with(401)
    r = client.post(URL, json={"address": ADDR, "refresh": True})
    assert r.status_code == 502 and r.json()["error"]["code"] == "auth" and market_cache.get("1 test way, nowhere, zz 00000")


def test_cold_cache_network_error_and_expired_not_served(client, calls, cfg):
    calls.routes["/properties"] = _fail_with(exc=httpx.ConnectError("x"))
    _setup(client)
    r = client.post(URL, json={"address": ADDR})
    assert r.status_code == 502 and r.json()["error"]["code"] == "network"
    calls.routes["/properties"] = lambda: httpx.Response(200, json=PROP)
    client.post(URL, json={"address": ADDR})
    NOW["t"] += 24 * 3600 + 1
    calls.routes["/properties"] = _fail_with(exc=httpx.ConnectError("x"))
    assert client.post(URL, json={"address": ADDR, "refresh": True}).status_code == 502


def test_partial_cache_plus_failure(client, calls):
    calls.routes["/avm/value"] = _fail_with(404)
    _setup(client)
    client.post(URL, json={"address": ADDR})  # property and rent cached, value not
    calls.routes["/avm/value"] = _fail_with(exc=httpx.ConnectError("x"))
    d = client.post(URL, json={"address": ADDR}).json()["data"]
    assert d["cached"] is True and d["stale_reason"] == "network"
    assert [s["status"] for s in d["sections"]] == ["available", "available", "unavailable"] and d["sections"][2]["code"] == "network"


def test_local_limit(client, calls):
    _setup(client)
    for i in range(20):
        assert client.post(URL, json={"address": f"{i} Test Way, Nowhere"}).status_code == 200
    n = len(calls)
    assert client.post(URL, json={"address": "0 Test Way, Nowhere"}).status_code == 200  # cache hit at 20: no count
    r = client.post(URL, json={"address": "99 Test Way, Nowhere"})
    assert r.status_code == 429 and r.json()["error"]["code"] == "MARKET_LOCAL_LIMIT" and len(calls) == n
    assert len(market_cache._uses) == 20


def test_counts_failed_lookup_not_gate_rejection(client, calls):
    client.post(URL, json={"address": ADDR})  # gate rejection
    assert len(market_cache._uses) == 0
    calls.routes["/properties"] = _fail_with(404)
    calls.routes["/avm/rent/long-term"] = _fail_with(404)
    calls.routes["/avm/value"] = _fail_with(404)
    _setup(client)
    assert client.post(URL, json={"address": ADDR}).status_code == 404
    assert len(market_cache._uses) == 1


def test_concurrent_identical_lookups_one_provider_set(client, calls):
    _setup(client)
    out = []
    ts = [threading.Thread(target=lambda: out.append(client.post(URL, json={"address": ADDR}).json()["data"]["figures"])) for _ in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(calls) == 3 and len(out) == 6 and all(o == out[0] for o in out)


def test_counter_and_bound_under_threads():
    c = MarketCache(clock=lambda: 5.0)
    got = []
    ts = [threading.Thread(target=lambda: got.append(c.take_slot())) for _ in range(60)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert got.count(True) == mc.HOURLY_LIMIT
    ts = [threading.Thread(target=lambda i=i: c.put(f"a{i}", {"property": object()})) for i in range(120)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(c._entries) == mc.MAX_ENTRIES


def test_deal_unchanged_no_deal_id_and_no_files(client, calls, cfg, engine):
    _setup(client)
    before = sorted(p.name for p in cfg.iterdir())
    deal = client.post("/api/v1/evaluations", json={"name": "Keep", "address": "5 Keep St"}).json()["data"]
    snap = client.get(f"/api/v1/evaluations/{deal['id']}").content
    client.post(URL, json={"address": ADDR})
    assert client.get(f"/api/v1/evaluations/{deal['id']}").content == snap
    assert sorted(p.name for p in cfg.iterdir()) == before  # no cache file
    assert not [t for t in inspect(engine).get_table_names() if "market" in t or "cache" in t]
    assert "deal" not in client.get("/openapi.json").json()["components"]["schemas"]["MarketLookupBody"]["properties"]


def test_no_key_or_address_in_logs_or_errors(client, calls, caplog):
    caplog.set_level(logging.DEBUG)
    _setup(client)
    calls.routes["/avm/value"] = _fail_with(500)
    texts = [client.post(URL, json={"address": ADDR}).text, client.post(URL, json={"address": ADDR, "refresh": True}).text]
    calls.routes["/properties"] = _fail_with(401)
    texts.append(client.post(URL, json={"address": "9 Secret Way, Nowhere", "refresh": True}).text)
    assert KEY not in caplog.text and "Secret Way" not in caplog.text and "Test Way" not in caplog.text
    assert all(KEY not in t for t in texts)


def test_market_modules_import_no_writer():
    root = Path(__file__).parents[1] / "app"
    for f in ("routers/v1/market.py", "services/providers/market.py", "services/providers/market_cache.py"):
        src = (root / f).read_text()
        assert not re.search(r"\bopen\(|sqlmodel|sqlalchemy|sqlite|write_text|Session", src), f


def test_protocol_module_has_no_rentcast_import():
    src = (Path(__file__).parents[1] / "app/services/providers/market.py").read_text()
    assert "rentcast import" not in src.lower() and "from .rentcast" not in src
