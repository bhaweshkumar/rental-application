"""Final-review fixes for Phase 31 (archived parents, conditional writes, label reuse, query count, conversion guards)."""
import uuid
from datetime import date

import pytest
from sqlalchemy import event
from sqlmodel import Session, SQLModel

from app.models.db.deal import Deal
from app.repositories.property_repo import property_repo as repo
from app.services import property_service as svc
from tests.test_properties_convert import EVAL, close, convert, deal  # noqa: F401
from tests.test_properties_api import P, mk, mk_unit  # noqa: F401

TODAY = date(2026, 12, 28)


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


def _listing(client, unit_id):
    return client.post(f"/api/v1/units/{unit_id}/listings", json={"asking_rent": 1000, "available_on": "2026-12-01", "channels": []})


def test_archived_property_rejects_new_units_and_listings(client):
    p = mk(client)
    u = mk_unit(client, p["id"])
    assert client.post(f"{P}/{p['id']}/archive").status_code == 200
    assert client.post(f"{P}/{p['id']}/units", json={"label": "New"}).status_code == 409
    assert _listing(client, u["id"]).status_code == 409


def test_concurrent_end_second_loses_and_reason_cannot_flip(db):
    uid = str(uuid.uuid4())
    prop = repo.create_property(db, user_id=uid, name="H", address="1 A")
    unit = repo.create_unit(db, user_id=uid, property_id=prop.id, label="U")
    listing = svc.create_listing(db, user_id=uid, unit_id=unit.id, asking_rent=1, available_on=TODAY, channels=[], description=None, today=TODAY)
    # Simulate request B having read the listing as active before A committed: A ends it as rented first.
    stale = repo.get_listing(db, user_id=uid, listing_id=listing.id)
    svc.end_listing(db, user_id=uid, listing_id=listing.id, reason="rented", today=TODAY)
    with pytest.raises(svc.ListingNotActive):
        svc._end_conditionally(db, stale, "withdrawn", TODAY)
    db.refresh(unit)
    assert unit.status == "leased"


def test_set_status_and_archive_cannot_clobber_a_listed_unit(client, engine):
    p = mk(client)
    u = mk_unit(client, p["id"])
    assert _listing(client, u["id"]).status_code == 201
    assert client.post(f"/api/v1/units/{u['id']}/status", json={"status": "offline"}).status_code == 409
    assert client.post(f"/api/v1/units/{u['id']}/archive").status_code == 409


def test_create_listing_is_conditional_on_the_unit_still_being_vacant(engine):
    uid = str(uuid.uuid4())
    with Session(engine) as a, Session(engine) as b:
        prop = repo.create_property(a, user_id=uid, name="H", address="1 A")
        unit_id = repo.create_unit(a, user_id=uid, property_id=prop.id, label="U").id
        repo.get_unit(a, user_id=uid, unit_id=unit_id)  # request A has now read the unit as vacant
        svc.set_unit_status(b, user_id=uid, unit_id=unit_id, status="offline")  # request B wins first
        with pytest.raises(svc.InvalidState):
            svc.create_listing(a, user_id=uid, unit_id=unit_id, asking_rent=1, available_on=TODAY, channels=[], description=None, today=TODAY)
        assert repo.active_listing(b, user_id=uid, unit_id=unit_id) is None


def test_archived_unit_label_can_be_reused(client):
    p = mk(client)
    u = mk_unit(client, p["id"], "Unit 1")
    assert client.post(f"/api/v1/units/{u['id']}/archive").status_code == 200
    assert client.post(f"{P}/{p['id']}/units", json={"label": "unit 1"}).status_code == 201


def test_archived_unit_rejects_status_changes(client):
    p = mk(client)
    u = mk_unit(client, p["id"])
    client.post(f"/api/v1/units/{u['id']}/archive")
    assert client.post(f"/api/v1/units/{u['id']}/status", json={"status": "offline"}).status_code == 409


def test_listing_history_query_count_does_not_grow_with_listings(client, engine):
    p = mk(client)
    u = mk_unit(client, p["id"])
    for _ in range(4):
        lid = _listing(client, u["id"]).json()["data"]["id"]
        client.post(f"/api/v1/listings/{lid}/end", json={"reason": "withdrawn"})
    seen = []
    def count(*a): seen.append(1)
    event.listen(engine, "before_cursor_execute", count)
    try:
        r = client.get(f"/api/v1/units/{u['id']}/listings")
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert len(r.json()["data"]["items"]) == 4
    assert len(seen) <= 6


def test_patch_listing_rent_and_fields_are_one_transaction(client, monkeypatch):
    p = mk(client)
    u = mk_unit(client, p["id"])
    lid = _listing(client, u["id"]).json()["data"]["id"]
    from app.repositories import property_repo as mod
    real = mod.PropertyRepository.update_listing
    monkeypatch.setattr(mod.PropertyRepository, "update_listing", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    with pytest.raises(RuntimeError):
        client.patch(f"/api/v1/listings/{lid}", json={"asking_rent": 777, "description": "x"})
    monkeypatch.setattr(mod.PropertyRepository, "update_listing", real)
    got = client.get(f"/api/v1/units/{u['id']}/listings").json()["data"]["items"][0]
    assert got["asking_rent"] == 1000 and len(got["rent_changes"]) == 1


def test_property_type_is_trimmed_and_blank_becomes_null(client):
    assert mk(client, property_type="   ")["property_type"] is None
    assert mk(client, "B", "2 B", property_type="  Duplex ")["property_type"] == "Duplex"


def test_convert_long_address_and_odd_names_do_not_500(client, engine):
    d = deal(client)
    with Session(engine) as s:
        row = s.get(Deal, d)
        row.address = "x" * 450  # legacy /deals records are not capped at the evaluation limit
        data = dict(row.deal_data)
        od = dict(data.get("other_details") or {})
        od["evaluation"] = {"name": 12345}
        data["other_details"] = od
        row.deal_data = data
        s.add(row)
        s.commit()
    r = convert(client, d)
    assert r.status_code == 201, r.text
    assert len(r.json()["data"]["name"]) <= 200


def test_convert_zero_sqft_leaves_unit_sqft_empty(client):
    p = convert(client, deal(client, sq_ft=0)).json()["data"]
    assert p["units"][0]["sq_ft"] is None


def test_convert_unexpected_integrity_error_is_not_reported_as_already_converted(client, monkeypatch):
    from sqlalchemy.exc import IntegrityError
    d = deal(client)
    real = repo.create_unit
    def bad(*a, **k):
        raise IntegrityError("x", {}, Exception("fk"))
    monkeypatch.setattr(repo, "create_unit", bad)
    with pytest.raises(IntegrityError):
        convert(client, d)
    monkeypatch.setattr(repo, "create_unit", real)
