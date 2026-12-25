"""Provider settings routes and key/consent storage (REQ-511 to REQ-513, REQ-518, REQ-520)."""
import logging
import os
import stat

import httpx
import pytest

from app.config import get_settings
from app.routers.v1.providers import get_client_factory

URL = "/api/v1/providers/rentcast"
KEY = "test-key-0000"
ADDR = "1 Test Way, Nowhere, ZZ 00000"
PROP = [{"formattedAddress": ADDR, "bedrooms": 3}]


@pytest.fixture(name="cfg")
def cfg_fixture(tmp_path, monkeypatch):
    d = tmp_path / "prov"
    monkeypatch.setenv("DEPLOYMENT_MODE", "local")
    monkeypatch.setenv("LOCAL_AUTH_DISABLED", "true")
    monkeypatch.setenv("PROVIDER_CONFIG_DIR", str(d))
    get_settings.cache_clear()
    yield d
    get_settings.cache_clear()


@pytest.fixture(name="calls")
def calls_fixture(client, cfg):
    calls = type("Calls", (list,), {})()
    state = {"handler": lambda req: httpx.Response(200, json=PROP)}

    def handler(req):
        calls.append(req)
        return state["handler"](req)

    client.app.dependency_overrides[get_client_factory] = lambda: (lambda **kw: httpx.Client(transport=httpx.MockTransport(handler), **kw))
    calls.state = state
    return calls


def _setup(client, consent=True):
    assert client.put(f"{URL}/key", json={"api_key": KEY}).status_code == 200
    if consent:
        assert client.put(f"{URL}/consent", json={"allowed": True}).status_code == 200


def test_default_state(client, cfg):
    d = client.get(URL).json()["data"]
    assert d == {"configured": False, "key_hint": None, "consent": False, "consent_updated_at": None}
    assert not cfg.exists()  # reading creates nothing


def test_save_key_modes_hint_and_no_key_in_responses(client, cfg):
    r = client.put(f"{URL}/key", json={"api_key": KEY})
    assert r.status_code == 200 and KEY not in r.text
    assert r.json()["data"]["key_hint"] == "0000" and r.json()["data"]["configured"] is True
    assert KEY not in client.get(URL).text
    assert stat.S_IMODE(cfg.stat().st_mode) == 0o700
    key_file = next(p for p in cfg.iterdir() if "consent" not in p.name)
    assert stat.S_IMODE(key_file.stat().st_mode) == 0o600
    assert [p.name for p in cfg.iterdir() if p.name.endswith(".tmp")] == []


@pytest.mark.parametrize("bad", ["short", "has space key1", "x" * 201, ""])
def test_key_validation(client, cfg, bad):
    assert client.put(f"{URL}/key", json={"api_key": bad}).status_code == 422
    assert client.get(URL).json()["data"]["configured"] is False


def test_delete_key_keeps_consent(client, cfg):
    _setup(client)
    client.delete(f"{URL}/key")
    d = client.get(URL).json()["data"]
    assert d["configured"] is False and d["consent"] is True


def test_key_does_not_change_consent_and_consent_is_timestamped(client, cfg):
    _setup(client, consent=False)
    assert client.get(URL).json()["data"]["consent"] is False
    d = client.put(f"{URL}/consent", json={"allowed": True}).json()["data"]
    assert d["consent"] is True and d["consent_updated_at"]
    consent_file = next(p for p in cfg.iterdir() if "consent" in p.name)
    assert stat.S_IMODE(consent_file.stat().st_mode) == 0o600


def test_unsafe_key_file_is_unavailable(client, cfg):
    _setup(client)
    key_file = next(p for p in cfg.iterdir() if "consent" not in p.name)
    os.chmod(key_file, 0o644)
    assert client.get(URL).json()["data"]["configured"] is False
    assert client.post(f"{URL}/test").json()["error"]["code"] == "PROVIDER_NOT_CONFIGURED"


