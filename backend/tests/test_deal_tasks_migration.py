"""REQ-2701, NFR-2703: deal_tasks migration (throwaway tmp SQLite only)."""
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text

BACKEND = Path(__file__).resolve().parents[1]


def _config(path: Path | None = None) -> Config:
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    if path:
        config.set_main_option("sqlalchemy.url", f"sqlite:///{path}")
    return config


def test_single_head_and_chain():
    script = ScriptDirectory.from_config(_config())
    assert script.get_heads() == ["0003_deal_tasks"]
    assert script.get_revision("0003_deal_tasks").down_revision == "0004"


def test_upgrade_inspect_downgrade_reupgrade(tmp_path, monkeypatch):
    path = tmp_path / "t.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    cfg = _config(path)
    engine = create_engine(f"sqlite:///{path}")
    command.upgrade(cfg, "head")
    insp = inspect(engine)
    cols = {c["name"]: c for c in insp.get_columns("deal_tasks")}
    assert set(cols) == {"id", "deal_id", "user_id", "title", "due_on", "status", "snoozed_until", "completed_at", "created_at", "updated_at"}
    assert cols["title"]["nullable"] is False and cols["due_on"]["nullable"] is True
    assert {i["name"] for i in insp.get_indexes("deal_tasks")} == {"ix_deal_tasks_deal_id", "ix_deal_tasks_user_status_due"}
    assert {c["name"] for c in insp.get_check_constraints("deal_tasks")} == {"ck_deal_tasks_status", "ck_deal_tasks_completed"}
    assert {f["referred_table"] for f in insp.get_foreign_keys("deal_tasks")} == {"deals", "users"}

    with engine.begin() as c:
        c.execute(text("INSERT INTO users (id, email, display_name, is_active, created_at) VALUES ('u','a@example.com','A',1,'2026-01-01')"))
        c.execute(text("INSERT INTO deals (id,user_id,status,revision,archived,created_at,strategy) VALUES ('d','u','analysis',1,0,'2026-01-01','ltr')"))
    bad = ["VALUES ('t','d','u','x',NULL,'bogus',NULL,'2026-01-01')", "VALUES ('t','d','u','x',NULL,'done',NULL,'2026-01-01')"]
    for values in bad:
        try:
            with engine.begin() as c:
                c.execute(text("INSERT INTO deal_tasks (id,deal_id,user_id,title,due_on,status,completed_at,created_at) " + values))
        except Exception:
            continue
        raise AssertionError("check constraint not enforced")

    command.downgrade(cfg, "-1")
    assert "deal_tasks" not in inspect(engine).get_table_names()
    assert "deals" in inspect(engine).get_table_names()
    command.upgrade(cfg, "head")
    assert "deal_tasks" in inspect(engine).get_table_names()
    engine.dispose()
