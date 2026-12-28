"""Persistence for estimated-vs-actual months (Phase 24). Revision bumps are one conditional UPDATE."""
from datetime import datetime, timezone
from typing import Optional, Sequence

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.models.db.analysis_snapshot import AnalysisSnapshot
from app.models.db.deal_actuals import DealActualMonth, DealActuals
from app.repositories.deal_repo import RevisionConflictError


class ActualsRepository:
    def get_header(self, db: Session, deal_id: str) -> Optional[DealActuals]:
        return db.exec(select(DealActuals).where(DealActuals.deal_id == deal_id)).first()

    def list_months(self, db: Session, deal_id: str) -> Sequence[DealActualMonth]:
        stmt = select(DealActualMonth).where(DealActualMonth.deal_id == deal_id).order_by(DealActualMonth.period.desc())
        return db.exec(stmt).all()

    def get_month(self, db: Session, deal_id: str, period: str) -> Optional[DealActualMonth]:
        stmt = select(DealActualMonth).where(DealActualMonth.deal_id == deal_id, DealActualMonth.period == period)
        return db.exec(stmt).first()

    def latest_snapshot(self, db: Session, deal_id: str) -> Optional[AnalysisSnapshot]:
        stmt = (
            select(AnalysisSnapshot).where(AnalysisSnapshot.deal_id == deal_id)
            .order_by(AnalysisSnapshot.created_at.desc(), AnalysisSnapshot.id.desc())
        )
        return db.exec(stmt).first()

    def get_snapshot(self, db: Session, deal_id: str, snapshot_id: str) -> Optional[AnalysisSnapshot]:
        stmt = select(AnalysisSnapshot).where(AnalysisSnapshot.deal_id == deal_id, AnalysisSnapshot.id == snapshot_id)
        return db.exec(stmt).first()

    def _bump(self, db: Session, deal_id: str, expected: int, snapshot_id: Optional[str], baseline_if_new: str) -> None:
        """Move the header revision from `expected` to `expected + 1`, creating it at 1 when expected is 0."""
        now = datetime.now(timezone.utc)
        if expected == 0:
            db.add(DealActuals(deal_id=deal_id, baseline_snapshot_id=baseline_if_new, revision=1))
            return
        values = {"revision": DealActuals.revision + 1, "updated_at": now}
        if snapshot_id:
            values["baseline_snapshot_id"] = snapshot_id
        result = db.execute(
            update(DealActuals).where(DealActuals.deal_id == deal_id, DealActuals.revision == expected).values(**values)
        )
        if result.rowcount != 1:
            header = self.get_header(db, deal_id)
            raise RevisionConflictError(deal_id, expected, header.revision if header else 0)

    def _commit(self, db: Session, deal_id: str, expected: int) -> None:
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            header = self.get_header(db, deal_id)
            raise RevisionConflictError(deal_id, expected, header.revision if header else 0)

    def upsert_month(
        self, db: Session, *, deal_id: str, period: str, cents: dict, expected: int, baseline_snapshot_id: str,
    ) -> None:
        """`baseline_snapshot_id` pins a new header only; an existing pin is kept (D6)."""
        self._bump(db, deal_id, expected, None, baseline_snapshot_id)
        now = datetime.now(timezone.utc)
        row = self.get_month(db, deal_id, period)
        if row is None:
            db.add(DealActualMonth(deal_id=deal_id, period=period, **cents))
        else:
            for key, value in cents.items():
                setattr(row, key, value)
            row.updated_at = now
            db.add(row)
        self._commit(db, deal_id, expected)

    def delete_month(self, db: Session, *, deal_id: str, row: DealActualMonth, expected: int) -> None:
        self._bump(db, deal_id, expected, None, "")
        db.delete(row)
        self._commit(db, deal_id, expected)

    def rebaseline(self, db: Session, *, deal_id: str, snapshot_id: str, expected: int) -> None:
        self._bump(db, deal_id, expected, snapshot_id, "")
        self._commit(db, deal_id, expected)


actuals_repo = ActualsRepository()
