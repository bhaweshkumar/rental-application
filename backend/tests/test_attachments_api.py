"""REQ-3001 to REQ-3010, REQ-3021, REQ-3022 and the upload failure sequence (Phase 29)."""
import errno
import os
import uuid

import pytest
from sqlmodel import Session, select

from app.models.db.attachment import Attachment
from app.models.db.deal import Deal, DealStatus
from app.models.db.inspection import InspectionChecklist, InspectionItem
from app.services.attachments import service, store
from app.services.attachments.limits import MAX_DEAL_BYTES, MAX_FILE_BYTES
from tests.attachment_helpers import GPS, PDF, jpeg, png
from tests.conftest import test_engine

MIB = 1024 * 1024


def _headers(client):
    r = client.post("/api/v1/auth/register", json={"email": f"{uuid.uuid4().hex}@example.com", "display_name": "T", "password": "securepassword"})
    return {"Authorization": f"Bearer {r.json()['data']['access_token']}"}


@pytest.fixture(name="h")
def h_fixture(client):
    return _headers(client)


def _deal(client, h, address="1 Oak St") -> str:
    r = client.post("/api/v1/evaluations", headers=h, json={"name": "Oak", "address": address})
    return r.json()["data"]["id"]


def _up(client, h, deal, data=None, name="a.jpg"):
    return client.post(f"/api/v1/deals/{deal}/attachments", headers=h, files={"file": (name, jpeg() if data is None else data, "image/jpeg")})


def _pdf(size: int) -> bytes:
    return PDF + b"0" * (size - len(PDF))


def _rows(deal):
    with Session(test_engine) as s:
        return s.exec(select(Attachment).where(Attachment.deal_id == deal)).all()


def test_upload_stores_file_and_row(client, h):
    d = _deal(client, h)
    r = _up(client, h, d, jpeg(orientation=6), "../../Photo.JPG")
    assert r.status_code == 201
    a = r.json()["data"]
    assert a["original_name"] == "Photo.JPG" and a["kind"] == "photo" and a["orientation"] == 6 and a["metadata_stripped"] is True
    assert a["effective_alt_text"] == "Photo of 1 Oak St, Photo.JPG"
    path = store.file_path(d, a["id"])
    data = path.read_bytes()
    assert GPS not in data and a["size_bytes"] == len(data) == path.stat().st_size
    assert "path" not in str(a).lower() and str(store.root()) not in r.text
    assert not [p for p in path.parent.iterdir() if p.name.startswith(".tmp-")]


def test_missing_foreign_and_bad_deal_404(client, h):
    d = _deal(client, h)
    assert _up(client, h, str(uuid.uuid4())).status_code == 404
    assert _up(client, h, "..%2Fx").status_code == 404
    assert _up(client, _headers(client), d).status_code == 404
    assert client.get(f"/api/v1/deals/{d}/attachments").status_code == 401


def test_magic_bytes_decide_the_type(client, h):
    d = _deal(client, h)
    assert _up(client, h, d, PDF, "x.jpg").json()["data"]["content_type"] == "application/pdf"
    assert _up(client, h, d, PDF, "x.jpg").json()["data"]["metadata_stripped"] is False
    for data, name in ((b"plain text", "a.png"), (b"<svg onload=alert(1)>", "a.svg"), (b"<html>", "a.html"), (b"MZ\x90\x00", "a.exe")):
        r = _up(client, h, d, data, name)
        assert r.status_code == 415, name
        assert r.json()["error"]["code"] == "unsupported_type"
    assert len(_rows(d)) == 2


def test_invalid_images_return_422_and_store_nothing(client, h):
    d = _deal(client, h)
    assert _up(client, h, d, jpeg()[:-12]).status_code == 422
    assert _up(client, h, d, png(bad_crc=True), "a.png").status_code == 422
    assert _rows(d) == []
    folder = store.deal_dir(d, create=False)
    assert not folder.exists() or list(folder.iterdir()) == []


def test_size_boundary(client, h):
    d = _deal(client, h)
    assert _up(client, h, d, _pdf(MAX_FILE_BYTES), "a.pdf").status_code == 201
    r = _up(client, h, d, _pdf(MAX_FILE_BYTES + 1), "b.pdf")
    assert r.status_code == 413 and r.json()["error"]["code"] == "file_too_large"
    assert len(_rows(d)) == 1 and len(list(store.deal_dir(d, create=False).iterdir())) == 1


