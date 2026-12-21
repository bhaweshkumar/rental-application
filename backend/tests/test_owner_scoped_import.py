"""Legacy identities belong to an authenticated owner, never a global ID."""
import copy
import json
import uuid
from datetime import datetime

import pytest
from sqlalchemy import text
from sqlmodel import Session, select

from app.models.db import ActivityEvent, Deal, User


def _owner(client):
    response = client.post("/api/v1/auth/register", json={
        "email": f"{uuid.uuid4()}@example.com",
        "display_name": "Importer", "password": "securepassword",
    })
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}


def _selection():
    return {
        "legacy_id": str(uuid.uuid4()),
        "record": {
            "status": "Closed",
            "property_details": {"address": "Shared source street"},
            "acquisition_details": {"purchase_price": 0},
            "other_details": {"unknown": {"retain": None}},
        },
        "events": [{
            "id": str(uuid.uuid4()), "event_type": "status_changed",
            "old_status": "Analysis", "new_status": "Closed",
            "created_at": "2026-12-19T13:00:00+02:00",
        }],
    }


def _import(client, headers, selected):
    response = client.post(
        "/api/v1/deals/import", headers=headers, json={"records": [selected]},
    )
    assert response.status_code == 200
    return response.json()["data"]["results"][0]


def test_two_owners_import_and_replay_same_deal_and_event_independently(client, tmp_path):
    first_owner, second_owner = _owner(client), _owner(client)
    selected = _selection()
    selected["record"]["id"] = selected["legacy_id"]
    source = tmp_path / "source.json"
    original_bytes = json.dumps([selected], indent=3).encode()
    source.write_bytes(original_bytes)
    original = copy.deepcopy(selected)
    first = _import(client, first_owner, selected)
    second = _import(client, second_owner, selected)
    assert first["outcome"] == second["outcome"] == "imported"
    assert first["deal_id"] != second["deal_id"]
    assert first["event_mappings"][0]["activity_event_id"] != (
        second["event_mappings"][0]["activity_event_id"]
    )
    for headers, mapping, foreign in (
        (first_owner, first, second), (second_owner, second, first),
    ):
        assert mapping["source"] == {
            "kind": "legacy_json", "legacy_id": selected["legacy_id"],
        }
        assert mapping["event_mappings"][0]["legacy_event_id"] == selected["events"][0]["id"]
        replay = _import(client, headers, selected)
        assert replay == {**mapping, "outcome": "duplicate"}
        deals = client.get("/api/v1/deals", headers=headers).json()["data"]
        assert len(deals) == 1
        assert deals[0]["id"] == mapping["deal_id"]
        assert deals[0]["source"] == mapping["source"]
        assert deals[0]["deal_data"] == original["record"]
        assert client.get(
            f"/api/v1/deals/{foreign['deal_id']}", headers=headers,
        ).status_code == 404
        activity = client.get("/api/v1/activity", headers=headers).json()["data"]["items"]
        assert len(activity) == 1
        assert activity[0]["deal_id"] == mapping["deal_id"]
        assert activity[0]["legacy_event_id"] == selected["events"][0]["id"]
        assert datetime.fromisoformat(activity[0]["created_at"]) == datetime.fromisoformat(
            selected["events"][0]["created_at"]
        )
        changed = copy.deepcopy(selected)
        changed["record"]["property_details"]["address"] = "Conflict"
        conflict = _import(client, headers, changed)
        assert conflict["outcome"] == "conflicting"
        assert "deal_id" not in conflict or conflict["deal_id"] is None
    assert selected == original
    assert source.read_bytes() == original_bytes


def test_reimport_uses_original_source_not_edited_backend_and_replays_recorded_events(client):
    headers = _owner(client)
    selected = _selection()
    selected["record"]["id"] = selected["legacy_id"]
    first = _import(client, headers, selected)
    assert first["outcome"] == "imported"
    deal_id = first["deal_id"]
    # Backend edits must not be overwritten, or cause an unchanged source to
    # be mistaken for a different import.
    updated = client.put(
        f"/api/v1/deals/{deal_id}", headers=headers,
        json={"expected_revision": 1, "deal_data": {"edited": True}},
    )
    assert updated.status_code == 200
    replay = _import(client, headers, selected)
    assert replay["outcome"] == "duplicate"
    assert replay["deal_id"] == deal_id
    assert client.get(
        f"/api/v1/deals/{deal_id}", headers=headers,
    ).json()["data"]["deal_data"] == {"edited": True}
    changed = copy.deepcopy(selected)
    changed["events"][0]["created_at"] = "2026-12-20T13:00:00+02:00"
    assert _import(client, headers, changed)["outcome"] == "conflicting"
    assert len(client.get(
        "/api/v1/activity", headers=headers,
    ).json()["data"]["items"]) == 1


