"""Owner-scoped scenario data access (Phase 28). Callers resolve the deal first (soft-deleted deals are unreachable)."""
from datetime import datetime
from typing import Optional, Sequence

from sqlalchemy import delete, func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.models.db.deal_scenario import DealScenario


class ScenarioNameTaken(Exception):
    pass


class ScenarioRepository:
    def list_for_deal(self, db: Session, *, deal_id: str, user_id: str) -> Sequence[DealScenario]:
        stmt = select(DealScenario).where(DealScenario.deal_id == deal_id, DealScenario.user_id == user_id)
        return db.exec(stmt.order_by(DealScenario.created_at, DealScenario.id)).all()

    def get(self, db: Session, *, deal_id: str, user_id: str, scenario_id: str) -> Optional[DealScenario]:
        return db.exec(select(DealScenario).where(
            DealScenario.id == scenario_id, DealScenario.deal_id == deal_id, DealScenario.user_id == user_id,
        )).first()

    def name_taken(self, db: Session, *, deal_id: str, name: str, except_id: Optional[str] = None) -> bool:
        stmt = select(func.count()).select_from(DealScenario).where(
            DealScenario.deal_id == deal_id, func.lower(DealScenario.name) == name.lower())
        if except_id:
            stmt = stmt.where(DealScenario.id != except_id)
        return db.exec(stmt).one() > 0

    def create(self, db: Session, *, deal_id: str, user_id: str, name: str, overrides: dict) -> DealScenario:
        if self.name_taken(db, deal_id=deal_id, name=name):
            raise ScenarioNameTaken(name)
        row = DealScenario(deal_id=deal_id, user_id=user_id, name=name, overrides=overrides)
        db.add(row)
        try:
            db.commit()
        except IntegrityError:  # the unique index won a race
            db.rollback()
            raise ScenarioNameTaken(name)
        db.refresh(row)
        return row

    def update(self, db: Session, *, row: DealScenario, name: Optional[str], overrides: Optional[dict]) -> DealScenario:
        if name is not None:
            if self.name_taken(db, deal_id=row.deal_id, name=name, except_id=row.id):
                raise ScenarioNameTaken(name)
            row.name = name
        if overrides is not None:
            row.overrides = overrides
        row.updated_at = datetime.utcnow()
        db.add(row)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise ScenarioNameTaken(name)
        db.refresh(row)
        return row

    def delete(self, db: Session, *, row: DealScenario) -> None:
        db.delete(row)
        db.commit()

    def delete_for_deal(self, db: Session, *, deal_id: str, user_id: str) -> None:
        """For a future hard-delete path of deals (spec D16): remove one deal's scenarios in the caller's transaction."""
        db.execute(delete(DealScenario).where(DealScenario.deal_id == deal_id, DealScenario.user_id == user_id))


scenario_repo = ScenarioRepository()
