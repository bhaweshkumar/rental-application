"""Lead notifications (Phase 5e, REQ-541 to REQ-548). Dummy data only; the key dir is a tmp_path."""
import pytest
from sqlmodel import Session, select

from app.config import get_settings
from app.models.db.deal import Deal
from app.models.db.user import User

OWN = "/api/v1/webhooks/lead-intake"
HOOK = "/api/v1/webhooks/leads"
EVAL = "/api/v1/evaluations"
NOTE = f"{EVAL}/lead-notifications"


@pytest.fixture(autouse=True)
def _empty_db(engine):
    """The session engine is shared; counts here need a clean slate (tmp in-memory DB, never the real file)."""
    from sqlmodel import SQLModel
    with Session(engine) as s:
        for t in reversed(SQLModel.metadata.sorted_tables):
            s.exec(t.delete())
        s.commit()


@pytest.fixture(name="cfg")
def cfg_fixture(tmp_path, monkeypatch):
    monkeypatch.setenv("DEPLOYMENT_MODE", "local")
    monkeypatch.setenv("LOCAL_AUTH_DISABLED", "true")
    monkeypatch.setenv("PROVIDER_CONFIG_DIR", str(tmp_path / "prov"))
    get_settings.cache_clear()
    yield tmp_path / "prov"
    get_settings.cache_clear()


@pytest.fixture(name="lead")
def lead_fixture(client, cfg):
    secret = client.post(f"{OWN}/secret").json()["data"]["secret"]
    n = iter(range(1000, 2000))

    def make():
        r = client.post(HOOK, json={"address": f"{next(n)} Seen Rd, Town, ZZ 00000", "contact_name": "Zed Seller"},
                        headers={"X-Webhook-Secret": secret})
        assert r.status_code in (200, 201), r.text
        return r.json()["id"]
    return make


def _unread(client):
    return client.get(NOTE).json()["data"]["unread"]


def _row(client, eid):
    return next(i for i in client.get(EVAL).json()["data"]["items"] if i["id"] == eid)


def test_count_zero_without_leads_and_route_order(client, cfg):
    r = client.get(NOTE)
    assert r.status_code == 200 and r.json()["data"] == {"unread": 0}
    plain = client.post(EVAL, json={"name": "Plain", "address": "1 Plain St"}).json()["data"]["id"]
    assert _unread(client) == 0
    assert client.post(f"{EVAL}/{plain}/lead/seen").status_code == 404


def test_count_mixed_archived_and_other_owner(client, lead, engine):
    a, b, c, d = lead(), lead(), lead(), lead()
    assert _unread(client) == 4
    assert client.post(f"{EVAL}/{a}/lead/seen").status_code == 200
    client.post(f"{EVAL}/{b}/archive")
    with Session(engine) as s:
        other = User(email="other-owner@example.test", display_name="Other")
        s.add(other)
        s.commit()
        deal = s.exec(select(Deal).where(Deal.id == d)).one()
        deal.user_id = other.id
        s.add(deal)
        s.commit()
    assert _unread(client) == 1  # only c
    arch = client.get(f"{EVAL}?archived=true").json()["data"]
    assert [i["lead_unread"] for i in arch["items"]] == [False] and arch["counts"]["unread_leads"] == 0
    assert "Zed" not in client.get(NOTE).text


def test_seen_one_idempotent_and_untouched_state(client, lead):
    eid = lead()
    before = client.get(f"{EVAL}/{eid}").json()["data"]
    row_before = _row(client, eid)
    assert row_before["lead_unread"] is True
    r = client.post(f"{EVAL}/{eid}/lead/seen")
    assert r.status_code == 200
    first = r.json()["data"]["seen_at"]
    assert first.endswith("Z")
    assert client.post(f"{EVAL}/{eid}/lead/seen").json()["data"]["seen_at"] == first
    after = client.get(f"{EVAL}/{eid}").json()["data"]
    assert after["revision"] == before["revision"] and after["status"] == before["status"]
    assert after["inputs"]["lead"]["seen_at"] == first
    row = _row(client, eid)
    assert row["lead_unread"] is False and row["updated_at"] == row_before["updated_at"]
    assert client.get(f"{EVAL}/{eid}/history").json()["data"] == client.get(f"{EVAL}/{eid}/history").json()["data"]
    assert client.get(f"{EVAL}/{eid}/activity").json()["data"]["items"] == []


def test_seen_keeps_list_order(client, lead):
    first, second = lead(), lead()  # second is newest, listed first
    order = [i["id"] for i in client.get(EVAL).json()["data"]["items"]]
    assert order == [second, first]
    client.post(f"{EVAL}/{first}/lead/seen")
    assert [i["id"] for i in client.get(EVAL).json()["data"]["items"]] == order


def test_seen_errors(client, lead):
    plain = client.post(EVAL, json={"name": "Plain", "address": "2 Plain St"}).json()["data"]["id"]
    r = client.post(f"{EVAL}/{plain}/lead/seen")
    assert r.status_code == 404 and r.json()["error"]["detail"][0]["code"] == "NOT_A_LEAD"
    eid = lead()
    client.post(f"{EVAL}/{eid}/archive")
    r = client.post(f"{EVAL}/{eid}/lead/seen")
    assert r.status_code == 409 and r.json()["error"]["detail"][0]["code"] == "EVALUATION_ARCHIVED"
    assert client.post(f"{EVAL}/does-not-exist/lead/seen").status_code == 404


