"""Provider provenance on evaluations (REQ-521 to REQ-524)."""
from datetime import datetime, timedelta, timezone

import pytest

from app.services.providers.base import asset_type_suggestion
from tests.test_evaluation_decisions_api import FILLED, URL, _create, _filled, _put, _save, h_fixture  # noqa: F401

h = h_fixture
NOW = datetime.now(timezone.utc).isoformat()


def _src(value, **extra):
    return {"provider": "RentCast", "retrieved_at": NOW, "value": value, **extra}


def _get(client, h, eid):
    return client.get(f"{URL}/{eid}", headers=h).json()["data"]


@pytest.mark.parametrize("raw,want", [
    ("Single Family", "Single-Family"), ("Condo", "Condo"), ("Townhouse", "Townhome"),
    ("Multi-Family", None), ("Apartment", None), ("Manufactured", None), ("Land", None), (None, None),
])
def test_asset_type_mapping(raw, want):
    assert asset_type_suggestion(raw) == want


def test_accept_live_entry_and_output(client, h):
    eid, rev = _filled(client, h)
    r = _put(client, h, eid, rev, {"income": {"monthly_rent": 2500}, "provider_sources": {"monthly_rent": _src(2500, range_low=2300, range_high=2700)}})
    assert r.status_code == 200, r.text
    ps = r.json()["data"]["inputs"]["provider_sources"]
    assert ps["monthly_rent"]["value"] == 2500 and ps["monthly_rent"]["range_high"] == 2700
    assert _get(client, h, eid)["inputs"]["provider_sources"] == ps
    snap = _save(client, h, eid, r.json()["data"]["revision"]).json()["data"]
    assert snap["payload"]["inputs"]["evaluation"]["provider_sources"]["monthly_rent"]["value"] == 2500
    assert snap["payload"]["schema_version"] == 2


def test_no_sources_means_empty_detail_and_no_snapshot_key(client, h):
    eid, rev = _filled(client, h)
    assert _get(client, h, eid)["inputs"]["provider_sources"] == {}
    snap = _save(client, h, eid, rev).json()["data"]
    assert "provider_sources" not in snap["payload"]["inputs"]["evaluation"]


def test_mismatch_is_422_and_stores_nothing(client, h):
    eid, rev = _filled(client, h)
    r = _put(client, h, eid, rev, {"income": {"monthly_rent": 2600}, "provider_sources": {"monthly_rent": _src(2500)}})
    assert r.status_code == 422
    d = _get(client, h, eid)
    assert d["revision"] == rev and d["inputs"]["income"]["monthly_rent"] == 2400 and d["inputs"]["provider_sources"] == {}


def test_same_update_arv_and_asset_type(client, h):
    eid, rev = _filled(client, h)
    r = _put(client, h, eid, rev, {"value_add": {"arv": 300000}, "property": {"asset_type": "Condo"},
                                   "provider_sources": {"arv": _src(300000, range_low=280000, range_high=320000), "asset_type": _src("Condo")}})
    assert r.status_code == 200, r.text
    assert set(r.json()["data"]["inputs"]["provider_sources"]) == {"arv", "asset_type"}


@pytest.mark.parametrize("entry", [
    {"provider": "Zillow"},
    {"retrieved_at": "2999-01-01T00:00:00+00:00"},  # fixed future date: a collection-time "now + 6 min" went stale in long runs
    {"retrieved_at": "2026-01-01T00:00:00"},
    {"range_low": 3, "range_high": 2},
    {"range_low": -1},
    {"extra": 1},
])
def test_invalid_entry(client, h, entry):
    eid, rev = _filled(client, h)
    r = _put(client, h, eid, rev, {"provider_sources": {"monthly_rent": _src(2400) | entry}})
    assert r.status_code == 422


def test_future_within_five_minutes_ok(client, h):
    eid, rev = _filled(client, h)
    soon = (datetime.now(timezone.utc) + timedelta(minutes=3)).isoformat()
    assert _put(client, h, eid, rev, {"provider_sources": {"monthly_rent": _src(2400) | {"retrieved_at": soon}}}).status_code == 200


def test_range_only_for_rent_and_arv(client, h):
    eid, rev = _filled(client, h)
    r = _put(client, h, eid, rev, {"provider_sources": {"sq_ft": _src(1500, range_low=1)}})
    assert r.status_code == 422


def test_unknown_key_rejected(client, h):
    eid, rev = _filled(client, h)
    assert _put(client, h, eid, rev, {"provider_sources": {"arv_x": _src(1)}}).status_code == 422


def test_null_removes(client, h):
    eid, rev = _filled(client, h)
    rev = _put(client, h, eid, rev, {"provider_sources": {"monthly_rent": _src(2400)}}).json()["data"]["revision"]
    r = _put(client, h, eid, rev, {"provider_sources": {"monthly_rent": None}}).json()["data"]
    assert r["inputs"]["provider_sources"] == {}


