"""Phase 24 actuals API: REQ-2501, 2502, 2504, 2505, NFR-2502 and the failure order."""
import uuid
from datetime import datetime, timezone

import pytest

from app.services.calc.actuals_service import LINES
from tests.test_evaluation_decisions_api import FILLED, URL, _create, _filled, _put, _save, _user

NOW = datetime.now(timezone.utc)
THIS_MONTH = NOW.strftime("%Y-%m")
PAST = "2020-01"


@pytest.fixture(name="h")
def h_fixture(client):
    return _user(client)


def _base(eid):
    return f"{URL}/{eid}/actuals"


def _deal(client, h, save=True):
    eid, rev = _filled(client, h)
    if save:
        assert _save(client, h, eid, rev).status_code == 200
    return eid, rev


def _month(client, h, eid, period=PAST, expected=0, **lines):
    return client.put(f"{_base(eid)}/{period}", headers=h, json={"expected_revision": expected, **lines})


def _code(resp):
    return resp.json()["error"]["detail"][0]["code"]


def test_empty_list_is_not_404(client, h):
    eid, _ = _deal(client, h)
    d = client.get(_base(eid), headers=h).json()["data"]
    assert d["revision"] == 0 and d["months"] == [] and d["baseline"] is None and d["can_record"] is True


def test_unknown_vs_zero_round_trip_for_all_ten_lines(client, h):
    eid, _ = _deal(client, h)
    for line in LINES:
        period = f"2020-{LINES.index(line) + 1:02d}"
        rev = client.get(_base(eid), headers=h).json()["data"]["revision"]
        zero = _month(client, h, eid, period, rev, **{line: 0}).json()["data"]["month"]["lines"]
        assert zero[line] == 0 and all(v is None for k, v in zero.items() if k != line)
        rev += 1
        blank = _month(client, h, eid, period, rev, **{line: None}).json()["data"]["month"]["lines"]
        assert all(v is None for v in blank.values())


def test_first_write_pins_baseline_and_second_bumps_revision(client, h):
    eid, rev = _deal(client, h)
    first = _month(client, h, eid, rent=1000).json()["data"]
    assert first["revision"] == 1
    snap = client.get(_base(eid), headers=h).json()["data"]["baseline"]
    assert snap["newer_available"] is False and snap["assessment_revision"] == rev
    second = _month(client, h, eid, expected=1, rent=1200, hoa=0).json()["data"]
    assert second["revision"] == 2 and second["month"]["lines"]["rent"] == 1200
    listed = client.get(_base(eid), headers=h).json()["data"]
    assert len(listed["months"]) == 1 and listed["months"][0]["lines"]["hoa"] == 0
    comp = listed["months"][0]["comparison"]["lines"]["rent"]
    assert comp["actual"] == 1200 and comp["baseline"] == 2256.0 and comp["variance"] == -1056.0


@pytest.mark.parametrize("value,cents", [(0.1, 10), (19.99, 1999), ("19.99", 1999), (12.50, 1250), ("12.50", 1250)])
def test_money_parse_exact(client, h, value, cents, db):
    eid, _ = _deal(client, h)
    r = _month(client, h, eid, rent=value)
    assert r.status_code == 200, r.text
    from app.models.db.deal_actuals import DealActualMonth
    from sqlmodel import select
    assert db.exec(select(DealActualMonth).where(DealActualMonth.deal_id == eid)).one().rent_cents == cents


@pytest.mark.parametrize("value", [12.345, -0.01, 100000000.00, "abc", "1e2", True, [1], float("nan")])
def test_money_parse_rejects(client, h, value):
    eid, _ = _deal(client, h)
    if isinstance(value, float) and value != value:
        r = client.put(f"{_base(eid)}/{PAST}", headers=h, content=b'{"expected_revision":0,"rent":NaN}')
    else:
        r = _month(client, h, eid, rent=value)
    assert r.status_code == 422
    assert r.json()["error"]["detail"][0].get("field") in ("rent", None)
    assert client.get(_base(eid), headers=h).json()["data"]["months"] == []


def test_period_rules(client, h):
    eid, _ = _deal(client, h)
    for bad in ("2027-13", "2027-1", "abc"):
        r = _month(client, h, eid, bad)
        assert r.status_code == 422 and _code(r) == "INVALID_PERIOD"
    future = f"{NOW.year + 1}-01"
    r = _month(client, h, eid, future)
    assert r.status_code == 422 and _code(r) == "PERIOD_IN_FUTURE"
    assert _month(client, h, eid, THIS_MONTH).status_code == 200


def test_no_snapshot_is_409_no_baseline(client, h):
    eid, _ = _deal(client, h, save=False)
    d = client.get(_base(eid), headers=h).json()["data"]
    assert d["can_record"] is False
    r = _month(client, h, eid)
    assert r.status_code == 409 and _code(r) == "NO_BASELINE"
    r = client.post(f"{_base(eid)}/rebaseline", headers=h, json={"expected_revision": 0})
    assert r.status_code == 409 and _code(r) == "NO_BASELINE"


def test_revision_conflict_writes_nothing(client, h):
    eid, _ = _deal(client, h)
    _month(client, h, eid, rent=1)
    r = _month(client, h, eid, PAST, expected=0, rent=999)
    assert r.status_code == 409 and _code(r) == "REVISION_CONFLICT"
    detail = r.json()["error"]["detail"][0]
    assert detail["expected_revision"] == 0 and detail["current_revision"] == 1
    assert client.get(_base(eid), headers=h).json()["data"]["months"][0]["lines"]["rent"] == 1
    r = _month(client, h, eid, "2020-02", expected=0)
    assert r.status_code == 409


