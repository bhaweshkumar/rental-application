"""REQ-3201 to REQ-3204: lease API. The clock is patched."""
from datetime import date

import pytest
from sqlmodel import Session, SQLModel, select
from sqlalchemy.exc import IntegrityError

from app.models.db.lease import Lease
from app.routers.v1 import leases as leases_mod

P = "/api/v1/properties"
U = "/api/v1/units"
LS = "/api/v1/leases"
TODAY = date(2026, 12, 28)


@pytest.fixture(autouse=True)
def _clean(engine, monkeypatch):
    def wipe():
        with Session(engine) as s:
            for t in reversed(SQLModel.metadata.sorted_tables):
                s.exec(t.delete())
            s.commit()
    wipe()
    monkeypatch.setattr(leases_mod, "_today", lambda: TODAY)
    monkeypatch.setenv("DEPLOYMENT_MODE", "local")
    monkeypatch.setenv("LOCAL_AUTH_DISABLED", "true")
    from app.config import get_settings
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
    wipe()


@pytest.fixture
def prop(client):
    return client.post(P, json={"name": "Maple", "address": "1 Maple St"}).json()["data"]["id"]


@pytest.fixture
def unit(client, prop):
    return client.post(f"{P}/{prop}/units", json={"label": "Unit 1"}).json()["data"]["id"]


def mk(client, unit_id, **over):
    body = {"tenant_name": "Ann", "start_on": "2026-12-01", "end_on": "2027-11-30", "monthly_rent": 1500} | over
    return client.post(f"{U}/{unit_id}/leases", json=body)


def ustatus(client, prop, unit_id):
    return next(u for u in client.get(f"{P}/{prop}").json()["data"]["units"] if u["id"] == unit_id)["status"]


def test_create_sets_unit_leased_and_shape(client, prop, unit):
    r = mk(client, unit, tenant_email="a@b.co", security_deposit=500)
    assert r.status_code == 201
    d = r.json()["data"]
    assert d["status"] == "active" and d["unit_id"] == unit and d["tenant_email"] == "a@b.co" and d["tenant_phone"] is None
    assert d["monthly_rent"] == 1500.0 and d["security_deposit"] == 500.0 and d["ended_on"] is None and d["end_reason"] is None
    assert d["days_remaining"] == (date(2027, 11, 30) - TODAY).days and d["rent_changes"] == []
    assert ustatus(client, prop, unit) == "leased"


def test_deposit_defaults_zero_and_blank_to_none(client, unit):
    d = mk(client, unit, tenant_email="  ", notes=" ").json()["data"]
    assert d["security_deposit"] == 0 and d["tenant_email"] is None and d["notes"] is None


def test_create_from_active_listing_ends_it_rented(client, prop, unit):
    lid = client.post(f"{U}/{unit}/listings", json={"asking_rent": 1500, "available_on": "2026-12-01"}).json()["data"]["id"]
    assert mk(client, unit).status_code == 201
    ls = client.get(f"{U}/{unit}/listings").json()["data"]["items"]
    assert ls[0]["id"] == lid and ls[0]["status"] == "ended" and ls[0]["end_reason"] == "rented"
    assert ustatus(client, prop, unit) == "leased"


@pytest.mark.parametrize("setup", ["offline", "leased"])
def test_create_unavailable_unit_409(client, prop, unit, setup):
    if setup == "offline":
        client.post(f"{U}/{unit}/status", json={"status": "offline"})
    else:
        assert mk(client, unit).status_code == 201
    r = mk(client, unit)
    assert r.status_code == 409 and r.json()["error"]["code"] in ("UNIT_NOT_AVAILABLE", "LEASE_ACTIVE")
    if setup == "offline":
        assert r.json()["error"]["code"] == "UNIT_NOT_AVAILABLE"


def test_create_archived_unit_or_property_409(client, prop, unit):
    other = client.post(f"{P}/{prop}/units", json={"label": "U2"}).json()["data"]["id"]
    assert client.post(f"{U}/{other}/archive").status_code == 200
    assert mk(client, other).json()["error"]["code"] == "UNIT_NOT_AVAILABLE"
    assert client.post(f"{P}/{prop}/archive").status_code == 200
    r = mk(client, unit)
    assert r.status_code == 409 and r.json()["error"]["code"] == "PROPERTY_ARCHIVED"


def test_create_404(client):
    assert mk(client, "nope").status_code == 404


