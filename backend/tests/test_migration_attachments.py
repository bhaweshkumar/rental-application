"""NFR-3004: Phase 29 migration on a throwaway database (never the owner's)."""
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text

BACKEND = Path(__file__).resolve().parents[1]
NEW = {"attachments", "inspection_checklists", "inspection_items"}


def _config(path: Path) -> Config:
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{path}")
    return config


def _script_dir(path: Path) -> ScriptDirectory:
    return ScriptDirectory.from_config(_config(path))


def test_single_head_and_up_down_up(tmp_path, monkeypatch):
    path = tmp_path / "m.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    config = _config(path)
    scripts = _script_dir(path)
    assert len(scripts.get_heads()) == 1
    prev = next(r.down_revision for r in scripts.walk_revisions() if r.doc and "Phase 29" in r.doc)
    engine = create_engine(f"sqlite:///{path}")

    command.upgrade(config, prev)
    assert not NEW & set(inspect(engine).get_table_names())
    with engine.begin() as c:
        c.execute(text("INSERT INTO users (id, email, display_name, is_active, created_at) VALUES ('u1','a@example.com','A',1,'2026-01-01')"))
        c.execute(text("INSERT INTO deals (id, user_id, address, status, revision, archived, created_at) VALUES ('d1','u1','1 Main St','analysis',3,0,'2026-01-01')"))

    command.upgrade(config, "head")
    insp = inspect(engine)
    assert NEW <= set(insp.get_table_names())
    assert {c["name"] for c in insp.get_columns("attachments")} >= {"id", "deal_id", "orientation", "metadata_stripped", "size_bytes"}
    assert {i["name"] for i in insp.get_indexes("attachments")} == {"ix_attachments_deal_id"}
    assert {i["name"] for i in insp.get_indexes("inspection_items")} == {"ix_inspection_items_checklist_id"}
    assert [u["column_names"] for u in insp.get_unique_constraints("inspection_checklists")] == [["deal_id"]]
    with engine.begin() as c:  # constraints bite
        for sql in (
            "INSERT INTO attachments VALUES ('a','d1','u1','x','text/html','photo',1,NULL,NULL,NULL,0,'2026-01-01')",
            "INSERT INTO attachments VALUES ('a','d1','u1','x','image/png','photo',0,NULL,NULL,NULL,0,'2026-01-01')",
            "INSERT INTO attachments VALUES ('a','d1','u1','x','image/png','photo',1,NULL,NULL,9,0,'2026-01-01')",
        ):
            try:
                with c.begin_nested():
                    c.execute(text(sql))
                raise AssertionError(sql)
            except AssertionError:
                raise
            except Exception:
                pass
    with engine.connect() as c:
        assert tuple(c.execute(text("SELECT address, revision FROM deals WHERE id='d1'")).one()) == ("1 Main St", 3)

    command.downgrade(config, "-1")
    assert not NEW & set(inspect(engine).get_table_names())
    command.upgrade(config, "head")
    assert NEW <= set(inspect(engine).get_table_names())
    engine.dispose()
