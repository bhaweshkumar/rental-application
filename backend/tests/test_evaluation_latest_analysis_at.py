"""Phase 14 D5: read-only latest_analysis_at on the evaluations list, plus payload traces for the report (REQ-1502, REQ-1503)."""
from tests.test_evaluation_decisions_api import URL, FILLED, _create, _decide, _filled, _put, _save, _user


def _item(client, h, eid):
    items = client.get(URL, headers=h).json()["data"]["items"]
    return next(i for i in items if i["id"] == eid)


def test_no_analysis_is_null(client):
    h = _user(client)
    d = _create(client, h)
    assert _item(client, h, d["id"])["latest_analysis_at"] is None


def test_decision_only_snapshot_is_null(client):
    h = _user(client)
    eid, rev = _filled(client, h)
    assert _decide(client, h, eid, rev).status_code == 200
    assert _item(client, h, eid)["latest_analysis_at"] is None


def test_two_saves_give_the_newer_date(client):
    h = _user(client)
    eid, rev = _filled(client, h)
    _save(client, h, eid, rev)
    _save(client, h, eid, rev)
    history = client.get(f"{URL}/{eid}/history", headers=h).json()["data"]["items"]  # newest first, Z suffix
    latest = _item(client, h, eid)["latest_analysis_at"]
    assert latest == history[0]["created_at"]
    assert latest.endswith("Z")


def test_other_owners_analyses_never_appear(client):
    a, b = _user(client), _user(client)
    eid, rev = _filled(client, a)
    _save(client, a, eid, rev)
    other = _create(client, b)
    items = client.get(URL, headers=b).json()["data"]["items"]
    assert [i["id"] for i in items] == [other["id"]]
    assert items[0]["latest_analysis_at"] is None


def test_report_payload_trace(client):
    """The report reads these keys: address, LTR metric values, and the decision's snapshot_id (D10, D11)."""
    h = _user(client)
    d = _create(client, h)
    rev = _put(client, h, d["id"], 1, {**FILLED, "property": {**FILLED["property"], "address": "1 Oak St"}}).json()["data"]["revision"]
    payload = _save(client, h, d["id"], rev).json()["data"]["payload"]
    assert payload["inputs"]["evaluation"]["property"]["address"] == "1 Oak St"
    for key in ("noi", "effective_gross_income", "monthly_cash_flow", "dscr", "cap_rate", "cash_on_cash", "total_cash_required"):
        assert "value" in payload["results"]["evaluation"]["metrics"][key]
    decision = _decide(client, h, d["id"], rev).json()["data"]
    detail = client.get(f"{URL}/{d['id']}/decisions/{decision['id']}", headers=h).json()["data"]
    assert detail["snapshot_id"]