def test_deal_quota_boundary_exact(client, h):
    d = _deal(client, h)
    for _ in range(13):
        assert _up(client, h, d, _pdf(MAX_FILE_BYTES), "a.pdf").status_code == 201
    assert _up(client, h, d, _pdf(5 * MIB), "b.pdf").status_code == 201
    assert sum(a.size_bytes for a in _rows(d)) == MAX_DEAL_BYTES
    r = _up(client, h, d, _pdf(len(PDF)), "c.pdf")
    assert r.status_code == 413 and r.json()["error"]["code"] == "deal_quota_exceeded"
    assert len(_rows(d)) == 14


def test_file_count_cap(client, h):
    d = _deal(client, h)
    for _ in range(25):
        assert _up(client, h, d, PDF, "a.pdf").status_code == 201
    r = _up(client, h, d, PDF, "a.pdf")
    assert r.status_code == 409 and r.json()["error"]["code"] == "too_many_files"
    assert len(_rows(d)) == 25


def test_list_patch_and_alt_text_fallbacks(client, h):
    d = _deal(client, h)
    a = _up(client, h, d).json()["data"]
    p = client.patch(f"/api/v1/deals/{d}/attachments/{a['id']}", headers=h, json={"caption": "Kitchen"}).json()["data"]
    assert p["effective_alt_text"] == "Kitchen" and p["alt_text"] is None
    p = client.patch(f"/api/v1/deals/{d}/attachments/{a['id']}", headers=h, json={"alt_text": "Sink"}).json()["data"]
    assert p["effective_alt_text"] == "Sink" and p["caption"] == "Kitchen"
    p = client.patch(f"/api/v1/deals/{d}/attachments/{a['id']}", headers=h, json={"alt_text": "", "caption": " "}).json()["data"]
    assert p["alt_text"] is None and p["caption"] is None and p["effective_alt_text"].startswith("Photo of 1 Oak St")
    assert client.patch(f"/api/v1/deals/{d}/attachments/{a['id']}", headers=h, json={"caption": "x" * 251}).status_code == 422
    assert client.patch(f"/api/v1/deals/{d}/attachments/{a['id']}", headers=h, json={"original_name": "z"}).json()["data"]["original_name"] == "a.jpg"
    b = _up(client, h, d, name="b.jpg").json()["data"]
    listed = client.get(f"/api/v1/deals/{d}/attachments", headers=h).json()["data"]
    assert [x["id"] for x in listed][0] == b["id"] and len(listed) == 2


def test_no_address_alt_text(client, h):
    d = _deal(client, h)
    with Session(test_engine) as s:
        deal = s.get(Deal, d)
        deal.address = None
        s.add(deal)
        s.commit()
    a = _up(client, h, d).json()["data"]
    assert a["effective_alt_text"] == "Photo, a.jpg"


def test_download_headers_and_scoping(client, h):
    d, d2 = _deal(client, h), _deal(client, h)
    a = _up(client, h, d, name="Ünï code.jpg").json()["data"]
    r = client.get(f"/api/v1/deals/{d}/attachments/{a['id']}/file", headers=h)
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["cache-control"] == "private, no-store"
    assert r.headers["content-disposition"].startswith("inline;") and "filename*=UTF-8''%C3%9C" in r.headers["content-disposition"]
    assert client.get(f"/api/v1/deals/{d2}/attachments/{a['id']}/file", headers=h).status_code == 404
    assert client.get(f"/api/v1/deals/{d}/attachments/{a['id']}/file").status_code == 401
    pdf = _up(client, h, d, PDF, "r.pdf").json()["data"]
    assert client.get(f"/api/v1/deals/{d}/attachments/{pdf['id']}/file", headers=h).headers["content-security-policy"] == "sandbox"


def test_download_missing_file_410_then_delete_204(client, h):
    d = _deal(client, h)
    a = _up(client, h, d).json()["data"]
    store.file_path(d, a["id"]).unlink()
    r = client.get(f"/api/v1/deals/{d}/attachments/{a['id']}/file", headers=h)
    assert r.status_code == 410 and r.json()["error"]["code"] == "file_missing"
    assert client.delete(f"/api/v1/deals/{d}/attachments/{a['id']}", headers=h).status_code == 204
    assert _rows(d) == []
    assert client.delete(f"/api/v1/deals/{d}/attachments/{a['id']}", headers=h).status_code == 404


