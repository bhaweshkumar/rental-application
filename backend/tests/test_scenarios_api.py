"""Phase 28 scenario routes and compare (REQ-2903, REQ-2904, NFR-2902)."""
import time

import pytest
from sqlmodel import text

from app.models.db.deal import Deal
from app.models.db.deal_scenario import DealScenario
from app.repositories.deal_repo import deal_repo
from app.repositories.scenario_repo import scenario_repo
from tests.test_evaluation_decisions_api import URL, _create, _error_detail, _filled, _put, _user, h_fixture  # noqa: F401

h = h_fixture


def _s(id_):
    return f"{URL}/{id_}/scenarios"


def _add(client, h, id_, name="Rate", overrides=None):
    return client.post(_s(id_), headers=h, json={"name": name, "overrides": overrides if overrides is not None else {"interest_rate_pct": 6.5}})


def test_create_list_patch_delete(client, h):
    id_, _ = _filled(client, h)
    r = _add(client, h, id_)
    assert r.status_code == 201 and r.json()["data"]["overrides"] == {"interest_rate_pct": 6.5}
    sid = r.json()["data"]["id"]
    _add(client, h, id_, "Rent", {"monthly_rent": 2600})
    assert [i["name"] for i in client.get(_s(id_), headers=h).json()["data"]["items"]] == ["Rate", "Rent"]
    p = client.patch(f"{_s(id_)}/{sid}", headers=h, json={"name": "Rate 6", "overrides": {"interest_rate_pct": 6}})
    assert p.status_code == 200 and p.json()["data"]["name"] == "Rate 6"
    assert client.delete(f"{_s(id_)}/{sid}", headers=h).status_code == 200
    assert len(client.get(_s(id_), headers=h).json()["data"]["items"]) == 1
    assert client.get(f"{URL}/{id_}", headers=h).status_code == 200  # deal untouched


@pytest.mark.parametrize("body,status,code", [
    ({"name": "x", "overrides": {"bogus": 1}}, 422, "unknown_override"),
    ({"name": "x", "overrides": {"vacancy_pct": 101}}, 422, "invalid_override"),
    ({"name": "x", "overrides": {"purchase_price": 0}}, 422, "invalid_override"),
    ({"name": "x", "overrides": {"ltv_pct": 75.5}}, 422, "invalid_override"),
    ({"name": "x", "overrides": {"ltv_pct": True}}, 422, "invalid_override"),
    ({"name": "x", "overrides": {"pmi_rate_pct": 6}}, 422, "invalid_override"),
    ({"name": "x", "overrides": {"heloc_amount": 99999999}}, 422, "invalid_override"),
    ({"name": "", "overrides": {}}, 422, "invalid_request"),
    ({"name": "y" * 61, "overrides": {}}, 422, "invalid_request"),
    ({"name": "x", "extra": 1}, 422, "invalid_request"),
    ({"name": "x", "overrides": {f"k{i}": 1 for i in range(9)}}, 422, "override_limit_reached"),
])
def test_create_errors(client, h, body, status, code):
    id_, _ = _filled(client, h)
    r = client.post(_s(id_), headers=h, json=body)
    assert r.status_code == status and _error_detail(r)["code"] == code


def test_duplicate_name_case_insensitive_and_limit(client, h):
    id_, _ = _filled(client, h)
    _add(client, h, id_, "Rate")
    r = _add(client, h, id_, "RATE")
    assert r.status_code == 409 and _error_detail(r)["code"] == "scenario_name_taken"
    for i in range(9):
        assert _add(client, h, id_, f"s{i}").status_code == 201
    r = _add(client, h, id_, "eleventh")
    assert r.status_code == 422 and _error_detail(r)["code"] == "scenario_limit_reached"


