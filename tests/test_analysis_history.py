"""Service-level coverage for analysis snapshot and restore."""
import pytest

from rental_platform.models import DealProfile


def test_snapshot_contains_unmodified_input_nulls_results_and_availability():
    from rental_platform.services.analysis_history import make_snapshot

    deal = DealProfile()
    deal.verdict_inputs.rent_ready_repairs = None
    deal.verdict_inputs.monthly_other_income = 0
    snapshot = make_snapshot(deal)
    assert snapshot["schema_version"] == 1
    assert snapshot["inputs"]["profile"]["verdict_inputs"]["rent_ready_repairs"] is None
    assert snapshot["inputs"]["profile"]["verdict_inputs"]["monthly_other_income"] == 0
    assert "verdict_outputs" in snapshot["results"]
    assert snapshot["availability"]
    deal.verdict_inputs.monthly_other_income = 500
    assert snapshot["inputs"]["profile"]["verdict_inputs"]["monthly_other_income"] == 0


def test_restore_requires_complete_stored_profile_and_returns_independent_copy():
    from rental_platform.services.analysis_history import make_snapshot, restore_snapshot

    deal = DealProfile()
    snapshot = make_snapshot(deal)
    restored = restore_snapshot(snapshot)
    restored.verdict_inputs.monthly_other_income = 500
    assert snapshot["inputs"]["profile"]["verdict_inputs"]["monthly_other_income"] == 0
    del snapshot["inputs"]["profile"]["verdict_inputs"]["rent_ready_repairs"]
    with pytest.raises(ValueError):
        restore_snapshot(snapshot)
