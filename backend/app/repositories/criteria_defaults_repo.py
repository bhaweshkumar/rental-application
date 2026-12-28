"""Owner default targets: one row per user (Phase 25)."""
from typing import Optional

from sqlmodel import Session, select

from app.models.db.analysis_snapshot import utc_now
from app.models.db.user_criteria_defaults import UserCriteriaDefaults
from app.repositories.base import BaseRepository


class CriteriaDefaultsRepository(BaseRepository[UserCriteriaDefaults]):
    model = UserCriteriaDefaults

    def get_for_user(self, db: Session, *, user_id: str) -> Optional[UserCriteriaDefaults]:
        return db.exec(select(UserCriteriaDefaults).where(UserCriteriaDefaults.user_id == user_id)).first()

    def upsert_for_user(
        self, db: Session, *, user_id: str, monthly_cash_flow_target: Optional[float], dscr_target: Optional[float]
    ) -> UserCriteriaDefaults:
        row = self.get_for_user(db, user_id=user_id)
        if row is None:
            row = UserCriteriaDefaults(user_id=user_id)
        row.monthly_cash_flow_target = monthly_cash_flow_target
        row.dscr_target = dscr_target
        row.updated_at = utc_now()
        db.add(row)
        db.commit()
        db.refresh(row)
        return row


criteria_defaults_repo = CriteriaDefaultsRepository()
