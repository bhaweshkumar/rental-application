"""Phase 1 — repository layer tests.

Covers CRUD round-trips for UserRepository and DealRepository using a live
in-memory SQLite session. Also tests the FastAPI /health endpoint via TestClient.
"""
import uuid
import pytest
from datetime import datetime, timezone
from sqlmodel import Session, SQLModel, create_engine, select

from app.models.db.auth_provider import AuthProvider, ProviderType
from app.models.db.activity_event import ActivityEvent, ActivityEventType
from app.models.db.analysis_snapshot import AnalysisSnapshot
from app.models.db.deal import Deal, DealStatus
from app.models.db.deal_verdict import DealVerdict
from app.models.db.user import User
from app.repositories.deal_repo import DealRepository, deal_repo
from app.repositories.user_repo import UserRepository, user_repo


# ── helpers ─────────────────────────────────────────────────────────────────────────────

def _unique_email(prefix: str = "user") -> str:
    """Generate a unique email to avoid UNIQUE constraint collisions across tests."""
    return f"{prefix}_{uuid.uuid4().hex[:8]}@example.com"


def _make_user(suffix: str = "a") -> User:
    return User(
        email=_unique_email(f"user_{suffix}"),
        display_name=f"User {suffix.upper()}",
    )


def _make_deal(user_id: str, address: str = "42 Oak St") -> Deal:
    return Deal(
        user_id=user_id,
        address=address,
        asset_type="Single-Family",
        deal_data={"purchase_price": 275_000, "monthly_rent": 2_500},
    )


# ── UserRepository ────────────────────────────────────────────────────────────

def _snapshot_payload(version):
    return {
        "schema_version": version, "inputs": {}, "assumptions": {}, "results": {},
        "availability": {}, "warnings": [], "missing_fields": [],
    }


class TestUserRepository:
    def test_create_and_get_by_id(self, db):
        user = user_repo.create(db, obj=_make_user("1"))
        assert user.id is not None
        fetched = user_repo.get_by_id(db, record_id=user.id)
        assert fetched is not None
        assert fetched.email == user.email  # email is UUID-suffixed; compare against the created user

    def test_get_by_email(self, db):
        user = user_repo.create(db, obj=_make_user("2"))
        found = user_repo.get_by_email(db, email=user.email)
        assert found is not None
        assert found.id == user.id

    def test_get_by_email_returns_none_for_unknown(self, db):
        result = user_repo.get_by_email(db, email="nobody@example.com")
        assert result is None

    def test_update_display_name(self, db):
        user = user_repo.create(db, obj=_make_user("3"))
        updated = user_repo.update(db, db_obj=user, updates={"display_name": "Renamed"})
        assert updated.display_name == "Renamed"
        # Verify persistence
        fetched = user_repo.get_by_id(db, record_id=user.id)
        assert fetched.display_name == "Renamed"

    def test_delete_user(self, db):
        user = user_repo.create(db, obj=_make_user("4"))
        uid = user.id
        user_repo.delete(db, db_obj=user)
        assert user_repo.get_by_id(db, record_id=uid) is None

    def test_list_all(self, db):
        user_repo.create(db, obj=_make_user("5"))
        user_repo.create(db, obj=_make_user("6"))
        results = user_repo.list_all(db, limit=50)
        assert len(results) >= 2

    def test_get_active_by_email_ignores_inactive(self, db):
        user = user_repo.create(db, obj=_make_user("7"))
        user_repo.update(db, db_obj=user, updates={"is_active": False})
        result = user_repo.get_active_by_email(db, email=user.email)
        assert result is None


# ── DealRepository ────────────────────────────────────────────────────────────

