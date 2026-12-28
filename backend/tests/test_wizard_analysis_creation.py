"""Atomic, retry-safe creation of a deal together with its first analysis."""
import uuid
from datetime import datetime, timedelta
import pytest


def _token(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"{uuid.uuid4()}@example.com",
            "display_name": "Wizard Tester",
            "password": "securepassword",
        },
    )
    return response.json()["data"]["access_token"]


def test_create_with_analysis_is_atomic_and_idempotent(client):
    headers = {"Authorization": f"Bearer {_token(client)}"}
    operation_id = str(uuid.uuid4())
    payload = {
        "operation_id": operation_id,
        "address": "First street",
        "asset_type": "Condo",
        "deal_data": {"draft": {"rent": 0, "repairs": None}},
        "payload": {
            "schema_version": 1,
            "inputs": {"rent": 0, "repairs": None},
            "assumptions": {},
            "results": {},
            "availability": {},
            "warnings": [],
            "missing_fields": ["repairs"],
        },
    }
    first = client.post("/api/v1/deals/with-analysis", headers=headers, json=payload)
    retry = client.post("/api/v1/deals/with-analysis", headers=headers, json=payload)
    assert first.status_code == retry.status_code == 200
    result = first.json()["data"]
    assert retry.json()["data"] == result
    assert result["analysis"]["id"] == operation_id
    assert result["analysis"]["deal_id"] == result["deal"]["id"]
    assert datetime.fromisoformat(result["analysis"]["created_at"]).utcoffset() == timedelta(0)
    assert result["analysis"]["payload"]["inputs"] == payload["payload"]["inputs"]
    changed = {**payload, "address": "Different street"}
    assert client.post(
        "/api/v1/deals/with-analysis", headers=headers, json=changed,
    ).status_code == 409
    assert len(client.get("/api/v1/deals", headers=headers).json()["data"]) == 1
    assert len(client.get("/api/v1/activity", headers=headers).json()["data"]["items"]) == 1


def test_create_replays_when_operation_commits_after_initial_lookup(client, monkeypatch):
    from sqlmodel import Session
    from app.models.db.wizard_create_operation import WizardCreateOperation

    headers = {"Authorization": f"Bearer {_token(client)}"}
    request = {
        "operation_id": str(uuid.uuid4()), "deal_data": {},
        "payload": {
            "schema_version": 1, "inputs": {}, "assumptions": {}, "results": {},
            "availability": {}, "warnings": [], "missing_fields": [],
        },
    }
    original = client.post("/api/v1/deals/with-analysis", headers=headers, json=request)
    assert original.status_code == 200
    real_get = Session.get
    missed = False

    def stale_lookup(self, entity, ident, **kwargs):
        nonlocal missed
        if entity is WizardCreateOperation and ident == request["operation_id"] and not missed:
            missed = True
            return None
        return real_get(self, entity, ident, **kwargs)

    monkeypatch.setattr(Session, "get", stale_lookup)
    replay = client.post("/api/v1/deals/with-analysis", headers=headers, json=request)
    assert replay.status_code == 200
    assert replay.json()["data"] == original.json()["data"]
    assert len(client.get("/api/v1/deals", headers=headers).json()["data"]) == 1


def test_saving_another_analysis_advances_revision_once_and_retries(client):
    headers = {"Authorization": f"Bearer {_token(client)}"}
    analysis = {
        "schema_version": 1, "inputs": {"rent": 0}, "assumptions": {},
        "results": {}, "availability": {}, "warnings": [], "missing_fields": [],
    }
    initial = client.post(
        "/api/v1/deals/with-analysis", headers=headers,
        json={"operation_id": str(uuid.uuid4()), "deal_data": {}, "payload": analysis},
    ).json()["data"]
    deal_id = initial["deal"]["id"]
    operation = str(uuid.uuid4())
    request = {
        "expected_revision": 1, "operation_id": operation,
        "deal_data": {"rent": 2500}, "payload": {**analysis, "inputs": {"rent": 2500}},
    }
    path = f"/api/v1/deals/{deal_id}/revision-analysis"
    saved = client.post(path, headers=headers, json=request)
    retry = client.post(path, headers=headers, json=request)
    assert saved.status_code == retry.status_code == 200
    assert saved.json()["data"]["deal"]["revision"] == 2
    assert saved.json()["data"]["analysis"]["assessment_revision"] == 2
    assert retry.json()["data"]["analysis"]["id"] == operation
    stale = {**request, "operation_id": str(uuid.uuid4())}
    assert client.post(path, headers=headers, json=stale).status_code == 409
    assert len(client.get(
        f"/api/v1/deals/{deal_id}/analyses", headers=headers,
    ).json()["data"]["items"]) == 2


