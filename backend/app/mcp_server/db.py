"""Read-only engine and startup checks (REQ-2407, REQ-2409). Never creates, migrates or stamps."""
from pathlib import Path
from urllib.parse import quote

from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import event
from sqlalchemy.engine import URL, Engine, make_url
from sqlmodel import Session, create_engine

from app.config import Settings

BUSY_TIMEOUT_SECONDS = 5


class StartupError(Exception):
    """A startup check failed; the message goes to stderr and the exit code is 2."""


def database_path(settings: Settings) -> Path:
    url = make_url(settings.database_url)
    if url.get_backend_name() != "sqlite":
        raise StartupError("Only a SQLite DATABASE_URL is supported.")
    if not url.database or url.database == ":memory:" or url.database.startswith("file:"):
        raise StartupError("DATABASE_URL must name a SQLite file.")
    return Path(url.database).resolve()  # relative paths resolve against the cwd, like the app


def make_readonly_engine(path: Path) -> Engine:
    url = URL.create("sqlite", database=f"file:{quote(str(path))}", query={"mode": "ro", "uri": "true"})
    engine = create_engine(url, connect_args={"timeout": BUSY_TIMEOUT_SECONDS})

    @event.listens_for(engine, "connect")
    def _query_only(dbapi_connection, _record):
        dbapi_connection.execute("PRAGMA query_only=ON")

    return engine


def readonly_session(engine: Engine) -> Session:
    session = Session(engine)

    @event.listens_for(session, "before_flush")
    def _refuse_writes(sess, _context, _instances):
        if sess.new or sess.dirty or sess.deleted:
            raise RuntimeError("read-only session")

    return session


def check_startup(settings: Settings) -> Path:
    """Run the REQ-2409 checks in order and return the database path."""
    if settings.deployment_mode.lower() != "local":
        raise StartupError("DEPLOYMENT_MODE must be 'local' (set it in the client config env).")
    path = database_path(settings)
    if not path.is_file():
        raise StartupError("The database file does not exist; check DATABASE_URL (use an absolute path).")
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).resolve().parents[2] / "alembic"))
    heads = set(ScriptDirectory.from_config(config).get_heads())
    engine = make_readonly_engine(path)
    try:
        with engine.connect() as connection:
            current = set(MigrationContext.configure(connection).get_current_heads())
    finally:
        engine.dispose()
    if current != heads:
        raise StartupError("The database is not at the migration head; start the app once or upgrade a copy.")
    return path
