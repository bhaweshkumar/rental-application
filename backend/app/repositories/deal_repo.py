"""DealRepository — data access for the Deal model."""
from typing import Optional, Sequence
from datetime import datetime, timezone

from sqlmodel import Session, select

from app.models.db.deal import Deal, DealStatus
from app.models.db.deal_verdict import DealVerdict
from .base import BaseRepository


class RevisionConflictError(Exception):
    status_code = 409

    def __init__(self, deal_id: str, expected_revision: int, current_revision: int):
        super().__init__("Assessment revision conflict")
        self.deal_id = deal_id
        self.expected_revision = expected_revision
        self.current_revision = current_revision


class DealRepository(BaseRepository[Deal]):
    model = Deal

    def list_by_user_id(
        self,
        db: Session,
        *,
        user_id: str,
        exclude_deleted: bool = True,
        limit: int = 100,
        offset: int = 0,
    ) -> Sequence[Deal]:
        """Return all deals owned by *user_id*, newest first.

        By default soft-deleted deals (status='deleted') are excluded.
        """
        stmt = (
            select(Deal)
            .where(Deal.user_id == user_id)
            .order_by(Deal.created_at.desc())  # type: ignore[union-attr]
            .offset(offset)
            .limit(limit)
        )
        if exclude_deleted:
            stmt = stmt.where(Deal.status != DealStatus.deleted)
        return db.exec(stmt).all()

    def get_by_id_for_user(
        self,
        db: Session,
        *,
        deal_id: str,
        user_id: str,
    ) -> Optional[Deal]:
        """Return the deal only if it belongs to *user_id*."""
        stmt = (
            select(Deal)
            .where(Deal.id == deal_id, Deal.user_id == user_id)
            .where(Deal.status != DealStatus.deleted)
        )
        return db.exec(stmt).first()

    def get_with_verdicts(
        self,
        db: Session,
        *,
        deal_id: str,
    ) -> tuple[Optional[Deal], Sequence[DealVerdict]]:
        """Return a deal and all its associated verdicts."""
        deal = db.get(Deal, deal_id)
        if deal is None:
            return None, []
        stmt = (
            select(DealVerdict)
            .where(DealVerdict.deal_id == deal_id)
            .order_by(DealVerdict.computed_at.desc())  # type: ignore[union-attr]
        )
        verdicts = db.exec(stmt).all()
        return deal, verdicts

    def soft_delete(self, db: Session, *, db_obj: Deal) -> Deal:
        """Mark a deal as deleted without removing the row."""
        return self.update(db, db_obj=db_obj, updates={"status": DealStatus.deleted})

    def update_assessment_with_revision(
        self,
        db: Session,
        *,
        deal_id: str,
        user_id: str,
        expected_revision: int,
        updates: dict,
    ) -> Deal:
        deal = self.get_by_id_for_user(db, deal_id=deal_id, user_id=user_id)
        if deal is None:
            raise ValueError("Deal not found")
        if deal.revision != expected_revision:
            raise RevisionConflictError(deal.id, expected_revision, deal.revision)

        updates = dict(updates)
        updates["revision"] = deal.revision + 1
        updates["updated_at"] = datetime.utcnow()
        updated = self.update(db, db_obj=deal, updates=updates)

        snapshot_stmt = (
            select(DealVerdict)
            .where(DealVerdict.deal_id == deal.id)
        )
        for snapshot in db.exec(snapshot_stmt).all():
            snapshot.outdated = True
        db.add_all(db.exec(snapshot_stmt).all())
        db.commit()
        db.refresh(updated)
        return updated

    def archive(self, db: Session, *, db_obj: Deal) -> Deal:
        return self.update(db, db_obj=db_obj, updates={"archived": True})

    def record_decision_snapshot(
        self,
        db: Session,
        *,
        deal_id: str,
        user_id: str,
        expected_revision: int,
        decision_type: str,
        verdict_status: str,
        snapshot_payload: dict,
        missing_fields: list[str],
        metrics: dict,
    ) -> DealVerdict:
        deal = self.get_by_id_for_user(db, deal_id=deal_id, user_id=user_id)
        if deal is None:
            raise ValueError("Deal not found")
        if deal.revision != expected_revision:
            raise RevisionConflictError(deal.id, expected_revision, deal.revision)

        snapshot = DealVerdict(
            deal_id=deal.id,
            verdict_status=verdict_status,
            decision_type=decision_type,
            assessment_revision=deal.revision,
            snapshot_payload=snapshot_payload,
            missing_fields=missing_fields,
            monthly_cash_flow=metrics.get("monthly_cash_flow", 0.0),
            dscr=metrics.get("dscr", 0.0),
            cap_rate=metrics.get("cap_rate", 0.0),
            cash_on_cash_return=metrics.get("cash_on_cash_return", 0.0),
            total_cash_required=metrics.get("total_cash_required", 0.0),
            noi=metrics.get("noi", 0.0),
        )
        db.add(snapshot)
        db.commit()
        db.refresh(snapshot)
        return snapshot

    def local_metrics(self, db: Session) -> dict:
        """Aggregate retained local decision snapshots by UTC month."""
        stmt = select(DealVerdict)
        snapshots = db.exec(stmt).all()
        monthly: dict[str, dict[str, int]] = {}

        for snapshot in snapshots:
            recorded_at = snapshot.computed_at
            if recorded_at.tzinfo is not None:
                recorded_at = recorded_at.astimezone(tz=timezone.utc)
            month = recorded_at.strftime("%Y-%m")
            bucket = monthly.setdefault(
                month,
                {
                    "investors": 0,
                    "pursue": 0,
                    "pass": 0,
                    "investigate_further": 0,
                },
            )
            bucket["investors"] = 1
            if snapshot.decision_type in {"pursue", "pass", "investigate_further"}:
                bucket[snapshot.decision_type] += 1

        return monthly


deal_repo = DealRepository()
