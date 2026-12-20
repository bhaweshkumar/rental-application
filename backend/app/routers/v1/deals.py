from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlmodel import Session

from app.auth.dependencies import LocalPrincipal, get_current_user
from app.database import get_db
from app.models.db.deal import Deal
from app.models.db.user import User
from app.repositories.deal_repo import RevisionConflictError, deal_repo
from app.repositories.user_repo import user_repo


router = APIRouter(prefix="/deals", tags=["deals"])


class DealCreate(BaseModel):
    address: str | None = None
    asset_type: str | None = None
    deal_data: dict[str, Any]


class DealUpdate(BaseModel):
    expected_revision: int
    address: str | None = None
    asset_type: str | None = None
    deal_data: dict[str, Any] | None = None


class DecisionCreate(BaseModel):
    expected_revision: int
    decision_type: str
    snapshot_payload: dict[str, Any]
    missing_fields: list[str] = []
    metrics: dict[str, Any] = {}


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


@router.get("")
def list_deals(
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    deals = deal_repo.list_by_user_id(db, user_id=owner_id)
    return _envelope([_deal_dict(deal) for deal in deals])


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
    return _envelope(_deal_dict(deal))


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
    if request.decision_type in {"pursue", "pass"} and missing:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "INCOMPLETE_DECISION", "missing_fields": missing},
        )
    try:
        snapshot = deal_repo.record_decision_snapshot(
            db,
            deal_id=deal_id,
            user_id=owner_id,
            expected_revision=request.expected_revision,
            decision_type=request.decision_type,
            verdict_status=request.metrics.get("status", "investigate"),
            snapshot_payload=request.snapshot_payload,
            missing_fields=missing,
            metrics=request.metrics,
        )
    except RevisionConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Assessment revision conflict")
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

    return _envelope(
        {
            "id": snapshot.id,
            "decision_type": snapshot.decision_type,
            "verdict_status": snapshot.verdict_status,
            "assessment_revision": snapshot.assessment_revision,
            "snapshot_payload": snapshot.snapshot_payload,
            "missing_fields": snapshot.missing_fields,
            "outdated": snapshot.outdated,
            "computed_at": snapshot.computed_at,
        }
    )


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
                "snapshot_payload": verdict.snapshot_payload,
                "missing_fields": verdict.missing_fields,
                "outdated": verdict.outdated,
                "computed_at": verdict.computed_at,
            }
            for verdict in verdicts
        ]
    )
