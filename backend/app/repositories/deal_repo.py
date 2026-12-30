"""DealRepository — owner-scoped deal and history data access."""
import copy
import uuid
from datetime import datetime, timezone
from typing import Optional, Sequence

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.models.db.activity_event import ActivityEvent, ActivityEventType
from app.models.db.analysis_snapshot import AnalysisSnapshot
from app.models.db.deal import Deal, DealStatus
from app.models.db.deal_verdict import DealVerdict
from app.services.calc.analysis_history import SUPPORTED_SNAPSHOT_SCHEMA_VERSIONS
from .base import BaseRepository


class DealArchivedError(Exception):
    """A conditional write matched an archived deal (409 EVALUATION_ARCHIVED)."""


class LeadArchivedError(Exception):
    """Marking an archived lead seen is rejected."""


class RevisionConflictError(Exception):
    status_code = 409

    def __init__(self, deal_id: str, expected_revision: int, current_revision: int):
        super().__init__("Assessment revision conflict")
        self.deal_id = deal_id
        self.expected_revision = expected_revision
        self.current_revision = current_revision


class SnapshotLimitError(Exception):
    """Soft cap of snapshots per evaluation reached (REQ-DEC-01, Q-7)."""

    status_code = 409

    def __init__(self, deal_id: str):
        super().__init__("Snapshot limit reached")
        self.deal_id = deal_id


class IdempotencyConflictError(ValueError):
    """Raised when an operation ID is reused for different content."""

    status_code = 409


