"""Reproduce the lookup/insert race with independent real SQLite sessions."""
import uuid

import pytest
from sqlmodel import Session, SQLModel, create_engine, select

from app.models.db.activity_event import ActivityEvent
from app.models.db.analysis_snapshot import AnalysisSnapshot
from app.models.db.deal import Deal
from app.models.db.deal_verdict import DealVerdict
from app.models.db.user import User
from app.repositories.deal_repo import IdempotencyConflictError, deal_repo


@pytest.mark.parametrize("kind", ["analysis", "decision"])
@pytest.mark.parametrize("retry_kind", ["same", "different_content", "other_owner", "other_deal"])
def test_history_retry_after_initial_lookup_misses_winner(
    tmp_path, monkeypatch, kind, retry_kind,
):
    engine = create_engine(f"sqlite:///{tmp_path / 'race.db'}")
    SQLModel.metadata.create_all(engine)
    payload = {
        "schema_version": 1, "inputs": {"rent": 0}, "assumptions": {},
        "results": {}, "availability": {}, "warnings": [], "missing_fields": [],
    }
    model = AnalysisSnapshot if kind == "analysis" else DealVerdict
    operation_id = str(uuid.uuid4())
    with Session(engine) as winner, Session(engine) as retry:
        owner = User(email="owner@example.com", display_name="Owner")
        other = User(email="other@example.com", display_name="Other")
        winner.add_all([owner, other])
        winner.flush()
        deal = Deal(user_id=owner.id, deal_data={})
        second = Deal(user_id=owner.id, deal_data={})
        foreign = Deal(user_id=other.id, deal_data={})
        winner.add_all([deal, second, foreign])
        winner.commit()
        owner_id, other_id, deal_id, second_id = owner.id, other.id, deal.id, second.id
        foreign_id = foreign.id
        snapshot_id = str(uuid.uuid4())
        second_snapshot_id = str(uuid.uuid4())
        foreign_snapshot_id = str(uuid.uuid4())
        if kind == "decision":
            deal_repo.save_analysis_snapshot(
                winner, deal_id=deal_id, user_id=owner_id,
                expected_revision=1, payload=payload, snapshot_id=snapshot_id,
            )
            deal_repo.save_analysis_snapshot(
                winner, deal_id=second_id, user_id=owner_id,
                expected_revision=1, payload=payload, snapshot_id=second_snapshot_id,
            )
            deal_repo.save_analysis_snapshot(
                winner, deal_id=foreign_id, user_id=other_id,
                expected_revision=1, payload=payload, snapshot_id=foreign_snapshot_id,
            )
            winner.commit()

        def perform(session, *, user_id=owner_id, target=deal_id, changed=False):
            common = dict(
                deal_id=target, user_id=user_id, expected_revision=1,
            )
            if kind == "analysis":
                return deal_repo.save_analysis_snapshot(
                    session, **common, snapshot_id=operation_id,
                    payload={**payload, "inputs": {"rent": 1}} if changed else payload,
                )
            return deal_repo.record_decision_with_activity(
                session, **common, decision_id=operation_id,
                analysis_snapshot_id=(
                    foreign_snapshot_id if target == foreign_id
                    else second_snapshot_id if target == second_id else snapshot_id
                ),
                decision_type="pass" if changed else "pursue",
                verdict_status="Pass", snapshot_payload=payload,
                missing_fields=[], metrics={"noi": 0},
            )

        original_get = retry.get
        missed = False
        marker_id = str(uuid.uuid4())

        def commit_after_missed_lookup(entity, identity, **kwargs):
            nonlocal missed
            result = original_get(entity, identity, **kwargs)
            if entity is model and identity == operation_id and not missed:
                assert result is None
                missed = True
                # The winner commits after the loser read "absent", before
                # its INSERT. No fabricated exception: SQLite enforces the PK.
                perform(winner)
                winner.commit()
                # This unrelated caller write flushes before begin_nested.
                # Recovery must roll back only the failed savepoint.
                retry.add(Deal(
                    id=marker_id, user_id=owner_id, deal_data={"unrelated": True},
                ))
            return result

        monkeypatch.setattr(retry, "get", commit_after_missed_lookup)
        arguments = {
            "changed": retry_kind == "different_content",
            "user_id": other_id if retry_kind == "other_owner" else owner_id,
            "target": (
                foreign_id if retry_kind == "other_owner"
                else second_id if retry_kind == "other_deal" else deal_id
            ),
        }
        if retry_kind == "same":
            result = perform(retry, **arguments)
            assert result.id == operation_id
            retry.commit()
        else:
            with pytest.raises(IdempotencyConflictError) as conflict:
                perform(retry, **arguments)
            assert conflict.value.status_code == 409
        assert missed
        # Recovery must leave the caller's session usable, with no second
        # source record or event, including for rejected content/owners.
        records = retry.exec(select(model).where(model.id == operation_id)).all()
        assert len(records) == 1
        events = retry.exec(
            select(ActivityEvent).where(ActivityEvent.source_record_id == operation_id)
        ).all()
        assert len(events) == 1
        assert events[0].deal_id == deal_id
        assert all(
            event.source_record_id != operation_id
            for event in deal_repo.list_activity_events(retry, user_id=other_id)
        )
        assert records[0].deal_id == deal_id
        assert retry.get(Deal, marker_id).deal_data == {"unrelated": True}
        retry.commit()
    with Session(engine) as verify:
        assert verify.get(Deal, marker_id).deal_data == {"unrelated": True}
    engine.dispose()
