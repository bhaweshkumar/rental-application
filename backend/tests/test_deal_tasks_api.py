"""Phase 26 task and inbox API (REQ-2702 to REQ-2719). Dummy data; the clock is patched."""
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import event
from sqlmodel import Session, SQLModel, select

from app.models.db.deal import Deal, DealStatus
from app.models.db.deal_task import DealTask
from app.models.db.user import User
from app.routers.v1 import tasks as tasks_mod

EVAL = "/api/v1/evaluations"
NOW = datetime(2026, 12, 28, 15, 0, 0)
TODAY = date(2026, 12, 28)


@pytest.fixture(autouse=True)
def _clean(engine, monkeypatch):
    def wipe():
        with Session(engine) as s:
            for t in reversed(SQLModel.metadata.sorted_tables):
                s.exec(t.delete())
            s.commit()
    wipe()
    monkeypatch.setattr(tasks_mod, "_now", lambda: NOW)
    monkeypatch.setenv("DEPLOYMENT_MODE", "local")
    monkeypatch.setenv("LOCAL_AUTH_DISABLED", "true")
    from app.config import get_settings
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
    wipe()  # leave no local user behind for tests that assert reads do not create one


@pytest.fixture(name="deal")
def deal_fixture(client):
    n = iter(range(100))
    return lambda: client.post(EVAL, json={"name": f"Deal {next(n)}", "address": "1 Oak St"}).json()["data"]["id"]


def mk(client, deal_id, title="Call agent", due=None):
    body = {"title": title} | ({"due_on": due} if due else {})
    r = client.post(f"/api/v1/deals/{deal_id}/tasks", json=body)
    assert r.status_code == 201, r.text
    return r.json()["data"]


def inbox(client, today="2026-12-28"):
    r = client.get(f"/api/v1/inbox?today={today}")
    assert r.status_code == 200, r.text
    return r.json()["data"]


def test_create_validation_and_404(client, deal):
    d = deal()
    url = f"/api/v1/deals/{d}/tasks"
    t = client.post(url, json={"title": "  Ask  "}).json()["data"]
    assert t["title"] == "Ask" and t["due_on"] is None and t["status"] == "open"
    for bad in ({"title": ""}, {"title": "   "}, {"title": "x" * 201}):
        assert client.post(url, json=bad).status_code == 422
    assert client.post(url, json={"title": "x" * 200}).status_code == 201
    assert client.post("/api/v1/deals/nope/tasks", json={"title": "a"}).status_code == 404


def test_list_order(client, deal):
    d = deal()
    undated = mk(client, d, "undated")
    late = mk(client, d, "late", "2026-12-30")
    early = mk(client, d, "early", "2026-12-20")
    done = mk(client, d, "done", "2026-12-01")
    client.post(f"/api/v1/tasks/{done['id']}/complete")
    items = client.get(f"/api/v1/deals/{d}/tasks").json()["data"]["items"]
    assert [i["id"] for i in items] == [early["id"], late["id"], undated["id"], done["id"]]


def test_patch_set_clear_omit(client, deal):
    t = mk(client, deal(), "a", "2026-12-30")
    url = f"/api/v1/tasks/{t['id']}"
    assert client.patch(url, json={"title": "b"}).json()["data"]["due_on"] == "2026-12-30"
    r = client.patch(url, json={"due_on": None}).json()["data"]
    assert r["due_on"] is None and r["title"] == "b"
    assert client.patch(url, json={"due_on": "2027-01-02", "expected_revision": 9}).json()["data"]["due_on"] == "2027-01-02"
    assert client.patch(url, json={"title": None}).status_code == 422
    assert client.patch(url, json={"title": " "}).status_code == 422
    assert client.patch("/api/v1/tasks/zzz", json={"title": "x"}).status_code == 404


