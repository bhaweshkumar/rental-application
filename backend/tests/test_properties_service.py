"""REQ-3102, REQ-3104, REQ-3105: unit-status rules, listing lifecycle, days on market (service level)."""
import uuid
from datetime import date

import pytest

from app.repositories.property_repo import UnitLabelTaken, property_repo as repo
from app.services import property_service as svc

TODAY = date(2026, 12, 28)


@pytest.fixture
def uid() -> str:
    return str(uuid.uuid4())


def _unit(db, uid, label="Unit 1"):
    prop = repo.create_property(db, user_id=uid, name="Home", address="1 Main St")
    return repo.create_unit(db, user_id=uid, property_id=prop.id, label=label)


def _list(db, uid, unit, rent=1500.0, available=date(2026, 12, 1)):
    return svc.create_listing(db, user_id=uid, unit_id=unit.id, asking_rent=rent, available_on=available, channels=["Zillow"], description=None, today=TODAY)


def test_days_on_market_same_day_is_zero():
    assert svc.days_on_market(TODAY, TODAY, TODAY) == 0


def test_days_on_market_active_uses_today_and_never_negative():
    assert svc.days_on_market(date(2026, 12, 18), None, TODAY) == 10
    assert svc.days_on_market(date(2026, 12, 30), None, TODAY) == 0  # start in the future clamps to zero
    assert svc.days_on_market(date(2026, 12, 1), date(2026, 12, 11), TODAY) == 10


def test_create_listing_sets_unit_listed(db, uid):
    unit = _unit(db, uid)
    listing = _list(db, uid, unit)
    db.refresh(unit)
    assert listing.status == "active" and listing.started_on == TODAY and unit.status == "listed"


def test_second_active_listing_conflicts(db, uid):
    unit = _unit(db, uid)
    _list(db, uid, unit)
    with pytest.raises(svc.ListingConflict):
        _list(db, uid, unit)


def test_listing_on_leased_or_offline_unit_is_invalid(db, uid):
    unit = _unit(db, uid)
    repo.set_unit_status(db, unit=unit, status="offline")
    with pytest.raises(svc.InvalidState):
        _list(db, uid, unit)


def test_asking_rent_must_be_positive(db, uid):
    unit = _unit(db, uid)
    with pytest.raises(svc.InvalidInput):
        _list(db, uid, unit, rent=0)


def test_end_listing_rented_sets_leased(db, uid):
    unit = _unit(db, uid)
    listing = _list(db, uid, unit)
    ended = svc.end_listing(db, user_id=uid, listing_id=listing.id, reason="rented", today=TODAY)
    db.refresh(unit)
    assert ended.status == "ended" and ended.ended_on == TODAY and ended.end_reason == "rented" and unit.status == "leased"


@pytest.mark.parametrize("reason", ["withdrawn", "expired"])
def test_end_listing_other_reasons_set_vacant(db, uid, reason):
    unit = _unit(db, uid)
    listing = _list(db, uid, unit)
    svc.end_listing(db, user_id=uid, listing_id=listing.id, reason=reason, today=TODAY)
    db.refresh(unit)
    assert unit.status == "vacant"


def test_end_already_ended_raises_and_changes_nothing(db, uid):
    unit = _unit(db, uid)
    listing = _list(db, uid, unit)
    svc.end_listing(db, user_id=uid, listing_id=listing.id, reason="withdrawn", today=TODAY)
    with pytest.raises(svc.ListingNotActive):
        svc.end_listing(db, user_id=uid, listing_id=listing.id, reason="rented", today=TODAY)
    db.refresh(unit)
    assert unit.status == "vacant"


def test_end_reason_must_be_known(db, uid):
    unit = _unit(db, uid)
    listing = _list(db, uid, unit)
    with pytest.raises(svc.InvalidInput):
        svc.end_listing(db, user_id=uid, listing_id=listing.id, reason="sold", today=TODAY)


def test_other_users_listing_is_not_found(db, uid):
    unit = _unit(db, uid)
    listing = _list(db, uid, unit)
    with pytest.raises(svc.NotFound):
        svc.end_listing(db, user_id=str(uuid.uuid4()), listing_id=listing.id, reason="rented", today=TODAY)


def test_unit_label_unique_per_property_case_insensitive(db, uid):
    prop = repo.create_property(db, user_id=uid, name="Home", address="1 Main St")
    repo.create_unit(db, user_id=uid, property_id=prop.id, label="Unit 1")
    with pytest.raises(UnitLabelTaken):
        repo.create_unit(db, user_id=uid, property_id=prop.id, label="UNIT 1")
    repo.create_unit(db, user_id=uid, property_id=prop.id, label="Unit 2")


def test_rent_change_recorded_not_overwritten(db, uid):
    unit = _unit(db, uid)
    listing = _list(db, uid, unit, rent=1500)
    svc.change_asking_rent(db, user_id=uid, listing_id=listing.id, asking_rent=1450, today=date(2026, 12, 29))
    db.refresh(listing)
    changes = repo.rent_changes(db, listing_id=listing.id)
    assert listing.asking_rent == 1450
    assert [(c.asking_rent, c.changed_on) for c in changes] == [(1500.0, TODAY), (1450.0, date(2026, 12, 29))]


def test_set_unit_status_rules(db, uid):
    unit = _unit(db, uid)
    svc.set_unit_status(db, user_id=uid, unit_id=unit.id, status="offline")
    svc.set_unit_status(db, user_id=uid, unit_id=unit.id, status="vacant")
    for bad in ("listed", "leased", "bogus"):
        with pytest.raises(svc.InvalidState):
            svc.set_unit_status(db, user_id=uid, unit_id=unit.id, status=bad)
    listing = _list(db, uid, unit)
    with pytest.raises(svc.InvalidState):  # a listed unit changes only by ending its listing
        svc.set_unit_status(db, user_id=uid, unit_id=unit.id, status="offline")
    svc.end_listing(db, user_id=uid, listing_id=listing.id, reason="rented", today=TODAY)
    svc.set_unit_status(db, user_id=uid, unit_id=unit.id, status="vacant")  # leased -> vacant
