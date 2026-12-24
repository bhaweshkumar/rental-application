"""Read-only comparison endpoint (REQ-005, REQ-010, D-A1-4)."""
import copy

import pytest

from tests.test_evaluation_decisions_api import FILLED, URL, _create, _put, _user, h_fixture  # noqa: F401

h = h_fixture
ZERO = {
    "income": {"monthly_rent": 0, "monthly_other_income": 0, "vacancy_pct": 0},
    "expenses": dict.fromkeys(FILLED["expenses"], 0),
}


def _mk(client, h, price=200000, rent=2400, arv=None, **over):
    d = _create(client, h)
    inputs = copy.deepcopy(FILLED) | {"purchase_price": price} | over
    if "income" not in over:
        inputs["income"] = inputs["income"] | {"monthly_rent": rent}
    if arv:
        inputs["value_add"] = {"rehab_level": "Medium", "rehab_rate_per_sqft": 20, "contingency_pct": 10,
                               "arv": arv, "refinance_ltv_pct": 70}
    assert _put(client, h, d["id"], 1, inputs).status_code == 200
    return d["id"]


def _cmp(client, h, ids, metric="cap_rate"):
    q = "&".join(f"ids={i}" for i in ids) + f"&metric={metric}"
    return client.get(f"{URL}/compare?{q}", headers=h)


def _rows(r):
    assert r.status_code == 200, r.text
    return r.json()["data"]["rows"]


def test_direction_per_metric(client, h):
    cheap, rich = _mk(client, h, 150000, 2400, 400000), _mk(client, h, 250000, 1500, 400000)
    for m in ("all_in_cost", "equity_capture", "monthly_cash_flow", "cap_rate", "dscr"):
        r = _cmp(client, h, [rich, cheap], m)
        d = r.json()["data"]
        assert d["direction"] == ("ascending" if m == "all_in_cost" else "descending")
        assert [x["id"] for x in d["rows"]] == [cheap, rich] and [x["rank"] for x in d["rows"]] == [1, 2], m
        assert set(d["rows"][0]["metrics"]) == {"all_in_cost", "equity_capture", "monthly_cash_flow", "cap_rate", "dscr"}


def test_unknown_unranked_last_never_zero(client, h):
    a, b, c = _mk(client, h, arv=400000), _mk(client, h), _mk(client, h, arv=300000)
    rows = _rows(_cmp(client, h, [b, a, c], "equity_capture"))
    assert [r["id"] for r in rows] == [a, c, b]
    assert [(r["rank"], r["status"]) for r in rows] == [(1, "ranked"), (2, "ranked"), (None, "unknown")]
    assert rows[2]["metrics"]["equity_capture"] is None


def test_explicit_zero_is_known_and_ranked(client, h):
    z, n = _mk(client, h, **ZERO), _mk(client, h)
    rows = _rows(_cmp(client, h, [z, n], "cap_rate"))
    zr = next(r for r in rows if r["id"] == z)
    assert zr["metrics"]["cap_rate"] == 0 and zr["status"] == "ranked" and zr["rank"] == 2


def test_ties_standard_competition_by_input_order(client, h):
    a, b, c = _mk(client, h, arv=1), _mk(client, h, arv=1), _mk(client, h, 300000, arv=1)
    rows = _rows(_cmp(client, h, [b, a, c], "all_in_cost"))
    assert [r["id"] for r in rows] == [b, a, c] and [r["rank"] for r in rows] == [1, 1, 3]


def test_duplicates_once_and_422_after_dedupe(client, h):
    a, b = _mk(client, h), _mk(client, h)
    assert [r["id"] for r in _rows(_cmp(client, h, [a, b, a, b]))].count(a) == 1
    assert _cmp(client, h, [a, a]).status_code == 422


def test_count_bounds_and_bad_metric(client, h):
    ids = [_create(client, h)["id"] for _ in range(7)]
    assert _cmp(client, h, ids[:1]).status_code == 422
    assert _cmp(client, h, ids).status_code == 422
    assert _cmp(client, h, ids[:6]).status_code == 200
    assert _cmp(client, h, ids[:2], "bogus").status_code == 422
    assert client.get(f"{URL}/compare?ids={ids[0]}&ids={ids[1]}", headers=h).status_code == 422


def test_foreign_and_missing_excluded_without_leak(client, h):
    mine, other = _mk(client, h), _mk(client, _user(client))
    r = _cmp(client, h, [mine, other, "nope", _mk(client, h)])
    d = r.json()["data"]
    assert d["excluded"] == [{"id": other, "reason": "not_found"}, {"id": "nope", "reason": "not_found"}]
    assert other not in [x["id"] for x in d["rows"]]


def test_read_only_revisions_unchanged_and_archived_included(client, h):
    a, b = _mk(client, h), _mk(client, h)
    client.post(f"{URL}/{b}/archive", headers=h)
    before = [client.get(f"{URL}/{i}", headers=h).json()["data"]["revision"] for i in (a, b)]
    hist = [client.get(f"{URL}/{i}/history", headers=h).json() for i in (a, b)]
    rows = _rows(_cmp(client, h, [a, b]))
    assert {r["id"]: r["archived"] for r in rows} == {a: False, b: True}
    assert [client.get(f"{URL}/{i}", headers=h).json()["data"]["revision"] for i in (a, b)] == before
    assert [client.get(f"{URL}/{i}/history", headers=h).json() for i in (a, b)] == hist


def test_unauthenticated_rejected(client, h):
    a, b = _mk(client, h), _mk(client, h)
    assert client.get(f"{URL}/compare?ids={a}&ids={b}&metric=dscr").status_code in (401, 403)


def test_metric_directions_is_public():
    from rental_platform.services.comparison_service import METRIC_DIRECTIONS, METRIC_LABELS
    assert set(METRIC_DIRECTIONS) == set(METRIC_LABELS)


def test_malformed_saved_evaluation_is_unknown_row(client, h, engine):
    """REQ-013: unreadable saved data gives an Unknown row, never a 500."""
    from sqlmodel import Session
    from app.models.db import Deal

    good, bad = _mk(client, h), _mk(client, h)
    with Session(engine) as s:
        deal = s.get(Deal, bad)
        data = dict(deal.deal_data)
        data["property_details"] = {"not_a_field": 1}
        deal.deal_data = data
        s.add(deal)
        s.commit()
    rows = _rows(_cmp(client, h, [bad, good]))
    assert [r["id"] for r in rows] == [good, bad]
    assert (rows[1]["rank"], rows[1]["status"]) == (None, "unknown")
    assert set(rows[1]["metrics"].values()) == {None}


def test_read_routes_do_not_create_local_user(client, engine):
    """REQ-014: GET routes never create the local user row."""
    from sqlmodel import Session, select
    from app.auth.dependencies import LocalPrincipal, get_current_user
    from app.models.db import User

    client.app.dependency_overrides[get_current_user] = lambda: LocalPrincipal()
    try:
        def users():
            with Session(engine) as s:
                return s.exec(select(User).where(User.email == "local@rental-platform.local")).all()
        with Session(engine) as s:
            for u in users():
                s.delete(u)
            s.commit()
        for path in (URL, f"{URL}/archived", "/api/v1/deals", "/api/v1/deals/portfolio", "/api/v1/deals/metrics/local"):
            client.get(path)
        client.get(f"{URL}/compare?ids=a&ids=b&metric=cap_rate")
        assert users() == []
        assert client.post(URL, json={"name": "x", "address": "y"}).status_code == 200
        assert len(users()) == 1
    finally:
        client.app.dependency_overrides.pop(get_current_user, None)