def test_complete_reopen_idempotent(client, deal):
    t = mk(client, deal())
    snooze = {"until": "2026-12-29T00:00:00Z"}
    assert client.post(f"/api/v1/tasks/{t['id']}/snooze", json=snooze).status_code == 200
    c1 = client.post(f"/api/v1/tasks/{t['id']}/complete").json()["data"]
    assert c1["status"] == "done" and c1["completed_at"] == "2026-12-28T15:00:00Z" and c1["snoozed_until"] is None
    monkey = tasks_mod._now
    tasks_mod._now = lambda: NOW + timedelta(hours=1)
    try:
        assert client.post(f"/api/v1/tasks/{t['id']}/complete").json()["data"]["completed_at"] == c1["completed_at"]
    finally:
        tasks_mod._now = monkey
    r1 = client.post(f"/api/v1/tasks/{t['id']}/reopen").json()["data"]
    assert r1["status"] == "open" and r1["completed_at"] is None
    assert client.post(f"/api/v1/tasks/{t['id']}/reopen").status_code == 200


def test_snooze_rules_and_utc(client, deal, engine):
    t = mk(client, deal())
    url = f"/api/v1/tasks/{t['id']}/snooze"
    assert client.post(url, json={"until": "2026-12-28T14:59:59Z"}).status_code == 422
    assert client.post(url, json={"until": "2026-12-28T15:00:00Z"}).status_code == 422  # equal to now
    assert client.post(url, json={"until": "2026-12-29T10:00:00"}).status_code == 422  # no zone
    r = client.post(url, json={"until": "2026-12-29T10:00:00-05:00"}).json()["data"]
    assert r["snoozed_until"] == "2026-12-29T15:00:00Z"
    with Session(engine) as s:
        assert s.exec(select(DealTask)).one().snoozed_until == datetime(2026, 12, 29, 15, 0, 0)
    assert client.delete(url).json()["data"]["snoozed_until"] is None
    client.post(f"/api/v1/tasks/{t['id']}/complete")
    assert client.post(url, json={"until": "2026-12-30T00:00:00Z"}).status_code == 409


def test_delete_task(client, deal):
    t = mk(client, deal())
    assert client.delete(f"/api/v1/tasks/{t['id']}").status_code == 200
    assert client.delete(f"/api/v1/tasks/{t['id']}").status_code == 404


def test_inbox_requires_today(client):
    assert client.get("/api/v1/inbox").status_code == 422
    assert client.get("/api/v1/inbox?today=12-28-2026").status_code == 422


def test_inbox_boundaries_and_groups(client, deal):
    d = deal()
    ids = {k: mk(client, d, k, (TODAY + timedelta(days=o)).isoformat())["id"] for k, o in
           {"m1": -1, "t0": 0, "p1": 1, "p14": 14, "p15": 15}.items()}
    mk(client, d, "undated")
    g = inbox(client)
    ids_of = lambda k: [i["id"] for i in g[k]]  # noqa: E731
    assert ids_of("overdue") == [ids["m1"]] and ids_of("due_today") == [ids["t0"]]
    assert ids_of("upcoming") == [ids["p1"], ids["p14"]]
    assert g["snoozed"] == [] and g["leads"] == {"unread": 0}
    row = g["overdue"][0]
    assert set(row) == {"id", "title", "due_on", "deal_id", "deal_label", "snoozed_until"}
    assert row["deal_label"].startswith("Deal ") and row["deal_id"] == d


def test_inbox_snooze_and_expiry(client, deal, monkeypatch):
    d = deal()
    t = mk(client, d, "x", "2026-12-27")
    client.post(f"/api/v1/tasks/{t['id']}/snooze", json={"until": "2026-12-29T00:00:00Z"})
    g = inbox(client)
    assert [i["id"] for i in g["snoozed"]] == [t["id"]] and g["overdue"] == []
    monkeypatch.setattr(tasks_mod, "_now", lambda: datetime(2026, 12, 29, 0, 0, 0))  # exactly at expiry
    g = inbox(client)
    assert g["snoozed"] == [] and [i["id"] for i in g["overdue"]] == [t["id"]]


