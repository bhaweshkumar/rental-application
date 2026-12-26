"""CRM JSON import (FR-06): POST /api/v1/imports/crm-deals."""
import json
import os
import uuid

import pytest

from app.routers.v1.imports import get_imports_dir

URL = "/api/v1/imports/crm-deals"
EVAL = "/api/v1/evaluations"


def _deal(address="123 Main St", price=200000, rent=2000):
    d = {"id": uuid.uuid4().hex, "status": "Analysis", "property_details": {"address": address, "state": "Texas"}}
    if price is not None:
        d["acquisition_details"] = {"purchase_price": price}
    if rent is not None:
        d["verdict_inputs"] = {"monthly_rent": rent}
    return d


@pytest.fixture(name="h")
def h_fixture(client):
    r = client.post("/api/v1/auth/register", json={"email": f"{uuid.uuid4().hex}@example.com", "display_name": "T", "password": "securepassword"})
    return {"Authorization": f"Bearer {r.json()['data']['access_token']}"}


@pytest.fixture(name="imports")
def imports_fixture(client, tmp_path):
    client.app.dependency_overrides[get_imports_dir] = lambda: str(tmp_path / "imports")
    return tmp_path / "imports"


def _post(client, h, raw: bytes, filename="deals.json"):
    return client.post(URL, headers=h, files={"file": (filename, raw, "application/json")})


def _body(records):
    return json.dumps(records).encode()


def _evals(client, h):
    return client.get(EVAL, headers=h).json()["data"]["counts"]["total"]


def test_import_creates_evaluations(client, h, imports):
    r = _post(client, h, _body([_deal("1 A St"), _deal("2 B St", 150000, 1500)]))
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert [i["index"] for i in data["imported"]] == [0, 1] and not data["skipped"] and not data["failed"]
    detail = client.get(f"{EVAL}/{data['imported'][0]['id']}", headers=h).json()["data"]
    assert detail["name"] == "1 A St"
    assert detail["inputs"]["purchase_price"] == 200000
    assert _evals(client, h) == 2


def test_reimport_same_file_skips_all_as_duplicates(client, h, imports):
    raw = _body([_deal("1 A St"), _deal("2 B St")])
    first = _post(client, h, raw).json()["data"]
    second = _post(client, h, raw).json()["data"]
    assert not second["imported"] and len(second["skipped"]) == 2
    assert second["skipped"][0]["existing_id"] == first["imported"][0]["id"]
    assert _evals(client, h) == 2


def test_duplicate_matches_archived_and_normalized_address(client, h, imports):
    first = _post(client, h, _body([_deal("1 A St.")])).json()["data"]["imported"][0]["id"]
    client.post(f"{EVAL}/{first}/archive", headers=h)
    d = _post(client, h, _body([_deal("  1  a ST ")])).json()["data"]
    assert d["skipped"][0]["existing_id"] == first


def test_duplicate_within_same_file(client, h, imports):
    d = _post(client, h, _body([_deal("1 A St"), _deal("1 a st!")])).json()["data"]
    assert len(d["imported"]) == 1
    assert d["skipped"] == [{"index": 1, "reason": "duplicate of record 0 in this file"}]


def test_malformed_json_reports_failure_no_writes(client, h, imports):
    for raw in (b"{not json", b'{"a": 1}', b"[1, 2]"):
        r = _post(client, h, raw)
        assert r.status_code == 422
    assert _evals(client, h) == 0
    assert len(list(imports.iterdir())) == 3  # sources still preserved


def test_record_missing_price_imported_incomplete(client, h, imports):
    d = _post(client, h, _body([_deal("1 A St", price=None, rent=None)])).json()["data"]
    item = client.get(EVAL, headers=h).json()["data"]["items"][0]
    assert d["imported"][0]["id"] == item["id"] and item["complete"] is False
    inputs = client.get(f"{EVAL}/{item['id']}", headers=h).json()["data"]["inputs"]
    assert inputs["purchase_price"] is None and inputs["income"]["monthly_rent"] is None


def test_bad_record_does_not_abort_others(client, h, imports):
    bad_addr = {"id": "x", "property_details": {}}
    bad_val = _deal("3 C St")
    bad_val["acquisition_details"] = {"purchase_price": -5}
    d = _post(client, h, _body([_deal("1 A St"), bad_addr, bad_val, _deal("4 D St")])).json()["data"]
    assert [i["index"] for i in d["imported"]] == [0, 3]
    assert [f["index"] for f in d["failed"]] == [1, 2]
    assert "-5" not in json.dumps(d["failed"])
    assert _evals(client, h) == 2  # no partial evaluation for the failed record


def test_source_file_preserved_byte_identical(client, h, imports):
    raw = b'[ {"property_details": {"address": "1 A St"}}  ,\n {"x": 1} ]\n'
    _post(client, h, raw)
    (saved,) = imports.iterdir()
    assert saved.read_bytes() == raw
    assert oct(saved.stat().st_mode & 0o777) == "0o600"
    assert oct(imports.stat().st_mode & 0o777) == "0o700"


def test_client_filename_never_used_in_path(client, h, imports, tmp_path):
    _post(client, h, _body([]), filename="../../evil.json")
    (saved,) = imports.iterdir()
    assert "evil" not in saved.name and saved.parent == imports
    assert not (tmp_path.parent / "evil.json").exists()


def test_oversize_rejected_413(client, h, imports, monkeypatch):
    monkeypatch.setattr("app.services.crm_import_service.MAX_IMPORT_BYTES", 10)
    assert _post(client, h, b"[" + b" " * 20 + b"]").status_code == 413
    assert _evals(client, h) == 0


def test_unauthenticated_rejected(client, imports):
    r = client.post(URL, files={"file": ("d.json", b"[]", "application/json")})
    assert r.status_code == 401
    assert not imports.exists()


def test_create_exception_midbatch_does_not_poison_session(client, h, imports, monkeypatch):
    from app.routers.v1 import imports as imports_router
    real = imports_router._create_deal

    def flaky(db, owner_id, profile):
        if profile.property_details.address == "2 B St":
            raise RuntimeError("boom")
        return real(db, owner_id, profile)

    monkeypatch.setattr(imports_router, "_create_deal", flaky)
    d = _post(client, h, _body([_deal("1 A St"), _deal("2 B St"), _deal("3 C St")])).json()["data"]
    assert [i["index"] for i in d["imported"]] == [0, 2]
    assert [f["index"] for f in d["failed"]] == [1]
    assert _evals(client, h) == 2


def test_mid_create_failure_leaves_no_partial_row_and_others_import(client, h, imports, monkeypatch):
    from app.repositories.base import BaseRepository
    real, calls = BaseRepository.create, []

    def flaky(self, db, *, obj):
        calls.append(obj.address)
        if len(calls) == 2:  # row 2: staged in the session, then the create fails before commit
            db.add(obj)
            raise RuntimeError("boom")
        return real(self, db, obj=obj)

    monkeypatch.setattr(BaseRepository, "create", flaky)
    r = _post(client, h, _body([_deal("1 A St"), _deal("2 B St"), _deal("3 C St")]))
    d = r.json()["data"]
    assert [i["index"] for i in d["imported"]] == [0, 2] and [f["index"] for f in d["failed"]] == [1]
    names = [e["address"] for e in client.get(EVAL, headers=h).json()["data"]["items"]]
    assert sorted(names) == ["1 A St", "3 C St"]
