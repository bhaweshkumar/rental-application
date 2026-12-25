"""Webhook lead intake (Phase 5d, REQ-531 to REQ-538). Dummy secrets only; the key dir is a tmp_path."""
import logging
import stat
import threading

import pytest

from app.config import get_settings

OWN = "/api/v1/webhooks/lead-intake"
HOOK = "/api/v1/webhooks/leads"
EVAL = "/api/v1/evaluations"
ADDR = "12 Lead Lane, Nowhere, ZZ 00000"
A2 = "13 Marker Ct, Nowhere, ZZ 00000"


@pytest.fixture(name="cfg")
def cfg_fixture(tmp_path, monkeypatch):
    d = tmp_path / "prov"
    monkeypatch.setenv("DEPLOYMENT_MODE", "local")
    monkeypatch.setenv("LOCAL_AUTH_DISABLED", "true")
    monkeypatch.setenv("PROVIDER_CONFIG_DIR", str(d))
    get_settings.cache_clear()
    yield d
    get_settings.cache_clear()


@pytest.fixture(name="secret")
def secret_fixture(client, cfg):
    return client.post(f"{OWN}/secret").json()["data"]["secret"]


def _post(client, secret, body, headers=None, **kw):
    h = {"X-Webhook-Secret": secret, "Content-Type": "application/json", **(headers or {})}
    return client.post(HOOK, content=__import__("json").dumps(body) if isinstance(body, (dict, list)) else body, headers=h, **kw)


def _addr(n):
    return f"{n} Unique Rd, Town, ZZ 00000"


