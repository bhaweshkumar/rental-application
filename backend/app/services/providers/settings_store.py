"""Local key and consent files for one provider (REQ-511, REQ-512). The key never leaves this module except via read_key."""
import json
import os
import re
import stat
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DIR = "~/.rental-platform"


def config_dir(setting: str) -> Path:
    return Path(setting or DEFAULT_DIR).expanduser()


KEY_RE = re.compile(r"[\x21-\x7e]{8,200}")


class StoreUnsafeError(Exception):
    """The settings directory cannot be trusted; the message is fixed and carries no path or key."""

    def __init__(self):
        super().__init__("The provider settings folder is not safe to write to.")


def _prepare_dir(directory: Path) -> None:
    if directory.is_symlink():  # only the final component; a symlinked ancestor (e.g. home) is fine
        raise StoreUnsafeError
    try:
        st = os.lstat(directory)
    except FileNotFoundError:
        directory.mkdir(mode=0o700, parents=True)
        os.chmod(directory, 0o700)  # only a directory we just created is ever chmodded
        return
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o022:
        raise StoreUnsafeError


def _read_secure(path: Path) -> str | None:
    """Own regular file with no group/other bits, opened without following symlinks; else None."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError:
        return None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
            return None
        with os.fdopen(fd, "r", encoding="utf-8") as f:
            fd = -1
            return f.read()
    except (OSError, ValueError):
        return None
    finally:
        if fd >= 0:
            os.close(fd)


def _write_atomic(path: Path, data: str) -> None:
    _prepare_dir(path.parent)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{os.urandom(4).hex()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


class ProviderSettingsStore:
    def __init__(self, directory: Path, provider: str = "rentcast"):
        self._key = directory / f"{provider}.key"
        self._consent = directory / f"{provider}.consent.json"

    def save_key(self, api_key: str) -> None:
        _write_atomic(self._key, api_key)

    def delete_key(self) -> None:
        self._key.unlink(missing_ok=True)

    def read_key(self) -> str | None:
        """None when absent, unsafe, or not matching the key format."""
        key = _read_secure(self._key)
        return key if key is not None and KEY_RE.fullmatch(key) else None

    def set_consent(self, allowed: bool) -> None:
        stamp = datetime.now(timezone.utc).isoformat()
        _write_atomic(self._consent, json.dumps({"allowed": allowed, "updated_at": stamp}))

    def read_consent(self) -> tuple[bool, str | None]:
        try:
            data = json.loads(_read_secure(self._consent) or "")
            return data.get("allowed") is True, data.get("updated_at")
        except (ValueError, AttributeError):
            return False, None