def test_owner_and_strategy_checks(client, h):
    id_, _ = _filled(client, h)
    sid = _add(client, h, id_).json()["data"]["id"]
    other = _user(client)
    assert client.get(_s(id_), headers=other).status_code == 404
    assert client.delete(f"{_s(id_)}/{sid}", headers=other).status_code == 404
    id2, _ = _filled(client, other)
    assert client.delete(f"{_s(id2)}/{sid}", headers=other).status_code == 404  # another deal's scenario
    flip = client.post(URL, headers=h, json={"name": "F", "address": "9 Elm", "strategy": "flip"}).json()["data"]
    r = client.get(_s(flip["id"]), headers=h)
    assert r.status_code == 409 and _error_detail(r)["code"] == "scenarios_not_supported"


def test_compare_base_and_scenarios(client, h):
    id_, _ = _filled(client, h)
    _add(client, h, id_, "empty", {})
    _add(client, h, id_, "rate", {"interest_rate_pct": 6.0})
    d = client.post(f"{_s(id_)}/compare", headers=h, json={}).json()["data"]
    base = d["base"]
    assert d["truncated"] is False and d["total_scenarios"] == 2 and d["engine_version"]
    empty, rate = d["scenarios"]
    assert empty["metrics"] == base["metrics"] and set(empty["delta"].values()) <= {0.0}
    assert rate["metrics"]["monthly_cash_flow"] > base["metrics"]["monthly_cash_flow"]
    assert rate["delta"]["monthly_cash_flow"] == round(rate["metrics"]["monthly_cash_flow"] - base["metrics"]["monthly_cash_flow"], 4)
    assert rate["pass_state"]["dscr"] in {"pass", "fail", "unknown", "not_applicable"}
    assert base["metrics"]["pmi_monthly"] == 0.0 and base["extras_state"]["pmi_monthly"] == "not_applicable"


def test_compare_extras_scenario_matches_engine(client, h):
    id_, _ = _filled(client, h)
    _add(client, h, id_, "ten down", {"ltv_pct": 90, "pmi_rate_pct": 0.6})
    _add(client, h, id_, "no pmi rate", {"ltv_pct": 90})
    ten, nopmi = client.post(f"{_s(id_)}/compare", headers=h, json={}).json()["data"]["scenarios"]
    assert ten["metrics"]["pmi_monthly"] == round(180000 * 0.6 / 100 / 12, 2) and ten["extras_state"]["pmi_monthly"] == "set"
    assert nopmi["metrics"]["pmi_monthly"] is None and nopmi["extras_state"]["pmi_monthly"] == "unknown"
    assert nopmi["delta"]["pmi_monthly"] is None  # a delta with an unknown side is null


def test_compare_stale_override_is_null_column_with_reason(client, h):
    id_, rev = _filled(client, h)
    assert _add(client, h, id_, "heloc", {"heloc_amount": 40000, "heloc_rate_pct": 9}).status_code == 201
    assert _add(client, h, id_, "rate", {"interest_rate_pct": 6}).status_code == 201
    rev = _put(client, h, id_, rev, {"financing": {"ltv_pct": 90}}).json()["data"]["revision"]  # base moves on
    cols = {c["name"]: c for c in client.post(f"{_s(id_)}/compare", headers=h, json={}).json()["data"]["scenarios"]}
    assert cols["heloc"]["reason"] == "invalid_input" and set(cols["heloc"]["metrics"].values()) == {None}
    assert cols["rate"]["reason"] is None
    assert _put(client, h, id_, rev, {"financing": {"purchase_mode": "cash"}}).status_code == 200
    cols = {c["name"]: c for c in client.post(f"{_s(id_)}/compare", headers=h, json={}).json()["data"]["scenarios"]}
    assert cols["rate"]["reason"] == "not_applicable" and cols["rate"]["delta"]["dscr"] is None