def test_hosted_mode_403(client, monkeypatch):
    monkeypatch.setenv("DEPLOYMENT_MODE", "hosted")
    get_settings.cache_clear()
    r = client.post(HOOK, json={"address": ADDR}, headers={"X-Webhook-Secret": "dummy-secret-1"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "WEBHOOK_LOCAL_ONLY"


def test_no_secret_equals_wrong_secret(client, cfg):
    a = _post(client, "dummy-secret-1", {"address": ADDR})
    assert a.status_code == 401 and a.json()["error"]["code"] == "WEBHOOK_UNAUTHORIZED"
    client.post(f"{OWN}/secret")
    b = _post(client, "dummy-secret-1", {"address": ADDR})
    assert b.status_code == 401 and b.json() == a.json()
    assert client.post(HOOK, json={"address": ADDR}).json() == a.json()  # missing header


def test_constant_time_compare(client, secret, monkeypatch):
    import app.routers.v1.webhooks as w
    calls = []
    real = w.secrets.compare_digest
    monkeypatch.setattr(w.secrets, "compare_digest", lambda a, b: calls.append(1) or real(a, b))
    _post(client, "x" * 20, {"address": ADDR})
    assert calls


def test_secret_lifecycle_and_file_mode(client, cfg):
    s0 = client.get(OWN).json()["data"]
    assert s0["configured"] is False and not cfg.exists()
    r = client.post(f"{OWN}/secret")
    secret = r.json()["data"]["secret"]
    assert stat.S_IMODE((cfg / "webhook.key").stat().st_mode) == 0o600
    st = client.get(OWN)
    assert secret not in st.text and st.json()["data"]["key_hint"] == secret[-4:]
    assert _post(client, secret, {"address": _addr(101)}).status_code == 201
    new = client.post(f"{OWN}/secret").json()["data"]["secret"]
    assert new != secret
    assert _post(client, secret, {"address": _addr(1)}).status_code == 401  # rotation
    assert _post(client, new, {"address": _addr(1)}).status_code == 201
    assert client.delete(f"{OWN}/secret").json()["data"]["configured"] is False
    assert _post(client, new, {"address": _addr(2)}).status_code == 401


def test_owner_routes_need_local_credential(client, cfg, monkeypatch):
    monkeypatch.setenv("LOCAL_AUTH_DISABLED", "false")
    get_settings.cache_clear()
    assert client.get(OWN).status_code == 401
    assert client.post(f"{OWN}/secret").status_code == 401
    assert client.delete(f"{OWN}/secret").status_code == 401
    assert not cfg.exists()


def test_origin_size_and_content_type(client, secret):
    assert _post(client, secret, {"address": ADDR}, headers={"Origin": "http://localhost:5173"}).status_code == 403
    r = _post(client, secret, '{"address": "' + "a" * 70000 + '"}')
    assert r.status_code == 413
    r = _post(client, secret, {"address": ADDR}, headers={"Content-Type": "text/plain"})
    assert r.status_code == 415
    assert _post(client, secret, {"address": ADDR}, headers={"X-Delivery-Id": "bad\x01id"}).status_code in (422, 400)


@pytest.mark.parametrize("body,field", [
    ({}, "address"),
    ({"address": "  "}, "address"),
    ({"address": "a" * 301}, "address"),
    ({"address": ADDR, "bogus": 1}, "unknown_field"),
    ({"address": ADDR, "purchase_price": -5}, "purchase_price"),
    ({"address": ADDR, "purchase_price": "$5,000"}, "purchase_price"),
    ({"address": ADDR, "monthly_rent": True}, "monthly_rent"),
    ({"address": ADDR, "state": "Nowhereland"}, "state"),
    ({"address": ADDR, "sq_ft": 1500.5}, "sq_ft"),
    ({"address": ADDR, "contact_name": "n" * 101}, "contact_name"),
    ({"address": ADDR, "contact_phone": "1" * 41}, "contact_phone"),
    ({"address": ADDR, "notes": "n" * 1001}, "notes"),
])
def test_payload_rules_name_fields_never_values(client, secret, body, field):
    r = _post(client, secret, body)
    assert r.status_code == 422, r.text
    assert field in r.json()["error"]["detail"][0]["fields"]
    for v in body.values():
        if isinstance(v, str) and len(v) > 3:
            assert v not in r.text


def test_non_object_and_bad_json_422(client, secret):
    assert _post(client, secret, "[1]").status_code == 422
    assert _post(client, secret, "{nope").status_code == 422


def test_create_unknown_stays_unknown_and_marker(client, secret, caplog):
    caplog.set_level(logging.DEBUG)
    r = _post(client, secret, {"address": A2, "purchase_price": "250000", "monthly_rent": None, "state": "tx",
                               "contact_name": "Zed Seller", "contact_phone": "555-0100", "notes": "motivated"},
              headers={"X-Delivery-Id": "dlv-secret-id-1"})
    assert r.status_code == 201 and r.json()["status"] == "created"
    d = client.get(f"{EVAL}/{r.json()['id']}").json()["data"]
    assert d["name"] == A2 and d["status"] == "analysis" and d["inputs"]["purchase_price"] == 250000
    assert d["inputs"]["income"]["monthly_rent"] is None
    lead = d["inputs"]["lead"]
    assert lead["source"] == "webhook" and lead["contact_name"] == "Zed Seller" and lead["delivery_id"] == "dlv-secret-id-1"
    assert lead["received_at"].endswith("Z")
    item = next(i for i in client.get(EVAL).json()["data"]["items"] if i["address"] == A2)
    assert item["lead_received_at"] == lead["received_at"] and "Zed" not in str(item)
    text = caplog.text
    for needle in ("Zed Seller", "555-0100", "motivated", "dlv-secret-id-1"):
        assert needle not in text


def test_lead_excluded_from_revision_snapshot_and_editable_view(client, secret):
    from app.services import evaluation_service as svc
    from rental_platform.models.serialization import deal_from_record
    from app.models.db.deal import Deal
    from sqlmodel import Session
    from tests.conftest import test_engine
    id_ = _post(client, secret, {"address": _addr(103), "contact_name": "Zed Seller"}).json()["id"]
    with Session(test_engine) as s:
        p = deal_from_record(s.get(Deal, id_).deal_data)
    assert "lead" not in svc.editable_view(p)["other"]
    assert "lead" not in svc.inputs_view(p)
    d = client.get(f"{EVAL}/{id_}").json()["data"]
    client.post(f"{EVAL}/{id_}/archive")
    assert client.get(f"{EVAL}/{id_}").json()["data"]["inputs"]["lead"]["source"] == "webhook"  # archive keeps it
    assert d["revision"] == client.get(f"{EVAL}/{id_}").json()["data"]["revision"]


def test_duplicates(client, secret):
    dup = "55 Dup Dr, Town, ZZ 00000"
    a = _post(client, secret, {"address": dup}, headers={"X-Delivery-Id": "d1"})
    b = _post(client, secret, {"address": _addr(9)}, headers={"X-Delivery-Id": "d1"})
    assert b.status_code == 200 and b.json() == {"id": a.json()["id"], "status": "duplicate_delivery"}
    c = _post(client, secret, {"address": "55 DUP dr town zz 00000"})
    assert c.status_code == 200 and c.json() == {"status": "duplicate_address"}
    client.post(f"{EVAL}/{a.json()['id']}/archive")  # archived still counts
    assert _post(client, secret, {"address": dup}).json()["status"] == "duplicate_address"
    items = client.get(EVAL).json()["data"]["items"] + client.get(f"{EVAL}?archived=true").json()["data"]["items"]
    assert sum(i["address"] == dup for i in items) == 1


def test_concurrent_identical_deliveries_create_one(client, secret):
    out = []
    addr = _addr(77)

    def go():
        out.append(_post(client, secret, {"address": addr}, headers={"X-Delivery-Id": "race"}).status_code)

    ts = [threading.Thread(target=go) for _ in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert out.count(201) == 1 and out.count(200) == 5


def test_chunked_oversize_413(client, secret):
    r = _post(client, secret, iter([b"x" * 40000] * 3))  # no Content-Length: streaming branch
    assert r.status_code == 413


def test_huge_numbers_422_not_500(client, secret):
    for v in (10**400, 1e308, "9" * 400, 10**30):
        r = _post(client, secret, '{"address": "%s", "purchase_price": %s}' % (_addr(500), v if not isinstance(v, str) else '"%s"' % v))
        assert r.status_code == 422, (str(v)[:10], r.status_code)


def test_unknown_key_text_not_echoed(client, secret):
    r = _post(client, secret, {"address": _addr(501), "jane doe 555-0100": 1})
    assert r.status_code == 422 and "jane" not in r.text and "555" not in r.text
    assert "unknown_field" in r.json()["error"]["detail"][0]["fields"]


def test_secret_response_no_store(client, cfg):
    assert client.post(f"{OWN}/secret").headers["cache-control"] == "no-store"


def test_origin_rejected_on_owner_routes(client, cfg):
    r = client.post(f"{OWN}/secret", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and not cfg.exists()


def test_no_leak_in_logs_responses_or_activity(client, secret, caplog):
    caplog.set_level(logging.DEBUG)
    needles = ("Zed Seller", "555-0100", "motivated-note", "dlv-leak-1", secret)
    body = {"address": _addr(600), "contact_name": "Zed Seller", "contact_phone": "555-0100", "notes": "motivated-note"}
    hdr = {"X-Delivery-Id": "dlv-leak-1"}
    rs = [
        _post(client, secret, body, headers=hdr),
        _post(client, secret, body, headers=hdr),  # duplicate_delivery
        _post(client, secret, body),  # duplicate_address
        _post(client, secret, {**body, "purchase_price": -1}, headers=hdr),  # 422
        _post(client, "wrong-secret-xx", body, headers=hdr),  # 401
        _post(client, secret, '{"address": "' + "a" * 70000 + '", "notes": "motivated-note"}', headers=hdr),  # 413
    ]
    assert [r.status_code for r in rs] == [201, 200, 200, 422, 401, 413]
    for r in rs[1:]:
        assert not any(n in r.text for n in needles)
    assert not any(n in caplog.text for n in needles)
    id_ = rs[0].json()["id"]
    assert not any(n in client.get(f"{EVAL}/{id_}/activity").text for n in needles)


def test_snapshot_and_decision_payloads_have_no_lead(client, secret):
    import json
    from sqlmodel import Session
    from app.models.db.deal import Deal
    from app.services import evaluation_service as svc
    from rental_platform.models.serialization import deal_from_record
    from rental_platform.services.analysis_history import build_snapshot_payload
    from tests.conftest import test_engine
    id_ = _post(client, secret, {"address": _addr(601), "contact_name": "Zed Seller", "notes": "motivated-note"}).json()["id"]
    with Session(test_engine) as s:
        p = deal_from_record(s.get(Deal, id_).deal_data)
    payload = build_snapshot_payload(p, origin="save", revision=1, engine_version=svc.ENGINE_VERSION, evaluation_inputs=svc.inputs_view(p))
    text = json.dumps(payload, default=str)
    assert "Zed Seller" not in text and "motivated-note" not in text and "webhook" not in text


def test_soft_deleted_evaluation_does_not_count_as_duplicate(client, secret):
    from sqlmodel import Session
    from app.models.db.deal import Deal, DealStatus
    from tests.conftest import test_engine
    addr = _addr(602)
    id_ = _post(client, secret, {"address": addr}).json()["id"]
    with Session(test_engine) as s:
        d = s.get(Deal, id_)
        d.status = DealStatus.deleted
        s.add(d)
        s.commit()
    r = _post(client, secret, {"address": addr})  # documented: a deleted evaluation is gone, so a new lead is created
    assert r.status_code == 201 and r.json()["id"] != id_
