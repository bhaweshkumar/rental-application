"""Owner-scoped import provenance is complete even for hidden deals."""
import uuid

from sqlmodel import select

from app.models.db import Deal, User


def _owner(client):
    response = client.post("/api/v1/auth/register", json={
        "email": f"{uuid.uuid4()}@example.com",
        "display_name": "Importer", "password": "securepassword",
    })
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}


def _import(client, owner, legacy_id):
    result = client.post("/api/v1/deals/import", headers=owner, json={
        "records": [{"legacy_id": legacy_id, "record": {
            "id": legacy_id, "property_details": {"address": legacy_id},
        }}],
    })
    return result.json()["data"]["results"][0]["deal_id"]


def test_mapping_pages_include_deleted_archived_and_only_current_owner(client, db):
    owner, other = _owner(client), _owner(client)
    ids = [_import(client, owner, f"source-{i}") for i in range(3)]
    _import(client, other, "foreign-source")
    archived = db.get(Deal, ids[1])
    archived.archived = True
    deleted = db.get(Deal, ids[2])
    deleted.status = "deleted"
    db.add_all([archived, deleted])
    db.commit()
    first = client.get("/api/v1/deals/legacy-mappings?limit=2", headers=owner)
    assert first.status_code == 200
    page = first.json()["data"]
    assert page["total"] == 3 and page["has_more"] is True
    second = client.get(
        "/api/v1/deals/legacy-mappings",
        params={"limit": 2, "offset": page["next_offset"], "snapshot": page["snapshot"]},
        headers=owner,
    )
    assert second.status_code == 200
    end = second.json()["data"]
    assert end["complete"] is True and end["has_more"] is False
    rows = {item["legacy_id"]: item for item in page["items"] + end["items"]}
    assert set(rows) == {"source-0", "source-1", "source-2"}
    assert rows["source-1"]["archived"] is True
    assert rows["source-2"]["deleted"] is True
    assert client.get("/api/v1/deals/legacy-mappings").status_code in {401, 403}


def test_mapping_snapshot_rejects_changes_between_pages(client):
    owner = _owner(client)
    _import(client, owner, "first")
    page = client.get("/api/v1/deals/legacy-mappings?limit=1", headers=owner).json()["data"]
    _import(client, owner, "second")
    response = client.get(
        "/api/v1/deals/legacy-mappings",
        params={"limit": 1, "offset": 1, "snapshot": page["snapshot"]},
        headers=owner,
    )
    assert response.status_code == 409
