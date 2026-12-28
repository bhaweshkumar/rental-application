"""Resolves the owner's default targets to plain floats for calc (Phase 25, REQ-2601). Never swallows a DB error."""
from sqlmodel import Session

from app.constants.criteria_defaults import BUILT_IN_DSCR_TARGET, BUILT_IN_MONTHLY_CASH_FLOW_TARGET
from app.repositories.criteria_defaults_repo import criteria_defaults_repo


def resolve_criteria_defaults(db: Session, user_id: str) -> tuple[float, float]:
    """(cash flow target, DSCR target): the owner's stored value, else the built-in. 0 is a value; NULL is unset."""
    row = criteria_defaults_repo.get_for_user(db, user_id=user_id) if user_id else None
    cf = BUILT_IN_MONTHLY_CASH_FLOW_TARGET if row is None or row.monthly_cash_flow_target is None else row.monthly_cash_flow_target
    dscr = BUILT_IN_DSCR_TARGET if row is None or row.dscr_target is None else row.dscr_target
    return cf, dscr


def default_sources(db: Session, user_id: str) -> tuple[str, str]:
    """Where each default came from: "default" (owner row value) or "built_in"."""
    row = criteria_defaults_repo.get_for_user(db, user_id=user_id) if user_id else None
    return (
        "built_in" if row is None or row.monthly_cash_flow_target is None else "default",
        "built_in" if row is None or row.dscr_target is None else "default",
    )