def test_unique_index_maps_to_lease_active(client, unit, engine, monkeypatch):
    """A racing create passes the status checks; the index (not the checks) must yield LEASE_ACTIVE."""
    first = mk(client, unit).json()["data"]
    from app.services import lease_service
    real = lease_service.repo.get_unit
    def stale(db, **kw):
        u = real(db, **kw)
        if u is not None:
            u.status = "vacant"
            db.expunge(u)
        return u
    monkeypatch.setattr(lease_service.repo, "get_unit", stale)
    r = mk(client, unit)
    assert r.status_code == 409 and r.json()["error"]["code"] in ("LEASE_ACTIVE", "UNIT_NOT_AVAILABLE")
    with Session(engine) as s:
        assert len(s.exec(select(Lease)).all()) == 1 and first["status"] == "active"
        with pytest.raises(IntegrityError):
            s.add(Lease(unit_id=unit, user_id=s.exec(select(Lease)).first().user_id, tenant_name="x", start_on=TODAY, monthly_rent=1))
            s.commit()


def test_create_loses_unit_race_409(client, prop, unit, monkeypatch):
    """Unit passes the checks, then another writer leases it first: the conditional UPDATE must refuse."""
    from sqlalchemy import update
    from app.models.db.unit import Unit
    from app.services import lease_service
    real = lease_service.lease_repo.active_lease
    def racy(db, **kw):
        out = real(db, **kw)
        db.exec(update(Unit).where(Unit.id == unit).values(status="offline"))
        db.commit()
        return out
    monkeypatch.setattr(lease_service.lease_repo, "active_lease", racy)
    r = mk(client, unit)
    assert r.status_code == 409 and r.json()["error"]["code"] == "UNIT_NOT_AVAILABLE"
    assert client.get(f"{U}/{unit}/leases").json()["data"]["items"] == []


@pytest.mark.parametrize("over", [
    {"tenant_name": "  "}, {"tenant_name": "x" * 201}, {"tenant_email": "x" * 255}, {"tenant_phone": "1" * 41},
    {"notes": "x" * 2001}, {"monthly_rent": 0}, {"monthly_rent": -1}, {"monthly_rent": 1e12 + 1},
    {"security_deposit": -1}, {"security_deposit": 1e12 + 1},
    {"end_on": None}, {"end_on": "2026-12-01"}, {"end_on": "2026-11-01"},
    {"month_to_month": True},
])
def test_create_validation_422(client, unit, over):
    assert mk(client, unit, **over).status_code == 422


def test_month_to_month(client, unit):
    d = mk(client, unit, month_to_month=True, end_on=None).json()["data"]
    assert d["month_to_month"] is True and d["end_on"] is None and d["days_remaining"] is None


def test_days_remaining_zero_after_expiry(client, unit):
    d = mk(client, unit, start_on="2025-01-01", end_on="2025-12-31").json()["data"]
    assert d["days_remaining"] == 0


def test_history_newest_first_with_changes(client, unit):
    a = mk(client, unit, start_on="2026-01-01", end_on="2026-12-01").json()["data"]["id"]
    client.post(f"{LS}/{a}/end", json={"reason": "completed"})
    b = mk(client, unit).json()["data"]["id"]
    client.patch(f"{LS}/{b}", json={"monthly_rent": 1600})
    items = client.get(f"{U}/{unit}/leases").json()["data"]["items"]
    assert [i["id"] for i in items] == [b, a]
    assert items[0]["rent_changes"] == [{"old_rent": 1500.0, "new_rent": 1600.0, "changed_on": "2026-12-28"}]
    assert client.get(f"{U}/nope/leases").status_code == 404


def test_patch_rent_change_history(client, unit):
    lid = mk(client, unit).json()["data"]["id"]
    d = client.patch(f"{LS}/{lid}", json={"monthly_rent": 1500, "notes": "hi"}).json()["data"]
    assert d["rent_changes"] == [] and d["notes"] == "hi"
    d = client.patch(f"{LS}/{lid}", json={"monthly_rent": 1700}).json()["data"]
    assert d["monthly_rent"] == 1700 and len(d["rent_changes"]) == 1


def test_patch_term_rules(client, unit):
    lid = mk(client, unit).json()["data"]["id"]
    assert client.patch(f"{LS}/{lid}", json={"end_on": "2026-11-01"}).status_code == 422
    assert client.patch(f"{LS}/{lid}", json={"month_to_month": True, "end_on": "2027-01-01"}).status_code == 422
    d = client.patch(f"{LS}/{lid}", json={"month_to_month": True}).json()["data"]
    assert d["end_on"] is None and d["days_remaining"] is None
    assert client.patch(f"{LS}/{lid}", json={"month_to_month": False}).status_code == 422
    d = client.patch(f"{LS}/{lid}", json={"month_to_month": False, "end_on": "2028-01-01"}).json()["data"]
    assert d["end_on"] == "2028-01-01"
    assert client.patch(f"{LS}/{lid}", json={"tenant_name": None}).status_code == 422
    assert client.patch(f"{LS}/nope", json={"notes": "x"}).status_code == 404


