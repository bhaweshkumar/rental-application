"""REQ-3501, REQ-3502, NFR-3501: leasing hub list and summary. The clock is patched."""
from datetime import date, timedelta

import pytest
from sqlalchemy import event
from sqlmodel import Session, SQLModel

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


def prop(client, name="Maple", address="1 Maple St"):
    return client.post(P, json={"name": name, "address": address}).json()["data"]["id"]


def unit(client, pid, label="Unit 1"):
    return client.post(f"{P}/{pid}/units", json={"label": label}).json()["data"]["id"]


def lease(client, uid, days=None, **over):
    body = {"tenant_name": "Ann", "start_on": "2026-01-01", "monthly_rent": 1000}
    if days is None and "month_to_month" not in over:
        days = 365
    if days is not None:
        body["end_on"] = (TODAY + timedelta(days=days)).isoformat()
    r = client.post(f"{U}/{uid}/leases", json=body | over)
    assert r.status_code == 201, r.text
    return r.json()["data"]["id"]


def hub(client, **params):
    r = client.get(LS, params=params)
    assert r.status_code == 200, r.text
    return r.json()["data"]


def names(client, **params):
    return [i["tenant_name"] for i in hub(client, **params)["items"]]


def test_default_active_only_with_unit_and_property(client):
    p = prop(client)
    u1, u2 = unit(client, p, "A"), unit(client, p, "B")
    lease(client, u1, tenant_name="Live")
    gone = lease(client, u2, tenant_name="Gone")
    assert client.post(f"{LS}/{gone}/end", json={"reason": "completed"}).status_code == 200
    d = hub(client)
    assert [i["tenant_name"] for i in d["items"]] == ["Live"] and d["total"] == 1
    assert (d["limit"], d["offset"]) == (50, 0)
    row = d["items"][0]
    assert row["unit"] == {"id": u1, "name": "A"}
    assert row["property"] == {"id": p, "name": "Maple", "address": "1 Maple St", "archived": False}
    assert row["rent_changes"] == [] and row["days_remaining"] == 365
    assert names(client, status="ended") == ["Gone"]
    assert sorted(names(client, status="all")) == ["Gone", "Live"]


@pytest.mark.parametrize("days,w30,w60,w90", [
    (0, 1, 1, 1), (29, 1, 1, 1), (30, 1, 1, 1), (31, 0, 1, 1), (90, 0, 0, 1), (91, 0, 0, 0)])
def test_expiring_windows(client, days, w30, w60, w90):
    lease(client, unit(client, prop(client)), days=days)
    assert len(hub(client, expiring_within=30)["items"]) == w30
    assert len(hub(client, expiring_within=60)["items"]) == w60
    assert len(hub(client, expiring_within=90)["items"]) == w90


def test_expiring_excludes_month_to_month_ended_and_expired(client):
    p = prop(client)
    lease(client, unit(client, p, "A"), tenant_name="M2M", month_to_month=True)
    ended = lease(client, unit(client, p, "B"), days=10, tenant_name="Ended")
    client.post(f"{LS}/{ended}/end", json={"reason": "terminated"})
    lease(client, unit(client, p, "C"), days=10, tenant_name="Soon")
    assert names(client, expiring_within=30) == ["Soon"]
    assert names(client, expiring_within=30, status="all") == ["Soon"]


def test_search_tenant_and_property_case_insensitive(client):
    pa, pb = prop(client, "Oak Court", "2 Oak"), prop(client, "Pine", "3 Pine")
    lease(client, unit(client, pa), tenant_name="Zed Smith")
    lease(client, unit(client, pb), tenant_name="Bob")
    assert names(client, q="zED sm") == ["Zed Smith"]
    assert names(client, q="oak COURT") == ["Zed Smith"]
    assert names(client, q="  bob ") == ["Bob"]
    assert names(client, q="nomatch") == []


def test_order_active_end_on_then_m2m_last_then_name_ended_desc(client, engine):
    p = prop(client)
    for i, (n, d, m) in enumerate([("Zoe", 50, False), ("Al", 50, False), ("Mo", None, True), ("Early", 5, False)]):
        lease(client, unit(client, p, f"U{i}"), days=d, tenant_name=n, month_to_month=m)
    assert names(client) == ["Early", "Al", "Zoe", "Mo"]
    for i, (n, ended) in enumerate([("E1", date(2026, 12, 1)), ("E2", date(2026, 12, 20))]):
        lid = lease(client, unit(client, p, f"V{i}"), tenant_name=n)
        client.post(f"{LS}/{lid}/end", json={"reason": "completed"})
        with Session(engine) as s:
            row = s.get(Lease, lid)
            row.ended_on = ended
            s.add(row)
            s.commit()
    assert names(client, status="ended") == ["E2", "E1"]


def test_pagination(client):
    p = prop(client)
    for i in range(5):
        lease(client, unit(client, p, f"U{i}"), days=10 + i, tenant_name=f"T{i}")
    d = hub(client, limit=2, offset=2)
    assert [i["tenant_name"] for i in d["items"]] == ["T2", "T3"]
    assert (d["total"], d["limit"], d["offset"]) == (5, 2, 2)
    assert hub(client, offset=10)["items"] == [] and hub(client, offset=10)["total"] == 5


