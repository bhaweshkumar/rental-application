"""REQ-3104, REQ-3105: listing API. The clock is patched."""
from datetime import date

import pytest
from sqlmodel import Session, SQLModel
from sqlalchemy.exc import IntegrityError

from app.models.db.listing import Listing
from app.routers.v1 import properties as props_mod

P = "/api/v1/properties"
U = "/api/v1/units"
L = "/api/v1/listings"
TODAY = date(2026, 12, 28)


@pytest.fixture(autouse=True)
def _clean(engine, monkeypatch):
    def wipe():
        with Session(engine) as s:
            for t in reversed(SQLModel.metadata.sorted_tables):
                s.exec(t.delete())
            s.commit()
    wipe()
    monkeypatch.setattr(props_mod, "_today", lambda: TODAY)
    monkeypatch.setenv("DEPLOYMENT_MODE", "local")
    monkeypatch.setenv("LOCAL_AUTH_DISABLED", "true")
    from app.config import get_settings
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
    wipe()


@pytest.fixture
def unit(client):
    p = client.post(P, json={"name": "Maple", "address": "1 Maple St"}).json()["data"]["id"]
    return client.post(f"{P}/{p}/units", json={"label": "Unit 1"}).json()["data"]["id"]


def mk(client, unit_id, **over):
    body = {"asking_rent": 1500, "available_on": "2026-12-01", "channels": ["Zillow"], "description": "Sunny"} | over
    return client.post(f"{U}/{unit_id}/listings", json=body)


def unit_status(client, unit_id):
    pid = client.get(P).json()["data"]["items"][0]["id"]
    return next(u for u in client.get(f"{P}/{pid}").json()["data"]["units"] if u["id"] == unit_id)["status"]


def test_create_listing_sets_unit_listed(client, unit):
    r = mk(client, unit)
    assert r.status_code == 201
    d = r.json()["data"]
    assert d["status"] == "active" and d["started_on"] == "2026-12-28" and d["channels"] == ["Zillow"] and d["days_on_market"] == 0
    assert d["rent_changes"] == [{"asking_rent": 1500.0, "changed_on": "2026-12-28"}]
    assert unit_status(client, unit) == "listed"


def test_second_create_409_and_index_blocks_direct_insert(client, unit, engine):
    assert mk(client, unit).status_code == 201
    assert mk(client, unit).status_code == 409
    with Session(engine) as s:
        first = s.exec(__import__("sqlmodel").select(Listing)).first()
        with pytest.raises(IntegrityError):
            s.add(Listing(unit_id=unit, user_id=first.user_id, asking_rent=1, available_on=TODAY, started_on=TODAY))
            s.commit()


def test_asking_rent_zero_or_negative_rejected(client, unit):
    for bad in (0, -5):
        assert mk(client, unit, asking_rent=bad).status_code == 422
    assert mk(client, unit, asking_rent="abc").status_code == 422


def test_past_available_date_allowed_and_bad_date_rejected(client, unit):
    assert mk(client, unit, available_on="2020-01-01").status_code == 201


def test_bad_date_rejected(client, unit):
    assert mk(client, unit, available_on="not-a-date").status_code == 422


def test_channels_are_trimmed_deduped_and_bounded(client, unit):
    d = mk(client, unit, channels=[" Zillow ", "zillow", "Craigslist"]).json()["data"]
    assert d["channels"] == ["Zillow", "Craigslist"]
    assert mk(client, unit, channels=["x" * 61]).status_code == 422


def test_listing_on_leased_or_offline_unit_409(client, unit):
    assert client.post(f"{U}/{unit}/status", json={"status": "offline"}).status_code == 200
    assert mk(client, unit).status_code == 409


def test_unknown_unit_404(client):
    assert mk(client, "nope").status_code == 404


def test_end_listing_twice_409_no_change(client, unit):
    lid = mk(client, unit).json()["data"]["id"]
    r = client.post(f"{L}/{lid}/end", json={"reason": "withdrawn"})
    assert r.status_code == 200 and r.json()["data"]["status"] == "ended" and r.json()["data"]["end_reason"] == "withdrawn"
    assert unit_status(client, unit) == "vacant"
    assert client.post(f"{L}/{lid}/end", json={"reason": "rented"}).status_code == 409
    assert unit_status(client, unit) == "vacant"


def test_end_rented_manual_leased(client, unit):
    lid = mk(client, unit).json()["data"]["id"]
    assert client.post(f"{L}/{lid}/end", json={"reason": "rented"}).status_code == 200
    assert unit_status(client, unit) == "leased"


def test_end_reason_validated(client, unit):
    lid = mk(client, unit).json()["data"]["id"]
    assert client.post(f"{L}/{lid}/end", json={"reason": "sold"}).status_code == 422
    assert client.post(f"{L}/{lid}/end", json={}).status_code == 422


def test_patch_rent_adds_history_row_and_other_fields_update(client, unit, monkeypatch):
    lid = mk(client, unit).json()["data"]["id"]
    monkeypatch.setattr(props_mod, "_today", lambda: date(2026, 12, 30))
    d = client.patch(f"{L}/{lid}", json={"asking_rent": 1450, "description": "New", "channels": ["Zumper"], "available_on": "2027-01-05"}).json()["data"]
    assert d["asking_rent"] == 1450 and d["description"] == "New" and d["channels"] == ["Zumper"] and d["available_on"] == "2027-01-05"
    assert d["rent_changes"] == [{"asking_rent": 1500.0, "changed_on": "2026-12-28"}, {"asking_rent": 1450.0, "changed_on": "2026-12-30"}]
    same = client.patch(f"{L}/{lid}", json={"asking_rent": 1450}).json()["data"]
    assert len(same["rent_changes"]) == 2  # an unchanged rent adds no row
    assert client.patch(f"{L}/{lid}", json={"asking_rent": 0}).status_code == 422


def test_patch_ended_listing_409(client, unit):
    lid = mk(client, unit).json()["data"]["id"]
    client.post(f"{L}/{lid}/end", json={"reason": "expired"})
    assert client.patch(f"{L}/{lid}", json={"description": "x"}).status_code == 409


def test_history_newest_first_with_days_on_market(client, unit, monkeypatch):
    first = mk(client, unit).json()["data"]["id"]
    monkeypatch.setattr(props_mod, "_today", lambda: date(2026, 12, 31))
    client.post(f"{L}/{first}/end", json={"reason": "withdrawn"})
    monkeypatch.setattr(props_mod, "_today", lambda: date(2027, 1, 5))
    second = mk(client, unit, asking_rent=1600).json()["data"]["id"]
    monkeypatch.setattr(props_mod, "_today", lambda: date(2027, 1, 8))
    items = client.get(f"{U}/{unit}/listings").json()["data"]["items"]
    assert [i["id"] for i in items] == [second, first]
    assert [i["days_on_market"] for i in items] == [3, 3]
    assert items[0]["status"] == "active" and items[1]["ended_on"] == "2026-12-31"


def test_other_users_listing_404(client, unit, engine):
    lid = mk(client, unit).json()["data"]["id"]
    with Session(engine) as s:
        row = s.get(Listing, lid)
        row.user_id = "someone-else"
        s.add(row)
        s.commit()
    assert client.post(f"{L}/{lid}/end", json={"reason": "rented"}).status_code == 404
    assert client.patch(f"{L}/{lid}", json={"description": "x"}).status_code == 404
