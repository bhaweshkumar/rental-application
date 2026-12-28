"""NFR-2501: migration 0004 (checked on a throwaway SQLite file in a temp dir only)."""
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect

NEW = ("deal_actuals", "deal_actual_months")


def _config(path: Path) -> Config:
    backend_dir = Path(__file__).resolve().parents[1]
    config = Config(str(backend_dir / "alembic.ini"))
    config.set_main_option("script_location", str(backend_dir / "alembic"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{path}")
    return config


def test_upgrade_downgrade_upgrade_and_single_head(tmp_path, monkeypatch):
    path = tmp_path / "actuals.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    config = _config(path)
    assert ScriptDirectory.from_config(config).get_heads() == ["0003_deal_tasks"]
    engine = create_engine(f"sqlite:///{path}")
    command.upgrade(config, "0002")
    assert not set(NEW) & set(inspect(engine).get_table_names())
    command.upgrade(config, "head")
    assert set(NEW) <= set(inspect(engine).get_table_names())
    command.downgrade(config, "0003")
    assert not set(NEW) & set(inspect(engine).get_table_names())
    command.upgrade(config, "head")
    assert set(NEW) <= set(inspect(engine).get_table_names())
    engine.dispose()


def test_migrated_tables_match_models(tmp_path, monkeypatch):
    from sqlmodel import SQLModel
    import app.models.db  # noqa: F401

    path = tmp_path / "match.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    command.upgrade(_config(path), "head")
    engine = create_engine(f"sqlite:///{path}")
    insp = inspect(engine)
    for name in NEW:
        table = SQLModel.metadata.tables[name]
        cols = {c["name"]: c["nullable"] for c in insp.get_columns(name)}
        assert cols == {c.name: c.nullable for c in table.columns}
        uniques = {tuple(u["column_names"]) for u in insp.get_unique_constraints(name)}
        assert uniques == {tuple(c.name for c in u.columns) for u in table.constraints if u.__class__.__name__ == "UniqueConstraint"}
    assert {i["name"] for i in insp.get_indexes("deal_actual_months")} == {"ix_deal_actual_months_deal_id"}
    engine.dispose()
