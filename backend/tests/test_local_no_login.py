"""Local mode without login (ADR-4): flag on, off, and refused in hosted mode."""
import os

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from starlette.requests import Request

from app.auth.dependencies import validate_local_request
from app.config import Settings


def _request(headers=None):
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/api/v1/evaluations",
            "headers": [
                (key.lower().encode(), value.encode())
                for key, value in (headers or {}).items()
            ],
        }
    )


def test_local_no_login_accepts_request_without_credential():
    settings = Settings(deployment_mode="local", local_auth_disabled=True)

    validate_local_request(_request(), settings)


def test_local_no_login_accepts_trusted_browser_origin():
    settings = Settings(deployment_mode="local", local_auth_disabled=True)

    validate_local_request(_request({"Origin": "http://localhost:5173"}), settings)


def test_local_no_login_still_rejects_untrusted_origin():
    settings = Settings(deployment_mode="local", local_auth_disabled=True)

    with pytest.raises(HTTPException) as exc:
        validate_local_request(_request({"Origin": "https://example.com"}), settings)

    assert exc.value.status_code == 403


def test_local_mode_requires_credential_when_flag_is_off():
    settings = Settings(deployment_mode="local", local_auth_disabled=False)

    with pytest.raises(HTTPException) as exc:
        validate_local_request(_request(), settings)

    assert exc.value.status_code == 401


def test_flag_defaults_to_off():
    assert Settings().local_auth_disabled is False


def test_settings_refuse_no_login_in_hosted_mode():
    with pytest.raises(ValidationError, match="local_auth_disabled"):
        Settings(deployment_mode="hosted", local_auth_disabled=True)


def _credential_settings(tmp_path, mode=0o600, secret="s3cret"):
    path = tmp_path / "cred"
    path.write_text(secret)
    os.chmod(path, mode)
    return Settings(
        deployment_mode="local", local_auth_disabled=False, local_credential_path=str(path)
    )


def test_missing_credential_header_rejected_even_without_origin(tmp_path):
    with pytest.raises(HTTPException) as exc:
        validate_local_request(_request(), _credential_settings(tmp_path))
    assert exc.value.status_code == 401


def test_wrong_credential_rejected(tmp_path):
    with pytest.raises(HTTPException) as exc:
        validate_local_request(
            _request({"X-Rental-Local-Credential": "nope"}), _credential_settings(tmp_path)
        )
    assert exc.value.status_code == 401


def test_correct_credential_accepted(tmp_path):
    validate_local_request(
        _request({"X-Rental-Local-Credential": "s3cret"}), _credential_settings(tmp_path)
    )


def test_unsafe_permissions_rejected(tmp_path):
    with pytest.raises(HTTPException) as exc:
        validate_local_request(
            _request({"X-Rental-Local-Credential": "s3cret"}),
            _credential_settings(tmp_path, mode=0o644),
        )
    assert exc.value.status_code == 401
    assert "permissions" in exc.value.detail
