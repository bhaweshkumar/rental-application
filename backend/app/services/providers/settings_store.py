"""Local key and consent files for one provider (REQ-511, REQ-512). The key never leaves this module except via read_key."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DIR = "~/.rental-platform"


def config_dir(setting: str) -> Path:
    return Path(setting or DEFAULT_DIR).expanduser()


def _write_atomic(path: Path, data: str) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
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
        """None when absent, unreadable, empty or readable by group/other (unsafe file)."""
        try:
            if os.stat(self._key).st_mode & 0o077:
                return None
            return self._key.read_text(encoding="utf-8").strip() or None
        except OSError:
            return None

    def set_consent(self, allowed: bool) -> None:
        stamp = datetime.now(timezone.utc).isoformat()
        _write_atomic(self._consent, json.dumps({"allowed": allowed, "updated_at": stamp}))

    def read_consent(self) -> tuple[bool, str | None]:
        try:
            data = json.loads(self._consent.read_text(encoding="utf-8"))
            return data.get("allowed") is True, data.get("updated_at")
        except (OSError, ValueError, AttributeError):
            return False, None
