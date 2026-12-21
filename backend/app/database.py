"""Database engine, session factory, and FastAPI dependency."""
from collections.abc import Generator
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect
from sqlmodel import Session, create_engine

from .config import get_settings

settings = get_settings()

# connect_args is SQLite-specific — allows multi-threaded access.
_connect_args = (
    {"check_same_thread": False}
    if settings.database_url.startswith("sqlite")
    else {}
)

engine = create_engine(
    settings.database_url,
    connect_args=_connect_args,
    echo=settings.debug,
)


def create_db_and_tables() -> None:
    """Initialize an empty database; never implicitly migrate an existing one.

    Fresh databases use the migration chain, so subsequent starts can verify
    the recorded revision. Existing unversioned schemas require explicit,
    backed-up recovery rather than create_all() or an unverified stamp.
    """
    config = Config()
    config.set_main_option(
        "script_location", str(Path(__file__).resolve().parents[1] / "alembic")
    )
    heads = set(ScriptDirectory.from_config(config).get_heads())
    with engine.connect() as connection:
        tables = set(inspect(connection).get_table_names())
        if not tables:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            connection.commit()
            return

        revisions = set(MigrationContext.configure(connection).get_current_heads())
        if not revisions:
            raise RuntimeError(
                "Unversioned database: startup has not changed the schema. "
                "Recovery guidance: back up the database, verify its schema and "
                "data against the migration history on a copy, and explicitly "
                "reconcile it before starting. Never stamp an unverified schema."
            )
        if revisions != heads:
            raise RuntimeError(
                "Database migration required: startup has not changed the schema. "
                "Back up the database and verify `alembic upgrade head` on a copy "
                "before explicitly upgrading the intended DATABASE_URL. "
                "For an unknown revision, reconcile the migration history first."
            )


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency — yields a database session per request."""
    with Session(engine) as session:
        yield session
