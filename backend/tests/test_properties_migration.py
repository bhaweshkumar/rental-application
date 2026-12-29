"""REQ-3101/3102/3104, NFR-3101: properties, units, listings migration (throwaway tmp SQLite only)."""
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

BACKEND = Path(__file__).resolve().parents[1]
TABLES = {"properties", "units", "listings", "listing_rent_changes"}


def _config(path: Path | None = None) -> Config:
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    if path:
        config.set_main_option("sqlalchemy.url", f"sqlite:///{path}")
    return config


def test_head_is_0008_chained_to_0007():
    script = ScriptDirectory.from_config(_config())
    assert script.get_heads() == ["0008"]
    assert script.get_revision("0008").down_revision == "0007"


def test_upgrade_creates_tables_and_downgrade_removes_them(tmp_path, monkeypatch):
    path = tmp_path / "t.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    cfg = _config(path)
    engine = create_engine(f"sqlite:///{path}")
    command.upgrade(cfg, "head")
    assert TABLES <= set(inspect(engine).get_table_names())
    command.downgrade(cfg, "0007")
    assert not (TABLES & set(inspect(engine).get_table_names()))
    command.upgrade(cfg, "head")
    assert TABLES <= set(inspect(engine).get_table_names())


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "c.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    command.upgrade(_config(path), "head")
    return create_engine(f"sqlite:///{path}")


def _seed(engine):
    with engine.begin() as c:  # SQLite does not enforce FKs here, so no user or deal rows are needed
        c.execute(text("INSERT INTO properties (id, user_id, name, address, archived, created_at) VALUES ('p1','u1','Home','1 Main',0,CURRENT_TIMESTAMP)"))
        c.execute(text("INSERT INTO units (id, property_id, user_id, label, status, archived, created_at) VALUES ('t1','p1','u1','Unit 1','vacant',0,CURRENT_TIMESTAMP)"))


def _listing(i, status="active", ended=None):
    ended_sql = "'2026-12-28'" if ended else "NULL"
    return text(f"INSERT INTO listings (id, unit_id, user_id, asking_rent, available_on, channels, status, started_on, ended_on, end_reason, created_at) VALUES ('{i}','t1','u1',1500,'2026-12-01','[]','{status}','2026-12-01',{ended_sql},{'NULL' if not ended else chr(39)+'rented'+chr(39)},CURRENT_TIMESTAMP)")


def test_one_active_listing_per_unit(db):
    _seed(db)
    with db.begin() as c:
        c.execute(_listing("l1"))
    with pytest.raises(IntegrityError):
        with db.begin() as c:
            c.execute(_listing("l2"))
    with db.begin() as c:  # an ended listing does not count
        c.execute(_listing("l3", status="ended", ended=True))


def test_unit_status_and_unique_label_and_one_property_per_deal(db):
    _seed(db)
    with pytest.raises(IntegrityError):
        with db.begin() as c:
            c.execute(text("INSERT INTO units (id, property_id, user_id, label, status, archived, created_at) VALUES ('t2','p1','u1','UNIT 1','vacant',0,CURRENT_TIMESTAMP)"))
    with pytest.raises(IntegrityError):
        with db.begin() as c:
            c.execute(text("INSERT INTO units (id, property_id, user_id, label, status, archived, created_at) VALUES ('t3','p1','u1','Unit 3','bogus',0,CURRENT_TIMESTAMP)"))
    with db.begin() as c:
        c.execute(text("UPDATE properties SET deal_id='d1' WHERE id='p1'"))
        c.execute(text("INSERT INTO properties (id, user_id, name, address, archived, created_at) VALUES ('p2','u1','B','2 Main',0,CURRENT_TIMESTAMP)"))
    with pytest.raises(IntegrityError):
        with db.begin() as c:
            c.execute(text("UPDATE properties SET deal_id='d1' WHERE id='p2'"))
