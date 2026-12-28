"""Editable criteria (FR-04, FR-05): targets, per-criterion results, revision bump, snapshots."""
from tests.test_evaluation_decisions_api import FILLED, URL, _create, _decide, _filled, _put, _save, h_fixture  # noqa: F401
from app.services.calc.verdict_service import classify_verdict

h = h_fixture


def _results(client, h, eid):
    return client.get(f"{URL}/{eid}", headers=h).json()["data"]["results"]


def _by_name(results):
    return {r["criterion"]: r for r in results["criteria_results"]}


def test_default_criteria_match_existing_verdicts(client, h):
    eid, _ = _filled(client, h)
    res = _results(client, h, eid)
    assert res["criteria"] == {
        "monthly_cash_flow_target": 300.0, "dscr_target": 1.2,
        "monthly_cash_flow_target_is_default": True, "dscr_target_is_default": True,
        "monthly_cash_flow_target_source": "built_in", "dscr_target_source": "built_in",  # additive, REQ-2606
    }
    # classify_verdict defaults are unchanged for other callers
    assert classify_verdict(300, 1.2) == classify_verdict(300, 1.2, monthly_cash_flow_target=300.0, dscr_target=1.20)
    assert classify_verdict(299, 1.2)[0] == "Caution"
    assert classify_verdict(300, 1.19)[0] == "Caution"
    assert classify_verdict(300, 1.2)[0] == "Pass"


def test_custom_target_changes_status(client, h):
    eid, rev = _filled(client, h)
    cf = _results(client, h, eid)["outputs"]["monthly_cash_flow"]
    before = _by_name(_results(client, h, eid))["monthly_cash_flow"]
    assert before["status"] == ("met" if cf >= 300 else "not_met")
    target = cf + 100
    data = _put(client, h, eid, rev, {"criteria": {"monthly_cash_flow_target": target}}).json()["data"]
    res = data["results"]
    assert _by_name(res)["monthly_cash_flow"]["status"] == "not_met"
    assert res["criteria"]["monthly_cash_flow_target"] == target
    assert res["criteria"]["monthly_cash_flow_target_is_default"] is False
    assert res["criteria"]["dscr_target_is_default"] is True
    # null reverts to the default
    rev = data["revision"]
    res = _put(client, h, eid, rev, {"criteria": {"monthly_cash_flow_target": None}}).json()["data"]["results"]
    assert res["criteria"]["monthly_cash_flow_target"] == 300.0
    assert res["criteria"]["monthly_cash_flow_target_is_default"] is True


def test_zero_target_is_valid(client, h):
    eid, rev = _filled(client, h)
    res = _put(client, h, eid, rev, {"criteria": {"monthly_cash_flow_target": 0, "dscr_target": 0}}).json()["data"]["results"]
    assert res["criteria"]["monthly_cash_flow_target"] == 0
    assert res["criteria"]["monthly_cash_flow_target_is_default"] is False
    assert res["criteria"]["dscr_target"] == 0
    assert {r["status"] for r in res["criteria_results"]} <= {"met", "not_met"}


def test_cash_dscr_not_applicable_and_missing_cannot_evaluate(client, h):
    eid, rev = _filled(client, h)
    cash = _put(client, h, eid, rev, {"financing": {"purchase_mode": "cash"}}).json()["data"]["results"]
    assert _by_name(cash)["dscr"]["status"] == "not_applicable"
    fresh = _create(client, h)
    res = _results(client, h, fresh["id"])
    assert {r["status"] for r in res["criteria_results"]} == {"cannot_evaluate"}
    assert all(r["reason"] for r in res["criteria_results"])


def test_criteria_edit_marks_prior_decision_outdated(client, h):
    eid, rev = _filled(client, h)
    decision = _decide(client, h, eid, rev, "investigate_further").json()["data"]
    assert decision["outdated"] is False
    bumped = _put(client, h, eid, rev, {"criteria": {"dscr_target": 1.5}}).json()["data"]
    assert bumped["revision"] == rev + 1
    history = client.get(f"{URL}/{eid}/history", headers=h).json()["data"]
    assert any(item.get("outdated") for item in history["items"])


def test_snapshot_stores_edited_criteria(client, h):
    eid, rev = _filled(client, h)
    rev = _put(client, h, eid, rev, {"criteria": {"monthly_cash_flow_target": 123, "dscr_target": 1.5}}).json()["data"]["revision"]
    snap = _save(client, h, eid, rev).json()["data"]
    payload = snap["payload"] if "payload" in snap else snap
    assert payload["schema_version"] == 2
    assert payload["assumptions"]["criteria"] == {"monthly_cash_flow_target": 123, "dscr_target": 1.5}
    assert payload["results"]["evaluation"]["criteria_results"]


def test_noop_criteria_and_expense_mode_do_not_bump_revision(client, h):
    eid, rev = _filled(client, h)
    decision = _decide(client, h, eid, rev, "investigate_further").json()["data"]
    for inputs in ({"criteria": {}}, {"criteria": {"dscr_target": None}}, {"expenses": {"mode": "itemized"}}):
        data = _put(client, h, eid, rev, inputs).json()["data"]
        assert data["revision"] == rev, inputs
    history = client.get(f"{URL}/{eid}/history", headers=h).json()["data"]
    assert not any(item.get("outdated") for item in history["items"])
    assert decision["outdated"] is False