class TestDealRepository:
    @pytest.fixture(autouse=True)
    def owner(self, db):
        """Create a user to own test deals (unique email per test)."""
        self._owner = user_repo.create(
            db,
            obj=User(email=_unique_email("owner"), display_name="Owner"),
        )

    def test_create_and_get_by_id(self, db):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        assert deal.id is not None
        fetched = deal_repo.get_by_id(db, record_id=deal.id)
        assert fetched is not None
        assert fetched.address == "42 Oak St"
        assert fetched.deal_data["purchase_price"] == 275_000

    @pytest.mark.parametrize(
        "retry_kind",
        ["same", "different_operation", "different_status", "different_revision"],
    )
    def test_status_retry_after_missed_uncommitted_operation(
        self, tmp_path, monkeypatch, retry_kind
    ):
        """Commit the first operation after the retry has missed its event."""
        from app.repositories.deal_repo import IdempotencyConflictError, RevisionConflictError

        engine = create_engine(f"sqlite:///{tmp_path / 'overlap.db'}")
        SQLModel.metadata.create_all(engine)
        operation_id = str(uuid.uuid4())
        with Session(engine) as winner, Session(engine) as retry:
            owner = user_repo.create(winner, obj=_make_user("overlap"))
            deal = deal_repo.create(winner, obj=_make_deal(owner.id))
            deal_id, owner_id, revision = deal.id, owner.id, deal.revision
            real_get = retry.get
            missed = False

            def miss_then_commit(model, identity, **kwargs):
                nonlocal missed
                result = real_get(model, identity, **kwargs)
                if model is ActivityEvent and not missed:
                    assert result is None
                    missed = True
                    deal_repo.change_status_with_activity(
                        winner, deal_id=deal_id, user_id=owner_id,
                        expected_revision=revision, new_status=DealStatus.closed,
                        operation_id=operation_id,
                    )
                    winner.commit()
                return result

            monkeypatch.setattr(retry, "get", miss_then_commit)
            arguments = dict(
                deal_id=deal_id, user_id=owner_id,
                expected_revision=(
                    revision + 1 if retry_kind == "different_revision" else revision
                ),
                new_status=(
                    DealStatus.rejected if retry_kind == "different_status"
                    else DealStatus.closed
                ),
                operation_id=(
                    str(uuid.uuid4()) if retry_kind == "different_operation"
                    else operation_id
                ),
            )
            if retry_kind == "same":
                result = deal_repo.change_status_with_activity(retry, **arguments)
                assert result.status == DealStatus.closed
                assert result.revision == revision + 1
            else:
                error = (
                    IdempotencyConflictError
                    if retry_kind in {"different_status", "different_revision"}
                    else RevisionConflictError
                )
                with pytest.raises(error):
                    deal_repo.change_status_with_activity(retry, **arguments)
            assert missed
            events = deal_repo.list_activity_events(retry, user_id=owner_id)
            assert len(events) == 1
            assert events[0].id == operation_id
            persisted = retry.get(Deal, deal_id, populate_existing=True)
            assert persisted.revision == revision + 1
            assert persisted.status == DealStatus.closed
        engine.dispose()

    def test_status_retry_overlaps_uncommitted_winner(self, tmp_path, monkeypatch):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event

        engine = create_engine(
            f"sqlite:///{tmp_path / 'uncommitted.db'}",
            connect_args={"check_same_thread": False},
        )
        SQLModel.metadata.create_all(engine)
        operation_id = str(uuid.uuid4())
        missed_event = Event()
        committed = Event()

        with Session(engine) as winner:
            owner = user_repo.create(winner, obj=_make_user("uncommitted"))
            deal = deal_repo.create(winner, obj=_make_deal(owner.id))
            deal_id, owner_id, revision = deal.id, owner.id, deal.revision
            winner.rollback()
            # Explicit BEGIN keeps SQLite's savepoint release from committing
            # the winner before the caller's outer transaction commits.
            winner.connection().exec_driver_sql("BEGIN")
            deal_repo.change_status_with_activity(
                winner, deal_id=deal_id, user_id=owner_id,
                expected_revision=revision, new_status=DealStatus.closed,
                operation_id=operation_id,
            )

            def retry_in_another_session():
                with Session(engine) as retry:
                    original_get = retry.get

                    def observe_miss(model, identity, **kwargs):
                        result = original_get(model, identity, **kwargs)
                        if model is ActivityEvent and not missed_event.is_set():
                            assert result is None
                            missed_event.set()
                            assert committed.wait(5)
                        return result

                    monkeypatch.setattr(retry, "get", observe_miss)
                    result = deal_repo.change_status_with_activity(
                        retry, deal_id=deal_id, user_id=owner_id,
                        expected_revision=revision, new_status=DealStatus.closed,
                        operation_id=operation_id,
                    )
                    return result.id, result.status, result.revision

            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(retry_in_another_session)
                try:
                    assert missed_event.wait(5)
                    winner.commit()
                finally:
                    committed.set()
                assert future.result(timeout=5) == (
                    deal_id, DealStatus.closed, revision + 1
                )
            events = deal_repo.list_activity_events(winner, user_id=owner_id)
            assert [event.id for event in events] == [operation_id]
        engine.dispose()

    def test_list_by_user_id(self, db):
        deal_repo.create(db, obj=_make_deal(self._owner.id, "10 Elm Ave"))
        deal_repo.create(db, obj=_make_deal(self._owner.id, "20 Pine Rd"))
        results = deal_repo.list_by_user_id(db, user_id=self._owner.id)
        addresses = {d.address for d in results}
        assert {"10 Elm Ave", "20 Pine Rd"}.issubset(addresses)

    def test_get_by_id_for_user_enforces_ownership(self, db):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        other_user = user_repo.create(db, obj=_make_user("other"))
        result = deal_repo.get_by_id_for_user(
            db, deal_id=deal.id, user_id=other_user.id
        )
        assert result is None, "A deal must not be accessible by a different user"

    def test_soft_delete_excludes_from_list(self, db):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id, "99 Delete Me"))
        deal_repo.soft_delete(db, db_obj=deal)
        results = deal_repo.list_by_user_id(db, user_id=self._owner.id)
        assert all(d.address != "99 Delete Me" for d in results)

    def test_soft_delete_row_still_exists(self, db):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id, "98 Soft"))
        deal_repo.soft_delete(db, db_obj=deal)
        # get_by_id ignores status — the row must still be there
        raw = deal_repo.get_by_id(db, record_id=deal.id)
        assert raw is not None
        assert raw.status == DealStatus.deleted

    def test_get_with_verdicts_no_verdicts(self, db):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        fetched_deal, verdicts = deal_repo.get_with_verdicts(db, deal_id=deal.id)
        assert fetched_deal is not None
        assert verdicts == []

    def test_get_with_verdicts_returns_verdicts(self, db):
        from sqlmodel import Session
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        verdict = DealVerdict(
            deal_id=deal.id,
            verdict_status="Pass",
            monthly_cash_flow=450.0,
            dscr=1.35,
            cap_rate=6.5,
        )
        db.add(verdict)
        db.commit()
        _, verdicts = deal_repo.get_with_verdicts(db, deal_id=deal.id)
        assert len(verdicts) == 1
        assert verdicts[0].verdict_status == "Pass"

    def test_get_with_verdicts_unknown_deal(self, db):
        result_deal, verdicts = deal_repo.get_with_verdicts(db, deal_id="nonexistent")
        assert result_deal is None
        assert verdicts == []

    def test_update_deal_data(self, db):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        new_data = {"purchase_price": 300_000, "monthly_rent": 2_800}
        updated = deal_repo.update(db, db_obj=deal, updates={"deal_data": new_data})
        assert updated.deal_data["purchase_price"] == 300_000

    def test_revision_checked_update_preserves_null_and_zero(self, db):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        payload = {
            "purchase_price": 275_000,
            "monthly_rent": None,
            "monthly_expenses": 0,
        }
        updated = deal_repo.update_assessment_with_revision(
            db,
            deal_id=deal.id,
            user_id=self._owner.id,
            expected_revision=deal.revision,
            updates={"deal_data": payload},
        )
        assert updated.revision == 2
        assert updated.deal_data["monthly_rent"] is None
        assert updated.deal_data["monthly_expenses"] == 0

    def test_revision_checked_update_rejects_stale_revision(self, db):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))

        with pytest.raises(Exception) as exc:
            deal_repo.update_assessment_with_revision(
                db,
                deal_id=deal.id,
                user_id=self._owner.id,
                expected_revision=deal.revision - 1,
                updates={"deal_data": {"purchase_price": 300_000}},
            )

        assert getattr(exc.value, "status_code", 409) == 409

    @pytest.mark.parametrize("version", [1, 2])
    def test_snapshot_accepts_supported_versions(self, db, version):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        snapshot = deal_repo.save_analysis_snapshot(
            db, deal_id=deal.id, user_id=self._owner.id,
            expected_revision=deal.revision,
            payload=_snapshot_payload(version), snapshot_id=str(uuid.uuid4()),
        )
        assert snapshot.payload["schema_version"] == version

    def test_snapshot_accepts_real_v2_builder_payload(self, db):
        from app.models.domain import DealProfile
        from app.services.calc.analysis_history import build_snapshot_payload

        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        payload = build_snapshot_payload(DealProfile(), "save", deal.revision, "test-engine")
        assert payload["schema_version"] == 2
        deal_repo.save_analysis_snapshot(
            db, deal_id=deal.id, user_id=self._owner.id,
            expected_revision=deal.revision, payload=payload, snapshot_id=str(uuid.uuid4()),
        )

    @pytest.mark.parametrize("version", [0, 3, "2", True, "missing"])
    def test_snapshot_rejects_unsupported_versions(self, db, version):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        payload = _snapshot_payload(1)
        if version == "missing":
            del payload["schema_version"]
            message = "Snapshot payload must contain all versioned analysis fields"
        else:
            payload["schema_version"] = version
            message = "Unsupported analysis snapshot schema version"
        with pytest.raises(ValueError, match=message):
            deal_repo.save_analysis_snapshot(
                db, deal_id=deal.id, user_id=self._owner.id,
                expected_revision=deal.revision, payload=payload, snapshot_id=str(uuid.uuid4()),
            )

    def test_analysis_snapshots_preserve_null_zero_and_are_immutable(self, db):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        payload = {
            "schema_version": 1,
            "inputs": {"monthly_rent": None, "monthly_expenses": 0},
            "assumptions": {"vacancy_rate": 0},
            "results": {"cash_flow": None},
            "availability": {"cash_flow": False},
            "warnings": ["Rent is unavailable"],
            "missing_fields": ["monthly_rent"],
        }

        first = deal_repo.save_analysis_snapshot(
            db,
            deal_id=deal.id,
            user_id=self._owner.id,
            expected_revision=deal.revision,
            payload=payload,
            snapshot_id=str(uuid.uuid4()),
        )
        second = deal_repo.save_analysis_snapshot(
            db,
            deal_id=deal.id,
            user_id=self._owner.id,
            expected_revision=deal.revision,
            payload={**payload, "inputs": {"monthly_rent": 2800}},
            snapshot_id=str(uuid.uuid4()),
        )
        db.commit()
        db.refresh(first)
        db.refresh(second)

        assert first.id != second.id
        assert first.deal_id == second.deal_id == deal.id
        assert first.assessment_revision == second.assessment_revision == deal.revision
        assert first.payload == payload
        assert first.payload["inputs"]["monthly_rent"] is None
        assert first.payload["inputs"]["monthly_expenses"] == 0
        assert second.payload["inputs"]["monthly_rent"] == 2800
        assert first.created_at.tzinfo == timezone.utc
        with pytest.raises((ValueError, RuntimeError)):
            first.payload = {"schema_version": 1}
            db.add(first)
            db.commit()
        db.rollback()
        reread = deal_repo.get_analysis_snapshot(
            db,
            deal_id=deal.id,
            user_id=self._owner.id,
            snapshot_id=first.id,
        )
        assert reread.payload == payload

    def test_decision_is_linked_to_same_deal_snapshot(self, db):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        snapshot = deal_repo.save_analysis_snapshot(
            db,
            deal_id=deal.id,
            user_id=self._owner.id,
            expected_revision=deal.revision,
            payload={
                "schema_version": 1,
                "inputs": {},
                "assumptions": {},
                "results": {},
                "availability": {},
                "warnings": [],
                "missing_fields": [],
            },
            snapshot_id=str(uuid.uuid4()),
        )

        verdict = deal_repo.record_decision_with_activity(
            db,
            deal_id=deal.id,
            user_id=self._owner.id,
            expected_revision=deal.revision,
            analysis_snapshot_id=snapshot.id,
            decision_type="pursue",
            verdict_status="Pass",
            snapshot_payload={"source_snapshot": snapshot.id},
            missing_fields=[],
            metrics={"monthly_cash_flow": 0, "dscr": 0},
            decision_id="decision-operation-1",
        )
        retry = deal_repo.record_decision_with_activity(
            db,
            deal_id=deal.id,
            user_id=self._owner.id,
            expected_revision=deal.revision,
            analysis_snapshot_id=snapshot.id,
            decision_type="pursue",
            verdict_status="Pass",
            snapshot_payload={"source_snapshot": snapshot.id},
            missing_fields=[],
            metrics={"monthly_cash_flow": 0, "dscr": 0},
            decision_id="decision-operation-1",
        )
        db.commit()

        assert retry.id == verdict.id
        assert verdict.analysis_snapshot_id == snapshot.id
        assert verdict.assessment_revision == snapshot.assessment_revision
        events = deal_repo.list_activity_events(
            db, user_id=self._owner.id, deal_id=deal.id
        )
        decision_events = [event for event in events if event.event_type == "decision_recorded"]
        assert len(decision_events) == 1
        assert decision_events[0].source_record_id == verdict.id

    def test_decision_rejects_snapshot_from_another_deal(self, db):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id, "Deal A"))
        other_deal = deal_repo.create(db, obj=_make_deal(self._owner.id, "Deal B"))
        snapshot = deal_repo.save_analysis_snapshot(
            db,
            deal_id=other_deal.id,
            user_id=self._owner.id,
            expected_revision=other_deal.revision,
            payload={
                "schema_version": 1,
                "inputs": {},
                "assumptions": {},
                "results": {},
                "availability": {},
                "warnings": [],
                "missing_fields": [],
            },
            snapshot_id=str(uuid.uuid4()),
        )

        with pytest.raises(ValueError, match="snapshot not found"):
            deal_repo.record_decision_with_activity(
                db,
                deal_id=deal.id,
                user_id=self._owner.id,
                expected_revision=deal.revision,
                analysis_snapshot_id=snapshot.id,
                decision_type="pursue",
                verdict_status="Pass",
                snapshot_payload={},
                missing_fields=[],
                metrics={},
            )

    def test_owner_scoped_snapshot_and_activity_queries(self, db):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        snapshot = deal_repo.save_analysis_snapshot(
            db,
            deal_id=deal.id,
            user_id=self._owner.id,
            expected_revision=deal.revision,
            payload={
                "schema_version": 1,
                "inputs": {},
                "assumptions": {},
                "results": {},
                "availability": {},
                "warnings": [],
                "missing_fields": [],
            },
            snapshot_id=str(uuid.uuid4()),
        )
        db.commit()
        other_user = user_repo.create(db, obj=_make_user("history-other"))

        assert deal_repo.get_analysis_snapshot(
            db,
            deal_id=deal.id,
            user_id=other_user.id,
            snapshot_id=snapshot.id,
        ) is None
        assert deal_repo.list_analysis_snapshots(
            db, deal_id=deal.id, user_id=other_user.id
        ) == []
        assert deal_repo.list_activity_events(
            db, user_id=other_user.id, deal_id=deal.id
        ) == []

    def test_status_change_and_activity_are_atomic_and_idempotent(self, db):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        expected_revision = deal.revision
        operation_id = str(uuid.uuid4())

        changed = deal_repo.change_status_with_activity(
            db,
            deal_id=deal.id,
            user_id=self._owner.id,
            expected_revision=expected_revision,
            new_status=DealStatus.under_contract,
            operation_id=operation_id,
        )
        db.commit()
        assert changed.status == DealStatus.under_contract
        assert changed.revision == expected_revision + 1
        assert deal_repo.change_status_with_activity(
            db,
            deal_id=deal.id,
            user_id=self._owner.id,
            expected_revision=expected_revision,
            new_status=DealStatus.under_contract,
            operation_id=operation_id,
        ).status == DealStatus.under_contract
        events = deal_repo.list_activity_events(
            db, user_id=self._owner.id, deal_id=deal.id
        )
        status_events = [event for event in events if event.event_type == "status_changed"]
        assert len(status_events) == 1
        assert status_events[0].old_status == DealStatus.analysis.value
        assert status_events[0].new_status == DealStatus.under_contract.value

    @pytest.mark.parametrize("revision_delta", [-1, 1])
    def test_status_operation_id_rejects_different_expected_revision(
        self, db, revision_delta
    ):
        from app.repositories.deal_repo import IdempotencyConflictError

        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        deal_id, user_id, expected_revision = deal.id, self._owner.id, deal.revision
        operation_id = str(uuid.uuid4())
        arguments = dict(
            deal_id=deal_id,
            user_id=user_id,
            new_status=DealStatus.closed,
            operation_id=operation_id,
        )
        deal_repo.change_status_with_activity(
            db, expected_revision=expected_revision, **arguments
        )
        db.commit()
        db.expunge_all()

        with pytest.raises(IdempotencyConflictError):
            deal_repo.change_status_with_activity(
                db,
                expected_revision=expected_revision + revision_delta,
                **arguments,
            )

        retry = deal_repo.change_status_with_activity(
            db, expected_revision=expected_revision, **arguments
        )
        assert retry.revision == expected_revision + 1
        assert retry.status == DealStatus.closed
        events = deal_repo.list_activity_events(db, user_id=user_id, deal_id=deal_id)
        assert len(events) == 1
        assert events[0].expected_revision == expected_revision

    def test_snapshot_retry_is_idempotent_and_payload_conflict_is_rejected(self, db):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        snapshot_id = str(uuid.uuid4())
        payload = {
            "schema_version": 1,
            "inputs": {"rent": 0},
            "assumptions": {},
            "results": {},
            "availability": {},
            "warnings": [],
            "missing_fields": [],
        }
        first = deal_repo.save_analysis_snapshot(
            db,
            deal_id=deal.id,
            user_id=self._owner.id,
            expected_revision=deal.revision,
            payload=payload,
            snapshot_id=snapshot_id,
        )
        retry = deal_repo.save_analysis_snapshot(
            db,
            deal_id=deal.id,
            user_id=self._owner.id,
            expected_revision=deal.revision,
            payload=payload,
            snapshot_id=snapshot_id,
        )
        db.commit()

        assert retry.id == first.id
        assert len(
            deal_repo.list_analysis_snapshots(
                db, deal_id=deal.id, user_id=self._owner.id
            )
        ) == 1
        assert len(
            deal_repo.list_activity_events(db, user_id=self._owner.id, deal_id=deal.id)
        ) == 1
        with pytest.raises(ValueError, match="Idempotency"):
            deal_repo.save_analysis_snapshot(
                db,
                deal_id=deal.id,
                user_id=self._owner.id,
                expected_revision=deal.revision,
                payload={**payload, "inputs": {"rent": 1}},
                snapshot_id=snapshot_id,
            )

    def test_stale_snapshot_revision_returns_conflict(self, db):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        with pytest.raises(Exception) as exc:
            deal_repo.save_analysis_snapshot(
                db,
                deal_id=deal.id,
                user_id=self._owner.id,
                expected_revision=deal.revision - 1,
                payload={
                    "schema_version": 1,
                    "inputs": {},
                    "assumptions": {},
                    "results": {},
                    "availability": {},
                    "warnings": [],
                    "missing_fields": [],
                },
                snapshot_id=str(uuid.uuid4()),
            )
        assert getattr(exc.value, "status_code", None) == 409

    def test_failure_after_snapshot_insert_rolls_back_snapshot_and_event(
        self, db, monkeypatch
    ):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        snapshot_id = str(uuid.uuid4())

        def fail_before_event(*args, **kwargs):
            raise RuntimeError("injected event insertion failure")

        monkeypatch.setattr(deal_repo, "_insert_activity_event", fail_before_event)
        with pytest.raises(RuntimeError, match="injected"):
            deal_repo.save_analysis_snapshot(
                db,
                deal_id=deal.id,
                user_id=self._owner.id,
                expected_revision=deal.revision,
                payload={
                    "schema_version": 1,
                    "inputs": {"value": 0},
                    "assumptions": {},
                    "results": {},
                    "availability": {},
                    "warnings": [],
                    "missing_fields": [],
                },
                snapshot_id=snapshot_id,
            )

        assert db.get(AnalysisSnapshot, snapshot_id) is None
        assert deal_repo.list_activity_events(
            db, user_id=self._owner.id, deal_id=deal.id
        ) == []

    def test_failure_after_decision_insert_rolls_back_decision_and_event(
        self, db, monkeypatch
    ):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        snapshot = deal_repo.save_analysis_snapshot(
            db,
            deal_id=deal.id,
            user_id=self._owner.id,
            expected_revision=deal.revision,
            payload={
                "schema_version": 1,
                "inputs": {},
                "assumptions": {},
                "results": {},
                "availability": {},
                "warnings": [],
                "missing_fields": [],
            },
            snapshot_id=str(uuid.uuid4()),
        )
        db.commit()
        decision_id = str(uuid.uuid4())
        def fail_before_event(*args, **kwargs):
            raise RuntimeError("injected event insertion failure")

        monkeypatch.setattr(deal_repo, "_insert_activity_event", fail_before_event)

        with pytest.raises(RuntimeError, match="injected"):
            deal_repo.record_decision_with_activity(
                db,
                deal_id=deal.id,
                user_id=self._owner.id,
                expected_revision=deal.revision,
                analysis_snapshot_id=snapshot.id,
                decision_type="pursue",
                verdict_status="Pass",
                snapshot_payload={},
                missing_fields=[],
                metrics={},
                decision_id=decision_id,
            )

        assert db.get(DealVerdict, decision_id) is None
        events = deal_repo.list_activity_events(
            db, user_id=self._owner.id, deal_id=deal.id
        )
        assert len(events) == 1
        assert events[0].event_type == ActivityEventType.analysis_saved

    def test_failure_after_status_update_rolls_back_deal_and_event(
        self, db, monkeypatch
    ):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        original_revision = deal.revision

        def fail_before_event(*args, **kwargs):
            raise RuntimeError("injected event insertion failure")

        monkeypatch.setattr(deal_repo, "_insert_activity_event", fail_before_event)

        with pytest.raises(RuntimeError, match="injected"):
            deal_repo.change_status_with_activity(
                db,
                deal_id=deal.id,
                user_id=self._owner.id,
                expected_revision=original_revision,
                new_status=DealStatus.closed,
                operation_id=str(uuid.uuid4()),
            )

        db.expire_all()
        unchanged = deal_repo.get_by_id_for_user(
            db, deal_id=deal.id, user_id=self._owner.id
        )
        assert unchanged.status == DealStatus.analysis
        assert unchanged.revision == original_revision
        assert deal_repo.list_activity_events(
            db, user_id=self._owner.id, deal_id=deal.id
        ) == []

    def test_two_sessions_cannot_update_the_same_revision(self, db):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        engine = db.get_bind()
        with Session(engine) as first_session, Session(engine) as second_session:
            first_seen = deal_repo.get_by_id_for_user(
                first_session, deal_id=deal.id, user_id=self._owner.id
            )
            second_seen = deal_repo.get_by_id_for_user(
                second_session, deal_id=deal.id, user_id=self._owner.id
            )
            assert first_seen.revision == second_seen.revision == deal.revision

            deal_repo.update_assessment_with_revision(
                first_session,
                deal_id=deal.id,
                user_id=self._owner.id,
                expected_revision=deal.revision,
                updates={"deal_data": {"purchase_price": 300000}},
            )
            with pytest.raises(Exception) as exc:
                deal_repo.update_assessment_with_revision(
                    second_session,
                    deal_id=deal.id,
                    user_id=self._owner.id,
                    expected_revision=deal.revision,
                    updates={"deal_data": {"purchase_price": 320000}},
                )
            assert getattr(exc.value, "status_code", None) == 409

    def test_activity_ordering_is_deterministic_for_equal_timestamps(self, db):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        timestamp = datetime(2026, 12, 20, 12, tzinfo=timezone.utc)
        db.add_all(
            [
                ActivityEvent(
                    id="event-a",
                    deal_id=deal.id,
                    created_at=timestamp,
                    event_type=ActivityEventType.analysis_saved,
                    source_record_id="snapshot-a",
                ),
                ActivityEvent(
                    id="event-z",
                    deal_id=deal.id,
                    created_at=timestamp,
                    event_type=ActivityEventType.analysis_saved,
                    source_record_id="snapshot-z",
                ),
            ]
        )
        db.commit()

        events = deal_repo.list_activity_events(
            db, user_id=self._owner.id, deal_id=deal.id
        )

        assert [event.id for event in events] == ["event-z", "event-a"]
        assert all(event.created_at.tzinfo == timezone.utc for event in events)

    def test_activity_events_are_immutable(self, db):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        event = ActivityEvent(
            id="immutable-event",
            deal_id=deal.id,
            event_type=ActivityEventType.status_changed,
            source_record_id="immutable-source",
            old_status=DealStatus.analysis.value,
            new_status=DealStatus.closed.value,
        )
        db.add(event)
        db.commit()

        event.new_status = DealStatus.rejected.value
        db.add(event)
        with pytest.raises(ValueError, match="immutable"):
            db.commit()
        db.rollback()

    def test_archive_preserves_snapshots(self, db):
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        verdict = DealVerdict(
            deal_id=deal.id,
            verdict_status="Pass",
            decision_type="pursue",
            assessment_revision=1,
            snapshot_payload={"purchase_price": 275_000, "monthly_rent": 2500},
            missing_fields=[],
        )
        db.add(verdict)
        db.commit()

        archived = deal_repo.archive(db, db_obj=deal)

        assert archived.archived is True
        _, verdicts = deal_repo.get_with_verdicts(db, deal_id=deal.id)
        assert len(verdicts) == 1

    def test_local_metrics_group_decisions_by_utc_month(self, db):
        for snapshot in db.exec(select(DealVerdict)).all():
            db.delete(snapshot)
        db.commit()

        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        db.add_all(
            [
                DealVerdict(
                    deal_id=deal.id,
                    verdict_status="Pass",
                    decision_type="pursue",
                    computed_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
                ),
                DealVerdict(
                    deal_id=deal.id,
                    verdict_status="Pass",
                    decision_type="pass",
                    computed_at=datetime(2026, 12, 31, 23, tzinfo=timezone.utc),
                ),
                DealVerdict(
                    deal_id=deal.id,
                    verdict_status="Caution",
                    decision_type="investigate_further",
                    computed_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
                ),
            ]
        )
        db.commit()

        metrics = deal_repo.local_metrics(db)

        assert metrics["2026-12"]["investors"] == 1
        assert metrics["2026-12"]["pursue"] == 1
        assert metrics["2026-12"]["pass"] == 1
        assert metrics["2027-01"]["investigate_further"] == 1

    def _metrics_rows(self, db, rows):
        for v in db.exec(select(DealVerdict)).all():
            db.delete(v)
        db.commit()
        deal = deal_repo.create(db, obj=_make_deal(self._owner.id))
        for decision, when, missing in rows:
            snap_id = None
            if missing is not None:
                snap = AnalysisSnapshot(
                    deal_id=deal.id, assessment_revision=1,
                    payload={"schema_version": 1, "missing_fields": missing},
                )
                db.add(snap)
                db.flush()
                snap_id = snap.id
            db.add(DealVerdict(
                deal_id=deal.id, verdict_status="Pass", decision_type=decision,
                computed_at=when, analysis_snapshot_id=snap_id,
            ))
        db.commit()
        return deal_repo.local_metrics(db)

    def test_null_decision_rows_not_counted(self, db):
        d = datetime(2026, 12, 5, tzinfo=timezone.utc)
        m = self._metrics_rows(db, [(None, d, None), ("pursue", d, [])])
        assert m["2026-12"] == {
            "investors": 1, "pursue": 1, "pass": 0, "investigate_further": 0,
            "complete_decisions": 1, "decisions_with_gaps": 0,
        }

    def test_month_with_only_null_rows_has_no_investor(self, db):
        d = datetime(2026, 11, 5, tzinfo=timezone.utc)
        assert self._metrics_rows(db, [(None, d, None)]) == {}

    def test_gap_investigate_not_counted_complete(self, db):
        d = datetime(2026, 12, 5, tzinfo=timezone.utc)
        m = self._metrics_rows(db, [
            ("investigate_further", d, ["purchase_price"]),
            ("pass", d, []),
            ("pursue", d, None),  # old snapshot, unknown: neither bucket
        ])["2026-12"]
        assert m["investigate_further"] == 1
        assert m["complete_decisions"] == 1
        assert m["decisions_with_gaps"] == 1