class DealRepository(BaseRepository[Deal]):
    model = Deal
    _activity_namespace = uuid.UUID("61dd57dc-a260-4290-9db0-5fa43e4bda76")

    @staticmethod
    def _utc_now() -> datetime:
        return datetime.now(timezone.utc)

    @staticmethod
    def _validate_snapshot_payload(payload: dict) -> None:
        required_fields = {
            "schema_version",
            "inputs",
            "assumptions",
            "results",
            "availability",
            "warnings",
            "missing_fields",
        }
        if not isinstance(payload, dict) or not required_fields.issubset(payload):
            raise ValueError("Snapshot payload must contain all versioned analysis fields")
        version = payload["schema_version"]
        # type check: True == 1 in Python
        if type(version) is not int or version not in SUPPORTED_SNAPSHOT_SCHEMA_VERSIONS:
            raise ValueError("Unsupported analysis snapshot schema version")
        if not all(
            isinstance(payload[field], dict)
            for field in ("inputs", "assumptions", "results", "availability")
        ):
            raise ValueError("Snapshot inputs, assumptions, results, and availability must be objects")
        if not isinstance(payload["warnings"], list) or not isinstance(
            payload["missing_fields"], list
        ):
            raise ValueError("Snapshot warnings and missing_fields must be lists")

    @staticmethod
    def _assert_deal_revision(
        db: Session,
        *,
        deal_id: str,
        user_id: str,
        expected_revision: int,
        reject_archived: bool = False,
    ) -> None:
        """Check ownership and revision with a conditional write, not a read-only check."""
        result = db.execute(
            update(Deal)
            .where(
                Deal.id == deal_id,
                Deal.user_id == user_id,
                Deal.status != DealStatus.deleted,
                Deal.revision == expected_revision,
                *([Deal.archived == False] if reject_archived else []),  # noqa: E712
            )
            .values(revision=Deal.revision)
            .execution_options(synchronize_session=False)
        )
        if result.rowcount == 1:
            return

        row = db.execute(
            select(Deal.revision, Deal.archived).where(
                Deal.id == deal_id,
                Deal.user_id == user_id,
                Deal.status != DealStatus.deleted,
            )
        ).first()
        if row is None:
            raise ValueError("Deal not found")
        if reject_archived and row.archived:
            raise DealArchivedError(deal_id)
        raise RevisionConflictError(deal_id, expected_revision, row.revision)

    @classmethod
    def _activity_id(cls, event_type: ActivityEventType, source_record_id: str) -> str:
        return str(
            uuid.uuid5(cls._activity_namespace, f"{event_type.value}:{source_record_id}")
        )

    def _insert_activity_event(
        self,
        db: Session,
        *,
        deal_id: str,
        event_type: ActivityEventType,
        source_record_id: Optional[str],
        old_status: Optional[str] = None,
        new_status: Optional[str] = None,
        event_id: Optional[str] = None,
        expected_revision: Optional[int] = None,
    ) -> ActivityEvent:
        event = ActivityEvent(
            id=event_id
            or self._activity_id(event_type, source_record_id or str(uuid.uuid4())),
            deal_id=deal_id,
            created_at=self._utc_now(),
            event_type=event_type,
            source_record_id=source_record_id,
            old_status=old_status,
            new_status=new_status,
            expected_revision=expected_revision,
        )
        db.add(event)
        db.flush()
        return event

    def save_analysis_snapshot(
        self,
        db: Session,
        *,
        deal_id: str,
        user_id: str,
        expected_revision: int,
        payload: dict,
        snapshot_id: Optional[str] = None,
    ) -> AnalysisSnapshot:
        """Save atomically, recovering an identical concurrent operation."""
        operation_id = snapshot_id or str(uuid.uuid4())
        arguments = dict(
            deal_id=deal_id, user_id=user_id,
            expected_revision=expected_revision, payload=payload,
            snapshot_id=operation_id,
        )
        try:
            return self._save_analysis_snapshot(db, **arguments)
        except IntegrityError:
            # The nested transaction has rolled back. Reload the winner
            # without rolling back unrelated work in the caller's transaction.
            if db.get(AnalysisSnapshot, operation_id, populate_existing=True) is None:
                raise
            # Reuse the normal ownership and exact-content validation.
            return self._save_analysis_snapshot(db, **arguments)

    def _save_analysis_snapshot(
        self,
        db: Session,
        *,
        deal_id: str,
        user_id: str,
        expected_revision: int,
        payload: dict,
        snapshot_id: Optional[str] = None,
    ) -> AnalysisSnapshot:
        """Atomically save an immutable analysis and its activity event.

        The caller owns the outer transaction and commit. ``snapshot_id`` is
        the stable operation ID; retries with identical content return the
        existing record without adding a second event.
        """
        self._validate_snapshot_payload(payload)
        operation_id = snapshot_id or str(uuid.uuid4())
        existing = db.get(AnalysisSnapshot, operation_id, populate_existing=True)
        if existing is not None:
            owned_deal = self.get_by_id_for_user(
                db, deal_id=existing.deal_id, user_id=user_id
            )
            if (
                owned_deal is None
                or existing.deal_id != deal_id
                or existing.assessment_revision != expected_revision
                or existing.payload != payload
            ):
                raise IdempotencyConflictError("Idempotency key conflicts with an existing snapshot")
            return existing

        with db.begin_nested():
            self._assert_deal_revision(
                db,
                deal_id=deal_id,
                user_id=user_id,
                expected_revision=expected_revision,
                reject_archived=True,
            )
            snapshot = AnalysisSnapshot(
                id=operation_id,
                deal_id=deal_id,
                assessment_revision=expected_revision,
                created_at=self._utc_now(),
                payload=payload,
            )
            db.add(snapshot)
            db.flush()
            self._insert_activity_event(
                db,
                deal_id=deal_id,
                event_type=ActivityEventType.analysis_saved,
                source_record_id=snapshot.id,
            )
            db.flush()
        return snapshot

    def get_analysis_snapshot(
        self,
        db: Session,
        *,
        deal_id: str,
        user_id: str,
        snapshot_id: str,
    ) -> Optional[AnalysisSnapshot]:
        stmt = (
            select(AnalysisSnapshot)
            .join(Deal, AnalysisSnapshot.deal_id == Deal.id)
            .where(
                AnalysisSnapshot.id == snapshot_id,
                AnalysisSnapshot.deal_id == deal_id,
                Deal.user_id == user_id,
            )
        )
        return db.exec(stmt).first()

    def list_analysis_snapshots(
        self,
        db: Session,
        *,
        deal_id: str,
        user_id: str,
        limit: int = 100,
        offset: int = 0,
    ) -> Sequence[AnalysisSnapshot]:
        stmt = (
            select(AnalysisSnapshot)
            .join(Deal, AnalysisSnapshot.deal_id == Deal.id)
            .where(AnalysisSnapshot.deal_id == deal_id, Deal.user_id == user_id)
            .order_by(
                AnalysisSnapshot.created_at.desc(),
                AnalysisSnapshot.id.desc(),
            )
            .offset(offset)
            .limit(limit)
        )
        return db.exec(stmt).all()

    def record_decision_with_activity(
        self,
        db: Session,
        *,
        deal_id: str,
        user_id: str,
        expected_revision: int,
        analysis_snapshot_id: str,
        decision_type: str,
        verdict_status: str,
        snapshot_payload: dict,
        missing_fields: list[str],
        metrics: dict,
        decision_id: Optional[str] = None,
        allow_historical: bool = False,
    ) -> DealVerdict:
        """Record atomically, recovering an identical concurrent operation."""
        operation_id = decision_id or str(uuid.uuid4())
        arguments = dict(
            deal_id=deal_id, user_id=user_id,
            expected_revision=expected_revision,
            analysis_snapshot_id=analysis_snapshot_id,
            decision_type=decision_type, verdict_status=verdict_status,
            snapshot_payload=snapshot_payload, missing_fields=missing_fields,
            metrics=metrics, decision_id=operation_id, allow_historical=allow_historical,
        )
        try:
            return self._record_decision_with_activity(db, **arguments)
        except IntegrityError:
            if db.get(DealVerdict, operation_id, populate_existing=True) is None:
                raise
            return self._record_decision_with_activity(db, **arguments)

    def _record_decision_with_activity(
        self,
        db: Session,
        *,
        deal_id: str,
        user_id: str,
        expected_revision: int,
        analysis_snapshot_id: str,
        decision_type: str,
        verdict_status: str,
        snapshot_payload: dict,
        missing_fields: list[str],
        metrics: dict,
        decision_id: Optional[str] = None,
        allow_historical: bool = False,
    ) -> DealVerdict:
        """Atomically create a decision linked to its same-deal analysis."""
        operation_id = decision_id or str(uuid.uuid4())
        existing = db.get(DealVerdict, operation_id, populate_existing=True)
        if existing is not None:
            metric_default = None if allow_historical else 0.0
            expected_metrics = {
                "monthly_cash_flow": metrics.get("monthly_cash_flow", metric_default),
                "dscr": metrics.get("dscr", metric_default),
                "cap_rate": metrics.get("cap_rate", metric_default),
                "cash_on_cash_return": metrics.get("cash_on_cash_return", metric_default),
                "total_cash_required": metrics.get("total_cash_required", metric_default),
                "noi": metrics.get("noi", metric_default),
            }
            if (
                existing.deal_id != deal_id
                or existing.analysis_snapshot_id != analysis_snapshot_id
                or (
                    not allow_historical
                    and existing.assessment_revision != expected_revision
                )
                or existing.decision_type != decision_type
                or existing.verdict_status != verdict_status
                or existing.snapshot_payload != snapshot_payload
                or existing.missing_fields != missing_fields
                or any(
                    getattr(existing, field) != value
                    for field, value in expected_metrics.items()
                )
            ):
                raise IdempotencyConflictError("Idempotency key conflicts with an existing decision")
            if self.get_by_id_for_user(db, deal_id=deal_id, user_id=user_id) is None:
                raise ValueError("Deal not found")
            return existing

        with db.begin_nested():
            self._assert_deal_revision(
                db,
                deal_id=deal_id,
                user_id=user_id,
                expected_revision=expected_revision,
                reject_archived=True,
            )
            analysis = self.get_analysis_snapshot(
                db,
                deal_id=deal_id,
                user_id=user_id,
                snapshot_id=analysis_snapshot_id,
            )
            if analysis is None:
                raise ValueError("Analysis snapshot not found for this deal")
            if not allow_historical and analysis.assessment_revision != expected_revision:
                raise RevisionConflictError(
                    deal_id,
                    expected_revision,
                    analysis.assessment_revision,
                )

            metric_default = None if allow_historical else 0.0
            decision = DealVerdict(
                id=operation_id,
                deal_id=deal_id,
                analysis_snapshot_id=analysis.id,
                outdated=analysis.assessment_revision != expected_revision,
                verdict_status=verdict_status,
                decision_type=decision_type,
                assessment_revision=analysis.assessment_revision,
                snapshot_payload=snapshot_payload,
                missing_fields=missing_fields,
                monthly_cash_flow=metrics.get("monthly_cash_flow", metric_default),
                dscr=metrics.get("dscr", metric_default),
                cap_rate=metrics.get("cap_rate", metric_default),
                cash_on_cash_return=metrics.get("cash_on_cash_return", metric_default),
                total_cash_required=metrics.get("total_cash_required", metric_default),
                noi=metrics.get("noi", metric_default),
                computed_at=self._utc_now(),
            )
            db.add(decision)
            db.flush()
            self._insert_activity_event(
                db,
                deal_id=deal_id,
                event_type=ActivityEventType.decision_recorded,
                source_record_id=decision.id,
            )
            db.flush()
        return decision

    def change_status_with_activity(
        self,
        db: Session,
        *,
        deal_id: str,
        user_id: str,
        expected_revision: int,
        new_status: DealStatus,
        operation_id: str,
    ) -> Deal:
        """Compare-and-swap a deal status and append its activity atomically."""
        existing = self._get_status_operation(
            db, deal_id=deal_id, user_id=user_id,
            new_status=new_status, operation_id=operation_id,
            expected_revision=expected_revision,
        )
        if existing is not None:
            return existing

        try:
            return self._change_status_with_activity(
                db, deal_id=deal_id, user_id=user_id,
                expected_revision=expected_revision, new_status=new_status,
                operation_id=operation_id,
            )
        except (RevisionConflictError, IntegrityError):
            # The first lookup can miss an in-flight operation. Once the
            # failed attempt's savepoint has rolled back, reload the winner;
            # only the exact same operation may turn a conflict into success.
            existing = self._get_status_operation(
                db, deal_id=deal_id, user_id=user_id,
                new_status=new_status, operation_id=operation_id,
                expected_revision=expected_revision,
            )
            if existing is not None:
                return existing
            raise

    def _get_status_operation(
        self, db: Session, *, deal_id: str, user_id: str,
        new_status: DealStatus, operation_id: str, expected_revision: int,
    ) -> Optional[Deal]:
        existing_event = db.get(ActivityEvent, operation_id, populate_existing=True)
        if existing_event is None:
            return None
        if (
            existing_event.deal_id != deal_id
            or existing_event.event_type != ActivityEventType.status_changed
            or existing_event.source_record_id != operation_id
            or existing_event.new_status != DealStatus(new_status).value
            or existing_event.expected_revision != expected_revision
        ):
            raise IdempotencyConflictError(
                "Idempotency key conflicts with an existing status change"
            )
        existing_deal = db.exec(
            select(Deal).where(
                Deal.id == deal_id, Deal.user_id == user_id,
                Deal.status != DealStatus.deleted,
            ).execution_options(populate_existing=True)
        ).first()
        if existing_deal is None:
            raise ValueError("Deal not found")
        return existing_deal

    def _change_status_with_activity(
        self, db: Session, *, deal_id: str, user_id: str,
        expected_revision: int, new_status: DealStatus, operation_id: str,
    ) -> Deal:
        with db.begin_nested():
            # Acquire the conditional write lock before reading status. This
            # also avoids a SQLite read-to-write snapshot upgrade race.
            self._assert_deal_revision(
                db, deal_id=deal_id, user_id=user_id,
                expected_revision=expected_revision,
            )
            current = db.exec(
                select(Deal.status, Deal.revision).where(
                    Deal.id == deal_id,
                    Deal.user_id == user_id,
                    Deal.status != DealStatus.deleted,
                )
            ).first()
            if current is None:
                raise ValueError("Deal not found")
            old_status, current_revision = current
            if current_revision != expected_revision:
                raise RevisionConflictError(deal_id, expected_revision, current_revision)
            status = DealStatus(new_status)
            result = db.execute(
                update(Deal)
                .where(
                    Deal.id == deal_id,
                    Deal.user_id == user_id,
                    Deal.revision == expected_revision,
                    Deal.status == old_status,
                )
                .values(
                    status=status,
                    revision=Deal.revision + 1,
                    updated_at=self._utc_now(),
                )
                .execution_options(synchronize_session=False)
            )
            if result.rowcount != 1:
                revision = db.execute(
                    select(Deal.revision).where(
                        Deal.id == deal_id,
                        Deal.user_id == user_id,
                        Deal.status != DealStatus.deleted,
                    )
                ).scalar_one_or_none()
                if revision is None:
                    raise ValueError("Deal not found")
                raise RevisionConflictError(deal_id, expected_revision, revision)

            self._insert_activity_event(
                db,
                deal_id=deal_id,
                event_type=ActivityEventType.status_changed,
                source_record_id=operation_id,
                event_id=operation_id,
                old_status=old_status.value,
                new_status=status.value,
                expected_revision=expected_revision,
            )
            db.flush()

        db.expire_all()
        updated = self.get_by_id_for_user(db, deal_id=deal_id, user_id=user_id)
        if updated is None:
            raise ValueError("Deal not found")
        return updated

    def set_status_with_activity(
        self, db: Session, *, deal_id: str, user_id: str,
        new_status: DealStatus, operation_id: str,
    ) -> Deal:
        """Set a pipeline status and append its activity atomically (A1 D-A1-2).

        Never touches revision. updated_at is bumped on purpose: the evaluation list sorts by it.
        Same status is a no-op (no event). Replaying an operation_id with the same status returns
        the deal; with a different status raises IdempotencyConflictError. The event id is derived
        from (deal_id, operation_id), so another deal or user reusing an operation_id never collides.
        """
        status = DealStatus(new_status)
        if status == DealStatus.deleted:
            raise ValueError("deleted is not a pipeline status")
        event_id = str(uuid.uuid5(self._activity_namespace, f"status:{deal_id}:{operation_id}"))

        def replay(event: ActivityEvent) -> Deal:
            if event.deal_id != deal_id or event.new_status != status.value:
                raise IdempotencyConflictError("Idempotency key conflicts with an existing status change")
            deal = self.get_by_id_for_user(db, deal_id=deal_id, user_id=user_id)
            if deal is None:
                raise ValueError("Deal not found")
            return deal

        for _ in range(3):  # a lost UPDATE race re-reads the fresh status and retries
            try:
                with db.begin_nested():
                    existing = db.get(ActivityEvent, event_id, populate_existing=True)
                    if existing is not None:
                        return replay(existing)
                    deal = db.exec(
                        select(Deal).where(
                            Deal.id == deal_id, Deal.user_id == user_id,
                            Deal.status != DealStatus.deleted,
                        ).execution_options(populate_existing=True)
                    ).first()
                    if deal is None:
                        raise ValueError("Deal not found")
                    old_status = deal.status
                    if old_status == status:
                        return deal
                    result = db.execute(
                        update(Deal)
                        .where(Deal.id == deal_id, Deal.user_id == user_id, Deal.status == old_status)
                        .values(status=status, updated_at=self._utc_now())
                        .execution_options(synchronize_session=False)
                    )
                    if result.rowcount != 1:
                        continue  # stale old_status: roll back the savepoint and retry
                    self._insert_activity_event(
                        db, deal_id=deal_id, event_type=ActivityEventType.status_changed,
                        source_record_id=operation_id, event_id=event_id,
                        old_status=old_status.value, new_status=status.value,
                    )
            except IntegrityError:
                # A concurrent request won the same operation: same status is success, else conflict.
                winner = db.get(ActivityEvent, event_id, populate_existing=True)
                if winner is None:
                    raise
                return replay(winner)
            db.expire_all()
            updated = self.get_by_id_for_user(db, deal_id=deal_id, user_id=user_id)
            if updated is None:
                raise ValueError("Deal not found")
            return updated
        raise RuntimeError("Status update lost repeated races")

    def set_lead_seen(self, db: Session, *, deal_id: str, user_id: str) -> str:
        """Stamp other_details.lead.seen_at once (Phase 5e REQ-542); returns the stored seen_at.

        Never touches revision or updated_at (the list sorts by it). The UPDATE is guarded by
        revision, updated_at and archived, so a concurrent edit, status change or archive forces a
        re-read and retry instead of being overwritten. Raises ValueError (not found / no lead) or
        LeadArchivedError.
        """
        for _ in range(3):
            with db.begin_nested():
                deal = db.exec(
                    select(Deal).where(
                        Deal.id == deal_id, Deal.user_id == user_id, Deal.status != DealStatus.deleted,
                    ).execution_options(populate_existing=True)
                ).first()
                if deal is None:
                    raise ValueError("Deal not found")
                data = copy.deepcopy(deal.deal_data or {})
                lead = (data.get("other_details") or {}).get("lead")
                if not lead:
                    raise ValueError("Not a lead")
                if deal.archived:
                    raise LeadArchivedError(deal_id)
                if lead.get("seen_at"):
                    return lead["seen_at"]
                lead["seen_at"] = self._utc_now().isoformat().replace("+00:00", "Z")
                result = db.execute(
                    update(Deal)
                    .where(
                        Deal.id == deal_id, Deal.user_id == user_id, Deal.archived == False,  # noqa: E712
                        Deal.status != DealStatus.deleted,
                        Deal.revision == deal.revision, Deal.updated_at == deal.updated_at,
                    )
                    .values(deal_data=data, updated_at=deal.updated_at)
                    .execution_options(synchronize_session=False)
                )
                if result.rowcount != 1:
                    continue  # lost a race: roll back the savepoint and re-read
            db.commit()
            db.expire_all()
            return lead["seen_at"]
        raise RuntimeError("Lead seen update lost repeated races")

    def list_activity_events(
        self,
        db: Session,
        *,
        user_id: str,
        deal_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> Sequence[ActivityEvent]:
        stmt = (
            select(ActivityEvent)
            .join(Deal, ActivityEvent.deal_id == Deal.id)
            .where(Deal.user_id == user_id)
        )
        if deal_id is not None:
            stmt = stmt.where(ActivityEvent.deal_id == deal_id)
        stmt = (
            stmt.order_by(ActivityEvent.created_at.desc(), ActivityEvent.id.desc())
            .offset(offset)
            .limit(limit)
        )
        return db.exec(stmt).all()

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
        bump_revision: bool = True,
        reject_archived: bool = False,
    ) -> Deal:
        updates = dict(updates)
        if {"id", "user_id", "revision"}.intersection(updates):
            raise ValueError("Deal identity and revision fields cannot be updated directly")
        updates.pop("updated_at", None)
        # A conditional UPDATE is the compare-and-swap boundary. Revision is
        # calculated by the database so two sessions cannot both win.
        with db.begin_nested():
            values = dict(updates)
            if isinstance(values.get("deal_data"), dict):
                # seen_at is stamped without a revision bump, so a stale edit must not drop it.
                current = db.execute(
                    select(Deal.deal_data).where(Deal.id == deal_id, Deal.user_id == user_id)
                ).scalar_one_or_none()
                seen = (((current or {}).get("other_details") or {}).get("lead") or {}).get("seen_at")
                new_lead = (values["deal_data"].get("other_details") or {}).get("lead")
                if seen and isinstance(new_lead, dict) and not new_lead.get("seen_at"):
                    values["deal_data"] = copy.deepcopy(values["deal_data"])
                    values["deal_data"]["other_details"]["lead"]["seen_at"] = seen
            # bump_revision False: a step-only or no-op PUT keeps the revision (ADR-3).
            values.update(
                revision=Deal.revision + 1 if bump_revision else Deal.revision,
                updated_at=self._utc_now(),
            )
            result = db.execute(
                update(Deal)
                .where(
                    Deal.id == deal_id,
                    Deal.user_id == user_id,
                    Deal.status != DealStatus.deleted,
                    Deal.revision == expected_revision,
                    *([Deal.archived == False] if reject_archived else []),  # noqa: E712
                )
                .values(**values)
                .execution_options(synchronize_session=False)
            )
            if result.rowcount != 1:
                row = db.execute(
                    select(Deal.revision, Deal.archived).where(
                        Deal.id == deal_id,
                        Deal.user_id == user_id,
                        Deal.status != DealStatus.deleted,
                    )
                ).first()
                if row is None:
                    raise ValueError("Deal not found")
                if reject_archived and row.archived:
                    raise DealArchivedError(deal_id)
                raise RevisionConflictError(
                    deal_id,
                    expected_revision,
                    row.revision,
                )
            db.flush()
        db.commit()
        db.expire_all()
        updated = db.get(Deal, deal_id)
        if updated is None or updated.user_id != user_id:
            raise ValueError("Deal not found")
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

    # ── Slice 2: server-built snapshots and decisions (ADR-5, ADR-7) ──────────

    @staticmethod
    def _namespaced_id(namespace: str, deal_id: str, operation_id: str) -> str:
        """Stored ids are per evaluation, so a reused client UUID never collides across owners."""
        return str(uuid.uuid5(uuid.UUID(deal_id), f"{namespace}:{operation_id}"))

    @staticmethod
    def normalize_notes_and_codes(notes: Optional[str], codes) -> tuple[Optional[str], list[str]]:
        """Single normalization for replay comparison and storage (ADR-5 item 4)."""
        cleaned = notes.strip() if notes is not None else None
        return (cleaned or None), sorted(set(codes or []))

    def _load_snapshot_for_replay(self, db: Session, snapshot_id: str, deal_id: str):
        return db.get(AnalysisSnapshot, snapshot_id, populate_existing=True)

    def save_analysis_server_built(
        self,
        db: Session,
        *,
        deal_id: str,
        user_id: str,
        expected_revision: int,
        operation_id: str,
        build_payload,
        soft_cap: int = 500,
    ) -> tuple[AnalysisSnapshot, bool]:
        """Returns (snapshot, created). Replay returns the stored record and adds no event."""
        snapshot_id = self._namespaced_id("snapshot", deal_id, operation_id)

        def replay_or_conflict():
            existing = self._load_snapshot_for_replay(db, snapshot_id, deal_id)
            if existing is None:
                return None
            if existing.deal_id != deal_id or existing.assessment_revision != expected_revision \
                    or existing.payload.get("origin") != "save":
                raise IdempotencyConflictError("Idempotency key conflicts with an existing analysis")
            return existing, False

        replayed = replay_or_conflict()
        if replayed is not None:
            return replayed
        try:
            with db.begin_nested():
                self._assert_deal_revision(db, deal_id=deal_id, user_id=user_id, expected_revision=expected_revision)
                count = db.execute(
                    select(AnalysisSnapshot.id).where(AnalysisSnapshot.deal_id == deal_id)
                ).all()
                if len(count) >= soft_cap:
                    raise SnapshotLimitError(deal_id)
                deal = db.get(Deal, deal_id)
                snapshot = AnalysisSnapshot(
                    id=snapshot_id,
                    deal_id=deal_id,
                    assessment_revision=expected_revision,
                    created_at=self._utc_now(),
                    payload=build_payload(deal),
                )
                db.add(snapshot)
                db.flush()
                self._insert_activity_event(
                    db,
                    deal_id=deal_id,
                    event_type=ActivityEventType.analysis_saved,
                    source_record_id=snapshot.id,
                    expected_revision=expected_revision,
                )
                db.flush()
            return snapshot, True
        except IntegrityError:
            # Concurrent same operation_id: the nested transaction rolled back; re-run the lookup.
            replayed = replay_or_conflict()
            if replayed is None:
                raise
            return replayed

    def record_decision_with_snapshot(
        self,
        db: Session,
        *,
        deal_id: str,
        user_id: str,
        expected_revision: int,
        operation_id: str,
        decision_type: str,
        notes: Optional[str],
        acknowledged_warnings,
        build_payload,
        soft_cap: int = 500,
    ) -> tuple[DealVerdict, AnalysisSnapshot, bool]:
        """Writes snapshot, decision, and one decision_recorded event together (ADR-7)."""
        decision_id = self._namespaced_id("decision", deal_id, operation_id)
        snapshot_id = self._namespaced_id("decision-snapshot", deal_id, operation_id)
        notes_n, codes_n = self.normalize_notes_and_codes(notes, acknowledged_warnings)

        def replay_or_conflict():
            decision = db.get(DealVerdict, decision_id, populate_existing=True)
            if decision is None:
                return None
            stored = (decision.snapshot_payload or {}).get("decision", {})
            if (
                decision.deal_id != deal_id
                or decision.assessment_revision != expected_revision
                or decision.decision_type != decision_type
                or stored.get("notes") != notes_n
                or sorted(stored.get("acknowledged_warnings", [])) != codes_n
            ):
                raise IdempotencyConflictError("Idempotency key conflicts with an existing decision")
            snapshot = db.get(AnalysisSnapshot, snapshot_id, populate_existing=True)
            return decision, snapshot, False

        replayed = replay_or_conflict()
        if replayed is not None:
            return replayed
        try:
            with db.begin_nested():
                self._assert_deal_revision(db, deal_id=deal_id, user_id=user_id, expected_revision=expected_revision)
                count = db.execute(
                    select(AnalysisSnapshot.id).where(AnalysisSnapshot.deal_id == deal_id)
                ).all()
                if len(count) >= soft_cap:
                    raise SnapshotLimitError(deal_id)
                deal = db.get(Deal, deal_id)
                payload = build_payload(deal)
                snapshot = AnalysisSnapshot(
                    id=snapshot_id,
                    deal_id=deal_id,
                    assessment_revision=expected_revision,
                    created_at=self._utc_now(),
                    payload=payload,
                )
                db.add(snapshot)
                db.flush()
                evaluation = payload["results"]["evaluation"]
                metrics = {name: m["value"] if m["state"] == "available" else None
                           for name, m in evaluation.get("metrics", {}).items()}  # a Flip payload has no LTR metrics
                decision = DealVerdict(
                    id=decision_id,
                    deal_id=deal_id,
                    verdict_status=evaluation["status"],
                    monthly_cash_flow=metrics.get("monthly_cash_flow"),
                    dscr=metrics.get("dscr"),
                    cap_rate=metrics.get("cap_rate"),
                    cash_on_cash_return=metrics.get("cash_on_cash"),
                    total_cash_required=metrics.get("total_cash_required"),
                    noi=metrics.get("noi"),
                    decision_type=decision_type,
                    assessment_revision=expected_revision,
                    snapshot_payload={"decision": {
                        "type": decision_type,
                        "notes": notes_n,
                        "acknowledged_warnings": codes_n,
                    }},
                    missing_fields=list(payload["missing_fields"]),
                    outdated=False,
                    analysis_snapshot_id=snapshot.id,
                    computed_at=self._utc_now(),
                )
                db.add(decision)
                db.flush()
                self._insert_activity_event(
                    db,
                    deal_id=deal_id,
                    event_type=ActivityEventType.decision_recorded,
                    source_record_id=decision.id,
                    expected_revision=expected_revision,
                )
                db.flush()
            return decision, snapshot, True
        except IntegrityError:
            replayed = replay_or_conflict()
            if replayed is None:
                raise
            return replayed

    def local_metrics(self, db: Session) -> dict:
        """Aggregate retained local decision snapshots by UTC month."""
        stmt = select(DealVerdict)
        snapshots = db.exec(stmt).all()
        monthly: dict[str, dict[str, int]] = {}

        for snapshot in snapshots:
            # Legacy rows without a recorded decision are not decisions.
            if snapshot.decision_type not in {"pursue", "pass", "investigate_further"}:
                continue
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
                    "complete_decisions": 0,
                    "decisions_with_gaps": 0,
                },
            )
            bucket["investors"] = 1
            bucket[snapshot.decision_type] += 1
            # Use the missing list stored with the snapshot, never current inputs.
            # No snapshot or no stored list (old data) = unknown: counted in neither bucket.
            stored = db.get(AnalysisSnapshot, snapshot.analysis_snapshot_id) if snapshot.analysis_snapshot_id else None
            missing = (stored.payload or {}).get("missing_fields") if stored else None
            if not isinstance(missing, list):
                continue
            if missing:
                bucket["decisions_with_gaps"] += 1
            elif snapshot.decision_type in {"pursue", "pass"}:
                bucket["complete_decisions"] += 1

        return monthly


deal_repo = DealRepository()
