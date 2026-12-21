"""The portfolio listing is complete, stable and scoped to one owner."""
import uuid

from app.auth.jwt import create_access_token
from app.models.db import Deal, User
from app.models.db.deal import DealStatus
from app.models.db.legacy_import import LegacyDealImport


def _owner(db):
    user = User(email=f"{uuid.uuid4()}@example.com", display_name="Owner")
    db.add(user)
    db.commit()
    return user, {"Authorization": f"Bearer {create_access_token(user_id=user.id)}"}


def test_portfolio_pages_include_all_owner_identities_and_hide_other_owners(client, db):
    owner, headers = _owner(db)
    other, _ = _owner(db)
    rows = [Deal(id=f"{owner.id}-{i:03}", user_id=owner.id,
                 deal_data={"id": f"profile-{i}"}) for i in range(103)]
    rows[101].status = DealStatus.deleted
    rows[102].archived = True
    db.add_all(rows + [Deal(id=f"{other.id}-foreign", user_id=other.id,
                            deal_data={"id": "foreign-profile"})])
    db.commit()
    db.add(LegacyDealImport(user_id=owner.id, legacy_id="legacy-deleted",
                            deal_id=rows[101].id, source_record={"id": "legacy-deleted"}))
    db.commit()

    first = client.get("/api/v1/deals/portfolio?limit=100", headers=headers)
    assert first.status_code == 200
    page = first.json()["data"]
    assert page["total"] == 103 and page["has_more"] is True
    second = client.get("/api/v1/deals/portfolio", headers=headers, params={
        "limit": 100, "offset": page["next_offset"], "snapshot": page["snapshot"],
    })
    assert second.status_code == 200
    final = second.json()["data"]
    assert final["complete"] is True and final["next_offset"] is None
    items = {item["id"]: item for item in page["items"] + final["items"]}
    assert len(items) == 103
    assert items[rows[101].id]["deleted"] is True
    assert items[rows[101].id]["source"]["legacy_id"] == "legacy-deleted"
    assert items[rows[102].id]["archived"] is True
    assert all(not item["id"].startswith(other.id) for item in items.values())
    assert client.get("/api/v1/deals/portfolio").status_code in {401, 403}
    old = client.get("/api/v1/deals", headers=headers).json()["data"]
    assert isinstance(old, list) and len(old) == 100
    assert all(item["status"] != "deleted" for item in old)


def test_portfolio_snapshot_rejects_changes_between_pages(client, db):
    owner, headers = _owner(db)
    rows = [Deal(id=f"{owner.id}-{i}", user_id=owner.id, deal_data={"id": f"p{i}"})
            for i in range(2)]
    db.add_all(rows)
    db.commit()
    first = client.get("/api/v1/deals/portfolio?limit=1", headers=headers).json()["data"]
    rows[1].address = "Changed without changing the count"
    db.add(rows[1])
    db.commit()
    response = client.get("/api/v1/deals/portfolio", headers=headers, params={
        "limit": 1, "offset": 1, "snapshot": first["snapshot"],
    })
    assert response.status_code == 409
    assert client.get("/api/v1/deals/portfolio?offset=1", headers=headers).status_code == 409


def test_portfolio_snapshot_changes_when_provenance_changes(client, db):
    owner, headers = _owner(db)
    rows = [Deal(id=f"{owner.id}-{i}", user_id=owner.id, deal_data={"id": f"p{i}"})
            for i in range(2)]
    db.add_all(rows)
    db.commit()
    page = client.get("/api/v1/deals/portfolio?limit=1", headers=headers).json()["data"]
    db.add(LegacyDealImport(user_id=owner.id, deal_id=rows[1].id,
                            legacy_id="new-import", source_record={"id": "new-import"}))
    db.commit()
    response = client.get("/api/v1/deals/portfolio", headers=headers, params={
        "limit": 1, "offset": 1, "snapshot": page["snapshot"],
    })
    assert response.status_code == 409


def test_foreign_misbound_mapping_fails_closed(client, db):
    owner, headers = _owner(db)
    other, _ = _owner(db)
    foreign = Deal(id=f"{other.id}-foreign", user_id=other.id, deal_data={"id": "foreign"})
    db.add(foreign)
    db.commit()
    db.add(LegacyDealImport(user_id=owner.id, deal_id=foreign.id,
                            legacy_id="bad", source_record={"id": "bad"}))
    db.commit()
    response = client.get("/api/v1/deals/portfolio", headers=headers)
    assert response.status_code == 409 and "foreign" not in response.text