def test_unmapped_old_rows_are_not_adopted_even_when_source_content_matches(client, db):
    headers = _owner(client)
    user_id = client.get("/api/v1/auth/me", headers=headers).json()["data"]["id"]
    selected = _selection()
    selected["record"]["id"] = selected["legacy_id"]
    old = Deal(
        id=selected["legacy_id"], user_id=user_id, deal_data=selected["record"],
    )
    db.add(old)
    db.commit()
    result = _import(client, headers, selected)
    assert result["outcome"] == "conflicting"
    db.refresh(old)
    assert old.deal_data == selected["record"]
    assert client.get(
        f"/api/v1/deals/{old.id}", headers=headers,
    ).json()["data"].get("source", {}).get("kind") != "legacy_json"
    assert client.get(
        "/api/v1/activity", headers=headers,
    ).json()["data"]["items"] == []


def test_same_owner_cannot_reuse_event_for_another_deal(client):
    headers = _owner(client)
    selected = _selection()
    selected["record"]["id"] = selected["legacy_id"]
    first = _import(client, headers, selected)
    assert first["outcome"] == "imported"
    second = copy.deepcopy(selected)
    second["legacy_id"] = second["record"]["id"] = str(uuid.uuid4())
    assert _import(client, headers, second)["outcome"] == "conflicting"
    assert len(client.get("/api/v1/deals", headers=headers).json()["data"]) == 1


def test_embedded_recorded_events_preserve_source_ids_per_owner_without_fabrication(client):
    headers = [_owner(client), _owner(client)]
    selected = _selection()
    selected["record"]["id"] = selected["legacy_id"]
    events = selected.pop("events")
    selected["record"]["other_details"]["_rental_activity"] = {
        "version": 1, "events": events,
    }
    for owner in headers:
        result = _import(client, owner, selected)
        assert result["outcome"] == "imported"
        assert _import(client, owner, selected)["outcome"] == "duplicate"
        timeline = client.get(
            "/api/v1/activity", headers=owner,
        ).json()["data"]["items"]
        assert len(timeline) == 1
        assert timeline[0]["legacy_event_id"] == events[0]["id"]
        assert timeline[0]["old_status"] == "Analysis"
        no_history = _selection()
        no_history["record"]["id"] = no_history["legacy_id"]
        no_history["events"] = []
        assert _import(client, owner, no_history)["outcome"] == "imported"
        assert len(client.get(
            "/api/v1/activity", headers=owner,
        ).json()["data"]["items"]) == 1


def test_ambiguous_prior_event_is_preserved_and_not_adopted(client, db):
    owner = _owner(client)
    user_id = client.get("/api/v1/auth/me", headers=owner).json()["data"]["id"]
    selected = _selection()
    selected["record"]["id"] = selected["legacy_id"]
    prior = Deal(user_id=user_id, deal_data={"not_an_import": True})
    db.add(prior)
    db.flush()
    event = ActivityEvent(
        id=selected["events"][0]["id"], deal_id=prior.id,
        source_record_id=selected["events"][0]["id"],
        event_type="status_changed", old_status="Analysis", new_status="Closed",
    )
    db.add(event)
    db.commit()
    result = _import(client, owner, selected)
    assert result["outcome"] == "conflicting"
    assert "reconciliation" in result["reason"]
    assert len(client.get("/api/v1/deals", headers=owner).json()["data"]) == 1
    timeline = client.get("/api/v1/activity", headers=owner).json()["data"]["items"]
    assert len(timeline) == 1 and timeline[0]["id"] == event.id
    assert "legacy_event_id" not in timeline[0]
    # Another owner is independent of that ambiguous old event/deal.
    other_owner = _owner(client)
    assert _import(client, other_owner, selected)["outcome"] == "imported"