def test_unsupported_strategy_writes_422_reads_empty(client, h):
    d = client.post(URL, headers=h, json={"name": "Flip", "address": "2 Elm", "strategy": "flip"}).json()["data"]
    r = _month(client, h, d["id"])
    assert r.status_code == 422 and _code(r) == "ACTUALS_UNSUPPORTED_STRATEGY"
    got = client.get(_base(d["id"]), headers=h).json()["data"]
    assert got["months"] == [] and got["strategy_supported"] is False


def test_archived_reads_ok_writes_409_and_unarchive_restores(client, h):
    eid, _ = _deal(client, h)
    _month(client, h, eid, rent=500)
    client.post(f"{URL}/{eid}/archive", headers=h)
    assert len(client.get(_base(eid), headers=h).json()["data"]["months"]) == 1
    for r in (
        _month(client, h, eid, expected=1),
        client.delete(f"{_base(eid)}/{PAST}?expected_revision=1", headers=h),
        client.post(f"{_base(eid)}/rebaseline", headers=h, json={"expected_revision": 1}),
    ):
        assert r.status_code == 409 and _code(r) == "EVALUATION_ARCHIVED"
    client.post(f"{URL}/{eid}/unarchive", headers=h)
    assert _month(client, h, eid, expected=1, rent=600).status_code == 200


def test_failure_order_archived_before_strategy_before_baseline_before_revision(client, h):
    eid, _ = _deal(client, h, save=False)
    # no snapshot AND stale revision AND bad body: baseline wins over revision wins over validation
    assert _code(_month(client, h, eid, expected=5, rent=-1)) == "NO_BASELINE"
    eid2, rev = _deal(client, h)
    assert _code(_month(client, h, eid2, expected=5, rent=-1)) == "REVISION_CONFLICT"
    assert _code(_month(client, h, eid2, expected=0, rent=-1)) == "INVALID_AMOUNT"


def test_delete_month_and_last_month_keeps_header(client, h):
    eid, _ = _deal(client, h)
    _month(client, h, eid, rent=1)
    assert client.delete(f"{_base(eid)}/2019-01?expected_revision=1", headers=h).json()["error"]["detail"][0]["code"] == "ACTUALS_MONTH_NOT_FOUND"
    assert client.delete(f"{_base(eid)}/{PAST}?expected_revision=0", headers=h).status_code == 409
    r = client.delete(f"{_base(eid)}/{PAST}?expected_revision=1", headers=h)
    d = r.json()["data"]
    assert d["months"] == [] and d["revision"] == 2 and d["baseline"] is not None


def test_rebaseline_after_analysis_edit(client, h):
    eid, rev = _deal(client, h)
    _month(client, h, eid, rent=2256)
    new = {**FILLED, "income": {**FILLED["income"], "monthly_rent": 3000}}
    rev2 = _put(client, h, eid, rev, new).json()["data"]["revision"]
    assert _save(client, h, eid, rev2).status_code == 200
    d = client.get(_base(eid), headers=h).json()["data"]
    assert d["baseline"]["newer_available"] is True
    assert d["months"][0]["comparison"]["lines"]["rent"]["baseline"] == 2256.0  # pinned, not live
    r = client.post(f"{_base(eid)}/rebaseline", headers=h, json={"expected_revision": 1}).json()["data"]
    assert r["revision"] == 2 and r["baseline"]["newer_available"] is False
    assert r["months"][0]["comparison"]["lines"]["rent"]["baseline"] == 2820.0
    again = client.post(f"{_base(eid)}/rebaseline", headers=h, json={"expected_revision": 2}).json()["data"]
    assert again["revision"] == 2  # no-op does not bump
    stale = client.post(f"{_base(eid)}/rebaseline", headers=h, json={"expected_revision": 1})
    assert stale.status_code == 409


def test_ytd_rows(client, h):
    eid, _ = _deal(client, h)
    for i, period in enumerate(("2020-01", "2020-02", "2020-03")):
        _month(client, h, eid, period, i, rent=1000)
    d = client.get(_base(eid), headers=h).json()["data"]
    assert [m["period"] for m in d["months"]] == ["2020-03", "2020-02", "2020-01"]
    ytd = d["ytd"][0]
    assert ytd["year"] == 2020 and ytd["months_recorded"] == 3 and ytd["lines"]["rent"]["actual"] == 3000


def test_other_users_get_404_everywhere(client, h):
    eid, _ = _deal(client, h)
    _month(client, h, eid, rent=1)
    other = _user(client)
    assert client.get(_base(eid), headers=other).status_code == 404
    assert _month(client, other, eid, expected=1).status_code == 404
    assert client.delete(f"{_base(eid)}/{PAST}?expected_revision=1", headers=other).status_code == 404
    assert client.post(f"{_base(eid)}/rebaseline", headers=other, json={"expected_revision": 1}).status_code == 404
    assert client.get(_base(str(uuid.uuid4())), headers=h).status_code == 404


def test_deleted_deal_is_404(client, h, engine):
    from sqlmodel import Session
    from app.models.db.deal import Deal, DealStatus

    eid, _ = _deal(client, h)
    with Session(engine) as s:
        deal = s.get(Deal, eid)
        deal.status = DealStatus.deleted
        s.add(deal)
        s.commit()
    assert client.get(_base(eid), headers=h).status_code == 404
    assert _month(client, h, eid).status_code == 404
