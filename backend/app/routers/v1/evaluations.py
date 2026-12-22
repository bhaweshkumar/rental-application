"""Evaluation endpoints: guided rental evaluations stored as deals."""
import copy
import uuid
from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session

from app.auth.dependencies import LocalPrincipal, get_current_user
from app.database import get_db
from app.models.db.deal import Deal
from app.models.db.user import User
from app.models.schemas.evaluations import EvaluationCreate, EvaluationUpdate
from app.repositories.deal_repo import RevisionConflictError, deal_repo
from app.routers.v1.deals import _deal_owner_id, _envelope
from app.services import evaluation_service as svc
from rental_platform.models.serialization import deal_from_record

router = APIRouter(prefix="/evaluations", tags=["evaluations"])


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evaluation not found")


def _meta(deal: Deal) -> dict | None:
    return ((deal.deal_data or {}).get("other_details") or {}).get("evaluation")


def _load(db: Session, deal_id: str, owner_id: str) -> tuple[Deal, dict]:
    deal = deal_repo.get_by_id_for_user(db, deal_id=deal_id, user_id=owner_id)
    meta = _meta(deal) if deal is not None else None
    if meta is None:
        raise _not_found()
    return deal, meta


def _detail(deal: Deal) -> dict:
    profile = deal_from_record(deal.deal_data)
    meta = _meta(deal)
    return {
        "id": deal.id,
        "name": meta["name"],
        "current_step": meta["current_step"],
        "revision": deal.revision,
        "inputs": svc.inputs_view(profile),
        "results": svc.compute_results(profile),
    }


def _store(profile) -> dict:
    return asdict(profile)


def _create_deal(db: Session, owner_id: str, profile) -> Deal:
    deal_id = str(uuid.uuid4())
    profile.id = deal_id
    return deal_repo.create(
        db,
        obj=Deal(
            id=deal_id,
            user_id=owner_id,
            address=profile.property_details.address,
            asset_type=profile.property_details.asset_type,
            deal_data=_store(profile),
        ),
    )


@router.post("")
def create_evaluation(
    request: EvaluationCreate,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    profile = svc.build_new_profile(request.name, request.address)
    return _envelope(_detail(_create_deal(db, owner_id, profile)))


@router.get("")
def list_evaluations(
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    # shortcut: loads up to 10000 rows and sorts in Python; paginate when lists grow.
    deals = [
        d for d in deal_repo.list_by_user_id(db, user_id=owner_id, limit=10000)
        if not d.archived and _meta(d) is not None
    ]
    deals.sort(key=lambda d: d.updated_at or d.created_at, reverse=True)
    items = []
    for d in deals:
        meta = _meta(d)
        items.append({
            "id": d.id,
            "name": meta["name"],
            "address": d.address,
            "current_step": meta["current_step"],
            "complete": svc.is_complete(deal_from_record(d.deal_data)),
            "updated_at": d.updated_at or d.created_at,
            "revision": d.revision,
        })
    incomplete = sum(1 for i in items if not i["complete"])
    return _envelope({
        "items": items,
        "counts": {"total": len(items), "incomplete": incomplete},
    })


@router.get("/{evaluation_id}")
def get_evaluation(
    evaluation_id: str,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    deal, _ = _load(db, evaluation_id, _deal_owner_id(db, current_user))
    return _envelope(_detail(deal))


@router.put("/{evaluation_id}")
def update_evaluation(
    evaluation_id: str,
    request: EvaluationUpdate,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    deal, _ = _load(db, evaluation_id, owner_id)
    profile = svc.apply_inputs(deal_from_record(deal.deal_data), request.inputs)
    if request.current_step is not None:
        profile.other_details["evaluation"]["current_step"] = request.current_step
    try:
        updated = deal_repo.update_assessment_with_revision(
            db,
            deal_id=evaluation_id,
            user_id=owner_id,
            expected_revision=request.expected_revision,
            updates={
                "address": profile.property_details.address,
                "asset_type": profile.property_details.asset_type,
                "deal_data": _store(profile),
            },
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
    except ValueError:
        raise _not_found()
    return _envelope(_detail(updated))


@router.post("/{evaluation_id}/duplicate")
def duplicate_evaluation(
    evaluation_id: str,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    deal, meta = _load(db, evaluation_id, owner_id)
    profile = deal_from_record(copy.deepcopy(deal.deal_data))
    profile.other_details["evaluation"] = {**meta, "name": f"{meta['name']} (copy)"}
    return _envelope(_detail(_create_deal(db, owner_id, profile)))
