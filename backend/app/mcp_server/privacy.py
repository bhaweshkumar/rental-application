"""Output privacy filter for every tool result (REQ-2408)."""
from typing import Any

from app.config import Settings
from app.services.evaluation_service import ENGINE_VERSION

DISCLAIMER = "Estimates for decision support. Not legal, tax or investment advice and not a guaranteed return."
LEAD_KEYS = frozenset({"lead", "lead_received_at", "lead_unread", "unread_leads"})
SECRET_KEYS = frozenset({"secret_key", "local_credential_path", "database_url", "password", "access_token", "refresh_token", "api_key"})


class SecretLeak(Exception):
    """A result matched the secret guard; `rule` is "b1" or "b2". Carries no data."""

    def __init__(self, rule: str):
        super().__init__(rule)
        self.rule = rule


def known_secrets(settings: Settings, database_path: str) -> tuple[str, ...]:
    values = (settings.secret_key, database_path, settings.local_credential_path)
    return tuple(v for v in values if v)


def _scrub(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _scrub(v) for k, v in value.items() if k not in LEAD_KEYS}
    if isinstance(value, list):
        return [_scrub(v) for v in value]
    return value


def _guard(value: Any, secrets: tuple[str, ...]) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(key, str) and key.lower() in SECRET_KEYS:
                raise SecretLeak("b1")
            _guard(item, secrets)
    elif isinstance(value, list):
        for item in value:
            _guard(item, secrets)
    elif isinstance(value, str) and any(s in value for s in secrets):
        raise SecretLeak("b2")


def finalize(result: dict, secrets: tuple[str, ...]) -> dict:
    """Scrub lead data, reject secrets, add engine_version and the disclaimer (in that order)."""
    clean = _scrub(result)
    _guard(clean, secrets)
    return {**clean, "engine_version": ENGINE_VERSION, "disclaimer": DISCLAIMER}
