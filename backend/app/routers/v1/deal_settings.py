"""Owner default criteria (Phase 25, REQ-2603). Owner-scoped; writes no history."""
from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.auth.dependencies import LocalPrincipal, get_current_user
from app.constants.criteria_defaults import BUILT_IN_DSCR_TARGET, BUILT_IN_MONTHLY_CASH_FLOW_TARGET
from app.database import get_db
from app.models.db.user import User
from app.models.schemas.criteria_defaults import CriteriaDefaultsRequest
from app.repositories.criteria_defaults_repo import criteria_defaults_repo
from app.routers.v1.deals import _deal_owner_id, _envelope

router = APIRouter(prefix="/deal-settings", tags=["deal-settings"])


def _view(row) -> dict:
    return {
        "monthly_cash_flow_target": None if row is None else row.monthly_cash_flow_target,
        "dscr_target": None if row is None else row.dscr_target,
        "built_in": {
            "monthly_cash_flow_target": BUILT_IN_MONTHLY_CASH_FLOW_TARGET,
            "dscr_target": BUILT_IN_DSCR_TARGET,
        },
        "updated_at": None if row is None else row.updated_at.isoformat(),
    }


@router.get("/criteria")
def get_criteria(
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user, create=False)  # a GET never inserts the local user
    row = criteria_defaults_repo.get_for_user(db, user_id=owner_id) if owner_id else None
    return _envelope(_view(row))


@router.put("/criteria")
def put_criteria(
    request: CriteriaDefaultsRequest,
    db: Session = Depends(get_db),
    current_user: User | LocalPrincipal = Depends(get_current_user),
) -> dict:
    owner_id = _deal_owner_id(db, current_user)
    row = criteria_defaults_repo.upsert_for_user(
        db, user_id=owner_id,
        monthly_cash_flow_target=request.monthly_cash_flow_target, dscr_target=request.dscr_target,
    )
    return _envelope(_view(row))