def test_stale_on_edit_and_clear_hidden_and_dropped(client, h):
    eid, rev = _filled(client, h)
    rev = _put(client, h, eid, rev, {"value_add": {"arv": 300000}, "provider_sources": {"arv": _src(300000), "monthly_rent": _src(2400)}}).json()["data"]["revision"]
    r = _put(client, h, eid, rev, {"income": {"monthly_rent": 2450}}).json()["data"]
    assert set(r["inputs"]["provider_sources"]) == {"arv"}
    r = _put(client, h, eid, r["revision"], {"value_add": {"arv": None}}).json()["data"]
    assert r["inputs"]["provider_sources"] == {}
    # editing back to the old value does not revive a dropped entry
    r = _put(client, h, eid, r["revision"], {"income": {"monthly_rent": 2400}, "value_add": {"arv": 300000}}).json()["data"]
    assert r["inputs"]["provider_sources"] == {}


def test_results_and_old_snapshot_unchanged(client, h):
    eid, rev = _filled(client, h)
    before = _get(client, h, eid)
    old = _save(client, h, eid, rev).json()["data"]
    r = _put(client, h, eid, rev, {"provider_sources": {"monthly_rent": _src(2400)}}).json()["data"]
    assert r["results"] == before["results"]
    got = client.get(f"{URL}/{eid}/analyses/{old['id']}", headers=h)
    assert got.status_code == 200 and "provider_sources" not in got.json()["data"]["payload"]["inputs"]["evaluation"]


def test_provenance_only_changes_never_bump_revision(client, h):
    eid, rev = _filled(client, h)
    r = _put(client, h, eid, rev, {"provider_sources": {"monthly_rent": _src(2400)}}).json()["data"]
    assert r["revision"] == rev and "monthly_rent" in r["inputs"]["provider_sources"]
    r = _put(client, h, eid, rev, {"provider_sources": {"monthly_rent": None}}).json()["data"]
    assert r["revision"] == rev and r["inputs"]["provider_sources"] == {}


def test_stale_drop_and_decision_not_outdated(client, h):
    from tests.test_evaluation_decisions_api import _decide
    eid, rev = _filled(client, h)
    rev = _put(client, h, eid, rev, {"provider_sources": {"monthly_rent": _src(2400)}}).json()["data"]["revision"]
    d = _decide(client, h, eid, rev)
    assert d.status_code == 200, d.text
    _put(client, h, eid, rev, {"provider_sources": {"monthly_rent": None}})
    assert not client.get(f"{URL}/{eid}/decisions/{d.json()['data']['id']}", headers=h).json()["data"]["outdated"]
    # a real input change still bumps
    assert _put(client, h, eid, rev, {"income": {"monthly_rent": 2401}}).json()["data"]["revision"] == rev + 1


@pytest.mark.parametrize("key,value", [
    ("sq_ft", 1500.0), ("sq_ft", True), ("sq_ft", "1500"), ("year_built", 1995.5), ("monthly_rent", True),
    ("monthly_rent", "2400"), ("arv", None), ("asset_type", 1), ("asset_type", True),
])
def test_value_types_per_key(client, h, key, value):
    eid, rev = _filled(client, h)
    assert _put(client, h, eid, rev, {"provider_sources": {key: _src(value)}}).status_code == 422


def test_int_value_matching_stored_and_float_money_ok(client, h):
    eid, rev = _filled(client, h)
    r = _put(client, h, eid, rev, {"provider_sources": {"sq_ft": _src(1500), "monthly_rent": _src(2400.0)}})
    assert r.status_code == 200, r.text


def test_offset_timestamp_rejected(client, h):
    eid, rev = _filled(client, h)
    assert _put(client, h, eid, rev, {"provider_sources": {"monthly_rent": _src(2400) | {"retrieved_at": "2026-12-24T10:00:00+05:30"}}}).status_code == 422


def test_range_on_disallowed_key_with_both_bounds(client, h):
    eid, rev = _filled(client, h)
    assert _put(client, h, eid, rev, {"provider_sources": {"sq_ft": _src(1500, range_low=1, range_high=2)}}).status_code == 422


def test_mismatch_with_other_valid_field_stores_nothing_and_is_structured(client, h):
    eid, rev = _filled(client, h)
    r = _put(client, h, eid, rev, {"purchase_price": 190000, "income": {"monthly_rent": 2600}, "provider_sources": {"monthly_rent": _src(2500)}})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "PROVIDER_SOURCE_MISMATCH"
    assert r.json()["error"]["detail"][0] == {"code": "PROVIDER_SOURCE_MISMATCH", "field": "monthly_rent", "message": "The applied provider value no longer matches the field."}
    d = _get(client, h, eid)
    assert d["inputs"]["purchase_price"] == 200000 and d["revision"] == rev


def test_stale_drop_in_stored_data_and_versions(client, h):
    from sqlmodel import Session
    from app.database import engine
    from app.models.db.deal import Deal
    eid, rev = _filled(client, h)
    rev = _put(client, h, eid, rev, {"provider_sources": {"monthly_rent": _src(2400)}}).json()["data"]["revision"]
    snap = _save(client, h, eid, rev).json()["data"]
    assert snap["payload"]["schema_version"] == 2
    assert snap["payload"]["inputs"]["evaluation"]["provider_sources"]
    from app.services.evaluation_service import ENGINE_VERSION
    assert ENGINE_VERSION == "2026.12.12"
    _put(client, h, eid, rev, {"income": {"monthly_rent": 2450}})
    with Session(engine) as s:
        deal = s.get(Deal, eid)
        assert "provider_sources" not in deal.deal_data["other_details"]
