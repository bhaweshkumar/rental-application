import secrets
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlmodel import Session

from app.auth.jwt import decode_token
from app.config import Settings, get_settings
from app.database import get_db
from app.repositories.user_repo import user_repo

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login",
    auto_error=False,
)


class LocalPrincipal:
    id = "local-installation"
    is_active = True


def validate_local_request(request: Request, settings: Settings) -> None:
    """Validate local-mode credential and browser origin."""
    if settings.deployment_mode.lower() != "local":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Local credentials are not allowed in hosted mode",
        )

    origin = request.headers.get("Origin")
    if origin:
        parsed = urlsplit(origin)
        if (
            parsed.scheme != "http"
            or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Untrusted browser origin",
            )

    # No-login mode (Settings rejects it outside local mode); the origin check above still applies.
    if settings.local_auth_disabled:
        return

    if not settings.local_credential_path:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Local credential is not configured",
        )

    credential_path = Path(settings.local_credential_path)
    try:
        credential_mode = credential_path.stat().st_mode & 0o777
        if credential_mode & 0o077:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Local credential file permissions are unsafe",
            )
        configured = credential_path.read_text(encoding="utf-8").strip()
    except HTTPException:
        raise
    except (FileNotFoundError, PermissionError, OSError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Local credential is unavailable",
        )

    supplied = request.headers.get("X-Rental-Local-Credential")
    if not supplied or not secrets.compare_digest(supplied, configured):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid local credential",
        )


def get_current_user(
    request: Request,
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if settings.deployment_mode.lower() == "local":
        validate_local_request(request, settings)
        return LocalPrincipal()

    if token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_token(token)
    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = user_repo.get_by_id(db, record_id=str(user_id))
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user
