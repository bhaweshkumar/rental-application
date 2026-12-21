import hashlib
import json
import uuid
from contextlib import nullcontext
from pathlib import Path
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy import or_, update
from sqlmodel import Session, select

from app.auth.dependencies import LocalPrincipal, get_current_user
from app.config import get_settings
from app.database import get_db
from app.models.db.activity_event import ActivityEvent, ActivityEventType
from app.models.db.analysis_snapshot import AnalysisSnapshot
from app.models.db.deal import Deal
from app.models.db.deal import DealStatus
from app.models.db.deal_verdict import DealVerdict
from app.models.db.user import User
from app.models.db.wizard_create_operation import WizardCreateOperation
from app.models.db.legacy_import import LegacyDealImport, LegacyEventImport
from app.models.schemas.deals import (
    AnalysisCreate,
    AnalysisSnapshotPayload,
    DealImportRequest,
    DealStatusUpdate,
    DecisionCreate,
)
from app.repositories.deal_repo import (
    IdempotencyConflictError,
    RevisionConflictError,
    deal_repo,
)
from app.repositories.user_repo import user_repo
from app.repositories.legacy_import_repo import import_record, source_metadata
from app.services.local_deal_source import canonical_source_path, source_lock


router = APIRouter(prefix="/deals", tags=["deals"])
activity_router = APIRouter(tags=["activity"])


class DealCreate(BaseModel):
    address: str | None = None
    asset_type: str | None = None
    deal_data: dict[str, Any]


class DealUpdate(BaseModel):
    expected_revision: int
    address: str | None = None
    asset_type: str | None = None
    deal_data: dict[str, Any] | None = None


class DealWithAnalysisCreate(DealCreate):
    operation_id: str
    payload: AnalysisSnapshotPayload


class RevisionAnalysisCreate(BaseModel):
    expected_revision: int
    operation_id: str
    deal_data: dict[str, Any]
    payload: AnalysisSnapshotPayload


def _envelope(data: object) -> dict:
    return {"success": True, "data": data, "error": None}


def _deal_owner_id(db: Session, current_user: User | LocalPrincipal) -> str:
    if isinstance(current_user, LocalPrincipal):
        local = user_repo.get_by_email(db, email="local@rental-platform.local")
        if local is None:
            local = user_repo.create(
                db,
                obj=User(
                    email="local@rental-platform.local",
                    display_name="Local installation",
                ),
            )
        return local.id
    return current_user.id


def _deal_dict(deal: Deal) -> dict:
    return {
        "id": deal.id,
        "address": deal.address,
        "asset_type": deal.asset_type,
        "status": deal.status.value,
        "deal_data": deal.deal_data,
        "revision": deal.revision,
        "archived": deal.archived,
        "created_at": deal.created_at,
        "updated_at": deal.updated_at,
    }


def _snapshot_dict(snapshot: AnalysisSnapshot) -> dict:
    return {
        "id": snapshot.id,
        "deal_id": snapshot.deal_id,
        "assessment_revision": snapshot.assessment_revision,
        "created_at": snapshot.created_at,
        "payload": snapshot.payload,
    }


def _decision_dict(snapshot: DealVerdict) -> dict:
    return {
        "id": snapshot.id,
        "decision_type": snapshot.decision_type,
        "verdict_status": snapshot.verdict_status,
        "assessment_revision": snapshot.assessment_revision,
        "analysis_snapshot_id": snapshot.analysis_snapshot_id,
        "snapshot_payload": snapshot.snapshot_payload,
        "missing_fields": snapshot.missing_fields,
        "outdated": snapshot.outdated,
        "computed_at": snapshot.computed_at,
    }


def _activity_dict(event: ActivityEvent) -> dict:
    return {
        "id": event.id,
        "deal_id": event.deal_id,
        "created_at": event.created_at,
        "event_type": getattr(event.event_type, "value", event.event_type),
        "source_record_id": event.source_record_id,
        "old_status": event.old_status,
        "new_status": event.new_status,
    }