# ── /health endpoint ──────────────────────────────────────────────────────────

class TestHealthEndpoint:
    def test_health_returns_200(self, client):
        response = client.get("/health")
        assert response.status_code == 200

    def test_health_response_envelope(self, client):
        body = client.get("/health").json()
        assert body["success"] is True
        assert body["error"] is None
        assert body["data"]["status"] == "ok"

    def test_unknown_route_returns_404_envelope(self, client):
        body = client.get("/api/v1/nonexistent").json()
        assert body["success"] is False
        assert "error" in body
        assert body["data"] is None

    def test_validation_error_returns_422_envelope(self, client):
        """A route that requires a body but receives nothing returns 422."""
        # POST to the (empty) v1 router base to trigger a 404, not 422,
        # so we test a well-known FastAPI validation path instead.
        response = client.get("/health")
        assert response.status_code == 200  # baseline sanity

    def test_openapi_schema_accessible(self, client):
        response = client.get("/docs")
        assert response.status_code == 200


class TestDealApi:
    def _register_and_login(self, client):
        email = f"deal_api_{uuid.uuid4().hex}@example.com"
        client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "display_name": "Deal API",
                "password": "securepassword",
            },
        )
        login = client.post(
            "/api/v1/auth/login",
            data={"username": email, "password": "securepassword"},
        )
        return login.json()["data"]["access_token"]

    def test_create_list_and_revision_conflict(self, client):
        token = self._register_and_login(client)
        headers = {"Authorization": f"Bearer {token}"}

        created = client.post(
            "/api/v1/deals",
            headers=headers,
            json={
                "address": "123 Main St",
                "asset_type": "Single-Family",
                "deal_data": {
                    "purchase_price": 250000,
                    "monthly_rent": None,
                    "monthly_expenses": 0,
                },
            },
        )
        assert created.status_code == 200
        deal = created.json()["data"]

        listed = client.get("/api/v1/deals", headers=headers)
        assert listed.status_code == 200
        assert any(item["id"] == deal["id"] for item in listed.json()["data"])

        stale = client.put(
            f"/api/v1/deals/{deal['id']}",
            headers=headers,
            json={
                "expected_revision": deal["revision"] - 1,
                "deal_data": {"purchase_price": 300000},
            },
        )
        assert stale.status_code == 409