def test_inbox_excludes_done_archived_deleted_and_roundtrip(client, deal, engine):
    a, b, c = deal(), deal(), deal()
    ta = mk(client, a, "a", "2026-12-28")
    tb = mk(client, b, "b", "2026-12-28")
    mk(client, c, "c", "2026-12-28")
    done = mk(client, a, "done", "2026-12-28")
    client.post(f"/api/v1/tasks/{done['id']}/complete")
    with Session(engine) as s:
        before = [t.model_dump() for t in s.exec(select(DealTask).order_by(DealTask.id))]
    client.post(f"{EVAL}/{b}/archive")
    assert {i["title"] for i in inbox(client)["due_today"]} == {"a", "c"}
    # archived deal: tasks stay listable and creatable (REQ-2711), absent from inbox
    assert client.get(f"/api/v1/deals/{b}/tasks").status_code == 200
    late = mk(client, b, "late", "2026-12-28")
    assert "late" not in {i["title"] for i in inbox(client)["due_today"]}
    client.post(f"{EVAL}/{b}/unarchive")
    assert {i["title"] for i in inbox(client)["due_today"]} == {"a", "b", "c", "late"}
    with Session(engine) as s:
        after = {t.id: t.model_dump() for t in s.exec(select(DealTask))}
    assert all(after[x["id"]] == x for x in before) and tb["id"] in after and ta["id"] in after
    assert late["id"] in after


def test_soft_deleted_deal_404s_and_rows_untouched(client, deal, engine):
    d = deal()
    t = mk(client, d, "keep", "2026-12-28")
    with Session(engine) as s:
        before = s.get(DealTask, t["id"]).model_dump()
        s.get(Deal, d).status = DealStatus.deleted
        s.commit()
    assert inbox(client)["due_today"] == []
    tid = t["id"]
    calls = [
        client.post(f"/api/v1/deals/{d}/tasks", json={"title": "n"}), client.get(f"/api/v1/deals/{d}/tasks"),
        client.patch(f"/api/v1/tasks/{tid}", json={"title": "n"}), client.post(f"/api/v1/tasks/{tid}/complete"),
        client.post(f"/api/v1/tasks/{tid}/reopen"), client.post(f"/api/v1/tasks/{tid}/snooze", json={"until": "2027-01-01T00:00:00Z"}),
        client.delete(f"/api/v1/tasks/{tid}/snooze"), client.delete(f"/api/v1/tasks/{tid}"),
    ]
    assert [r.status_code for r in calls] == [404] * 8
    with Session(engine) as s:
        assert s.get(DealTask, tid).model_dump() == before


def test_other_owner_is_404(client, deal, engine):
    d = deal()
    t = mk(client, d)
    with Session(engine) as s:
        other = User(email="other-task@example.test", display_name="O")
        s.add(other)
        s.commit()
        s.get(Deal, d).user_id = other.id
        s.commit()
    assert client.get(f"/api/v1/deals/{d}/tasks").status_code == 404
    assert client.post(f"/api/v1/tasks/{t['id']}/complete").status_code == 404
    assert inbox(client)["due_today"] == []


def test_inbox_query_count_is_flat(client, deal, engine):
    d = deal()
    counts = []
    for n in (1, 1000):
        with Session(engine) as s:
            owner = s.get(Deal, d).user_id
            s.add_all(DealTask(deal_id=d, user_id=owner, title=f"t{i}", due_on=TODAY, created_at=NOW) for i in range(n))
            s.commit()
        seen = []
        hook = lambda *a: seen.append(1)  # noqa: E731
        event.listen(engine, "before_cursor_execute", hook)
        try:
            inbox(client)
        finally:
            event.remove(engine, "before_cursor_execute", hook)
        counts.append(len(seen))
    assert counts[0] == counts[1]
