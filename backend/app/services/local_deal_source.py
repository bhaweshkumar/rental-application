"""Standard-library coordination shared by the local API and Streamlit."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3
from collections.abc import Iterator


def canonical_source_path(configured: str) -> Path:
    if not configured or not Path(configured).is_absolute():
        raise ValueError("Configure LOCAL_DEALS_PATH with an absolute JSON file path.")
    return Path(configured).resolve()


@contextmanager
def source_lock(path: Path) -> Iterator[None]:
    # A separate SQLite file survives atomic JSON replacement; process exit
    # releases its OS lock without expiring a lease during a slow API request.
    try:
        connection = sqlite3.connect(str(path.resolve()) + ".rental-lock.sqlite3", timeout=10)
    except sqlite3.Error as exc:
        raise OSError("Could not open the local deal lock; check directory permissions.") from exc
    try:
        try:
            connection.execute("BEGIN IMMEDIATE")
        except sqlite3.Error as exc:
            raise OSError("Local deals are busy or the lock is unavailable; retry.") from exc
        yield
    finally:
        connection.close()