def test_delete_removes_file_and_row_and_failure_keeps_row(client, h, monkeypatch):
    d = _deal(client, h)
    a, b = _up(client, h, d).json()["data"], _up(client, h, d).json()["data"]
    monkeypatch.setattr(store, "remove_file", lambda p: (_ for _ in ()).throw(PermissionError(errno.EACCES, "no")))
    r = client.delete(f"/api/v1/deals/{d}/attachments/{a['id']}", headers=h)
    assert r.status_code == 500 and r.json()["error"]["code"] == "storage_error" and str(store.root()) not in r.text
    assert len(_rows(d)) == 2
    monkeypatch.undo()
    assert client.delete(f"/api/v1/deals/{d}/attachments/{a['id']}", headers=h).status_code == 204
    assert not store.file_path(d, a["id"]).exists() and store.file_path(d, b["id"]).exists()


def _archive(client, h, d, verb="archive"):
    assert client.post(f"/api/v1/evaluations/{d}/{verb}", headers=h).status_code == 200


def test_archived_deal_is_read_only(client, h):
    d = _deal(client, h)
    a = _up(client, h, d).json()["data"]
    _archive(client, h, d)
    base = f"/api/v1/deals/{d}/attachments"
    for r in (_up(client, h, d), client.patch(f"{base}/{a['id']}", headers=h, json={"caption": "x"}),
              client.delete(f"{base}/{a['id']}", headers=h), client.delete(base, headers=h)):
        assert r.status_code == 409 and r.json()["error"]["message"] == "This deal is archived."
    assert len(client.get(base, headers=h).json()["data"]) == 1
    assert store.file_path(d, a["id"]).exists()
    assert client.get(f"{base}/{a['id']}/file", headers=h).status_code == 200


def _soft_delete(deal_id, status=DealStatus.deleted):
    with Session(test_engine) as s:
        deal = s.get(Deal, deal_id)
        deal.status = status
        s.add(deal)
        s.commit()


def test_soft_deleted_deal_404_and_restore(client, h):
    d = _deal(client, h)
    a = _up(client, h, d).json()["data"]
    assert client.post(f"/api/v1/deals/{d}/inspection", headers=h).status_code == 201
    _soft_delete(d)
    base = f"/api/v1/deals/{d}"
    for r in (client.get(f"{base}/attachments", headers=h), _up(client, h, d), client.get(f"{base}/attachments/{a['id']}/file", headers=h),
              client.delete(f"{base}/attachments", headers=h), client.get(f"{base}/inspection", headers=h), client.post(f"{base}/inspection", headers=h)):
        assert r.status_code == 404
    assert store.file_path(d, a["id"]).exists() and len(_rows(d)) == 1
    _soft_delete(d, DealStatus.analysis)
    assert len(client.get(f"{base}/attachments", headers=h).json()["data"]) == 1


def test_delete_deal_files_keeps_checklist_and_clears_links(client, h):
    d = _deal(client, h)
    a = _up(client, h, d).json()["data"]
    _up(client, h, d, PDF, "r.pdf")
    cl = client.post(f"/api/v1/deals/{d}/inspection", headers=h).json()["data"]
    item = cl["items"][0]["id"]
    assert client.patch(f"/api/v1/deals/{d}/inspection/items/{item}", headers=h, json={"attachment_ids": [a["id"]]}).status_code == 200
    assert client.delete(f"/api/v1/deals/{d}/attachments", headers=h).status_code == 204
    assert _rows(d) == [] and not store.deal_dir(d, create=False).exists()
    after = client.get(f"/api/v1/deals/{d}/inspection", headers=h).json()["data"]
    assert len(after["items"]) == len(cl["items"]) and after["items"][0]["attachment_ids"] == []


def test_deleting_one_attachment_unlinks_it_from_items(client, h):
    d = _deal(client, h)
    a, b = _up(client, h, d).json()["data"], _up(client, h, d).json()["data"]
    item = client.post(f"/api/v1/deals/{d}/inspection", headers=h).json()["data"]["items"][0]["id"]
    client.patch(f"/api/v1/deals/{d}/inspection/items/{item}", headers=h, json={"attachment_ids": [a["id"], b["id"]]})
    client.delete(f"/api/v1/deals/{d}/attachments/{a['id']}", headers=h)
    items = client.get(f"/api/v1/deals/{d}/inspection", headers=h).json()["data"]["items"]
    assert items[0]["attachment_ids"] == [b["id"]]


