"""Contract tests for owner-scoped deal history and status."""
import uuid

from fastapi.testclient import TestClient
import pytest


def _token(client: TestClient, email: str) -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "display_name": "History Tester",
            "password": "securepassword",
        },
    )
    assert response.status_code == 200
    return response.json()["data"]["access_token"]


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _deal(client: TestClient, token: str, *, deal_data=None) -> dict:
    response = client.post(
        "/api/v1/deals",
        headers=_headers(token),
        json={
            "address": "42 Oak Street",
            "asset_type": "Single-Family",
            "deal_data": deal_data or {"monthly_rent": 0},
        },
    )
    assert response.status_code == 200
    return response.json()["data"]


def _analysis_payload(**overrides) -> dict:
    payload = {
        "schema_version": 1,
        "inputs": {"monthly_rent": 0, "monthly_expenses": None},
        "assumptions": {"vacancy_rate": 0},
        "results": {"cash_flow": None},
        "availability": {"cash_flow": False},
        "warnings": ["Cash flow is unavailable"],
        "missing_fields": ["monthly_expenses"],
    }
    payload.update(overrides)
    return payload


def _save_analysis(
    client: TestClient,
    token: str,
    deal_id: str,
    *,
    operation_id: str | None = None,
    expected_revision: int = 1,
    payload: dict | None = None,
):
    return client.post(
        f"/api/v1/deals/{deal_id}/analyses",
        headers=_headers(token),
        json={
            "expected_revision": expected_revision,
            "operation_id": operation_id or str(uuid.uuid4()),
            "payload": payload or _analysis_payload(),
        },
    )


def test_analysis_history_requires_authentication_and_owner_scope(client: TestClient):
    owner = _token(client, "history-owner@example.com")
    other = _token(client, "history-other@example.com")
    deal = _deal(client, owner)
    saved = _save_analysis(client, owner, deal["id"]).json()["data"]
    fetched = client.get(
        f"/api/v1/deals/{deal['id']}/analyses/{saved['id']}",
        headers=_headers(owner),
    )
    assert fetched.status_code == 200
    assert fetched.json()["data"]["payload"] == _analysis_payload()

    missing_auth = client.get(f"/api/v1/deals/{deal['id']}/analyses")
    assert missing_auth.status_code == 401
    assert missing_auth.json()["success"] is False
    missing_activity_auth = client.get("/api/v1/activity")
    assert missing_activity_auth.status_code == 401

    hidden_list = client.get(
        f"/api/v1/deals/{deal['id']}/analyses",
        headers=_headers(other),
    )
    hidden_snapshot = client.get(
        f"/api/v1/deals/{deal['id']}/analyses/{saved['id']}",
        headers=_headers(other),
    )
    assert hidden_list.status_code == hidden_snapshot.status_code == 404
    assert hidden_list.json()["error"]["code"] == "HTTP_404"


def test_analysis_payload_validation_stale_revision_and_idempotency(client: TestClient):
    token = _token(client, "analysis-contract@example.com")
    deal = _deal(client, token)
    operation_id = str(uuid.uuid4())

    malformed = _save_analysis(
        client,
        token,
        deal["id"],
        operation_id=operation_id,
        payload={"schema_version": 2, "inputs": {}},
    )
    assert malformed.status_code == 422
    assert malformed.json()["success"] is False

    stale = _save_analysis(
        client,
        token,
        deal["id"],
        operation_id=operation_id,
        expected_revision=2,
    )
    assert stale.status_code == 409

    first = _save_analysis(
        client, token, deal["id"], operation_id=operation_id
    )
    retry = _save_analysis(
        client, token, deal["id"], operation_id=operation_id
    )
    changed_request = _save_analysis(
        client,
        token,
        deal["id"],
        operation_id=operation_id,
        payload=_analysis_payload(inputs={"monthly_rent": 2500}),
    )

    assert first.status_code == retry.status_code == 200
    assert retry.json()["data"]["id"] == first.json()["data"]["id"]
    assert changed_request.status_code == 409


