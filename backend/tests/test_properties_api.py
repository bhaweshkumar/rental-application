"""REQ-3101, REQ-3102, D10, NFR-3103: property and unit API."""
import uuid
from datetime import date

import pytest
from sqlalchemy import text
from sqlmodel import Session, SQLModel

from app.repositories.property_repo import property_repo as repo
from app.services import property_service as svc

P = "/api/v1/properties"


@pytest.fixture(autouse=True)
def _clean(engine, monkeypatch):
    def wipe():
        with Session(engine) as s:
            for t in reversed(SQLModel.metadata.sorted_tables):
                s.exec(t.delete())
            s.commit()
    wipe()
    monkeypatch.setenv("DEPLOYMENT_MODE", "local")
    monkeypatch.setenv("LOCAL_AUTH_DISABLED", "true")
    from app.config import get_settings
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
    wipe()


def mk(client, name="Maple House", address="1 Maple St", **extra):
    r = client.post(P, json={"name": name, "address": address, **extra})
    assert r.status_code == 201, r.text
    return r.json()["data"]


def mk_unit(client, pid, label="Unit 1", **extra):
    r = client.post(f"{P}/{pid}/units", json={"label": label, **extra})
    assert r.status_code == 201, r.text
    return r.json()["data"]


def test_create_property_rejects_empty_name_or_address(client):
    for bad in ({"name": "", "address": "1 A"}, {"name": "  ", "address": "1 A"}, {"name": "A", "address": ""}, {"name": "A"}):
        assert client.post(P, json=bad).status_code == 422
    p = mk(client, name="  Maple  ", property_type="Single-Family", notes="n")
    assert p["name"] == "Maple" and p["archived"] is False and p["deal_id"] is None


def test_unknown_fields_rejected(client):
    assert client.post(P, json={"name": "A", "address": "B", "owner": "x"}).status_code == 422


def test_get_includes_units_and_patch_updates(client):
    p = mk(client)
    mk_unit(client, p["id"])
    got = client.get(f"{P}/{p['id']}").json()["data"]
    assert [u["label"] for u in got["units"]] == ["Unit 1"]
    patched = client.patch(f"{P}/{p['id']}", json={"name": "Renamed"}).json()["data"]
    assert patched["name"] == "Renamed" and patched["address"] == "1 Maple St"
    assert client.patch(f"{P}/{p['id']}", json={"name": ""}).status_code == 422


def test_list_excludes_archived_by_default(client):
    a, b = mk(client, "A"), mk(client, "B")
    assert client.post(f"{P}/{b['id']}/archive").status_code == 200
    names = lambda q: [i["name"] for i in client.get(P + q).json()["data"]["items"]]  # noqa: E731
    assert names("") == ["A"] and names("?archived=true") == ["B"]
    assert client.post(f"{P}/{b['id']}/restore").status_code == 200
    assert sorted(names("")) == ["A", "B"]
    assert a["id"]


def test_list_is_paginated(client):
    for i in range(5):
        mk(client, f"P{i}", f"{i} St")
    page = client.get(P + "?limit=2&offset=2").json()["data"]
    assert len(page["items"]) == 2 and page["total"] == 5
    assert client.get(P + "?limit=0").status_code == 422
    assert client.get(P + "?limit=101").status_code == 422


def test_list_query_uses_the_owner_archived_index(engine):
    with engine.connect() as c:
        plan = " ".join(r[3] for r in c.execute(text("EXPLAIN QUERY PLAN SELECT id FROM properties WHERE user_id='u' AND archived=0 ORDER BY created_at DESC LIMIT 50")))
    assert "ix_properties_user_archived" in plan


def test_unit_validation(client):
    p = mk(client)["id"]
    assert mk_unit(client, p, "Studio", beds=0, baths=1, sq_ft=400, target_rent=1200)["beds"] == 0
    for bad in ({"label": "x", "beds": -1}, {"label": "x", "baths": -0.5}, {"label": "x", "sq_ft": 0}, {"label": "x", "target_rent": -1}, {"label": " "}):
        assert client.post(f"{P}/{p}/units", json=bad).status_code == 422
    assert client.post(f"{P}/{p}/units", json={"label": "Z", "status": "listed"}).status_code == 422  # status is not settable on create