def test_compare_limits_and_truncation(client, h):
    id_, _ = _filled(client, h)
    ids = [_add(client, h, id_, f"s{i}", {}).json()["data"]["id"] for i in range(7)]
    d = client.post(f"{_s(id_)}/compare", headers=h, json={}).json()["data"]
    assert d["truncated"] is True and d["total_scenarios"] == 7 and len(d["scenarios"]) == 5
    r = client.post(f"{_s(id_)}/compare", headers=h, json={"scenario_ids": ids[:6]})
    assert r.status_code == 422 and _error_detail(r)["code"] == "compare_limit_exceeded"
    assert client.post(f"{_s(id_)}/compare", headers=h, json={"scenario_ids": ["nope"]}).status_code == 404
    pick = client.post(f"{_s(id_)}/compare", headers=h, json={"scenario_ids": ids[5:7]}).json()["data"]
    assert [c["name"] for c in pick["scenarios"]] == ["s5", "s6"] and pick["truncated"] is False


def test_compare_incomplete_409(client, h):
    d = _create(client, h)
    r = client.post(f"{_s(d['id'])}/compare", headers=h, json={})
    assert r.status_code == 409 and _error_detail(r)["code"] == "evaluation_incomplete" and _error_detail(r)["missing_fields"]


def test_compare_changes_nothing_and_is_fast(client, h, db):
    id_, _ = _filled(client, h)
    for i in range(5):
        _add(client, h, id_, f"s{i}", {"monthly_rent": 2000 + i * 100})

    def snap():
        return {t: db.exec(text(f"select * from {t}")).all() for t in ("deals", "analysis_snapshots", "deal_verdicts", "activity_events", "deal_scenarios")}

    before = snap()
    t0 = time.perf_counter()
    assert client.post(f"{_s(id_)}/compare", headers=h, json={}).status_code == 200
    assert time.perf_counter() - t0 < 1.0
    assert snap() == before


def test_soft_deleted_deal_keeps_rows_and_routes_404(client, h, db):
    id_, _ = _filled(client, h)
    _add(client, h, id_)
    deal_repo.soft_delete(db, db_obj=db.get(Deal, id_))
    assert client.get(_s(id_), headers=h).status_code == 404
    assert _add(client, h, id_, "again").status_code == 404
    assert client.post(f"{_s(id_)}/compare", headers=h, json={}).status_code == 404
    assert db.exec(text("select count(*) from deal_scenarios where deal_id = :d").bindparams(d=id_)).one()[0] == 1


def test_repo_delete_for_deal_leaves_other_deals(client, h, db):
    a, _ = _filled(client, h)
    b, _ = _filled(client, h)
    ra, rb = _add(client, h, a).json()["data"], _add(client, h, b).json()["data"]
    owner = db.get(DealScenario, ra["id"]).user_id
    scenario_repo.delete_for_deal(db, deal_id=a, user_id=owner)
    db.commit()
    assert db.get(DealScenario, ra["id"]) is None and db.get(DealScenario, rb["id"]) is not None


def test_extras_inputs_round_trip_and_heloc_validation(client, h):
    id_, rev = _filled(client, h)
    r = _put(client, h, id_, rev, {"financing": {"pmi_rate_pct": 0, "heloc_amount": 20000, "heloc_rate_pct": 9}})
    d = r.json()["data"]
    assert d["inputs"]["financing"]["pmi_rate_pct"] == 0 and d["inputs"]["financing"]["points_pct"] is None
    assert d["results"]["extras_state"]["pmi_monthly"] == "not_applicable"
    r = _put(client, h, id_, d["revision"], {"financing": {"pmi_rate_pct": None}})
    assert r.json()["data"]["inputs"]["financing"]["pmi_rate_pct"] is None
    bad = _put(client, h, id_, r.json()["data"]["revision"], {"financing": {"heloc_amount": 60000}})
    assert bad.status_code == 422 and _error_detail(bad)["field"] == "heloc_amount"
    assert _put(client, h, id_, r.json()["data"]["revision"], {"projection": {"holding_period_years": 30}}).status_code == 200