def test_analysis_history_paginates_newest_first_without_duplicates(client: TestClient):
    token = _token(client, "analysis-pages@example.com")
    deal = _deal(client, token)
    snapshot_ids = []
    for rent in (1000, 2000, 3000):
        response = _save_analysis(
            client,
            token,
            deal["id"],
            payload=_analysis_payload(inputs={"monthly_rent": rent}),
        )
        assert response.status_code == 200
        snapshot_ids.append(response.json()["data"]["id"])

    first = client.get(
        f"/api/v1/deals/{deal['id']}/analyses?limit=2&offset=0",
        headers=_headers(token),
    )
    second = client.get(
        f"/api/v1/deals/{deal['id']}/analyses?limit=2&offset=2",
        headers=_headers(token),
    )
    assert first.status_code == second.status_code == 200
    first_page = first.json()["data"]
    second_page = second.json()["data"]
    ids = [row["id"] for row in first_page["items"] + second_page["items"]]
    assert len(ids) == len(set(ids)) == 3
    assert ids == list(reversed(snapshot_ids))
    assert first_page["has_more"] is True
    assert second_page["has_more"] is False


def test_decisions_link_only_same_deal_snapshot_and_preserve_legacy_records(
    client: TestClient,
):
    token = _token(client, "decision-contract@example.com")
    deal = _deal(client, token)
    other_deal = _deal(client, token, deal_data={"monthly_rent": 1000})
    snapshot = _save_analysis(client, token, deal["id"]).json()["data"]
    other_snapshot = _save_analysis(client, token, other_deal["id"]).json()["data"]

    cross_link = client.post(
        f"/api/v1/deals/{deal['id']}/decisions",
        headers=_headers(token),
        json={
            "expected_revision": 1,
            "analysis_snapshot_id": other_snapshot["id"],
            "operation_id": str(uuid.uuid4()),
            "decision_type": "investigate_further",
            "snapshot_payload": {"source": "analysis"},
        },
    )
    assert cross_link.status_code == 404

    decision_id = str(uuid.uuid4())
    linked_payload = {
        "expected_revision": 1,
        "analysis_snapshot_id": snapshot["id"],
        "operation_id": decision_id,
        "decision_type": "investigate_further",
        "snapshot_payload": {"source": "analysis"},
    }
    linked = client.post(
        f"/api/v1/deals/{deal['id']}/decisions",
        headers=_headers(token),
        json=linked_payload,
    )
    linked_retry = client.post(
        f"/api/v1/deals/{deal['id']}/decisions",
        headers=_headers(token),
        json=linked_payload,
    )
    conflicting_retry = client.post(
        f"/api/v1/deals/{deal['id']}/decisions",
        headers=_headers(token),
        json={**linked_payload, "decision_type": "pursue"},
    )
    assert linked.status_code == 200
    assert linked_retry.status_code == 200
    assert linked_retry.json()["data"]["id"] == linked.json()["data"]["id"]
    assert conflicting_retry.status_code == 409
    assert linked.json()["data"]["analysis_snapshot_id"] == snapshot["id"]
    linked_event = client.get(
        "/api/v1/activity?limit=10&offset=0",
        headers=_headers(token),
    ).json()["data"]["items"][0]
    assert linked_event["event_type"] == "decision_recorded"
    assert linked_event["source_record_id"] == linked.json()["data"]["id"]

    legacy = client.post(
        f"/api/v1/deals/{deal['id']}/decisions",
        headers=_headers(token),
        json={
            "expected_revision": 1,
            "decision_type": "investigate_further",
            "snapshot_payload": {"legacy": True},
        },
    )
    assert legacy.status_code == 200
    verdicts = client.get(
        f"/api/v1/deals/{deal['id']}/verdicts",
        headers=_headers(token),
    )
    assert verdicts.status_code == 200
    legacy_record = next(
        item for item in verdicts.json()["data"] if item["id"] == legacy.json()["data"]["id"]
    )
    assert legacy_record["analysis_snapshot_id"] is None


