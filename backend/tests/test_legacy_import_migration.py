"""The import-identity migration is additive and never guesses old provenance."""
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlmodel import Session, create_engine

from app.models.db import ActivityEvent, Deal, DealVerdict, User


def _config():
    config = Config()
    config.set_main_option(
        "script_location", str(Path(__file__).resolve().parents[1] / "alembic"),
    )
    return config


def test_mapping_migration_preserves_old_rows_and_does_not_backfill(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    config = _config()
    with engine.connect() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "b7d802e9f421")
        connection.commit()
    with Session(engine) as db:
        user = User(email="old@example.com", display_name="Old owner")
        db.add(user)
        db.flush()
        deal = Deal(id="old-local-id", user_id=user.id, deal_data={
            "id": "old-local-id", "unknown": {"zero": 0, "missing": None},
        }, revision=7)
        db.add(deal)
        db.flush()
        db.add(DealVerdict(
            deal_id=deal.id, verdict_status="Pass", assessment_revision=7,
            snapshot_payload={"keep": True}, analysis_snapshot_id=None,
        ))
        db.add(ActivityEvent(
            id="old-recorded-event", deal_id=deal.id,
            event_type="status_changed", source_record_id="old-recorded-event",
            old_status="Analysis", new_status="Closed",
        ))
        db.commit()
    old_tables = ["users", "deals", "deal_verdicts", "activity_events",
                  "analysis_snapshots", "wizard_create_operations"]
    with engine.connect() as connection:
        before = {
            table: connection.execute(text(f"SELECT * FROM {table} ORDER BY id")).all()
            for table in old_tables
        }
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
        connection.commit()
        for table in old_tables:
            assert connection.execute(
                text(f"SELECT * FROM {table} ORDER BY id")
            ).all() == before[table]
        assert {"legacy_deal_imports", "legacy_event_imports"}.issubset(
            inspect(connection).get_table_names()
        )
        for table in ("legacy_deal_imports", "legacy_event_imports"):
            assert connection.execute(text(f"SELECT count(*) FROM {table}")).scalar() == 0
        # Empty additive provenance tables are safely reversible.
        command.downgrade(config, "b7d802e9f421")
        connection.commit()
        for table in old_tables:
            assert connection.execute(
                text(f"SELECT * FROM {table} ORDER BY id")
            ).all() == before[table]
    engine.dispose()


def test_mapping_downgrade_refuses_to_erase_populated_provenance(tmp_path):
    from app.models.db.legacy_import import LegacyDealImport
    engine = create_engine(f"sqlite:///{tmp_path / 'populated.db'}")
    config = _config()
    with engine.connect() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
        connection.commit()
    with Session(engine) as db:
        owner = User(email="mapped@example.com", display_name="Owner")
        db.add(owner)
        db.flush()
        deal = Deal(user_id=owner.id, deal_data={"id": "original"})
        db.add(deal)
        db.flush()
        db.add(LegacyDealImport(
            user_id=owner.id, legacy_id="original", deal_id=deal.id,
            source_record={"id": "original"},
        ))
        db.commit()
    with engine.connect() as connection:
        config.attributes["connection"] = connection
        with pytest.raises(RuntimeError, match="preserve provenance"):
            command.downgrade(config, "b7d802e9f421")
        assert connection.execute(
            text("SELECT legacy_id FROM legacy_deal_imports")
        ).scalar_one() == "original"
        assert connection.execute(text("SELECT count(*) FROM deals")).scalar_one() == 1
    engine.dispose()
