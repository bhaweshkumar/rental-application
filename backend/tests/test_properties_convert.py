"""REQ-3103, D3, D4, D12, D13: convert a closed deal to a property."""
import uuid

import pytest
from sqlmodel import Session, SQLModel

from app.models.db.deal import Deal
from app.repositories.property_repo import property_repo as repo

EVAL = "/api/v1/evaluations"
UNITS = [{"label": "1BR", "count": 2, "monthly_rent": 1100}, {"label": "", "count": 1, "monthly_rent": 900}]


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


def close(client, deal_id):
    r = client.patch(f"{EVAL}/{deal_id}/status", json={"status": "closed", "operation_id": str(uuid.uuid4())})
    assert r.status_code == 200, r.text


def deal(client, *, strategy=None, units=None, sq_ft=None, closed=True, name="Oak", address="1 Oak St"):
    body = {"name": name, "address": address} | ({"strategy": strategy} if strategy else {})
    d = client.post(EVAL, json=body).json()["data"]
    inputs = {}
    if units is not None:
        inputs["multifamily"] = {"units": units}
    if sq_ft is not None:
        inputs["property"] = {"sq_ft": sq_ft}
    if inputs:
        r = client.put(f"{EVAL}/{d['id']}", json={"expected_revision": d["revision"], "inputs": inputs})
        assert r.status_code == 200, r.text
    if closed:
        close(client, d["id"])
    return d["id"]


def convert(client, deal_id):
    return client.post(f"{EVAL}/{deal_id}/convert-to-property")


def test_convert_single_family_creates_one_unit(client):
    r = convert(client, deal(client, sq_ft=1450))
    assert r.status_code == 201, r.text
    p = r.json()["data"]
    assert p["name"] == "Oak" and p["address"] == "1 Oak St" and p["deal_id"]
    assert [(u["label"], u["sq_ft"], u["beds"], u["status"]) for u in p["units"]] == [("Unit 1", 1450, None, "vacant")]


def test_single_family_without_saved_sqft_leaves_it_empty(client):
    p = convert(client, deal(client)).json()["data"]
    assert p["units"][0]["sq_ft"] is None  # the default 1000 is not a confirmed value


def test_convert_multifamily_expands_counts_and_copies_rent(client):
    p = convert(client, deal(client, strategy="multifamily", units=UNITS)).json()["data"]
    assert [(u["label"], u["target_rent"]) for u in p["units"]] == [("1BR 1", 1100.0), ("1BR 2", 1100.0), ("Unit 1", 900.0)]
    assert all(u["beds"] is None and u["sq_ft"] is None for u in p["units"])


def test_convert_unlabeled_row_uses_unit_fallback_numbering(client):
    p = convert(client, deal(client, strategy="multifamily", units=[{"count": 2, "monthly_rent": 800}])).json()["data"]
    assert [u["label"] for u in p["units"]] == ["Unit 1", "Unit 2"]


def test_duplicate_row_labels_stay_unique(client):
    units = [{"label": "2BR", "count": 1, "monthly_rent": 1}, {"label": "2br", "count": 1, "monthly_rent": 1}]
    p = convert(client, deal(client, strategy="multifamily", units=units)).json()["data"]
    labels = [u["label"].lower() for u in p["units"]]
    assert len(set(labels)) == 2


def test_convert_twice_409_with_existing_property_id(client):
    d = deal(client)
    first = convert(client, d).json()["data"]["id"]
    r = convert(client, d)
    assert r.status_code == 409
    err = r.json()["error"]
    assert err["code"] == "ALREADY_CONVERTED" and err["detail"][0]["property_id"] == first
    assert client.get("/api/v1/properties").json()["data"]["total"] == 1


def test_convert_non_closed_deal_409(client):
    r = convert(client, deal(client, closed=False))
    assert r.status_code == 409 and r.json()["error"]["code"] == "DEAL_NOT_CLOSED"
    assert client.get("/api/v1/properties").json()["data"]["total"] == 0


def test_convert_deleted_or_unknown_deal_404(client, engine):
    d = deal(client)
    with Session(engine) as s:  # soft delete has no HTTP route yet; the sentinel status is what the repository filters on
        row = s.get(Deal, d)
        row.status = "deleted"
        s.add(row)
        s.commit()
    assert convert(client, d).status_code == 404
    assert convert(client, "nope").status_code == 404


def test_convert_foreign_deal_404(client, engine):
    d = deal(client)
    with Session(engine) as s:
        row = s.get(Deal, d)
        row.user_id = "someone-else"
        s.add(row)
        s.commit()
    assert convert(client, d).status_code == 404


def test_convert_over_500_units_422_and_nothing_created(client):
    units = [{"label": f"T{i}", "count": 200, "monthly_rent": 1} for i in range(3)]  # 600 units
    r = convert(client, deal(client, strategy="multifamily", units=units))
    assert r.status_code == 422 and r.json()["error"]["code"] == "TOO_MANY_UNITS"
    assert client.get("/api/v1/properties").json()["data"]["total"] == 0


def test_convert_leaves_deal_unchanged(client, engine):
    d = deal(client, strategy="multifamily", units=UNITS)
    with Session(engine) as s:
        before = s.get(Deal, d)
        snap = (before.revision, before.status, before.deal_data, before.updated_at)
    convert(client, d)
    with Session(engine) as s:
        after = s.get(Deal, d)
        assert (after.revision, after.status, after.deal_data, after.updated_at) == snap


def test_conversion_is_atomic_when_unit_insert_fails(client, engine, monkeypatch):
    d = deal(client, strategy="multifamily", units=UNITS)
    calls = {"n": 0}
    real = repo.create_unit

    def boom(*a, **k):
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("disk")
        return real(*a, **k)

    monkeypatch.setattr(repo, "create_unit", boom)
    with pytest.raises(RuntimeError):
        convert(client, d)
    monkeypatch.setattr(repo, "create_unit", real)
    assert client.get("/api/v1/properties").json()["data"]["total"] == 0
    assert convert(client, d).status_code == 201  # retry works: no half-created property blocks it