def test_seen_all_idempotent_and_counts(client, lead):
    a, b = lead(), lead()
    client.post(f"{EVAL}/{a}/lead/seen")
    d = client.get(EVAL).json()["data"]
    assert d["counts"]["unread_leads"] == 1
    r = client.post(f"{NOTE}/seen-all")
    assert r.status_code == 200 and r.json()["data"] == {"marked": 1, "failed": 0}
    assert client.post(f"{NOTE}/seen-all").json()["data"] == {"marked": 0, "failed": 0}
    assert _unread(client) == 0 and client.get(EVAL).json()["data"]["counts"]["unread_leads"] == 0
    assert _row(client, b)["lead_unread"] is False


def test_list_non_lead_row_not_unread(client, cfg):
    client.post(EVAL, json={"name": "Plain", "address": "3 Plain St"})
    d = client.get(EVAL).json()["data"]
    assert d["items"][0]["lead_unread"] is False and d["counts"]["unread_leads"] == 0


def test_seen_all_partial_failure(client, lead, monkeypatch):
    from app.repositories.deal_repo import deal_repo
    a, b = lead(), lead()
    real = deal_repo.set_lead_seen

    def flaky(db, *, deal_id, user_id):
        if deal_id == a:
            raise RuntimeError("boom")
        return real(db, deal_id=deal_id, user_id=user_id)

    monkeypatch.setattr(deal_repo, "set_lead_seen", flaky)
    assert client.post(f"{NOTE}/seen-all").json()["data"] == {"marked": 1, "failed": 1}
    assert _row(client, a)["lead_unread"] is True and _row(client, b)["lead_unread"] is False


def test_seen_retries_lost_race(client, lead, monkeypatch):
    """First guarded UPDATE matches no row (a concurrent edit moved revision): re-read, retry, then succeed."""
    from app.repositories import deal_repo as mod
    eid = lead()
    real_update, calls = mod.update, []

    def racing(table):
        calls.append(1)
        stmt = real_update(table)
        return stmt.where(table.id == "lost-race") if len(calls) == 1 else stmt

    monkeypatch.setattr(mod, "update", racing)
    assert client.post(f"{EVAL}/{eid}/lead/seen").status_code == 200
    assert len(calls) == 2 and _row(client, eid)["lead_unread"] is False


def test_requires_local_credential_and_origin(client, lead, monkeypatch):
    eid = lead()
    r = client.post(f"{EVAL}/{eid}/lead/seen", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    assert client.post(f"{NOTE}/seen-all", headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.get(NOTE, headers={"Origin": "https://evil.example"}).status_code == 403
    monkeypatch.setenv("LOCAL_AUTH_DISABLED", "false")
    get_settings.cache_clear()
    assert client.get(NOTE).status_code == 401
    assert client.post(f"{NOTE}/seen-all").status_code == 401
    assert client.post(f"{EVAL}/{eid}/lead/seen").status_code == 401


def test_stale_edit_keeps_seen_at(client, lead, db):
    """An edit that read before the seen stamp (same revision) must not drop seen_at."""
    import copy
    from app.repositories.deal_repo import deal_repo
    eid = lead()
    deal = db.get(Deal, eid)
    stale, rev = copy.deepcopy(deal.deal_data), deal.revision
    assert client.post(f"{EVAL}/{eid}/lead/seen").status_code == 200
    stale["property_details"]["address"] = "9 Edited Way"
    deal_repo.update_assessment_with_revision(db, deal_id=eid, user_id=deal.user_id, expected_revision=rev, updates={"deal_data": stale})
    d = client.get(f"{EVAL}/{eid}").json()["data"]
    assert d["inputs"]["lead"]["seen_at"] and _row(client, eid)["lead_unread"] is False


def test_seen_conflict_is_409_not_500(client, lead, monkeypatch):
    from app.repositories.deal_repo import deal_repo

    def boom(*a, **k):
        raise RuntimeError("lost")
    monkeypatch.setattr(deal_repo, "set_lead_seen", boom)
    r = client.post(f"{EVAL}/{lead()}/lead/seen")
    assert r.status_code == 409 and r.json()["error"]["detail"][0]["code"] == "SEEN_CONFLICT"


def test_seen_all_runtime_error_counts_failed(client, lead, monkeypatch):
    from app.repositories.deal_repo import deal_repo
    lead()
    monkeypatch.setattr(deal_repo, "set_lead_seen", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
    assert client.post(f"{NOTE}/seen-all").json()["data"] == {"marked": 0, "failed": 1}
    assert _unread(client) == 1


def test_seen_on_row_soft_deleted_mid_race_is_404_and_untouched(client, lead, engine, monkeypatch):
    """Row is soft-deleted after the route's load but before the guarded UPDATE: no resurrect, no edit, 404."""
    from app.models.db.deal import DealStatus
    from app.repositories import deal_repo as mod
    eid = lead()
    real_update, calls, keep = mod.update, [], []

    def racing(table):
        calls.append(1)
        if len(calls) == 1:
            # StaticPool shares one connection, so write through its raw cursor: no commit/rollback
            # that would invalidate the repo's savepoint; the repo's own commit persists it.
            raw = engine.raw_connection()  # keep referenced: releasing it to the pool would roll back
            keep.append(raw)
            raw.driver_connection.execute(
                f"UPDATE {Deal.__tablename__} SET status = ? WHERE id = ?", (DealStatus.deleted.value, eid))
        return real_update(table)

    monkeypatch.setattr(mod, "update", racing)
    r = client.post(f"{EVAL}/{eid}/lead/seen")
    assert r.status_code == 404 and r.json()["error"]["message"] == "Evaluation not found"
    with Session(engine) as s:
        deal = s.get(Deal, eid)
        assert deal.status == DealStatus.deleted
        assert "seen_at" not in deal.deal_data["other_details"]["lead"]
