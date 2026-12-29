"""REQ-2903, NFR-2901: deal_scenarios migration on a temporary SQLite file only."""
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text


def _config(path: Path) -> Config:
    backend_dir = Path(__file__).resolve().parents[1]
    config = Config(str(backend_dir / "alembic.ini"))
    config.set_main_option("script_location", str(backend_dir / "alembic"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{path}")
    return config


def test_single_head():
    assert len(ScriptDirectory.from_config(_config(Path("/unused"))).get_heads()) == 1


def test_upgrade_downgrade_reupgrade(tmp_path, monkeypatch):
    path = tmp_path / "mig.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    config, engine = _config(path), create_engine(f"sqlite:///{path}")
    command.upgrade(config, "head")
    insp = inspect(engine)
    assert {c["name"] for c in insp.get_columns("deal_scenarios")} == {"id", "deal_id", "user_id", "name", "overrides", "created_at", "updated_at"}
    with engine.connect() as c:  # the inspector skips expression indexes, so read sqlite_master
        names = {r[0] for r in c.execute(text("SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='deal_scenarios'"))}
    assert {"ix_deal_scenarios_deal_id", "ix_deal_scenarios_user_id", "ux_deal_scenarios_deal_name"} <= names
    with engine.begin() as c:
        c.execute(text("INSERT INTO users (id, email, display_name, is_active, created_at) VALUES ('u','a@example.com','A',1,'2026-01-01')"))
        c.execute(text("INSERT INTO deals (id, user_id, status, revision, archived, created_at) VALUES ('d','u','analysis',1,0,'2026-01-01')"))
        c.execute(text("INSERT INTO deal_scenarios (id, deal_id, user_id, name) VALUES ('s1','d','u','Rate')"))
    with engine.connect() as c:
        row = c.execute(text("SELECT overrides, created_at FROM deal_scenarios")).one()
        assert row[0] == "{}" and row[1]
    try:
        with engine.begin() as c:
            c.execute(text("INSERT INTO deal_scenarios (id, deal_id, user_id, name) VALUES ('s2','d','u','RATE')"))
        raise AssertionError("case-insensitive unique index did not fire")
    except Exception as exc:  # IntegrityError
        assert "UNIQUE" in str(exc).upper()
    command.downgrade(config, "0006")
    assert "deal_scenarios" not in inspect(engine).get_table_names()
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM sqlite_master WHERE name LIKE '%deal_scenarios%'")).scalar() == 0
    with engine.connect() as c:
        assert c.execute(text("SELECT count(*) FROM deals")).scalar() == 1
    command.upgrade(config, "head")
    assert "deal_scenarios" in inspect(engine).get_table_names()
    engine.dispose()
