"""Archive/unarchive evaluations (FR-05): never delete, keep history and metrics."""
import uuid

from tests.test_evaluation_decisions_api import URL, _create, _decide, _filled, _put, _save, h_fixture  # noqa: F401


def _archive(client, h, eid, verb="archive"):
    return client.post(f"{URL}/{eid}/{verb}", headers=h)


def _history(client, h, eid):
    return client.get(f"{URL}/{eid}/history", headers=h).json()["data"]


def test_archive_keeps_snapshots_and_history(client, h):
    eid, rev = _filled(client, h)
    assert _save(client, h, eid, rev).status_code == 200
    assert _decide(client, h, eid, rev, "investigate_further").status_code == 200
    before = _history(client, h, eid)
    r = _archive(client, h, eid)
    assert r.status_code == 200 and r.json()["data"]["archived"] is True
    assert _history(client, h, eid) == before
    assert client.get(f"{URL}/{eid}", headers=h).json()["data"]["revision"] == rev


def test_archive_idempotent_and_unarchive_restores_editing(client, h):
    eid, rev = _filled(client, h)
    assert _archive(client, h, eid).status_code == 200
    assert _archive(client, h, eid).status_code == 200
    assert _put(client, h, eid, rev, {"purchase_price": 1}).status_code == 409
    for _ in range(2):
        r = _archive(client, h, eid, "unarchive")
        assert r.status_code == 200 and r.json()["data"]["archived"] is False
    assert _put(client, h, eid, rev, {"purchase_price": 210000}).status_code == 200


def test_archived_hidden_from_default_list(client, h):
    eid, _ = _filled(client, h)
    _archive(client, h, eid)
    d = client.get(URL, headers=h).json()["data"]
    assert d["items"] == [] and d["counts"]["total"] == 0
    d = client.get(f"{URL}?archived=false", headers=h).json()["data"]
    assert d["items"] == []
    d = client.get(f"{URL}?archived=true", headers=h).json()["data"]
    assert [i["id"] for i in d["items"]] == [eid]
    assert d["items"][0]["archived"] is True and d["counts"]["total"] == 1


def test_archived_counts_in_local_metrics(client, h):
    eid, rev = _filled(client, h)
    assert _decide(client, h, eid, rev, "investigate_further").status_code == 200
    before = client.get("/api/v1/deals/metrics/local", headers=h).json()["data"]
    _archive(client, h, eid)
    after = client.get("/api/v1/deals/metrics/local", headers=h).json()["data"]
    assert before and after == before


def test_archived_rejects_edits_and_decisions(client, h):
    eid, rev = _filled(client, h)
    _archive(client, h, eid)
    assert _put(client, h, eid, rev, {"purchase_price": 1}).status_code == 409
    assert _save(client, h, eid, rev).status_code == 409
    assert _decide(client, h, eid, rev, "investigate_further").status_code == 409


def test_archive_unknown_is_404(client, h):
    assert _archive(client, h, str(uuid.uuid4())).status_code == 404
    assert _archive(client, h, str(uuid.uuid4()), "unarchive").status_code == 404