def test_status_change_checks_auth_status_revision_and_operation_content(client: TestClient):
    token = _token(client, "status-contract@example.com")
    other = _token(client, "status-other@example.com")
    deal = _deal(client, token)
    path = f"/api/v1/deals/{deal['id']}/status"

    unauthenticated = client.patch(
        path,
        json={"status": "closed", "expected_revision": 1, "operation_id": str(uuid.uuid4())},
    )
    assert unauthenticated.status_code == 401

    invalid = client.patch(
        path,
        headers=_headers(token),
        json={"status": "lost", "expected_revision": 1, "operation_id": str(uuid.uuid4())},
    )
    assert invalid.status_code == 422

    hidden = client.patch(
        path,
        headers=_headers(other),
        json={"status": "closed", "expected_revision": 1, "operation_id": str(uuid.uuid4())},
    )
    assert hidden.status_code == 404

    stale = client.patch(
        path,
        headers=_headers(token),
        json={"status": "closed", "expected_revision": 2, "operation_id": str(uuid.uuid4())},
    )
    assert stale.status_code == 409
    assert client.get(
        "/api/v1/activity?limit=10&offset=0",
        headers=_headers(token),
    ).json()["data"]["items"] == []

    operation_id = str(uuid.uuid4())
    request = {
        "status": "closed",
        "expected_revision": 1,
        "operation_id": operation_id,
    }
    first = client.patch(path, headers=_headers(token), json=request)
    retry = client.patch(path, headers=_headers(token), json=request)
    conflict = client.patch(
        path,
        headers=_headers(token),
        json={**request, "status": "rejected"},
    )
    assert first.status_code == retry.status_code == 200
    assert first.json()["data"]["revision"] == retry.json()["data"]["revision"] == 2
    assert conflict.status_code == 409
    assert client.get(
        "/api/v1/activity?limit=10&offset=0",
        headers=_headers(token),
    ).json()["data"]["items"][0]["id"] == operation_id


def test_activity_pagination_is_stable_and_owner_scoped(client: TestClient):
    token = _token(client, "activity-pages@example.com")
    other = _token(client, "activity-other@example.com")
    expected_ids = [
        "00000000-0000-0000-0000-000000000001",
        "00000000-0000-0000-0000-000000000002",
        "00000000-0000-0000-0000-000000000003",
    ]
    for event_id in expected_ids:
        deal = _deal(client, token)
        response = client.patch(
            f"/api/v1/deals/{deal['id']}/status",
            headers=_headers(token),
            json={"status": "closed", "expected_revision": 1, "operation_id": event_id},
        )
        assert response.status_code == 200

    first = client.get(
        "/api/v1/activity?limit=2&offset=0",
        headers=_headers(token),
    )
    second = client.get(
        "/api/v1/activity?limit=2&offset=2",
        headers=_headers(token),
    )
    foreign = client.get(
        "/api/v1/activity?limit=10&offset=0",
        headers=_headers(other),
    )
    assert first.status_code == second.status_code == foreign.status_code == 200
    first_data, second_data = first.json()["data"], second.json()["data"]
    ids = [item["id"] for item in first_data["items"] + second_data["items"]]
    assert len(ids) == len(set(ids)) == 3
    assert set(ids) == set(expected_ids)
    assert all("legacy_event_id" not in item for item in first_data["items"] + second_data["items"])
    assert len(foreign.json()["data"]["items"]) == 0
    assert first_data["has_more"] is True
    assert second_data["has_more"] is False


@pytest.mark.parametrize("version,status", [(1, 200), (2, 200), (3, 422), ("2", 422)])
def test_client_supplied_snapshot_schema_versions(client: TestClient, version, status):
    token = _token(client, f"schema-{version}-{status}@example.com")
    deal = _deal(client, token)
    response = _save_analysis(
        client, token, deal["id"], payload=_analysis_payload(schema_version=version)
    )
    assert response.status_code == status
    if status == 200:
        assert response.json()["data"]["payload"]["schema_version"] == version
