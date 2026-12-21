import json
from datetime import datetime
from uuid import UUID

import pytest
from rental_platform.services import crm_service
from rental_platform.services.crm_service import (
    DEAL_STATUSES,
    group_deals_by_status,
    import_legacy_deals,
    normalize_deal_status,
    save_deals,
    save_deal_profile,
    load_deals,
    update_deal_status,
)
from rental_platform.models import DealProfile, PropertyDetails
from rental_platform.services.market_service import apply_market_assumptions


@pytest.mark.parametrize("operation", ["save", "status"])
def test_local_write_checks_provenance_under_cross_process_lock(tmp_path, operation):
    import sqlite3
    path = tmp_path / "deals.json"
    deal = DealProfile(id="local")
    save_deals([deal], str(path))
    before = path.read_bytes()

    def deny_imported_record():
        with sqlite3.connect(str(path.resolve()) + ".rental-lock.sqlite3", timeout=0) as other:
            with pytest.raises(sqlite3.OperationalError, match="locked"):
                other.execute("BEGIN IMMEDIATE")
        raise ValueError("Already imported")

    with pytest.raises(ValueError, match="Already imported"):
        if operation == "save":
            save_deal_profile(deal, str(path), before_write=deny_imported_record)
        else:
            update_deal_status(str(path), deal.id, "Closed", before_write=deny_imported_record)
    assert path.read_bytes() == before


