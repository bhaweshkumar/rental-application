"""REQ-701: deals.strategy column, migration 0002 (checked on a copy in a temp dir only)."""
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text


def _config(path: Path) -> Config:
    backend_dir = Path(__file__).resolve().parents[1]
    config = Config(str(backend_dir / "alembic.ini"))
    config.set_main_option("script_location", str(backend_dir / "alembic"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{path}")
    return config


def _seed(engine) -> None:
    with engine.begin() as c:
        c.execute(text("INSERT INTO users (id, email, display_name, is_active, created_at) VALUES ('u1','a@example.com','A',1,'2026-01-01')"))
        c.execute(text(
            "INSERT INTO deals (id, user_id, address, status, revision, archived, created_at) "
            "VALUES ('d1','u1','1 Main St','analysis',3,0,'2026-01-01')"
        ))


def test_upgrade_defaults_existing_rows_to_ltr_and_downgrade_restores_0001(tmp_path, monkeypatch):
    path = tmp_path / "copy.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    config = _config(path)
    engine = create_engine(f"sqlite:///{path}")
    command.upgrade(config, "0001")
    assert "strategy" not in {c["name"] for c in inspect(engine).get_columns("deals")}
    _seed(engine)

    command.upgrade(config, "0002")
    with engine.connect() as c:
        row = c.execute(text("SELECT strategy, address, revision FROM deals WHERE id='d1'")).one()
    assert tuple(row) == ("ltr", "1 Main St", 3)
    col = next(c for c in inspect(engine).get_columns("deals") if c["name"] == "strategy")
    assert col["nullable"] is False
    assert "ltr" in str(col["default"])

    command.downgrade(config, "0001")
    assert "strategy" not in {c["name"] for c in inspect(engine).get_columns("deals")}
    with engine.connect() as c:
        assert tuple(c.execute(text("SELECT address, revision FROM deals WHERE id='d1'")).one()) == ("1 Main St", 3)
    engine.dispose()


def test_fresh_upgrade_head_matches_model_columns(tmp_path, monkeypatch):
    from app.models.db.deal import Deal

    path = tmp_path / "fresh.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    command.upgrade(_config(path), "head")
    engine = create_engine(f"sqlite:///{path}")
    assert {c["name"] for c in inspect(engine).get_columns("deals")} == set(Deal.__table__.columns.keys())
    engine.dispose()
