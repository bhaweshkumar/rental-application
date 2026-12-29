"""REQ-3201..3204 data, NFR-3201: leases migration (throwaway tmp SQLite only)."""
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

BACKEND = Path(__file__).resolve().parents[1]
TABLES = {"leases", "lease_rent_changes"}


def _config(path: Path | None = None) -> Config:
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    if path:
        config.set_main_option("sqlalchemy.url", f"sqlite:///{path}")
    return config


def test_head_is_0009_chained_to_0008():
    script = ScriptDirectory.from_config(_config())
    assert script.get_heads() == ["0009"]
    assert script.get_revision("0009").down_revision == "0008"


def test_upgrade_downgrade_reupgrade(tmp_path, monkeypatch):
    path = tmp_path / "t.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    cfg = _config(path)
    engine = create_engine(f"sqlite:///{path}")
    command.upgrade(cfg, "head")
    assert TABLES <= set(inspect(engine).get_table_names())
    command.downgrade(cfg, "0008")
    assert not (TABLES & set(inspect(engine).get_table_names()))
    command.upgrade(cfg, "head")
    assert TABLES <= set(inspect(engine).get_table_names())


def _lease(i, status="active", ended=False, reason=None):
    ended_sql = "'2026-12-28'" if ended else "NULL"
    reason_sql = f"'{reason}'" if reason else "NULL"
    return text(f"INSERT INTO leases (id, unit_id, user_id, tenant_name, start_on, month_to_month, monthly_rent, security_deposit, status, ended_on, end_reason, created_at) VALUES ('{i}','t1','u1','Tenant','2026-12-01',1,1500,0,'{status}',{ended_sql},{reason_sql},CURRENT_TIMESTAMP)")


def test_one_active_lease_per_unit_and_checks(tmp_path, monkeypatch):
    path = tmp_path / "c.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    command.upgrade(_config(path), "head")
    db = create_engine(f"sqlite:///{path}")
    with db.begin() as c:
        c.execute(_lease("a"))
    with pytest.raises(IntegrityError):
        with db.begin() as c:
            c.execute(_lease("b"))
    with db.begin() as c:  # ended leases do not count
        c.execute(_lease("c", "ended", True, "completed"))
    with pytest.raises(IntegrityError):  # bad end_reason
        with db.begin() as c:
            c.execute(_lease("d", "ended", True, "bogus"))
    with pytest.raises(IntegrityError):  # ended without ended_on
        with db.begin() as c:
            c.execute(_lease("e", "ended", False))