def test_local_status_waits_for_other_process_and_preserves_its_fields(tmp_path):
    from concurrent.futures import ThreadPoolExecutor, TimeoutError
    import subprocess
    import sys

    path = tmp_path / "deals.json"
    save_deals([DealProfile(id="local")], str(path))
    writer = subprocess.Popen([sys.executable, "-c", """
import json, sqlite3, sys
from pathlib import Path
path = Path(sys.argv[1])
connection = sqlite3.connect(str(path.resolve()) + ".rental-lock.sqlite3")
connection.execute("BEGIN IMMEDIATE")
print("locked", flush=True)
sys.stdin.readline()
records = json.loads(path.read_text())
records[0]["concurrent_unknown"] = 0
path.write_text(json.dumps(records))
connection.close()
""", str(path)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        assert writer.stdout.readline().strip() == "locked"
        with ThreadPoolExecutor(max_workers=1) as executor:
            update = executor.submit(update_deal_status, str(path), "local", "Closed")
            try:
                with pytest.raises(TimeoutError):
                    update.result(timeout=0.25)
            finally:
                writer.stdin.write("\n")
                writer.stdin.flush()
            update.result(timeout=10)
        record = json.loads(path.read_text())[0]
        assert record["status"] == "Closed"
        assert record["concurrent_unknown"] == 0
        assert len(record["other_details"]["_rental_activity"]["events"]) == 1
    finally:
        writer.communicate(timeout=10)
    assert writer.returncode == 0


def test_source_lock_is_released_when_process_exits(tmp_path):
    import subprocess
    import sys
    from backend.app.services.local_deal_source import source_lock

    path = tmp_path / "deals.json"
    process = subprocess.Popen([sys.executable, "-c", """
import sys
from pathlib import Path
from backend.app.services.local_deal_source import source_lock
with source_lock(Path(sys.argv[1])):
    print("locked", flush=True)
    sys.stdin.readline()
""", str(path)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        assert process.stdout.readline().strip() == "locked"
        process.terminate()
        process.wait(timeout=10)
        with source_lock(path):
            pass
    finally:
        if process.poll() is None:
            process.terminate()
        process.communicate(timeout=10)


@pytest.mark.parametrize("operation", ["save", "status", "replace_all"])
def test_local_writes_update_canonical_source_without_replacing_symlink(tmp_path, operation):
    source = tmp_path / "canonical.json"
    alias = tmp_path / "deals.json"
    profile = DealProfile(id="local")
    save_deals([profile], str(source))
    alias.symlink_to(source)

    profile.status = "Closed"
    if operation == "save":
        save_deal_profile(profile, str(alias))
    elif operation == "status":
        update_deal_status(str(alias), profile.id, "Closed")
    else:
        save_deals([profile], str(alias))

    assert alias.is_symlink()
    assert load_deals(str(source))[0].status == "Closed"

def test_save_and_load_deals(tmp_path):
    """Tests that deals can be saved to and loaded from a JSON file."""
    # 1. Create some sample deals
    deal1 = DealProfile(property_details=PropertyDetails(address="123 Main St"))
    deal2 = DealProfile(property_details=PropertyDetails(address="456 Oak Ave"))
    deals_to_save = [deal1, deal2]

    filepath = tmp_path / "deals.json"

    # 2. Save the deals
    save_deals(deals_to_save, str(filepath))

    # 3. Check if file was created and has content
    assert filepath.exists()
    assert filepath.read_text() != ""

    # 4. Load the deals back
    loaded_deals = load_deals(str(filepath))

    # 5. Assert the loaded deals match the original ones
    assert len(loaded_deals) == 2
    assert loaded_deals[0].property_details.address == "123 Main St"
    assert loaded_deals[1].property_details.address == "456 Oak Ave"
    assert loaded_deals[0].id == deal1.id

def test_load_deals_non_existent_file():
    """Tests that loading from a non-existent file returns an empty list."""
    loaded_deals = load_deals("non_existent_file.json")
    assert loaded_deals == []


def test_round_trip_restores_verdict_expenses_and_nested_market(tmp_path):
    deal = DealProfile()
    deal.verdict_inputs.monthly_rent = 2300
    deal.expense_line_items.annual_insurance = 1234
    deal.verdict_outputs.noi = -50
    deal.property_details.vacancy_override = 9.5
    apply_market_assumptions(deal)
    deal.acquisition_details.refi_ltv_pct = 65
    path = tmp_path / "deals.json"
    save_deals([deal], str(path))
    loaded = load_deals(str(path))[0]
    assert loaded == deal
    assert loaded.market_assumptions.state_risk.risk_level == "Unknown"
    imported = import_legacy_deals(str(path)).deals[0]
    assert imported == deal


def test_import_legacy_deals_preserves_source_and_reports_mixed_results(tmp_path):
    source = tmp_path / "legacy.json"
    source.write_text(
        json.dumps(
            [
                {"id": "deal-new", "property_details": {"address": "123 Main St"}, "unknown_field": "keep"},
                {"id": "deal-existing", "property_details": {"address": "456 Oak Ave"}},
                {"id": "deal-bad"},
                "not-a-record",
            ]
        ),
        encoding="utf-8",
    )
    original = source.read_bytes()

    result = import_legacy_deals(
        str(source),
        existing_ids={"deal-existing"},
    )

    assert source.read_bytes() == original
    assert result.imported == 1
    assert result.skipped == 1
    assert result.failed == 2
    assert result.deals[0].other_details["unknown_field"] == "keep"


def test_phase4_status_helpers_normalize_and_group_deals():
    analysis = DealProfile(id="analysis", status="Analysis")
    contracted = DealProfile(id="contracted", status="Under Contract")
    closed = DealProfile(id="closed", status="Closed")
    rejected = DealProfile(id="rejected", status="Rejected")
    unknown = DealProfile(id="unknown", status="Lost")

    assert DEAL_STATUSES == (
        "Analysis",
        "Under Contract",
        "Closed",
        "Rejected",
    )
    assert normalize_deal_status("Lost") == "Analysis"

    grouped = group_deals_by_status(
        [analysis, contracted, closed, rejected, unknown]
    )
    assert [deal.id for deal in grouped["Analysis"]] == ["analysis", "unknown"]
    assert [deal.id for deal in grouped["Under Contract"]] == ["contracted"]
    assert [deal.id for deal in grouped["Closed"]] == ["closed"]
    assert [deal.id for deal in grouped["Rejected"]] == ["rejected"]


def test_update_deal_status_persists_and_preserves_fields(tmp_path):
    deal = DealProfile(id="deal-1", status="Analysis")
    deal.property_details.address = "123 Main St"
    deal.acquisition_details.purchase_price = 250000
    filepath = tmp_path / "deals.json"
    save_deals([deal], str(filepath))

    update_deal_status(str(filepath), "deal-1", "Under Contract")

    loaded = load_deals(str(filepath))[0]
    assert loaded.status == "Under Contract"
    assert loaded.id == "deal-1"
    assert loaded.property_details.address == "123 Main St"
    assert loaded.acquisition_details.purchase_price == 250000


def test_update_deal_status_rejects_unknown_status(tmp_path):
    filepath = tmp_path / "deals.json"
    save_deals([DealProfile(id="deal-1")], str(filepath))

    with pytest.raises(ValueError, match="Invalid deal status"):
        update_deal_status(str(filepath), "deal-1", "Lost")


def test_load_deals_normalizes_unknown_persisted_status(tmp_path):
    filepath = tmp_path / "deals.json"
    filepath.write_text(
        json.dumps([{"id": "deal-1", "status": "Lost", "property_details": {}}]),
        encoding="utf-8",
    )

    loaded = load_deals(str(filepath))

    assert loaded[0].status == "Analysis"


def test_save_deal_profile_adds_and_updates_by_stable_id(tmp_path):
    filepath = tmp_path / "deals.json"
    first = DealProfile(id="deal-1", status="Analysis")
    first.property_details.address = "123 Main St"
    save_deal_profile(first, str(filepath))

    updated = DealProfile(id="deal-1", status="Closed")
    updated.property_details.address = "456 Oak Ave"
    save_deal_profile(updated, str(filepath))
    save_deal_profile(DealProfile(id="deal-2", status="Under Contract"), str(filepath))

    loaded = load_deals(str(filepath))
    assert [deal.id for deal in loaded] == ["deal-1", "deal-2"]
    assert loaded[0].status == "Closed"
    assert loaded[0].property_details.address == "456 Oak Ave"
    assert loaded[1].status == "Under Contract"


def test_save_deals_preserves_existing_file_when_serialization_fails(
    tmp_path,
    monkeypatch,
):
    filepath = tmp_path / "deals.json"
    original = [{"id": "existing", "status": "Closed"}]
    filepath.write_text(json.dumps(original), encoding="utf-8")
    before = filepath.read_bytes()

    def fail_dump(*args, **kwargs):
        raise TypeError("cannot serialize")

    monkeypatch.setattr(
        "rental_platform.services.crm_service.json.dump",
        fail_dump,
    )

    with pytest.raises(TypeError, match="cannot serialize"):
        save_deals([DealProfile(id="new")], str(filepath))

    assert filepath.read_bytes() == before


def test_status_change_records_event_and_preserves_unknown_fields(tmp_path):
    filepath = tmp_path / "deals.json"
    record = {
        "id": "deal-1",
        "status": "Analysis",
        "property_details": {"address": "123 Main St"},
        "unknown": {"keep": 0},
        "other_details": {"note": "keep"},
    }
    filepath.write_text(json.dumps([record]), encoding="utf-8")

    update_deal_status(str(filepath), "deal-1", "Closed")

    result = json.loads(filepath.read_text(encoding="utf-8"))
    assert result[0]["status"] == "Closed"
    assert result[0]["unknown"] == {"keep": 0}
    assert result[0]["other_details"]["note"] == "keep"
    activity = result[0]["other_details"]["_rental_activity"]
    assert activity["version"] == 1
    event = activity["events"][0]
    UUID(event["id"])
    assert datetime.fromisoformat(event["created_at"]).utcoffset().total_seconds() == 0
    assert (event["event_type"], event["old_status"], event["new_status"]) == (
        "status_changed", "Analysis", "Closed"
    )
    assert crm_service.load_deals_strict(str(filepath))[0].status == "Closed"


def test_status_update_rejects_malformed_file_without_overwrite(tmp_path):
    filepath = tmp_path / "deals.json"
    filepath.write_bytes(b'[{broken')
    with pytest.raises(json.JSONDecodeError):
        update_deal_status(str(filepath), "deal-1", "Closed")
    assert filepath.read_bytes() == b'[{broken'


@pytest.mark.parametrize("records", [
    [{"status": "Analysis"}],
    [{"id": "same"}, {"id": "same"}],
])
def test_strict_read_rejects_missing_or_duplicate_ids(tmp_path, records):
    filepath = tmp_path / "deals.json"
    filepath.write_text(json.dumps(records), encoding="utf-8")
    original = filepath.read_bytes()

    with pytest.raises(ValueError):
        crm_service.load_deals_strict(str(filepath))

    assert filepath.read_bytes() == original


def test_status_update_preserves_file_when_rename_fails(tmp_path, monkeypatch):
    filepath = tmp_path / "deals.json"
    save_deals([DealProfile(id="deal-1")], str(filepath))
    before = filepath.read_bytes()

    def fail_replace(*args):
        raise OSError("rename failed")

    monkeypatch.setattr("rental_platform.services.crm_service.os.replace", fail_replace)
    with pytest.raises(OSError, match="rename failed"):
        update_deal_status(str(filepath), "deal-1", "Closed")
    assert filepath.read_bytes() == before


def test_saving_stale_deal_preserves_recorded_status_activity(tmp_path):
    filepath = tmp_path / "deals.json"
    deal = DealProfile(id="deal-1", status="Analysis")
    save_deal_profile(deal, str(filepath))
    update_deal_status(str(filepath), deal.id, "Closed")
    deal.status = "Under Contract"

    save_deal_profile(deal, str(filepath))

    saved = load_deals(str(filepath))[0]
    events = saved.other_details["_rental_activity"]["events"]
    assert [(event["old_status"], event["new_status"]) for event in events] == [
        ("Analysis", "Closed"), ("Closed", "Under Contract")
    ]