def test_mapping_failure_rolls_back_deal_events_and_provenance(client, monkeypatch):
    from sqlalchemy.exc import IntegrityError
    from app.models.db.legacy_import import LegacyEventImport
    headers = _owner(client)
    selected = _selection()
    selected["record"]["id"] = selected["legacy_id"]
    real_flush = Session.flush
    failed = False

    def fail_event_mapping(session, *args, **kwargs):
        nonlocal failed
        if not failed and any(isinstance(item, LegacyEventImport) for item in session.new):
            failed = True
            raise IntegrityError("injected mapping insert failure", {}, Exception())
        return real_flush(session, *args, **kwargs)

    monkeypatch.setattr(Session, "flush", fail_event_mapping)
    result = _import(client, headers, selected)
    assert result["outcome"] == "conflicting"
    assert failed
    assert client.get("/api/v1/deals", headers=headers).json()["data"] == []
    assert client.get("/api/v1/activity", headers=headers).json()["data"]["items"] == []
    # Neither a partial mapping nor the failed deal survives; a retry succeeds.
    assert _import(client, headers, selected)["outcome"] == "imported"


def test_import_database_enforces_owner_legacy_uniqueness(engine, db):
    # The API's checks are not a replacement for database uniqueness.
    from sqlalchemy import inspect
    inspector = inspect(engine)
    for table, columns in (
        ("legacy_deal_imports", {"user_id", "legacy_id"}),
        ("legacy_event_imports", {"user_id", "legacy_event_id"}),
    ):
        assert table in inspector.get_table_names()
        constraints = inspector.get_unique_constraints(table)
        primary = inspector.get_pk_constraint(table)
        assert any(
            set(item["column_names"]) == columns for item in constraints
        ) or set(primary["constrained_columns"]) == columns
    from sqlalchemy.exc import IntegrityError
    from app.models.db.legacy_import import LegacyDealImport, LegacyEventImport
    owner = User(email=f"{uuid.uuid4()}@example.com", display_name="Owner")
    db.add(owner)
    db.flush()
    deals = [Deal(user_id=owner.id, deal_data={}) for _ in range(2)]
    db.add_all(deals)
    db.flush()
    db.add(LegacyDealImport(
        user_id=owner.id, legacy_id="same-source", deal_id=deals[0].id,
        source_record={},
    ))
    db.flush()
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(LegacyDealImport(
                user_id=owner.id, legacy_id="same-source", deal_id=deals[1].id,
                source_record={},
            ))
            db.flush()
    events = [ActivityEvent(
        deal_id=deals[0].id, event_type="status_changed",
        source_record_id=str(uuid.uuid4()),
    ) for _ in range(2)]
    db.add_all(events)
    db.flush()
    db.add(LegacyEventImport(
        user_id=owner.id, legacy_id="same-source", legacy_event_id="same-event",
        activity_event_id=events[0].id,
    ))
    db.flush()
    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(LegacyEventImport(
                user_id=owner.id, legacy_id="same-source", legacy_event_id="same-event",
                activity_event_id=events[1].id,
            ))
            db.flush()


@pytest.mark.parametrize("changed", [False, True])
def test_concurrent_same_owner_imports_do_not_duplicate_or_overwrite(tmp_path, changed):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from sqlmodel import SQLModel, create_engine
    from app.routers.v1.deals import _import_one_legacy_record

    engine = create_engine(
        f"sqlite:///{tmp_path / 'race.db'}",
        connect_args={"check_same_thread": False, "timeout": 10},
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as db:
        owner = User(email="race@example.com", display_name="Owner")
        db.add(owner)
        db.commit()
        owner_id = owner.id
    selected = _selection()
    selected["record"]["id"] = selected["legacy_id"]
    competing = copy.deepcopy(selected)
    if changed:
        competing["record"]["property_details"]["address"] = "Competing source"
    ready = Barrier(2)

    def run(record):
        with Session(engine) as db:
            ready.wait(timeout=5)
            result = _import_one_legacy_record(db, user_id=owner_id, selected=record)
            db.commit()
            return result

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(run, selected)
        second = pool.submit(run, competing)
        results = [first.result(timeout=15), second.result(timeout=15)]
    assert sorted(result["outcome"] for result in results) == (
        ["conflicting", "imported"] if changed else ["duplicate", "imported"]
    )
    with Session(engine) as db:
        deals = db.exec(select(Deal)).all()
        assert len(deals) == 1
        assert deals[0].deal_data in (selected["record"], competing["record"])
        assert len(db.exec(select(ActivityEvent)).all()) == 1
        assert db.execute(text("SELECT count(*) FROM legacy_deal_imports")).scalar() == 1
        assert db.execute(text("SELECT count(*) FROM legacy_event_imports")).scalar() == 1
    engine.dispose()