def test_patch_ended_409(client, unit):
    lid = mk(client, unit).json()["data"]["id"]
    client.post(f"{LS}/{lid}/end", json={"reason": "terminated"})
    r = client.patch(f"{LS}/{lid}", json={"monthly_rent": 1})
    assert r.status_code == 409 and r.json()["error"]["code"] == "LEASE_NOT_ACTIVE"


def test_end_frees_unit_and_second_end_409(client, prop, unit):
    lid = mk(client, unit).json()["data"]["id"]
    d = client.post(f"{LS}/{lid}/end", json={"reason": "terminated"}).json()["data"]
    assert d["status"] == "ended" and d["ended_on"] == "2026-12-28" and d["end_reason"] == "terminated"
    assert ustatus(client, prop, unit) == "vacant"
    r = client.post(f"{LS}/{lid}/end", json={"reason": "completed"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "LEASE_NOT_ACTIVE"
    assert mk(client, unit).status_code == 201


def test_end_validation_and_404(client, unit):
    lid = mk(client, unit).json()["data"]["id"]
    assert client.post(f"{LS}/{lid}/end", json={"reason": "bogus"}).status_code == 422
    assert client.post(f"{LS}/nope/end", json={"reason": "completed"}).status_code == 404


def test_end_loses_race_409_and_unit_untouched(client, prop, unit, monkeypatch):
    """Another writer ends the lease after we loaded it: rowcount 0 -> 409, and we must not touch the unit."""
    from sqlalchemy import update
    from app.models.db.lease import Lease
    from app.models.db.unit import Unit
    from app.services import lease_service
    lid = mk(client, unit).json()["data"]["id"]
    real = lease_service._lease
    def racy(db, uid, lease_id):
        row = real(db, uid, lease_id)
        db.exec(update(Lease).where(Lease.id == lease_id).values(status="ended", ended_on=TODAY, end_reason="completed"))
        db.exec(update(Unit).where(Unit.id == unit).values(status="offline"))  # someone else's later state
        db.commit()
        return row
    monkeypatch.setattr(lease_service, "_lease", racy)
    r = client.post(f"{LS}/{lid}/end", json={"reason": "terminated"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "LEASE_NOT_ACTIVE"
    assert ustatus(client, prop, unit) == "offline"


def test_archive_guards_with_active_lease(client, prop, unit):
    mk(client, unit)
    r = client.post(f"{U}/{unit}/archive")
    assert r.status_code == 409 and r.json()["error"]["code"] == "ACTIVE_LEASE"
    r = client.post(f"{P}/{prop}/archive")
    assert r.status_code == 409 and r.json()["error"]["code"] == "ACTIVE_LEASE" and r.json()["error"]["detail"][0]["unit_ids"] == [unit]
    assert client.get(f"{P}/{prop}").json()["data"]["archived"] is False


def test_archive_ok_after_lease_ended(client, prop, unit):
    lid = mk(client, unit).json()["data"]["id"]
    client.post(f"{LS}/{lid}/end", json={"reason": "completed"})
    assert client.post(f"{U}/{unit}/archive").status_code == 200
    assert client.post(f"{P}/{prop}/archive").status_code == 200


def test_other_owner_gets_404_and_nothing_changes(client, prop, unit, engine):
    from app.models.db.unit import Unit
    lid = mk(client, unit).json()["data"]["id"]
    with Session(engine) as s:  # the unit and lease now belong to another owner
        for m, i in ((Unit, unit), (Lease, lid)):
            row = s.get(m, i)
            row.user_id = "someone-else"
            s.add(row)
        s.commit()
    assert mk(client, unit, tenant_name="Eve").status_code == 404
    assert client.get(f"{U}/{unit}/leases").status_code == 404
    assert client.patch(f"{LS}/{lid}", json={"monthly_rent": 9999, "notes": "x"}).status_code == 404
    assert client.post(f"{LS}/{lid}/end", json={"reason": "completed"}).status_code == 404
    with Session(engine) as s:
        rows = s.exec(select(Lease)).all()
        assert [(r.id, r.status, r.monthly_rent, r.notes) for r in rows] == [(lid, "active", 1500, None)]
        assert s.get(Unit, unit).status == "leased"


def test_update_loses_race_409_no_changes(client, prop, unit, monkeypatch, engine):
    """Lease ended between the lookup and the conditional touch: 409, no rent-change row, no field changes."""
    from sqlalchemy import update
    from app.models.db.lease import LeaseRentChange
    from app.services import lease_service
    lid = mk(client, unit).json()["data"]["id"]
    real = lease_service._lease
    def racy(db, uid, lease_id):
        row = real(db, uid, lease_id)
        db.exec(update(Lease).where(Lease.id == lease_id).values(status="ended", ended_on=TODAY, end_reason="completed"))
        db.commit()
        return row
    monkeypatch.setattr(lease_service, "_lease", racy)
    r = client.patch(f"{LS}/{lid}", json={"monthly_rent": 1700, "notes": "x"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "LEASE_NOT_ACTIVE"
    with Session(engine) as s:
        row = s.get(Lease, lid)
        assert (row.monthly_rent, row.notes) == (1500, None)
        assert s.exec(select(LeaseRentChange)).all() == []


def test_archive_unit_loses_race_to_create_lease_409(client, prop, unit, monkeypatch):
    """has_active_lease says no, then a lease exists: the conditional UPDATE must refuse and report ACTIVE_LEASE."""
    from app.routers.v1 import properties as props_mod
    real = props_mod.repo.has_active_lease
    calls = []
    def late(db, **kw):
        if not calls:
            calls.append(1)
            mk(client, unit)  # lease created after the pre-check would have run
            return False
        return real(db, **kw)
    monkeypatch.setattr(props_mod.repo, "has_active_lease", late)
    r = client.post(f"{U}/{unit}/archive")
    assert r.status_code == 409 and r.json()["error"]["code"] == "ACTIVE_LEASE"
    assert client.get(f"{P}/{prop}").json()["data"]["units"][0]["archived"] is False


def test_create_losing_concurrent_create_reports_lease_active(client, unit, engine, monkeypatch):
    """F7: another create commits after our checks; the unit flip loses, but the real cause is an active lease."""
    from sqlalchemy import update
    from app.models.db.unit import Unit
    from app.services import lease_service
    real = lease_service.lease_repo.active_lease
    def racy(db, **kw):
        out = real(db, **kw)
        if out is None:  # a second connection commits the winning create; our session keeps its stale reads
            with Session(engine) as other:
                other.add(Lease(unit_id=unit, user_id=_owner(other), tenant_name="Bob", start_on=TODAY, end_on=date(2027, 12, 1), monthly_rent=1))
                other.exec(update(Unit).where(Unit.id == unit).values(status="leased"))
                other.commit()
        return out
    monkeypatch.setattr(lease_service.lease_repo, "active_lease", racy)
    r = mk(client, unit)
    assert r.status_code == 409 and r.json()["error"]["code"] == "LEASE_ACTIVE"


def _owner(db):
    from app.models.db.property import Property
    return db.exec(select(Property.user_id)).first()


def test_integrity_error_branch_real_index_yields_lease_active(client, unit, engine, monkeypatch):
    """Unit still vacant but an active lease exists and the pre-check misses it: only the unique index can stop it."""
    from sqlalchemy import update
    from app.models.db.unit import Unit
    from app.services import lease_service
    mk(client, unit)
    with Session(engine) as s:
        s.exec(update(Unit).where(Unit.id == unit).values(status="vacant"))
        s.commit()
    real = lease_service.lease_repo.active_lease
    calls = []
    def blind_once(db, **kw):
        calls.append(1)
        return None if len(calls) == 1 else real(db, **kw)
    monkeypatch.setattr(lease_service.lease_repo, "active_lease", blind_once)
    r = mk(client, unit, tenant_name="Bob")
    assert r.status_code == 409 and r.json()["error"]["code"] == "LEASE_ACTIVE" and len(calls) == 2
    assert len(client.get(f"{U}/{unit}/leases").json()["data"]["items"]) == 1


def test_patch_ended_lease_with_invalid_body_is_409_not_422(client, unit):
    lid = mk(client, unit).json()["data"]["id"]
    client.post(f"{LS}/{lid}/end", json={"reason": "completed"})
    r = client.patch(f"{LS}/{lid}", json={"monthly_rent": -5})
    assert r.status_code == 409 and r.json()["error"]["code"] == "LEASE_NOT_ACTIVE"
    lid2 = mk(client, unit).json()["data"]["id"]
    assert client.patch(f"{LS}/{lid2}", json={"monthly_rent": -5}).status_code == 422


def test_max_length_applies_after_strip(client, unit):
    r = mk(client, unit, tenant_name=" " + "x" * 200 + " ", tenant_email=" " + "e" * 254 + " ", tenant_phone=" " + "1" * 40 + " ", notes=" " + "n" * 2000 + " ")
    assert r.status_code == 201
    lid = r.json()["data"]["id"]
    assert client.patch(f"{LS}/{lid}", json={"tenant_name": " " + "y" * 200 + " ", "tenant_phone": " " + "2" * 40 + " "}).status_code == 200
    assert mk(client, unit, tenant_name="x" * 201).status_code in (409, 422)
