import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy import update
from sqlmodel import Session, select

from app.auth.dependencies import LocalPrincipal, get_current_user
from app.database import get_db
from app.models.db.activity_event import ActivityEvent, ActivityEventType
from app.models.db.analysis_snapshot import AnalysisSnapshot
from app.models.db.deal import Deal
from app.models.db.deal import DealStatus
from app.models.db.deal_verdict import DealVerdict
from app.models.db.user import User
from app.models.db.wizard_create_operation import WizardCreateOperation
from app.models.schemas.deals import (
    AnalysisCreate,
    AnalysisSnapshotPayload,
    DealStatusUpdate,
    DecisionCreate,
)
from app.repositories.deal_repo import (
    DealArchivedError,
    IdempotencyConflictError,
    RevisionConflictError,
    deal_repo,
)
from app.repositories.user_repo import user_repo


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


def reject_if_evaluation(db: Session, deal_id: str, owner_id: str) -> None:
    """ADR-9: /deals write routes refuse evaluation deals (409 EVALUATION_MANAGED); reads stay open."""
    deal = deal_repo.get_by_id_for_user(db, deal_id=deal_id, user_id=owner_id)
    if deal is not None and ((deal.deal_data or {}).get("other_details") or {}).get("evaluation") is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "EVALUATION_MANAGED", "message": "Evaluation deals are changed through /api/v1/evaluations."},
        )


def _envelope(data: object) -> dict:
    return {"success": True, "data": data, "error": None}


def _deal_owner_id(db: Session, current_user: User | LocalPrincipal, *, create: bool = True) -> str:
    """Owner id for the caller; read-only routes pass create=False so a GET never inserts the local user (REQ-014)."""
    if isinstance(current_user, LocalPrincipal):
        local = user_repo.get_by_email(db, email="local@rental-platform.local")
        if local is None and not create:
            return ""  # no local user yet, so no deals: reads return empty/not found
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


def _archived_error() -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail={"code": "EVALUATION_ARCHIVED"})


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
    except DealArchivedError:
        db.rollback()
        raise _archived_error()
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
    reject_if_evaluation(db, deal_id, owner_id)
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
    except DealArchivedError:
        db.rollback()
        raise _archived_error()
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
    owner_id = _deal_owner_id(db, current_user, create=False)
    deals = deal_repo.list_by_user_id(db, user_id=owner_id)
    return _envelope([_deal_dict(deal) for deal in deals])


@router.get("/portfolio")
def list_portfolio(
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    snapshot: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    """List a consistent owner-scoped portfolio, including deleted deals."""
    owner_id = _deal_owner_id(db, current_user, create=False)
    rows = db.exec(
        select(Deal)
        .where(Deal.user_id == owner_id)
        .order_by(Deal.id)
    ).yield_per(100)
    digest = hashlib.sha256()
    items = []
    total = 0
    for deal in rows:
        item = jsonable_encoder({
            **_deal_dict(deal), "deleted": deal.status == DealStatus.deleted,
        })
        encoded = json.dumps(item, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False).encode("utf-8")
        digest.update(encoded)
        digest.update(b"\n")
        if offset <= total < offset + limit:
            items.append(item)
        total += 1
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


@router.get("/{deal_id}")
def get_deal(
    deal_id: str,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user, create=False)
    deal = deal_repo.get_by_id_for_user(db, deal_id=deal_id, user_id=owner_id)
    if deal is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found")
    return _envelope(_deal_dict(deal))


@router.put("/{deal_id}")
def update_deal(
    deal_id: str,
    request: DealUpdate,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    reject_if_evaluation(db, deal_id, owner_id)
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
            reject_archived=True,
        )
    except DealArchivedError:
        raise _archived_error()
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
    _deal_owner_id(db, current_user, create=False)
    return _envelope(deal_repo.local_metrics(db))


@router.post("/{deal_id}/archive")
def archive_deal(
    deal_id: str,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    reject_if_evaluation(db, deal_id, owner_id)
    deal = deal_repo.get_by_id_for_user(db, deal_id=deal_id, user_id=owner_id)
    if deal is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found")
    return _envelope(_deal_dict(deal_repo.archive(db, db_obj=deal)))


@router.post("/{deal_id}/decisions", deprecated=True)
def record_decision(
    deal_id: str,
    request: DecisionCreate,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    if request.decision_type not in {"pursue", "pass", "investigate_further"}:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid decision type")

    owner_id = _deal_owner_id(db, current_user)
    reject_if_evaluation(db, deal_id, owner_id)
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
    except DealArchivedError:
        raise _archived_error()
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
    owner_id = _deal_owner_id(db, current_user, create=False)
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
            reject_archived=True,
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


@router.post("/{deal_id}/analyses", deprecated=True)
def save_analysis(
    deal_id: str,
    request: AnalysisCreate,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    reject_if_evaluation(db, deal_id, owner_id)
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
    except DealArchivedError:
        raise _archived_error()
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
    owner_id = _deal_owner_id(db, current_user, create=False)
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
    owner_id = _deal_owner_id(db, current_user, create=False)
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
    reject_if_evaluation(db, deal_id, owner_id)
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
    return _envelope(
        {
            "items": [_activity_dict(item) for item in items],
            "limit": limit,
            "offset": offset,
            "has_more": has_more,
            "next_offset": offset + limit if has_more else None,
        }
    )