def test_gating_order_and_no_network(client, cfg, calls):
    for path, body in (("test", None), ("lookup", {"address": ADDR})):
        r = client.post(f"{URL}/{path}", json=body)
        assert (r.status_code, r.json()["error"]["code"]) == (409, "PROVIDER_NOT_CONFIGURED")
    _setup(client, consent=False)
    for path, body in (("test", None), ("lookup", {"address": ADDR})):
        r = client.post(f"{URL}/{path}", json=body)
        assert (r.status_code, r.json()["error"]["code"]) == (409, "PROVIDER_CONSENT_REQUIRED")
    assert calls == []


def test_consent_without_key_still_requires_key(client, cfg, calls):
    client.put(f"{URL}/consent", json={"allowed": True})
    assert client.post(f"{URL}/test").json()["error"]["code"] == "PROVIDER_NOT_CONFIGURED"
    assert calls == []


def test_hosted_mode_blocks_every_route(client, tmp_path, monkeypatch):
    monkeypatch.setenv("DEPLOYMENT_MODE", "hosted")
    monkeypatch.setenv("PROVIDER_CONFIG_DIR", str(tmp_path / "prov"))
    get_settings.cache_clear()
    try:
        for method, path, body in (("get", "", None), ("put", "/key", {"api_key": KEY}), ("delete", "/key", None),
                                   ("put", "/consent", {"allowed": True}), ("post", "/test", None), ("post", "/lookup", {"address": ADDR})):
            r = client.request(method, URL + path, json=body)
            assert (r.status_code, r.json()["error"]["code"]) == (403, "PROVIDER_LOCAL_ONLY"), path
        assert not (tmp_path / "prov").exists()
    finally:
        get_settings.cache_clear()


def test_test_connection(client, cfg, calls):
    _setup(client)
    assert client.post(f"{URL}/test").json()["data"] == {"ok": True, "code": None}
    assert len(calls) == 1 and calls[0].headers["X-Api-Key"] == KEY
    calls.state["handler"] = lambda req: httpx.Response(401, json={"message": "SECRET-BODY"})
    r = client.post(f"{URL}/test")
    assert r.json()["data"] == {"ok": False, "code": "auth"} and "SECRET-BODY" not in r.text


def test_lookup_with_one_failing_section_and_no_leaks(client, cfg, calls, caplog):
    _setup(client)

    def handler(req):
        if "rent" in req.url.path:
            return httpx.Response(404, json={"message": "SECRET-BODY"})
        if "value" in req.url.path:
            return httpx.Response(200, json={"price": 250000, "priceRangeLow": 230000, "priceRangeHigh": 270000, "comparables": [{}]})
        return httpx.Response(200, json=PROP)

    calls.state["handler"] = handler
    with caplog.at_level(logging.DEBUG):
        r = client.post(f"{URL}/lookup", json={"address": f"  {ADDR}  "})
    d = r.json()["data"]
    assert len(calls) == 3
    assert d["property"]["status"] == "available" and d["property"]["data"]["bedrooms"] == 3
    assert d["property"]["data"]["square_feet"] is None
    assert d["rent"]["status"] == "unavailable" and d["rent"]["code"] == "not_found"
    assert d["value"]["status"] == "available" and d["value"]["data"]["estimate"] == 250000
    assert "SECRET-BODY" not in r.text and KEY not in r.text
    assert KEY not in caplog.text and ADDR not in caplog.text


@pytest.mark.parametrize("addr", ["abc", "x" * 301, "1 Main\nSt Town", "    "])
def test_lookup_address_validation(client, cfg, calls, addr):
    _setup(client)
    assert client.post(f"{URL}/lookup", json={"address": addr}).status_code == 422
    assert calls == []


def test_non_provider_routes_work_without_key_or_consent(client, cfg):
    assert client.get("/api/v1/evaluations").status_code == 200