def test_duplicate_unit_label_409(client):
    p = mk(client)["id"]
    mk_unit(client, p, "Unit 1")
    assert client.post(f"{P}/{p}/units", json={"label": "unit 1"}).status_code == 409
    u2 = mk_unit(client, p, "Unit 2")
    assert client.patch(f"/api/v1/units/{u2['id']}", json={"label": "UNIT 1"}).status_code == 409


def test_unit_patch_and_status(client):
    p = mk(client)["id"]
    u = mk_unit(client, p)
    assert client.patch(f"/api/v1/units/{u['id']}", json={"beds": 3, "target_rent": 1800}).json()["data"]["beds"] == 3
    assert client.post(f"/api/v1/units/{u['id']}/status", json={"status": "offline"}).json()["data"]["status"] == "offline"
    assert client.post(f"/api/v1/units/{u['id']}/status", json={"status": "listed"}).status_code == 409
    assert client.post(f"/api/v1/units/{u['id']}/status", json={"status": "bogus"}).status_code == 422


def test_archive_blocked_with_active_listing_returns_409_with_unit_ids(client, engine):
    p = mk(client)
    u = mk_unit(client, p["id"])
    with Session(engine) as s:
        owner = repo.get_property(s, user_id=_owner(s), property_id=p["id"]).user_id
        svc.create_listing(s, user_id=owner, unit_id=u["id"], asking_rent=1500, available_on=date(2026, 12, 1), channels=[], description=None, today=date(2026, 12, 28))
    r = client.post(f"{P}/{p['id']}/archive")
    assert r.status_code == 409
    err = r.json()["error"]
    assert err["code"] == "ACTIVE_LISTING" and err["detail"][0]["unit_ids"] == [u["id"]]
    assert client.get(f"{P}/{p['id']}").json()["data"]["archived"] is False


def _owner(s):
    return s.exec(text("SELECT user_id FROM properties LIMIT 1")).first()[0]


def test_unit_archive_blocked_with_active_listing_and_allowed_otherwise(client, engine):
    p = mk(client)
    u = mk_unit(client, p["id"])
    free = mk_unit(client, p["id"], "Unit 2")
    with Session(engine) as s:
        svc.create_listing(s, user_id=_owner(s), unit_id=u["id"], asking_rent=1500, available_on=date(2026, 12, 1), channels=[], description=None, today=date(2026, 12, 28))
    assert client.post(f"/api/v1/units/{u['id']}/archive").status_code == 409
    assert client.post(f"/api/v1/units/{free['id']}/archive").status_code == 200
    ids = [x["id"] for x in client.get(f"{P}/{p['id']}").json()["data"]["units"]]
    assert ids == [u["id"]]  # archived units are hidden from the detail


def test_other_users_property_and_unit_404(client, engine):
    other = str(uuid.uuid4())
    with Session(engine) as s:
        prop = repo.create_property(s, user_id=other, name="Theirs", address="9 Elm")
        prop_id = prop.id
        unit_id = repo.create_unit(s, user_id=other, property_id=prop_id, label="U").id
    for call in (lambda: client.get(f"{P}/{prop_id}"), lambda: client.patch(f"{P}/{prop_id}", json={"name": "x"}),
                 lambda: client.post(f"{P}/{prop_id}/archive"), lambda: client.post(f"{P}/{prop_id}/units", json={"label": "n"}),
                 lambda: client.patch(f"/api/v1/units/{unit_id}", json={"beds": 1}), lambda: client.post(f"/api/v1/units/{unit_id}/status", json={"status": "offline"})):
        assert call().status_code == 404
    assert client.get(P).json()["data"]["items"] == []