def test_revision_updates_listing_identity_atomically_with_profile(client):
    headers = {"Authorization": f"Bearer {_token(client)}"}
    analysis = {
        "schema_version": 1, "inputs": {}, "assumptions": {}, "results": {},
        "availability": {}, "warnings": [], "missing_fields": [],
    }
    initial = client.post("/api/v1/deals/with-analysis", headers=headers, json={
        "operation_id": str(uuid.uuid4()), "address": "Old", "asset_type": "Condo",
        "deal_data": {"property_details": {"address": "Old", "asset_type": "Condo"}},
        "payload": analysis,
    }).json()["data"]
    deal_id = initial["deal"]["id"]
    path = f"/api/v1/deals/{deal_id}/revision-analysis"
    request = {
        "operation_id": str(uuid.uuid4()), "expected_revision": 1,
        "deal_data": {"property_details": {"address": "New", "asset_type": "Duplex"}},
        "payload": analysis,
    }
    saved = client.post(path, headers=headers, json=request)
    assert saved.status_code == 200
    deal = saved.json()["data"]["deal"]
    assert (deal["address"], deal["asset_type"]) == ("New", "Duplex")
    assert deal["deal_data"]["property_details"] == {"address": "New", "asset_type": "Duplex"}
    retry = client.post(path, headers=headers, json=request)
    assert retry.status_code == 200
    assert retry.json()["data"]["deal"]["address"] == "New"
    listed = next(d for d in client.get("/api/v1/deals", headers=headers).json()["data"] if d["id"] == deal_id)
    assert (listed["address"], listed["asset_type"]) == ("New", "Duplex")
    stale = {**request, "operation_id": str(uuid.uuid4()),
             "deal_data": {"property_details": {"address": "Stale", "asset_type": "House"}}}
    assert client.post(path, headers=headers, json=stale).status_code == 409
    current = client.get(f"/api/v1/deals/{deal_id}", headers=headers).json()["data"]
    assert (current["address"], current["asset_type"], current["revision"]) == ("New", "Duplex", 2)
    invalid = {**request, "operation_id": str(uuid.uuid4()), "expected_revision": 2,
               "deal_data": {"property_details": {"address": "Next", "asset_type": {"bad": "value"}}}}
    assert client.post(path, headers=headers, json=invalid).status_code == 422
    current = client.get(f"/api/v1/deals/{deal_id}", headers=headers).json()["data"]
    assert (current["address"], current["asset_type"], current["revision"]) == ("New", "Duplex", 2)
    legacy = {**request, "operation_id": str(uuid.uuid4()), "expected_revision": 2, "deal_data": {"rent": 10}}
    unchanged = client.post(path, headers=headers, json=legacy)
    assert unchanged.status_code == 200
    assert (unchanged.json()["data"]["deal"]["address"], unchanged.json()["data"]["deal"]["asset_type"]) == ("New", "Duplex")


def test_decision_can_link_to_older_saved_analysis_without_rewriting_history(client, db):
    headers = {"Authorization": f"Bearer {_token(client)}"}
    analysis = {
        "schema_version": 1, "inputs": {"rent": 0}, "assumptions": {},
        "results": {}, "availability": {}, "warnings": [], "missing_fields": [],
    }
    initial = client.post(
        "/api/v1/deals/with-analysis", headers=headers,
        json={"operation_id": str(uuid.uuid4()), "deal_data": {}, "payload": analysis},
    ).json()["data"]
    deal_id = initial["deal"]["id"]
    response = client.post(
        f"/api/v1/deals/{deal_id}/revision-analysis", headers=headers,
        json={
            "expected_revision": 1, "operation_id": str(uuid.uuid4()),
            "deal_data": {"rent": 10}, "payload": {**analysis, "inputs": {"rent": 10}},
        },
    )
    assert response.status_code == 200
    decision_id = str(uuid.uuid4())
    decision = {
        "expected_revision": 2, "operation_id": decision_id,
        "analysis_snapshot_id": initial["analysis"]["id"],
        "decision_type": "investigate_further",
        "snapshot_payload": initial["analysis"]["payload"],
        "missing_fields": [], "metrics": {}, "allow_historical": True,
    }
    path = f"/api/v1/deals/{deal_id}/decisions"
    first = client.post(path, headers=headers, json=decision)
    retry = client.post(path, headers=headers, json=decision)
    assert first.status_code == retry.status_code == 200
    assert first.json()["data"]["analysis_snapshot_id"] == initial["analysis"]["id"]
    assert first.json()["data"]["assessment_revision"] == 1
    assert first.json()["data"]["outdated"] is True
    from app.models.db.deal_verdict import DealVerdict
    stored = db.get(DealVerdict, decision_id)
    assert stored.monthly_cash_flow is None
    assert stored.dscr is None


