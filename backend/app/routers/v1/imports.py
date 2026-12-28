"""CRM JSON import (FR-06): POST /api/v1/imports/crm-deals, multipart field `file`."""
import json

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlmodel import Session

from app.auth.dependencies import LocalPrincipal, get_current_user
from app.config import get_settings
from app.database import get_db
from app.models.db.user import User
from app.repositories.deal_repo import deal_repo
from app.routers.v1.deals import _deal_owner_id, _envelope
from app.routers.v1.evaluations import _create_deal, _meta
from app.services import crm_import_service as svc
from app.services import property_csv_import_service as csv_svc

router = APIRouter(prefix="/imports", tags=["imports"])


def get_imports_dir() -> str:
    return get_settings().imports_dir


def _row_creator(db: Session, owner_id: str):
    def create(profile):
        try:
            return _create_deal(db, owner_id, profile)
        except Exception:
            db.rollback()  # a half-staged row must not be committed by the next row's create
            raise

    return create


@router.post("/crm-deals")
async def import_crm_deals(
    file: UploadFile,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
    imports_dir: str = Depends(get_imports_dir),
) -> dict:
    raw = await file.read(svc.MAX_IMPORT_BYTES + 1)
    if len(raw) > svc.MAX_IMPORT_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Import file exceeds the 5 MB limit")
    svc.preserve_source(imports_dir, raw)  # before parsing: a malformed file is still kept
    try:
        records = json.loads(raw)
    except (ValueError, RecursionError):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "File is not valid UTF-8 JSON")
    if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "File must be a JSON array of objects")

    owner_id = _deal_owner_id(db, current_user)
    existing: dict[str, str] = {}
    # shortcut: same 10000-row cap as the evaluations list; page when lists grow.
    for d in deal_repo.list_by_user_id(db, user_id=owner_id, limit=10000):
        if _meta(d) is not None and d.address:
            existing.setdefault(svc.normalize_address(d.address), d.id)
    return _envelope(svc.import_records(records, existing, _row_creator(db, owner_id)))


@router.post("/property-csv")
async def import_property_csv(
    file: UploadFile,
    dry_run: bool = False,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
    imports_dir: str = Depends(get_imports_dir),
) -> dict:
    raw = await file.read(svc.MAX_IMPORT_BYTES + 1)
    if len(raw) > svc.MAX_IMPORT_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Import file exceeds the 5 MB limit")
    if not dry_run:  # a preview writes nothing, including the source file (D2)
        svc.preserve_source(imports_dir, raw, prefix="property-csv-import", extension="csv")
    try:
        parsed = csv_svc.parse_property_csv(raw)
    except csv_svc.CsvFileError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    owner_id = _deal_owner_id(db, current_user)
    # Duplicate lookup excludes soft-deleted deals (repo default) and shares the CRM route's 10000 cap.
    existing: dict[str, str] = {}
    for d in deal_repo.list_by_user_id(db, user_id=owner_id, limit=10000):
        if _meta(d) is not None and d.address:
            existing.setdefault(svc.normalize_address(d.address), d.id)
    result = csv_svc.import_csv_rows(parsed, existing, (lambda profile: None) if dry_run else _row_creator(db, owner_id))
    if dry_run:
        result["dry_run"] = True
    return _envelope(result)
