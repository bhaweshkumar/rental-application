"""Webhook lead intake and its owner-managed secret (REQ-531 to REQ-538). Local mode only."""
import json
import secrets
import threading

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from sqlmodel import Session

from app.auth.dependencies import LocalPrincipal, get_current_user
from app.config import get_settings
from app.database import get_db
from app.repositories.deal_repo import deal_repo
from app.routers.v1.deals import _deal_owner_id, _envelope
from app.routers.v1.evaluations import _create_deal, _meta
from app.services import lead_intake_service as svc
from app.services.crm_import_service import normalize_address
from app.services.providers.settings_store import ProviderSettingsStore, StoreUnsafeError, config_dir


def _fail(http_status: int, code: str, message: str, **extra):
    raise HTTPException(http_status, detail={"code": code, "message": message, **extra})


def _local_only() -> None:
    if get_settings().deployment_mode.lower() != "local":
        _fail(status.HTTP_403_FORBIDDEN, "WEBHOOK_LOCAL_ONLY", "Webhook intake is available only in local mode.")


# Local-mode check first so hosted mode never reaches secret code.
router = APIRouter(prefix="/webhooks", tags=["webhooks"], dependencies=[Depends(_local_only)])
_intake_lock = threading.Lock()  # shortcut: one process; a multi-process deployment needs a DB constraint


def get_store() -> ProviderSettingsStore:
    return ProviderSettingsStore(config_dir(get_settings().provider_config_dir), "webhook")


def _state(store: ProviderSettingsStore) -> dict:
    key = store.read_key()
    return {"configured": key is not None, "key_hint": key[-4:] if key else None, "endpoint": "/api/v1/webhooks/leads"}


@router.get("/lead-intake", dependencies=[Depends(get_current_user)])
def get_state(store: ProviderSettingsStore = Depends(get_store)) -> dict:
    return _envelope(_state(store))


@router.post("/lead-intake/secret", dependencies=[Depends(get_current_user)])
def generate_secret(response: Response, store: ProviderSettingsStore = Depends(get_store)) -> dict:
    response.headers["Cache-Control"] = "no-store"
    secret = secrets.token_urlsafe(32)
    try:
        store.save_key(secret)
    except StoreUnsafeError as e:
        _fail(status.HTTP_500_INTERNAL_SERVER_ERROR, "PROVIDER_STORE_UNSAFE", str(e))
    return _envelope(_state(store) | {"secret": secret})  # shown once


@router.delete("/lead-intake/secret", dependencies=[Depends(get_current_user)])
def delete_secret(store: ProviderSettingsStore = Depends(get_store)) -> dict:
    store.delete_key()
    return _envelope(_state(store))


def _unauthorized():
    _fail(status.HTTP_401_UNAUTHORIZED, "WEBHOOK_UNAUTHORIZED", "Unauthorized.")


async def _read_body(request: Request) -> bytes:
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > svc.MAX_BODY_BYTES:
        _fail(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "WEBHOOK_TOO_LARGE", "Body exceeds 64 KB.")
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > svc.MAX_BODY_BYTES:
            _fail(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "WEBHOOK_TOO_LARGE", "Body exceeds 64 KB.")
        chunks.append(chunk)
    return b"".join(chunks)


def _create_lead(db: Session, address: str, inputs, extras: dict, delivery_id: str | None) -> tuple[int, dict]:
    with _intake_lock:  # check and create together so concurrent identical deliveries make one
        owner_id = _deal_owner_id(db, LocalPrincipal())
        key = normalize_address(address)
        by_address = None
        # shortcut: same 10000-row cap as the other imports.
        for d in deal_repo.list_by_user_id(db, user_id=owner_id, limit=10000):
            if _meta(d) is None:
                continue
            lead = ((d.deal_data or {}).get("other_details") or {}).get("lead") or {}
            if delivery_id and lead.get("delivery_id") == delivery_id:
                return 200, {"id": d.id, "status": "duplicate_delivery"}
            if by_address is None and d.address and normalize_address(d.address) == key:
                by_address = d.id
        if by_address:
            return 200, {"status": "duplicate_address"}
        deal = _create_deal(db, owner_id, svc.build_lead_profile(address, inputs, extras, delivery_id))
        return 201, {"id": deal.id, "status": "created"}


@router.post("/leads")
async def receive_lead(request: Request, db: Session = Depends(get_db), store: ProviderSettingsStore = Depends(get_store)):
    key = store.read_key()
    sent = request.headers.get("X-Webhook-Secret", "")
    # Compare even with no key so timing does not reveal whether a secret exists.
    if not secrets.compare_digest((key or "\0").encode(), sent.encode()) or key is None:
        _unauthorized()
    if request.headers.get("Origin") is not None:
        _fail(status.HTTP_403_FORBIDDEN, "WEBHOOK_BROWSER_ORIGIN", "Browser requests are not accepted.")
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        _fail(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "WEBHOOK_UNSUPPORTED_TYPE", "Content type must be application/json.")
    delivery_id = request.headers.get("X-Delivery-Id")
    if delivery_id is not None and not svc.DELIVERY_ID_RE.fullmatch(delivery_id):
        _fail(status.HTTP_422_UNPROCESSABLE_ENTITY, "WEBHOOK_INVALID_PAYLOAD", "Invalid fields.", fields=["X-Delivery-Id"])
    raw = await _read_body(request)
    try:
        address, inputs, extras = svc.parse_lead(json.loads(raw))
    except (ValueError, RecursionError) as exc:
        fields = exc.fields if isinstance(exc, svc.PayloadError) else ["body"]
        _fail(status.HTTP_422_UNPROCESSABLE_ENTITY, "WEBHOOK_INVALID_PAYLOAD", "Invalid fields.", fields=fields)
    code, body = await run_in_threadpool(_create_lead, db, address, inputs, extras, delivery_id)
    return JSONResponse(body, status_code=code)
