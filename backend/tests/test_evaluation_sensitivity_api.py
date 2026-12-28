"""Phase 16 sensitivity endpoint (REQ-1702, REQ-1703)."""
from sqlmodel import text

from tests.test_evaluation_decisions_api import FILLED, URL, _create, _decide, _error_detail, _filled, _save, _user, h_fixture  # noqa: F401

h = h_fixture
CELL_KEYS = {"row_index", "col_index", "step_label", "flexed_value", "value", "reason", "pass_state", "rank", "is_base"}
BODY = {"axes": [{"input": "purchase_price"}, {"input": "monthly_rent"}], "metric": "monthly_cash_flow"}


def _post(client, h, id_, body):
    return client.post(f"{URL}/{id_}/sensitivity", headers=h, json=body)


def test_two_way_200_shape_and_base_label(client, h):
    id_, _ = _filled(client, h)
    r = _post(client, h, id_, BODY)
    assert r.status_code == 200 and r.json()["success"] is True
    d = r.json()["data"]
    assert d["mode"] == "two_way" and d["base"]["engine_version"] and len(d["cells"]) == 25
    assert all(set(c) == CELL_KEYS for c in d["cells"])
    assert all(c["pass_state"] in {"pass", "fail", "unknown", "not_applicable", "none"} for c in d["cells"])
    assert all(c["reason"] in {None, "invalid_input", "missing_input", "not_applicable", "incomplete"} for c in d["cells"])
    assert sum(c["is_base"] for c in d["cells"]) == 1


def test_one_way_200(client, h):
    id_, _ = _filled(client, h)
    d = _post(client, h, id_, {"axes": [{"input": "vacancy_pct", "steps": [0, 1]}]}).json()["data"]
    assert d["mode"] == "one_way" and len(d["cells"]) == 6


def test_404_unknown_and_other_owner(client, h):
    id_, _ = _filled(client, h)
    assert _post(client, h, "nope", BODY).status_code == 404
    assert _post(client, _user(client), id_, BODY).status_code == 404


def test_409_not_supported_and_incomplete(client, h):
    flip = client.post(URL, headers=h, json={"name": "F", "address": "9 Elm", "strategy": "flip"}).json()["data"]
    r = _post(client, h, flip["id"], BODY)
    assert r.status_code == 409 and _error_detail(r)["code"] == "sensitivity_not_supported"
    d = _create(client, h)
    r = _post(client, h, d["id"], BODY)
    assert r.status_code == 409 and _error_detail(r)["code"] == "evaluation_incomplete"
    assert _error_detail(r)["missing_fields"]


def test_422_cases(client, h):
    id_, _ = _filled(client, h)
    bad = [
        {"axes": [{"input": "monthly_rent", "steps": list(range(10))}]},
        {"axes": [{"input": "monthly_rent"}, {"input": "monthly_rent"}], "metric": "dscr"},
        {"axes": [{"input": "bogus"}]},
        {"axes": [{"input": "monthly_rent"}, {"input": "vacancy_pct"}]},
        {"axes": []},
    ]
    assert [_post(client, h, id_, b).status_code for b in bad] == [422] * 5


def test_archived_is_readable(client, h):
    id_, _ = _filled(client, h)
    assert client.post(f"{URL}/{id_}/archive", headers=h).status_code == 200
    assert _post(client, h, id_, BODY).status_code == 200


def test_call_changes_nothing(client, h, db):
    id_, rev = _filled(client, h)
    assert _save(client, h, id_, rev).status_code == 200
    assert _decide(client, h, id_, rev, "investigate_further").status_code == 200

    def snap():
        tables = ("deals", "analysis_snapshots", "deal_verdicts", "activity_events")
        out = {}
        for t in tables:
            try:
                out[t] = db.exec(text(f"select * from {t}")).all()
            except Exception:
                db.rollback()
        return out, client.get(f"{URL}/{id_}", headers=h).json()["data"]["revision"]

    before = snap()
    assert _post(client, h, id_, BODY).status_code == 200
    assert before[0] and snap() == before