def test_historical_decision_cannot_hide_missing_fields(client):
    headers = {"Authorization": f"Bearer {_token(client)}"}
    analysis = {
        "schema_version": 1, "inputs": {}, "assumptions": {}, "results": {},
        "availability": {}, "warnings": [], "missing_fields": ["rent"],
    }
    initial = client.post(
        "/api/v1/deals/with-analysis", headers=headers,
        json={"operation_id": str(uuid.uuid4()), "deal_data": {}, "payload": analysis},
    ).json()["data"]
    response = client.post(
        f"/api/v1/deals/{initial['deal']['id']}/decisions", headers=headers,
        json={
            "expected_revision": 1, "operation_id": str(uuid.uuid4()),
            "analysis_snapshot_id": initial["analysis"]["id"],
            "decision_type": "pursue", "snapshot_payload": initial["analysis"]["payload"],
            "missing_fields": [], "metrics": {}, "allow_historical": True,
        },
    )
    assert response.status_code == 422


def test_create_operation_never_attaches_an_existing_deal(client):
    headers = {"Authorization": f"Bearer {_token(client)}"}
    record = {"property_details": {"address": "Legacy address"}}
    created = client.post(
        "/api/v1/deals", headers=headers,
        json={"address": "Legacy address", "deal_data": record},
    )
    assert created.status_code == 200
    backend_deal_id = created.json()["data"]["id"]
    operation = str(uuid.uuid4())
    payload = {
        "schema_version": 1, "inputs": {}, "assumptions": {}, "results": {},
        "availability": {}, "warnings": [], "missing_fields": [],
    }
    # Even a pre-existing snapshot with a forged creation marker is not a
    # record of this operation having created a deal.
    forged = {
        **payload,
        "_creation": {"address": "Legacy address", "asset_type": None, "deal_data": record},
    }
    assert client.post(
        f"/api/v1/deals/{backend_deal_id}/analyses", headers=headers,
        json={"expected_revision": 1, "operation_id": operation, "payload": forged},
    ).status_code == 200
    result = client.post(
        "/api/v1/deals/with-analysis", headers=headers,
        json={"operation_id": operation, "address": "Legacy address",
              "deal_data": record, "payload": payload},
    )
    assert result.status_code == 409


def test_revision_save_does_not_accept_forged_snapshot_as_retry(client):
    headers = {"Authorization": f"Bearer {_token(client)}"}
    analysis = {
        "schema_version": 1, "inputs": {}, "assumptions": {}, "results": {},
        "availability": {}, "warnings": [], "missing_fields": [],
    }
    initial = client.post(
        "/api/v1/deals/with-analysis", headers=headers,
        json={"operation_id": str(uuid.uuid4()), "deal_data": {}, "payload": analysis},
    ).json()["data"]
    deal_id = initial["deal"]["id"]
    operation = str(uuid.uuid4())
    forged = {**analysis, "_revision_save": {"expected_revision": 1, "deal_data": {}}}
    assert client.post(
        f"/api/v1/deals/{deal_id}/analyses", headers=headers,
        json={"expected_revision": 1, "operation_id": operation, "payload": forged},
    ).status_code == 200
    result = client.post(
        f"/api/v1/deals/{deal_id}/revision-analysis", headers=headers,
        json={"operation_id": operation, "expected_revision": 1, "deal_data": {}, "payload": analysis},
    )
    assert result.status_code == 409
    assert client.get(f"/api/v1/deals/{deal_id}", headers=headers).json()["data"]["revision"] == 1


