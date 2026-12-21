"""Contract tests for owner-scoped deal history, status, and legacy import."""
from datetime import datetime, timezone
import json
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


def _import_record(legacy_id: str, *, extra=None, events=None) -> dict:
    record = {
        "id": legacy_id,
        "status": "Analysis",
        "property_details": {"address": f"{legacy_id} Main Street"},
        "acquisition_details": {"purchase_price": 0},
        "other_details": {"operator_note": "keep"},
        "unknown_legacy_field": {"preserve": True},
    }
    if extra:
        record.update(extra)
    return {"legacy_id": legacy_id, "record": record, "events": events or []}


@pytest.mark.parametrize("changed_field", ["new_status", "created_at"])
def test_import_rejects_conflicting_event_ids_before_any_record_write(
    client, tmp_path, changed_field
):
    token = _token(client, f"event-collision-{changed_field}@example.com")
    legacy_id = f"event-collision-{changed_field}"
    event = {
        "id": str(uuid.uuid4()),
        "created_at": "2026-12-19T10:30:00+00:00",
        "event_type": "status_changed",
        "old_status": "Analysis",
        "new_status": "Closed",
    }
    conflicting = {
        **event,
        changed_field: (
            "Rejected" if changed_field == "new_status"
            else "2026-12-20T10:30:00+00:00"
        ),
    }
    records = [
        _import_record(legacy_id, events=[event, conflicting]),
        _import_record(f"{legacy_id}-valid"),
    ]
    source = tmp_path / "legacy.json"
    original = json.dumps(records).encode()
    source.write_bytes(original)
    response = client.post(
        "/api/v1/deals/import",
        headers=_headers(token),
        json={"records": json.loads(source.read_bytes())},
    )
    assert response.status_code == 200
    result = response.json()["data"]
    assert result["counts"] == {
        "imported": 1, "duplicate": 0, "conflicting": 0, "failed": 1,
    }
    assert result["results"][0]["outcome"] == "failed"
    assert "event" in result["results"][0]["reason"].lower()
    assert client.get(
        f"/api/v1/deals/{legacy_id}", headers=_headers(token),
    ).status_code == 404
    assert client.get(
        "/api/v1/activity", headers=_headers(token),
    ).json()["data"]["items"] == []
    assert source.read_bytes() == original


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
    missing_import_auth = client.post("/api/v1/deals/import", json={"records": []})
    assert missing_activity_auth.status_code == missing_import_auth.status_code == 401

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
    backend_ids = []
    for index, event_id in enumerate(expected_ids):
        response = client.post(
            "/api/v1/deals/import",
            headers=_headers(token),
            json={
                "records": [
                    _import_record(
                        f"activity-legacy-{index}",
                        events=[
                            {
                                "id": event_id,
                                "created_at": "2026-12-19T10:30:00+00:00",
                                "event_type": "status_changed",
                                "old_status": "Analysis",
                                "new_status": "Closed",
                            }
                        ],
                    )
                ]
            },
        )
        assert response.status_code == 200
        backend_ids.append(
            response.json()["data"]["results"][0]["event_mappings"][0]["activity_event_id"]
        )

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
    assert ids == sorted(backend_ids, reverse=True)
    assert {
        item["legacy_event_id"] for item in first_data["items"] + second_data["items"]
    } == set(expected_ids)
    assert len(foreign.json()["data"]["items"]) == 0
    assert first_data["has_more"] is True
    assert second_data["has_more"] is False


def test_import_reports_mixed_results_and_retries_without_overwrite(
    client: TestClient, tmp_path
):
    token = _token(client, "import-contract@example.com")
    event_id = str(uuid.uuid4())
    event_time = datetime(2026, 12, 19, 10, 30, tzinfo=timezone.utc)
    selected = _import_record(
        "legacy-oak",
        events=[
            {
                "id": event_id,
                "created_at": event_time.isoformat(),
                "event_type": "status_changed",
                "old_status": "Analysis",
                "new_status": "Closed",
            }
        ],
    )
    batch = [
        selected,
        _import_record("legacy-oak"),
        _import_record(
            "legacy-oak",
            extra={"unknown_legacy_field": {"preserve": False}},
        ),
        {
            "legacy_id": "invalid-status",
            "record": {
                "id": "invalid-status",
                "status": [],
                "property_details": {"address": "Invalid Status Road"},
            },
            "events": [],
        },
        {
            "legacy_id": "invalid-event",
            "record": {
                "id": "invalid-event",
                "status": "Analysis",
                "property_details": {"address": "Invalid Event Road"},
            },
            "events": [
                {
                    "id": str(uuid.uuid4()),
                    "created_at": "2026-12-19T10:30:00+00:00",
                    "event_type": "status_changed",
                    "old_status": [],
                    "new_status": "Closed",
                }
            ],
        },
    ]
    source_bytes = json.dumps(batch, separators=(",", ":")).encode("utf-8")
    source_file = tmp_path / "legacy-deals.json"
    source_file.write_bytes(source_bytes)
    selected_records = json.loads(source_file.read_text(encoding="utf-8"))

    first = client.post(
        "/api/v1/deals/import",
        headers=_headers(token),
        json={"records": selected_records},
    )
    assert first.status_code == 200
    result = first.json()["data"]
    assert result["counts"] == {
        "imported": 1,
        "duplicate": 1,
        "conflicting": 1,
        "failed": 2,
    }
    assert [item["outcome"] for item in result["results"]] == [
        "imported",
        "duplicate",
        "conflicting",
        "failed",
        "failed",
    ]
    assert result["results"][2]["reason"]
    assert result["results"][3]["reason"]
    assert result["results"][4]["reason"]
    assert source_file.read_bytes() == source_bytes

    other_owner = _token(client, "import-other-owner@example.com")
    foreign_retry = client.post(
        "/api/v1/deals/import",
        headers=_headers(other_owner),
        json={"records": [selected]},
    )
    assert foreign_retry.status_code == 200
    assert foreign_retry.json()["data"]["counts"]["imported"] == 1

    get_deal = client.get(
        f"/api/v1/deals/{result['results'][0]['deal_id']}",
        headers=_headers(token),
    )
    assert get_deal.status_code == 200
    stored = get_deal.json()["data"]["deal_data"]
    assert stored["unknown_legacy_field"] == {"preserve": True}
    assert stored["acquisition_details"]["purchase_price"] == 0

    events = client.get(
        "/api/v1/activity?limit=10&offset=0",
        headers=_headers(token),
    ).json()["data"]["items"]
    imported_event = next(item for item in events if item.get("legacy_event_id") == event_id)
    assert datetime.fromisoformat(
        imported_event["created_at"].replace("Z", "+00:00")
    ) == event_time

    retry = client.post(
        "/api/v1/deals/import",
        headers=_headers(token),
        json={"records": [selected]},
    )
    assert retry.status_code == 200
    assert retry.json()["data"]["counts"]["duplicate"] == 1
    assert retry.json()["data"]["counts"]["imported"] == 0
    assert len(
        [
            item
            for item in client.get(
                "/api/v1/activity?limit=10&offset=0",
                headers=_headers(token),
            ).json()["data"]["items"]
            if item.get("legacy_event_id") == event_id
        ]
    ) == 1
    assert source_file.read_bytes() == source_bytes
