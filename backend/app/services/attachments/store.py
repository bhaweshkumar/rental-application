"""Local file store for deal attachments (spec D1, D2, REQ-3004, REQ-3005). Paths come only from server UUIDs."""
import os
import re
import shutil
import uuid
from pathlib import Path

from app.config import get_settings
from app.services.providers.settings_store import StoreUnsafeError, _prepare_dir, config_dir

UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
NAME_MAX = 120


class StorageUnsafe(Exception):
    """The attachments folder cannot be trusted; fixed message, no path."""


def is_uuid(value: str) -> bool:
    return bool(UUID_RE.fullmatch(value))


def root() -> Path:
    setting = get_settings().attachments_dir
    return config_dir(setting) if setting else config_dir("") / "attachments"


def sanitize_name(name: str | None) -> str:
    base = re.split(r"[\\/]", name or "")[-1]
    base = "".join(ch for ch in base if ch >= " " and ch != "\x7f" and not (0x80 <= ord(ch) < 0xA0))
    base = base.replace("..", "").strip().strip(".")
    return base[:NAME_MAX] or "attachment"


def deal_dir(deal_id: str, *, create: bool) -> Path:
    """<root>/<deal_id>; created 0700 on first upload, with the same safety checks as the provider store."""
    if not is_uuid(deal_id):
        raise StorageUnsafe
    r = root()
    d = r / deal_id
    if create:
        try:
            _prepare_dir(r)
            _prepare_dir(d)
        except StoreUnsafeError as exc:
            raise StorageUnsafe from exc
    return _inside(d, r)


def _inside(path: Path, base: Path) -> Path:
    if base.resolve() not in path.resolve().parents:
        raise StorageUnsafe
    return path


def file_path(deal_id: str, attachment_id: str) -> Path:
    if not is_uuid(attachment_id):
        raise StorageUnsafe
    d = deal_dir(deal_id, create=False)
    return _inside(d / attachment_id, d)


def new_temp(deal_id: str) -> Path:
    return deal_dir(deal_id, create=False) / f".tmp-{uuid.uuid4()}"


def open_temp(path: Path) -> int:
    return os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)


def commit_file(tmp: Path, final: Path) -> None:
    """Atomic rename; a separate function so tests can inject a failure."""
    os.replace(tmp, final)


def read_bytes(path: Path) -> bytes | None:
    """None when the file is missing; no symlink is followed."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except FileNotFoundError:
        return None
    with os.fdopen(fd, "rb") as f:
        return f.read()


def remove_file(path: Path) -> None:
    path.unlink(missing_ok=True)


def remove_deal_dir(deal_id: str) -> None:
    d = deal_dir(deal_id, create=False)
    if d.is_symlink():
        d.unlink()
    elif d.exists():
        shutil.rmtree(d)