def _raise_revision_conflict(exc: RevisionConflictError) -> None:
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={
            "code": "REVISION_CONFLICT",
            "deal_id": exc.deal_id,
            "expected_revision": exc.expected_revision,
            "current_revision": exc.current_revision,
        },
    )


def _raise_idempotency_conflict(exc: IdempotencyConflictError) -> None:
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={"code": "IDEMPOTENCY_CONFLICT", "message": str(exc)},
    )


@router.post("")
def create_deal(
    request: DealCreate,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    deal = deal_repo.create(
        db,
        obj=Deal(
            user_id=owner_id,
            address=request.address,
            asset_type=request.asset_type,
            deal_data=request.deal_data,
        ),
    )
    return _envelope(_deal_dict(deal))


@router.post("/with-analysis")
def create_deal_with_analysis(
    request: DealWithAnalysisCreate,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    """Create the first snapshot and deal atomically under one retry ID."""
    if not request.operation_id or len(request.operation_id) > 36:
        raise HTTPException(status_code=422, detail="Invalid operation ID")
    owner_id = _deal_owner_id(db, current_user)
    content = request.payload.model_dump(mode="json")
    request_data = request.model_dump(mode="json")

    def replay() -> dict | None:
        operation = db.get(WizardCreateOperation, request.operation_id)
        if operation is None:
            return None
        if operation.user_id != owner_id or operation.kind != "create" or operation.request != request_data:
            raise HTTPException(status_code=409, detail="Operation conflict")
        snapshot = db.get(AnalysisSnapshot, request.operation_id)
        if snapshot is None or snapshot.deal_id != operation.deal_id:
            raise HTTPException(status_code=409, detail="Operation conflict")
        deal = deal_repo.get_by_id_for_user(
            db, deal_id=operation.deal_id, user_id=owner_id
        )
        if deal is None or snapshot.payload != content:
            raise HTTPException(status_code=409, detail="Operation conflict")
        return _envelope({"deal": _deal_dict(deal), "analysis": _snapshot_dict(snapshot)})

    existing = replay()
    if existing is not None:
        return existing
    try:
        deal = Deal(
            user_id=owner_id,
            address=request.address,
            asset_type=request.asset_type,
            deal_data=request.deal_data,
        )
        db.add(deal)
        db.flush()
        snapshot = deal_repo.save_analysis_snapshot(
            db,
            deal_id=deal.id,
            user_id=owner_id,
            expected_revision=deal.revision,
            payload=content,
            snapshot_id=request.operation_id,
        )
        db.add(WizardCreateOperation(
            id=request.operation_id, user_id=owner_id, deal_id=deal.id, kind="create",
            request=request_data,
        ))
        db.flush()
        db.commit()
        db.refresh(deal)
        db.refresh(snapshot)
        return _envelope({"deal": _deal_dict(deal), "analysis": _snapshot_dict(snapshot)})
    except IntegrityError:
        db.rollback()
        existing = replay()
        if existing is None:
            raise HTTPException(status_code=409, detail="Operation conflict") from None
        return existing
    except IdempotencyConflictError:
        db.rollback()
        existing = replay()
        if existing is None:
            raise HTTPException(status_code=409, detail="Operation conflict") from None
        return existing


@router.post("/{deal_id}/revision-analysis")
def save_revision_analysis(
    deal_id: str,
    request: RevisionAnalysisCreate,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    if not request.operation_id or len(request.operation_id) > 36 or request.expected_revision < 1:
        raise HTTPException(status_code=422, detail="Invalid operation")
    owner_id = _deal_owner_id(db, current_user)
    content = request.payload.model_dump(mode="json")
    if "_revision_save" in content:
        raise HTTPException(status_code=422, detail="Reserved snapshot field")
    content["_revision_save"] = {
        "expected_revision": request.expected_revision,
        "deal_data": request.deal_data,
    }
    request_data = request.model_dump(mode="json")

    def replay() -> dict | None:
        operation = db.get(WizardCreateOperation, request.operation_id, populate_existing=True)
        if operation is None:
            return None
        if (
            operation.user_id != owner_id or operation.deal_id != deal_id
            or operation.kind != "revision" or operation.request != request_data
        ):
            raise HTTPException(status_code=409, detail="Operation conflict")
        snapshot = db.get(AnalysisSnapshot, request.operation_id, populate_existing=True)
        if snapshot is None:
            raise HTTPException(status_code=409, detail="Operation conflict")
        deal = deal_repo.get_by_id_for_user(db, deal_id=deal_id, user_id=owner_id)
        if deal is None or snapshot.deal_id != deal_id or snapshot.payload != content:
            raise HTTPException(status_code=409, detail="Operation conflict")
        return _envelope({"deal": _deal_dict(deal), "analysis": _snapshot_dict(snapshot)})

    existing = replay()
    if existing is not None:
        return existing
    identity = {}
    details = request.deal_data.get("property_details")
    if details is not None:
        if not isinstance(details, dict):
            raise HTTPException(status_code=422, detail="Invalid property details")
        for field, max_length in (("address", 500), ("asset_type", 100)):
            if field in details:
                value = details[field]
                if value is not None and (not isinstance(value, str) or len(value) > max_length):
                    raise HTTPException(status_code=422, detail=f"Invalid {field}")
                identity[field] = value
    try:
        result = db.execute(
            update(Deal)
            .where(
                Deal.id == deal_id, Deal.user_id == owner_id,
                Deal.status != DealStatus.deleted,
                Deal.revision == request.expected_revision,
            )
            .values(
                deal_data=request.deal_data,
                revision=Deal.revision + 1,
                updated_at=datetime.now(timezone.utc),
                **identity,
            )
            .execution_options(synchronize_session=False)
        )
        if result.rowcount != 1:
            db.rollback()
            existing = replay()
            if existing is not None:
                return existing
            raise HTTPException(status_code=409, detail="Revision conflict")
        db.execute(
            update(DealVerdict).where(DealVerdict.deal_id == deal_id).values(outdated=True)
        )
        snapshot = deal_repo.save_analysis_snapshot(
            db, deal_id=deal_id, user_id=owner_id,
            expected_revision=request.expected_revision + 1,
            payload=content, snapshot_id=request.operation_id,
        )
        db.add(WizardCreateOperation(
            id=request.operation_id, user_id=owner_id, deal_id=deal_id,
            kind="revision", request=request_data,
        ))
        db.flush()
        db.commit()
        db.expire_all()
        deal = deal_repo.get_by_id_for_user(db, deal_id=deal_id, user_id=owner_id)
        return _envelope({"deal": _deal_dict(deal), "analysis": _snapshot_dict(snapshot)})
    except IntegrityError:
        db.rollback()
        existing = replay()
        if existing is None:
            raise HTTPException(status_code=409, detail="Operation conflict") from None
        return existing
    except IdempotencyConflictError:
        db.rollback()
        existing = replay()
        if existing is None:
            raise HTTPException(status_code=409, detail="Operation conflict") from None
        return existing


@router.get("")
def list_deals(
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    deals = deal_repo.list_by_user_id(db, user_id=owner_id)
    mappings = db.exec(select(LegacyDealImport).where(
        LegacyDealImport.user_id == owner_id,
        LegacyDealImport.deal_id.in_([deal.id for deal in deals]),
    )).all()
    sources = {item.deal_id: source_metadata(item.legacy_id) for item in mappings}
    return _envelope([
        {**_deal_dict(deal), "source": sources.get(deal.id, {"kind": "backend"})}
        for deal in deals
    ])


@router.get("/legacy-mappings")
def list_legacy_mappings(
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    snapshot: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    """Page a consistent owner-scoped view, including deleted provenance."""
    owner_id = _deal_owner_id(db, current_user)
    rows = db.exec(
        select(LegacyDealImport, Deal)
        .outerjoin(Deal, LegacyDealImport.deal_id == Deal.id)
        .where(LegacyDealImport.user_id == owner_id)
        .order_by(LegacyDealImport.legacy_id)
    ).all()
    items = []
    for mapping, deal in rows:
        if deal is None or deal.user_id != owner_id:
            raise HTTPException(status_code=409, detail="Mapping requires reconciliation")
        items.append({
            "legacy_id": mapping.legacy_id,
            "deal_id": mapping.deal_id,
            "deleted": deal.status == DealStatus.deleted,
            "archived": deal.archived,
        })
    token = hashlib.sha256(
        json.dumps(items, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if (offset and snapshot is None) or (snapshot is not None and snapshot != token):
        raise HTTPException(status_code=409, detail="Mapping snapshot changed; retry")
    if offset > len(items):
        raise HTTPException(status_code=400, detail="Invalid mapping offset")
    end = min(offset + limit, len(items))
    has_more = end < len(items)
    return _envelope({
        "items": items[offset:end],
        "total": len(items),
        "offset": offset,
        "snapshot": token,
        "has_more": has_more,
        "next_offset": end if has_more else None,
        "complete": not has_more,
    })


@router.get("/portfolio")
def list_portfolio(
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    snapshot: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    """List a consistent owner-scoped portfolio, including hidden identities."""
    owner_id = _deal_owner_id(db, current_user)
    invalid_mapping = (
        select(LegacyDealImport.deal_id)
        .outerjoin(Deal, LegacyDealImport.deal_id == Deal.id)
        .where(
            LegacyDealImport.user_id == owner_id,
            or_(Deal.id.is_(None), Deal.user_id != owner_id),
        )
        .limit(1)
    )
    if db.exec(invalid_mapping).first() is not None:
        raise HTTPException(status_code=409, detail="Mapping requires reconciliation")
    rows = db.exec(
        select(Deal, LegacyDealImport)
        .outerjoin(
            LegacyDealImport,
            (LegacyDealImport.deal_id == Deal.id) & (LegacyDealImport.user_id == owner_id),
        )
        .where(Deal.user_id == owner_id)
        .order_by(Deal.id)
    ).yield_per(100)
    digest = hashlib.sha256()
    items = []
    total = 0
    for deal, mapping in rows:
        item = jsonable_encoder({
            **_deal_dict(deal), "deleted": deal.status == DealStatus.deleted,
            "source": source_metadata(mapping.legacy_id) if mapping else {"kind": "backend"},
        })
        encoded = json.dumps(item, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False).encode("utf-8")
        digest.update(encoded)
        digest.update(b"\n")
        if offset <= total < offset + limit:
            items.append(item)
        total += 1
    if db.exec(invalid_mapping).first() is not None:
        raise HTTPException(status_code=409, detail="Mapping requires reconciliation")
    token = digest.hexdigest()
    if (offset and snapshot is None) or (snapshot is not None and snapshot != token):
        raise HTTPException(status_code=409, detail="Portfolio snapshot changed; retry")
    if offset > total:
        raise HTTPException(status_code=400, detail="Invalid portfolio offset")
    end = min(offset + limit, total)
    has_more = end < total
    return _envelope({
        "items": items, "total": total, "offset": offset,
        "snapshot": token, "has_more": has_more,
        "next_offset": end if has_more else None, "complete": not has_more,
    })


def _local_source_path():
    try:
        return canonical_source_path(get_settings().local_deals_path)
    except (ValueError, OSError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/local-source")
def get_local_source(
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    if not isinstance(current_user, LocalPrincipal):
        raise HTTPException(status_code=403, detail="Local source is available only in local mode")
    return _envelope({"path": str(_local_source_path())})


@router.get("/{deal_id}")
def get_deal(
    deal_id: str,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    deal = deal_repo.get_by_id_for_user(db, deal_id=deal_id, user_id=owner_id)
    if deal is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found")
    mapping = db.exec(select(LegacyDealImport).where(
        LegacyDealImport.user_id == owner_id, LegacyDealImport.deal_id == deal.id,
    )).first()
    return _envelope({
        **_deal_dict(deal),
        "source": source_metadata(mapping.legacy_id) if mapping else {"kind": "backend"},
    })


@router.put("/{deal_id}")
def update_deal(
    deal_id: str,
    request: DealUpdate,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    updates = {}
    if request.address is not None:
        updates["address"] = request.address
    if request.asset_type is not None:
        updates["asset_type"] = request.asset_type
    if request.deal_data is not None:
        updates["deal_data"] = request.deal_data
    try:
        deal = deal_repo.update_assessment_with_revision(
            db,
            deal_id=deal_id,
            user_id=owner_id,
            expected_revision=request.expected_revision,
            updates=updates,
        )
    except RevisionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "REVISION_CONFLICT",
                "deal_id": exc.deal_id,
                "expected_revision": exc.expected_revision,
                "current_revision": exc.current_revision,
            },
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    return _envelope(_deal_dict(deal))


@router.get("/metrics/local")
def local_metrics(
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    _deal_owner_id(db, current_user)
    return _envelope(deal_repo.local_metrics(db))


@router.post("/{deal_id}/archive")
def archive_deal(
    deal_id: str,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    deal = deal_repo.get_by_id_for_user(db, deal_id=deal_id, user_id=owner_id)
    if deal is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found")
    return _envelope(_deal_dict(deal_repo.archive(db, db_obj=deal)))


@router.post("/{deal_id}/decisions")
def record_decision(
    deal_id: str,
    request: DecisionCreate,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    if request.decision_type not in {"pursue", "pass", "investigate_further"}:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid decision type")

    owner_id = _deal_owner_id(db, current_user)
    missing = list(request.missing_fields)
    if request.allow_historical:
        if not request.analysis_snapshot_id or not request.operation_id:
            raise HTTPException(status_code=422, detail="A saved analysis and operation ID are required")
        analysis = deal_repo.get_analysis_snapshot(
            db, deal_id=deal_id, user_id=owner_id,
            snapshot_id=request.analysis_snapshot_id,
        )
        if analysis is None:
            raise HTTPException(status_code=404, detail="Analysis not found")
        if (
            analysis.payload != request.snapshot_payload
            or analysis.payload.get("missing_fields") != missing
        ):
            raise HTTPException(status_code=422, detail="Decision must use the saved analysis")
    if request.decision_type in {"pursue", "pass"} and missing:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "INCOMPLETE_DECISION", "missing_fields": missing},
        )
    try:
        if request.analysis_snapshot_id:
            snapshot_payload = dict(request.snapshot_payload)
            if request.allow_historical:
                if "_decision_expected_revision" in snapshot_payload:
                    raise HTTPException(status_code=422, detail="Reserved decision field")
                snapshot_payload["_decision_expected_revision"] = request.expected_revision
            snapshot = deal_repo.record_decision_with_activity(
                db,
                deal_id=deal_id,
                user_id=owner_id,
                expected_revision=request.expected_revision,
                analysis_snapshot_id=request.analysis_snapshot_id,
                decision_type=request.decision_type,
                verdict_status=request.metrics.get("status", "investigate"),
                snapshot_payload=snapshot_payload,
                missing_fields=missing,
                metrics=request.metrics,
                decision_id=request.operation_id,
                allow_historical=request.allow_historical,
            )
        else:
            snapshot = _record_legacy_decision(
                db,
                deal_id=deal_id,
                user_id=owner_id,
                request=request,
                missing_fields=missing,
            )
        db.commit()
        db.refresh(snapshot)
    except RevisionConflictError as exc:
        _raise_revision_conflict(exc)
    except IdempotencyConflictError as exc:
        _raise_idempotency_conflict(exc)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

    return _envelope(_decision_dict(snapshot))


@router.get("/{deal_id}/verdicts")
def list_decisions(
    deal_id: str,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    deal, verdicts = deal_repo.get_with_verdicts(db, deal_id=deal_id)
    if deal is None or deal.user_id != owner_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found")
    return _envelope(
        [
            {
                "id": verdict.id,
                "decision_type": verdict.decision_type,
                "verdict_status": verdict.verdict_status,
                "assessment_revision": verdict.assessment_revision,
                "analysis_snapshot_id": verdict.analysis_snapshot_id,
                "snapshot_payload": verdict.snapshot_payload,
                "missing_fields": verdict.missing_fields,
                "outdated": verdict.outdated,
                "computed_at": verdict.computed_at,
            }
            for verdict in verdicts
        ]
    )


def _record_legacy_decision(
    db: Session,
    *,
    deal_id: str,
    user_id: str,
    request: DecisionCreate,
    missing_fields: list[str],
) -> DealVerdict:
    """Keep the original unlinked decision shape, with atomic activity."""
    operation_id = request.operation_id or str(uuid.uuid4())
    existing = db.get(DealVerdict, operation_id)
    metrics = request.metrics
    expected_metrics = {
        "monthly_cash_flow": metrics.get("monthly_cash_flow", 0.0),
        "dscr": metrics.get("dscr", 0.0),
        "cap_rate": metrics.get("cap_rate", 0.0),
        "cash_on_cash_return": metrics.get("cash_on_cash_return", 0.0),
        "total_cash_required": metrics.get("total_cash_required", 0.0),
        "noi": metrics.get("noi", 0.0),
    }
    if existing is not None:
        if (
            existing.deal_id != deal_id
            or existing.analysis_snapshot_id is not None
            or existing.assessment_revision != request.expected_revision
            or existing.decision_type != request.decision_type
            or existing.verdict_status != metrics.get("status", "investigate")
            or existing.snapshot_payload != request.snapshot_payload
            or existing.missing_fields != missing_fields
            or any(
                getattr(existing, field) != value
                for field, value in expected_metrics.items()
            )
        ):
            raise IdempotencyConflictError(
                "Idempotency key conflicts with an existing decision"
            )
        if deal_repo.get_by_id_for_user(
            db, deal_id=deal_id, user_id=user_id
        ) is None:
            raise ValueError("Deal not found")
        return existing

    with db.begin_nested():
        deal_repo._assert_deal_revision(
            db,
            deal_id=deal_id,
            user_id=user_id,
            expected_revision=request.expected_revision,
        )
        snapshot = DealVerdict(
            id=operation_id,
            deal_id=deal_id,
            verdict_status=metrics.get("status", "investigate"),
            decision_type=request.decision_type,
            assessment_revision=request.expected_revision,
            snapshot_payload=request.snapshot_payload,
            missing_fields=missing_fields,
            **expected_metrics,
        )
        db.add(snapshot)
        db.flush()
        deal_repo._insert_activity_event(
            db,
            deal_id=deal_id,
            event_type=ActivityEventType.decision_recorded,
            source_record_id=snapshot.id,
        )
        db.flush()
    return snapshot


@router.post("/{deal_id}/analyses")
def save_analysis(
    deal_id: str,
    request: AnalysisCreate,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    try:
        snapshot = deal_repo.save_analysis_snapshot(
            db,
            deal_id=deal_id,
            user_id=owner_id,
            expected_revision=request.expected_revision,
            payload=request.payload.model_dump(mode="json"),
            snapshot_id=request.operation_id,
        )
        db.commit()
        db.refresh(snapshot)
    except RevisionConflictError as exc:
        _raise_revision_conflict(exc)
    except IdempotencyConflictError as exc:
        _raise_idempotency_conflict(exc)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    return _envelope(_snapshot_dict(snapshot))


@router.get("/{deal_id}/analyses")
def list_analyses(
    deal_id: str,
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    if deal_repo.get_by_id_for_user(
        db, deal_id=deal_id, user_id=owner_id
    ) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found")
    page = deal_repo.list_analysis_snapshots(
        db,
        deal_id=deal_id,
        user_id=owner_id,
        limit=limit + 1,
        offset=offset,
    )
    has_more = len(page) > limit
    items = list(page[:limit])
    return _envelope(
        {
            "items": [_snapshot_dict(item) for item in items],
            "limit": limit,
            "offset": offset,
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }
    )


@router.get("/{deal_id}/analyses/{snapshot_id}")
def get_analysis(
    deal_id: str,
    snapshot_id: str,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    snapshot = deal_repo.get_analysis_snapshot(
        db,
        deal_id=deal_id,
        user_id=owner_id,
        snapshot_id=snapshot_id,
    )
    if snapshot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis snapshot not found",
        )
    return _envelope(_snapshot_dict(snapshot))


@router.patch("/{deal_id}/status")
def update_deal_status(
    deal_id: str,
    request: DealStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    try:
        deal = deal_repo.change_status_with_activity(
            db,
            deal_id=deal_id,
            user_id=owner_id,
            expected_revision=request.expected_revision,
            new_status=DealStatus(request.status),
            operation_id=request.operation_id,
        )
        db.commit()
        db.refresh(deal)
    except RevisionConflictError as exc:
        _raise_revision_conflict(exc)
    except IdempotencyConflictError as exc:
        _raise_idempotency_conflict(exc)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    return _envelope(_deal_dict(deal))


_LEGACY_STATUSES = {
    "Analysis": DealStatus.analysis,
    "Under Contract": DealStatus.under_contract,
    "Closed": DealStatus.closed,
    "Rejected": DealStatus.rejected,
    "analysis": DealStatus.analysis,
    "under_contract": DealStatus.under_contract,
    "closed": DealStatus.closed,
    "rejected": DealStatus.rejected,
}


def _import_event_data(
    event_data: Any,
    *,
    deal_id: str,
) -> ActivityEvent:
    if not isinstance(event_data, dict):
        raise ValueError("Activity event must be an object")
    event_id = event_data.get("id")
    event_type = event_data.get("event_type")
    if not isinstance(event_id, str) or not event_id.strip() or len(event_id) > 36:
        raise ValueError("Activity event must have a stable ID")
    if event_type != ActivityEventType.status_changed.value:
        raise ValueError("Only recorded status changes can be imported")
    old_status = event_data.get("old_status")
    new_status = event_data.get("new_status")
    if (
        not isinstance(old_status, str)
        or not isinstance(new_status, str)
        or old_status not in _LEGACY_STATUSES
        or new_status not in _LEGACY_STATUSES
    ):
        raise ValueError("Activity event contains an invalid status")
    raw_timestamp = event_data.get("created_at")
    if not isinstance(raw_timestamp, str):
        raise ValueError("Activity event must have a recorded timestamp")
    try:
        created_at = datetime.fromisoformat(raw_timestamp.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("Activity event timestamp must be ISO-8601") from exc
    if created_at.tzinfo is None:
        raise ValueError("Activity event timestamp must include a UTC offset")
    created_at = created_at.astimezone(timezone.utc)
    return ActivityEvent(
        id=event_id,
        deal_id=deal_id,
        created_at=created_at,
        event_type=ActivityEventType.status_changed,
        source_record_id=event_id,
        old_status=old_status,
        new_status=new_status,
    )


def _import_one_legacy_record(
    db: Session,
    *,
    user_id: str,
    selected: Any,
) -> dict:
    def failed(reason: str) -> dict:
        return {"outcome": "failed", "reason": reason}

    if not isinstance(selected, dict):
        return failed("Import selection must be an object")
    legacy_id = selected.get("legacy_id")
    record = selected.get("record")
    if (
        not isinstance(legacy_id, str)
        or not legacy_id.strip()
        or len(legacy_id) > 255
        or not isinstance(record, dict)
    ):
        return failed("Legacy ID and record object are required")
    if record.get("id") != legacy_id:
        return failed("Record ID must match the selected legacy ID")
    property_details = record.get("property_details")
    if not isinstance(property_details, dict):
        return failed("A valid property_details object is required")
    status_text = record.get("status", "Analysis")
    if not isinstance(status_text, str):
        return failed("Legacy deal status is invalid")
    deal_status = _LEGACY_STATUSES.get(status_text)
    if deal_status is None:
        return failed("Legacy deal status is invalid")
    address = property_details.get("address")
    if address is not None and not isinstance(address, str):
        return failed("Property address must be a string")
    asset_type = record.get("asset_type")
    if asset_type is None:
        asset_type = property_details.get("asset_type")
    if asset_type is not None and not isinstance(asset_type, str):
        return failed("Asset type must be a string")

    event_data = selected.get("events", [])
    if event_data == []:
        other_details = record.get("other_details")
        local_activity = (
            other_details.get("_rental_activity")
            if isinstance(other_details, dict)
            else None
        )
        if isinstance(local_activity, dict):
            event_data = local_activity.get("events", [])
    if not isinstance(event_data, list):
        return failed("Selected activity events must be a list")
    try:
        imported_events = [
            _import_event_data(item, deal_id=legacy_id) for item in event_data
        ]
    except ValueError as exc:
        return failed(str(exc))

    events_by_id: dict[str, ActivityEvent] = {}
    for imported_event in imported_events:
        previous = events_by_id.get(imported_event.id)
        if previous is not None and (
            previous.created_at != imported_event.created_at
            or previous.event_type != imported_event.event_type
            or previous.old_status != imported_event.old_status
            or previous.new_status != imported_event.new_status
        ):
            return failed("Duplicate activity event ID has conflicting content")
        events_by_id[imported_event.id] = imported_event
    imported_events = list(events_by_id.values())

    return import_record(
        db, user_id=user_id, legacy_id=legacy_id, record=record,
        status=deal_status, address=address, asset_type=asset_type,
        events=imported_events,
    )


@router.post("/import")
def import_legacy_deals(
    request: DealImportRequest,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    path = _local_source_path() if isinstance(current_user, LocalPrincipal) else None
    if path is not None and request.source_path is not None and Path(request.source_path).resolve() != path:
        raise HTTPException(
            status_code=409, detail="Source path differs from LOCAL_DEALS_PATH; check both processes.",
        )
    try:
        with source_lock(path) if path is not None else nullcontext():
            records = None
            if path is not None:
                try:
                    records = json.loads(path.read_text(encoding="utf-8"))
                    if not isinstance(records, list):
                        raise ValueError("Local JSON must contain a list")
                except (OSError, UnicodeError, ValueError) as exc:
                    raise HTTPException(
                        status_code=503, detail="Local JSON source is unreadable; check LOCAL_DEALS_PATH.",
                    ) from exc
            owner_id = _deal_owner_id(db, current_user)
            results = []
            counts = {"imported": 0, "duplicate": 0, "conflicting": 0, "failed": 0}
            for index, selection in enumerate(request.records):
                selected = selection.model_dump(mode="json", exclude_unset=True)
                result = None
                if records is not None:
                    matching = [record for record in records if isinstance(record, dict)
                                and record.get("id") == selected.get("legacy_id")]
                    details = matching[0].get("other_details") if len(matching) == 1 else None
                    activity = details.get("_rental_activity") if isinstance(details, dict) else None
                    events = activity.get("events", []) if isinstance(activity, dict) else []
                    if (len(matching) != 1
                        or json.dumps(matching[0], sort_keys=True) != json.dumps(selected.get("record"), sort_keys=True)
                        or ("events" in selected and selected["events"] not in ([], events))):
                        result = {
                            "outcome": "conflicting",
                            "reason": "Local record changed or is ambiguous; reload and select it again.",
                        }
                if result is None:
                    result = _import_one_legacy_record(db, user_id=owner_id, selected=selected)
                counts[result["outcome"]] += 1
                results.append({"legacy_id": selected.get("legacy_id"), **result, "index": index})
            db.commit()
    except OSError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return _envelope({"counts": counts, "results": results})


@activity_router.get("/activity")
def list_activity(
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    page = deal_repo.list_activity_events(
        db,
        user_id=owner_id,
        limit=limit + 1,
        offset=offset,
    )
    has_more = len(page) > limit
    items = list(page[:limit])
    mappings = db.exec(select(LegacyEventImport).where(
        LegacyEventImport.user_id == owner_id,
        LegacyEventImport.activity_event_id.in_([item.id for item in items]),
    )).all()
    legacy_ids = {item.activity_event_id: item.legacy_event_id for item in mappings}
    return _envelope(
        {
            "items": [
                {**_activity_dict(item), **(
                    {"legacy_event_id": legacy_ids[item.id]}
                    if item.id in legacy_ids else {}
                )}
                for item in items
            ],
            "limit": limit,
            "offset": offset,
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }
    )