def test_cleanup_service_with_foreign_keys_off(client, h):
    d = _deal(client, h)
    for _ in range(3):
        _up(client, h, d)
    cl = client.post(f"/api/v1/deals/{d}/inspection", headers=h).json()["data"]["id"]
    with Session(test_engine) as s:
        assert s.exec(select(InspectionItem).where(InspectionItem.checklist_id == cl)).first() is not None
        service.delete_deal_children(s, d)
        assert s.exec(select(Attachment).where(Attachment.deal_id == d)).all() == []
        assert s.exec(select(InspectionChecklist).where(InspectionChecklist.deal_id == d)).all() == []
        assert s.exec(select(InspectionItem).where(InspectionItem.checklist_id == cl)).all() == []
    assert not store.deal_dir(d, create=False).exists()


# ── failure injection at each upload step ─────────────────────────────────────
def _temps(d):
    f = store.deal_dir(d, create=False)
    return [p.name for p in f.iterdir() if p.name.startswith(".tmp-")] if f.exists() else []


def test_enospc_during_stream_leaves_nothing(client, h, monkeypatch):
    d = _deal(client, h)

    def boom(*a, **k):
        raise OSError(errno.ENOSPC, "full")

    monkeypatch.setattr(store, "open_temp", boom)
    r = _up(client, h, d)
    assert r.status_code == 507 and r.json()["error"]["code"] == "storage_full"
    assert _rows(d) == [] and _temps(d) == []


def test_failed_insert_leaves_no_temp_and_no_row(client, h, monkeypatch):
    d = _deal(client, h)
    orig = Session.commit
    calls = {"n": 0}

    def flaky(self):
        calls["n"] += 1
        raise RuntimeError("db down")

    monkeypatch.setattr(Session, "commit", flaky)
    with pytest.raises(RuntimeError):
        _up(client, h, d)
    monkeypatch.setattr(Session, "commit", orig)
    assert _rows(d) == [] and _temps(d) == []


def test_failed_rename_with_working_compensating_delete(client, h, monkeypatch):
    d = _deal(client, h)
    monkeypatch.setattr(store, "commit_file", lambda a, b: (_ for _ in ()).throw(OSError(errno.EIO, "io")))
    r = _up(client, h, d)
    assert r.status_code == 500 and r.json()["error"]["code"] == "storage_error"
    assert _rows(d) == [] and _temps(d) == [] and list(store.deal_dir(d, create=False).iterdir()) == []


def test_failed_rename_with_failing_compensating_delete_keeps_row_with_410(client, h, monkeypatch):
    d = _deal(client, h)
    monkeypatch.setattr(store, "commit_file", lambda a, b: (_ for _ in ()).throw(OSError(errno.EIO, "io")))
    orig = Session.delete
    monkeypatch.setattr(Session, "delete", lambda self, obj: (_ for _ in ()).throw(RuntimeError("db")))
    assert _up(client, h, d).status_code == 500
    monkeypatch.setattr(Session, "delete", orig)
    rows = _rows(d)
    assert len(rows) == 1 and _temps(d) == []
    assert client.get(f"/api/v1/deals/{d}/attachments/{rows[0].id}/file", headers=h).status_code == 410
    assert client.delete(f"/api/v1/deals/{d}/attachments/{rows[0].id}", headers=h).status_code == 204


def test_symlinked_deal_folder_is_storage_unsafe(client, h, tmp_path):
    d = _deal(client, h)
    store.root().mkdir(parents=True, mode=0o700, exist_ok=True)
    (tmp_path / "elsewhere").mkdir()
    os.symlink(tmp_path / "elsewhere", store.root() / d)
    r = _up(client, h, d)
    assert r.status_code == 500 and r.json()["error"]["code"] == "storage_unsafe" and str(tmp_path) not in r.text
    assert list((tmp_path / "elsewhere").iterdir()) == []


def test_stale_tmp_files_are_ignored(client, h):
    d = _deal(client, h)
    a = _up(client, h, d).json()["data"]
    (store.deal_dir(d, create=False) / ".tmp-stale").write_bytes(b"x")
    assert [x["id"] for x in client.get(f"/api/v1/deals/{d}/attachments", headers=h).json()["data"]] == [a["id"]]
