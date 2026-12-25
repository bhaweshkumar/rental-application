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
    assert r.json()["data"]["key_hint"] == "00"  # short key: last 2 only and r.json()["data"]["configured"] is True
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


# ---- fix wave ----
LONG_KEY = "test-key-0000-long-dummy"  # 24 chars


def test_key_hint_last_4_only_for_long_keys(client, cfg):
    d = client.put(f"{URL}/key", json={"api_key": LONG_KEY}).json()["data"]
    assert d["key_hint"] == "ummy"


def test_non_ascii_key_rejected_422(client, cfg):
    r = client.put(f"{URL}/key", json={"api_key": "caf\u00e9-key-0000"})
    assert r.status_code == 422 and "Traceback" not in r.text
    assert client.put(f"{URL}/key", json={"api_key": "test-key-0000\n"}).status_code == 422


def test_hand_edited_non_ascii_key_file_reads_unconfigured(client, cfg, caplog):
    _setup(client)
    key_file = next(p for p in cfg.iterdir() if p.name.endswith(".key"))
    key_file.write_text("caf\u00e9-secret-key", encoding="utf-8")
    with caplog.at_level(logging.DEBUG):
        r = client.get(URL)
    assert r.status_code == 200 and r.json()["data"]["configured"] is False
    assert "secret-key" not in caplog.text and "secret-key" not in r.text


def test_symlinked_key_file_and_foreign_mode_are_unavailable(client, cfg, tmp_path):
    _setup(client)
    key_file = next(p for p in cfg.iterdir() if p.name.endswith(".key"))
    real = tmp_path / "elsewhere.key"
    real.write_text(KEY)
    os.chmod(real, 0o600)
    key_file.unlink()
    key_file.symlink_to(real)
    assert client.get(URL).json()["data"]["configured"] is False
    consent = next(p for p in cfg.iterdir() if "consent" in p.name)
    os.chmod(consent, 0o666)
    assert client.get(URL).json()["data"]["consent"] is False


def test_existing_directory_is_never_chmodded_and_unsafe_ones_refused(client, cfg):
    cfg.mkdir(mode=0o755)
    os.chmod(cfg, 0o755)
    assert client.put(f"{URL}/key", json={"api_key": KEY}).status_code == 200
    assert stat.S_IMODE(cfg.stat().st_mode) == 0o755  # not tightened, and a 0755 dir is accepted
    os.chmod(cfg, 0o777)
    r = client.put(f"{URL}/key", json={"api_key": KEY})
    assert r.status_code == 500 and r.json()["error"]["code"] == "PROVIDER_STORE_UNSAFE"
    assert str(cfg) not in r.text and KEY not in r.text
    assert stat.S_IMODE(cfg.stat().st_mode) == 0o777


def test_symlinked_config_dir_refused_for_writes(client, cfg, tmp_path):
    target = tmp_path / "real"
    target.mkdir(mode=0o700)
    cfg.symlink_to(target)
    r = client.put(f"{URL}/consent", json={"allowed": True})
    assert r.status_code == 500 and r.json()["error"]["code"] == "PROVIDER_STORE_UNSAFE"
    assert list(target.iterdir()) == []


@pytest.fixture(name="strict")
def strict_fixture(client, tmp_path, monkeypatch):
    cred = tmp_path / "cred"
    cred.write_text("dummy-local-credential")
    os.chmod(cred, 0o600)
    monkeypatch.setenv("DEPLOYMENT_MODE", "local")
    monkeypatch.setenv("LOCAL_AUTH_DISABLED", "false")
    monkeypatch.setenv("LOCAL_CREDENTIAL_PATH", str(cred))
    monkeypatch.setenv("PROVIDER_CONFIG_DIR", str(tmp_path / "prov"))
    get_settings.cache_clear()
    factory_calls = []
    client.app.dependency_overrides[get_client_factory] = lambda: (lambda **kw: factory_calls.append(kw))
    return factory_calls


ROUTES = [("get", "", None), ("put", "/key", {"api_key": KEY}), ("delete", "/key", None),
          ("put", "/consent", {"allowed": True}), ("post", "/test", None), ("post", "/lookup", {"address": ADDR})]
CRED = "X-Rental-Local-Credential"


@pytest.mark.parametrize("method,path,body", ROUTES)
def test_local_auth_enforced_on_every_route(client, strict, tmp_path, method, path, body):
    for headers, code in (({}, 401), ({CRED: "wrong"}, 401),
                          ({CRED: "dummy-local-credential", "Origin": "http://evil.example"}, 403)):
        assert client.request(method, URL + path, json=body, headers=headers).status_code == code
    assert strict == [] and not (tmp_path / "prov").exists()
    r = client.request(method, URL + path, json=body, headers={CRED: "dummy-local-credential"})
    assert r.status_code in (200, 409)
    assert strict == []  # not configured/consented, so still no provider call


def test_lookup_stops_after_blocking_error(client, cfg, calls):
    _setup(client)
    for status_code, code in ((401, "auth"), (403, "forbidden_or_billing"), (429, "rate_limited")):
        calls.clear()
        calls.state["handler"] = lambda req, s=status_code: httpx.Response(s, json={})
        d = client.post(f"{URL}/lookup", json={"address": ADDR}).json()["data"]
        assert len(calls) == 1
        assert [d[k]["code"] for k in ("property", "rent", "value")] == [code] * 3
        assert all(d[k]["status"] == "unavailable" for k in d)

    def boom(req):
        raise httpx.ConnectError("x", request=req)

    calls.clear()
    calls.state["handler"] = boom
    d = client.post(f"{URL}/lookup", json={"address": ADDR}).json()["data"]
    assert len(calls) == 1 and d["value"]["code"] == "network"


def test_lookup_continues_after_not_found(client, cfg, calls):
    _setup(client)
    calls.state["handler"] = lambda req: httpx.Response(404, json={})
    client.post(f"{URL}/lookup", json={"address": ADDR})
    assert len(calls) == 3


def test_config_dir_under_symlinked_parent_works(client, tmp_path, monkeypatch):
    real = tmp_path / "realparent"
    real.mkdir()
    link = tmp_path / "linkparent"
    link.symlink_to(real)
    monkeypatch.setenv("DEPLOYMENT_MODE", "local")
    monkeypatch.setenv("LOCAL_AUTH_DISABLED", "true")
    monkeypatch.setenv("PROVIDER_CONFIG_DIR", str(link / "prov"))
    get_settings.cache_clear()
    assert client.put(f"{URL}/key", json={"api_key": KEY}).status_code == 200
    assert (real / "prov").is_dir()


def test_lookup_property_has_asset_type_suggestion(client, cfg, calls):
    _setup(client)
    calls.state["handler"] = lambda req: httpx.Response(200, json=[{"propertyType": "Townhouse"}] if "properties" in req.url.path else {})
    d = client.post(f"{URL}/lookup", json={"address": ADDR}).json()["data"]
    assert d["property"]["data"]["asset_type_suggestion"] == "Townhome"