def test_atomic_creation_rolls_back_deal_when_activity_fails(client, monkeypatch):
    from app.repositories.deal_repo import deal_repo

    headers = {"Authorization": f"Bearer {_token(client)}"}
    analysis = {
        "schema_version": 1, "inputs": {}, "assumptions": {}, "results": {},
        "availability": {}, "warnings": [], "missing_fields": [],
    }

    def fail(*args, **kwargs):
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(deal_repo, "_insert_activity_event", fail)
    with pytest.raises(RuntimeError):
        client.post(
            "/api/v1/deals/with-analysis", headers=headers,
            json={"operation_id": str(uuid.uuid4()), "deal_data": {}, "payload": analysis},
        )
    assert client.get("/api/v1/deals", headers=headers).json()["data"] == []


def test_revision_save_rolls_back_when_activity_fails(client, monkeypatch):
    from app.repositories.deal_repo import deal_repo

    headers = {"Authorization": f"Bearer {_token(client)}"}
    analysis = {
        "schema_version": 1, "inputs": {}, "assumptions": {}, "results": {},
        "availability": {}, "warnings": [], "missing_fields": [],
    }
    initial = client.post(
        "/api/v1/deals/with-analysis", headers=headers,
        json={"operation_id": str(uuid.uuid4()), "deal_data": {"rent": 0}, "payload": analysis},
    ).json()["data"]

    def fail(*args, **kwargs):
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(deal_repo, "_insert_activity_event", fail)
    with pytest.raises(RuntimeError):
        client.post(
            f"/api/v1/deals/{initial['deal']['id']}/revision-analysis", headers=headers,
            json={"expected_revision": 1, "operation_id": str(uuid.uuid4()),
                  "deal_data": {"rent": 123}, "payload": analysis},
        )
    deal = client.get(f"/api/v1/deals/{initial['deal']['id']}", headers=headers).json()["data"]
    assert deal["revision"] == 1
    assert deal["deal_data"] == {"rent": 0}


def test_history_survives_restart_on_temporary_database(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from sqlmodel import create_engine
    import app.database as database
    from app.main import create_app

    db_path = tmp_path / "restart.sqlite"
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    monkeypatch.setattr(database, "engine", engine)
    analysis = {
        "schema_version": 1, "inputs": {"unknown": None, "zero": 0},
        "assumptions": {"rate": 0}, "results": {"cash": None},
        "availability": {"cash": "unavailable"}, "warnings": ["missing"],
        "missing_fields": ["cash"],
    }
    with TestClient(create_app()) as first:
        headers = {"Authorization": f"Bearer {_token(first)}"}
        saved = first.post(
            "/api/v1/deals/with-analysis", headers=headers,
            json={"operation_id": str(uuid.uuid4()), "deal_data": {}, "payload": analysis},
        ).json()["data"]
        second = first.post(
            f"/api/v1/deals/{saved['deal']['id']}/revision-analysis", headers=headers,
            json={
                "expected_revision": 1, "operation_id": str(uuid.uuid4()),
                "deal_data": {"zero": 7}, "payload": {**analysis, "inputs": {"zero": 7}},
            },
        )
        assert second.status_code == 200
    engine.dispose()
    restarted = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    monkeypatch.setattr(database, "engine", restarted)
    with TestClient(create_app()) as second_client:
        history = second_client.get(
            f"/api/v1/deals/{saved['deal']['id']}/analyses", headers=headers,
        ).json()["data"]["items"]
        assert len(history) == 2
        original = next(item for item in history if item["id"] == saved["analysis"]["id"])
        assert original["payload"] == analysis
        assert {item["assessment_revision"] for item in history} == {1, 2}
    restarted.dispose()


def test_create_with_analysis_accepts_v2_snapshot(client):
    headers = {"Authorization": f"Bearer {_token(client)}"}
    response = client.post("/api/v1/deals/with-analysis", headers=headers, json={
        "operation_id": str(uuid.uuid4()), "address": "V2 street", "asset_type": "Condo",
        "deal_data": {},
        "payload": {
            "schema_version": 2, "inputs": {}, "assumptions": {}, "results": {},
            "availability": {}, "warnings": [], "missing_fields": [],
        },
    })
    assert response.status_code == 200
    assert response.json()["data"]["analysis"]["payload"]["schema_version"] == 2
