"""Local imports must serialize with writes to their actual JSON source."""
import json
import uuid

import pytest

from app.auth.dependencies import LocalPrincipal, get_current_user
from app.config import Settings


@pytest.fixture
def local_source(client, tmp_path, monkeypatch):
    source = tmp_path / "deals.json"
    record = {
        "id": str(uuid.uuid4()), "status": "Analysis",
        "property_details": {"address": "Local source"},
        "acquisition_details": {"purchase_price": 0},
        "other_details": {"unknown": None},
    }
    source.write_text(json.dumps([record], indent=3), encoding="utf-8")
    settings = Settings(deployment_mode="local", local_deals_path=str(source))
    monkeypatch.setattr("app.routers.v1.deals.get_settings", lambda: settings, raising=False)
    client.app.dependency_overrides[get_current_user] = LocalPrincipal
    yield source, record, settings
    client.app.dependency_overrides.pop(get_current_user, None)


def test_local_source_endpoint_reports_configured_canonical_path(client, local_source):
    source, _, _ = local_source
    response = client.get("/api/v1/deals/local-source")
    assert response.status_code == 200
    assert response.json()["data"]["path"] == str(source.resolve())


def test_local_import_rejects_stale_record_and_preserves_source(client, local_source):
    source, record, _ = local_source
    original = source.read_bytes()
    stale = {**record, "status": "Closed"}
    response = client.post("/api/v1/deals/import", json={
        "records": [{"legacy_id": record["id"], "record": stale}],
    })
    assert response.status_code == 200
    result = response.json()["data"]["results"][0]
    assert result["outcome"] == "conflicting"
    assert "changed" in result["reason"].lower()
    assert source.read_bytes() == original
    assert all(deal["deal_data"].get("id") != record["id"]
               for deal in client.get("/api/v1/deals").json()["data"])


def test_local_import_does_not_treat_false_as_recorded_zero(client, local_source):
    _, record, _ = local_source
    stale = {**record, "acquisition_details": {"purchase_price": False}}
    response = client.post("/api/v1/deals/import", json={
        "records": [{"legacy_id": record["id"], "record": stale}],
    })
    assert response.status_code == 200
    assert response.json()["data"]["results"][0]["outcome"] == "conflicting"


def test_local_import_and_retry_keep_source_bytes(client, local_source):
    source, record, _ = local_source
    original = source.read_bytes()
    body = {"records": [{"legacy_id": record["id"], "record": record}]}
    first = client.post("/api/v1/deals/import", json=body)
    second = client.post("/api/v1/deals/import", json=body)
    assert first.status_code == second.status_code == 200
    assert first.json()["data"]["results"][0]["outcome"] == "imported"
    assert second.json()["data"]["results"][0]["outcome"] == "duplicate"
    assert source.read_bytes() == original


def test_local_import_without_source_configuration_fails_explicitly(client, local_source, monkeypatch):
    _, record, settings = local_source
    monkeypatch.setattr("app.routers.v1.deals.get_settings",
                        lambda: settings.model_copy(update={"local_deals_path": ""}))
    response = client.post("/api/v1/deals/import", json={
        "records": [{"legacy_id": record["id"], "record": record}],
    })
    assert response.status_code == 503
    assert "LOCAL_DEALS_PATH" in response.text


def test_local_import_rejects_different_source_path(client, local_source, tmp_path):
    source, record, _ = local_source
    before = source.read_bytes()
    response = client.post("/api/v1/deals/import", json={
        "source_path": str(tmp_path / "different.json"),
        "records": [{"legacy_id": record["id"], "record": record}],
    })
    assert response.status_code == 409
    assert source.read_bytes() == before


def test_local_import_rejects_fabricated_events_with_non_object_details(client, local_source):
    source, record, _ = local_source
    record["other_details"] = "legacy value"
    source.write_text(json.dumps([record]), encoding="utf-8")
    response = client.post("/api/v1/deals/import", json={
        "records": [{"legacy_id": record["id"], "record": record, "events": [{"id": "invented"}]}],
    })
    assert response.status_code == 200
    assert response.json()["data"]["results"][0]["outcome"] == "conflicting"


def test_failed_import_commit_rolls_back_and_releases_source_lock(client, local_source, monkeypatch):
    import sqlite3
    from sqlmodel import Session

    source, record, _ = local_source
    original = source.read_bytes()
    assert client.get("/api/v1/deals").status_code == 200
    commit = Session.commit

    def fail_commit(_session):
        raise RuntimeError("Injected commit failure")

    body = {"records": [{"legacy_id": record["id"], "record": record}]}
    monkeypatch.setattr(Session, "commit", fail_commit)
    with pytest.raises(RuntimeError, match="Injected commit failure"):
        client.post("/api/v1/deals/import", json=body)
    monkeypatch.setattr(Session, "commit", commit)
    with sqlite3.connect(str(source.resolve()) + ".rental-lock.sqlite3", timeout=0) as lock:
        lock.execute("BEGIN IMMEDIATE")
    response = client.post("/api/v1/deals/import", json=body)
    assert response.status_code == 200
    assert response.json()["data"]["results"][0]["outcome"] == "imported"
    assert source.read_bytes() == original


def _hold_source_lock(source, entered, release):
    """Act as another process writing a newer JSON record under the lock."""
    import sqlite3
    from pathlib import Path
    path = Path(source)
    connection = sqlite3.connect(str(path) + ".rental-lock.sqlite3")
    try:
        connection.execute("BEGIN IMMEDIATE")
        entered.set()
        if not release.wait(10):
            raise RuntimeError("Test did not release source lock")
        records = json.loads(path.read_text(encoding="utf-8"))
        records[0]["status"] = "Closed"
        path.write_text(json.dumps(records), encoding="utf-8")
        connection.commit()
    finally:
        connection.close()


def test_import_waits_for_other_process_and_rejects_its_stale_selection(client, local_source):
    from concurrent.futures import ThreadPoolExecutor, TimeoutError
    import multiprocessing

    source, record, _ = local_source
    context = multiprocessing.get_context("spawn")
    entered, release = context.Event(), context.Event()
    writer = context.Process(target=_hold_source_lock, args=(str(source), entered, release))
    writer.start()
    try:
        assert entered.wait(10)
        with ThreadPoolExecutor(max_workers=1) as executor:
            response = executor.submit(client.post, "/api/v1/deals/import", json={
                "records": [{"legacy_id": record["id"], "record": record}],
            })
            try:
                with pytest.raises(TimeoutError):
                    response.result(timeout=0.25)
            finally:
                release.set()
            result = response.result(timeout=10)
        assert result.status_code == 200
        assert result.json()["data"]["results"][0]["outcome"] == "conflicting"
        assert json.loads(source.read_text())[0]["status"] == "Closed"
    finally:
        release.set()
        writer.join(10)
        if writer.is_alive():
            writer.terminate()
            writer.join()
    assert writer.exitcode == 0