@pytest.mark.parametrize("params", [
    {"limit": 0}, {"limit": 101}, {"offset": -1}, {"expiring_within": 45}, {"q": "x" * 101}, {"status": "bogus"}])
def test_bad_params_422(client, params):
    prop(client)
    assert client.get(LS, params=params).status_code == 422


def test_cross_owner_isolation(client, engine):
    p = prop(client)
    lid = lease(client, unit(client, p))
    mine = lease(client, unit(client, p, "B"), tenant_name="Mine")
    with Session(engine) as s:
        row = s.get(Lease, lid)
        row.user_id = "someone-else"
        s.add(row)
        s.commit()
    assert names(client, status="all") == ["Mine"] and hub(client)["total"] == 1
    assert client.get(f"{LS}/summary").json()["data"]["active"] == 1
    assert mine


def test_summary_fields_and_route_order(client, monkeypatch):
    p = prop(client)
    lease(client, unit(client, p, "A"), days=0, monthly_rent=1000, security_deposit=100)  # today
    lease(client, unit(client, p, "B"), days=45, monthly_rent=2000.555, security_deposit=200)
    lease(client, unit(client, p, "C"), days=90, monthly_rent=500)
    lease(client, unit(client, p, "D"), days=200, monthly_rent=100)
    lease(client, unit(client, p, "E"), month_to_month=True, monthly_rent=300, security_deposit=50)
    expired = lease(client, unit(client, p, "F"), days=1, monthly_rent=10)
    ended = lease(client, unit(client, p, "G"), days=5, monthly_rent=7777, security_deposit=999)
    client.post(f"{LS}/{ended}/end", json={"reason": "completed"})
    monkeypatch.setattr(leases_mod, "_today", lambda: TODAY + timedelta(days=2))  # F is now past end_on
    r = client.get(f"{LS}/summary")
    assert r.status_code == 200
    d = r.json()["data"]
    # at TODAY+2: A (end today-2) and F (end today-1) are expired_active; B in 60 (43d); C in 90 (88d)
    assert d == {"active": 6, "month_to_month": 1, "expiring_30": 0, "expiring_60": 1, "expiring_90": 2,
                 "expired_active": 2, "vacant_units": 1,  # G's unit is vacant again after its lease ended
                 
                 "monthly_rent_total": round(1000 + 2000.555 + 500 + 100 + 300 + 10, 2),
                 "deposits_held_total": 350.0}
    assert expired


def test_summary_today_boundary_and_vacant(client):
    p = prop(client)
    lease(client, unit(client, p, "A"), days=0)
    lease(client, unit(client, p, "B"), days=30)
    lease(client, unit(client, p, "C"), days=31)
    vac = unit(client, p, "V1")
    gone = unit(client, p, "V2")
    client.post(f"{U}/{gone}/archive")
    p2 = prop(client, "Old")
    unit(client, p2, "W")
    client.post(f"{P}/{p2}/archive")
    d = client.get(f"{LS}/summary").json()["data"]
    assert (d["expiring_30"], d["expiring_60"], d["expiring_90"], d["expired_active"]) == (2, 3, 3, 0)
    assert d["vacant_units"] == 1 and vac


def test_summary_empty_zeros(client):
    prop(client)
    d = client.get(f"{LS}/summary").json()["data"]
    assert d == {k: 0 for k in d} and len(d) == 9


def _count_queries(client, engine, url):
    n = []
    def hook(conn, cur, stmt, *a):
        n.append(stmt)
    event.listen(engine, "before_cursor_execute", hook)
    try:
        assert client.get(url).status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", hook)
    return len(n)


def test_query_count_bounded(client, engine):
    p = prop(client)
    for i in range(5):
        lid = lease(client, unit(client, p, f"U{i}"), days=i)
        client.patch(f"{LS}/{lid}", json={"monthly_rent": 1234})
    few = _count_queries(client, engine, f"{LS}?status=all")
    for i in range(5, 50):
        lid = lease(client, unit(client, p, f"U{i}"), days=i)
        client.patch(f"{LS}/{lid}", json={"monthly_rent": 1234})
    assert _count_queries(client, engine, f"{LS}?status=all") == few


def test_fresh_install_no_user_row_empty_list(client):
    r = client.get(LS)  # no property created, so no local user row yet
    assert r.status_code == 200
    d = r.json()["data"]
    assert (d["items"], d["total"], d["limit"], d["offset"]) == ([], 0, 50, 0)


def test_fresh_install_no_user_row_summary_zeros(client):
    r = client.get(f"{LS}/summary")
    assert r.status_code == 200
    d = r.json()["data"]
    assert d and all(v == 0 for v in d.values())


def test_expiring_within_422_is_validation_envelope(client):
    r = client.get(LS, params={"expiring_within": 45})
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"
    assert client.get(LS, params={"expiring_within": "30"}).status_code == 200
