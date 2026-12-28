"""Phase 25 owner default criteria: API, resolution matrix, history immutability, migration, single definition."""
import copy
import re
import subprocess
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlmodel import Session, func, select

from app.constants.criteria_defaults import BUILT_IN_DSCR_TARGET, BUILT_IN_MONTHLY_CASH_FLOW_TARGET
from app.models.db.activity_event import ActivityEvent
from app.models.db.analysis_snapshot import AnalysisSnapshot
from app.models.db.deal_verdict import DealVerdict
from app.models.db.user_criteria_defaults import UserCriteriaDefaults
from app.services.calc import verdict_service as vs
from app.services.calc.sensitivity_service import run as sens_run
from tests.test_evaluation_decisions_api import FILLED, URL, _decide, _filled, _put, _save, _user, h_fixture  # noqa: F401
from tests.test_evaluation_multifamily_api import M_INPUTS
from tests.test_evaluation_str_api import S_INPUTS
from tests.test_quick_api import BODY as QUICK_BODY

h = h_fixture
API = "/api/v1/deal-settings/criteria"
QUICK = "/api/v1/evaluations/quick-analyze"
BACKEND = Path(__file__).resolve().parents[1]


def _set(client, h, cf, dscr):
    r = client.put(API, headers=h, json={"monthly_cash_flow_target": cf, "dscr_target": dscr})
    assert r.status_code == 200, r.text
    return r.json()["data"]


def _res(client, h, eid):
    return client.get(f"{URL}/{eid}", headers=h).json()["data"]["results"]


def _rows(engine, model):
    with Session(engine) as s:
        return s.exec(select(func.count()).select_from(model)).one()


# ---- REQ-2603 API -------------------------------------------------------------------------------

def test_requires_auth(client):
    assert client.get(API).status_code in (401, 403)
    assert client.put(API, json={}).status_code in (401, 403)


def test_get_without_row_is_null_and_creates_no_row(client, h, engine):
    before = _rows(engine, UserCriteriaDefaults)
    d = client.get(API, headers=h).json()["data"]
    assert d == {"monthly_cash_flow_target": None, "dscr_target": None, "updated_at": None,
                 "built_in": {"monthly_cash_flow_target": 300.0, "dscr_target": 1.2}}
    assert _rows(engine, UserCriteriaDefaults) == before


def test_put_upserts_one_row_and_zero_is_a_value(client, h, engine):
    _set(client, h, 500, 1.35)
    d = _set(client, h, 0, 0)
    assert (d["monthly_cash_flow_target"], d["dscr_target"]) == (0, 0) and d["updated_at"]
    assert client.get(API, headers=h).json()["data"]["monthly_cash_flow_target"] == 0
    with Session(engine) as s:
        assert len(s.exec(select(UserCriteriaDefaults)).all()) >= 1
    d = _set(client, h, None, None)
    assert d["monthly_cash_flow_target"] is None and d["dscr_target"] is None


@pytest.mark.parametrize("body", [
    {"monthly_cash_flow_target": -1}, {"monthly_cash_flow_target": 1e13}, {"dscr_target": -0.1},
    {"dscr_target": 100.1}, {"dscr_target": "nan"}, {"bogus": 1}, {"monthly_cash_flow_target": "x"},
])
def test_put_rejects_bad_values_and_writes_no_row(client, h, engine, body):
    before = _rows(engine, UserCriteriaDefaults)
    assert client.put(API, headers=h, json=body).status_code == 422
    assert _rows(engine, UserCriteriaDefaults) == before


def test_full_precision_kept(client, h):
    assert _set(client, h, 123.456789, 1.23456789)["dscr_target"] == 1.23456789


def test_owner_scoped(client, h):
    _set(client, h, 777, 2.0)
    other = _user(client)
    assert client.get(API, headers=other).json()["data"]["monthly_cash_flow_target"] is None


# ---- REQ-2601 / 2602 / 2606 resolution ----------------------------------------------------------

def test_ltr_matrix(client, h):
    eid, rev = _filled(client, h)
    c = _res(client, h, eid)["criteria"]
    assert (c["monthly_cash_flow_target"], c["dscr_target"]) == (300.0, 1.2)
    assert (c["monthly_cash_flow_target_source"], c["dscr_target_source"]) == ("built_in", "built_in")
    _set(client, h, 500, 1.35)
    res = _res(client, h, eid)
    c = res["criteria"]
    assert (c["monthly_cash_flow_target"], c["dscr_target"]) == (500, 1.35)
    assert c["monthly_cash_flow_target_is_default"] is True
    assert (c["monthly_cash_flow_target_source"], c["dscr_target_source"]) == ("default", "default")
    assert any("$500" in r for r in res["verdict"]["reasons"]) or any("500" in str(x) for x in res["criteria_results"])
    # explicit deal value wins
    d = _put(client, h, eid, rev, {"criteria": {"monthly_cash_flow_target": 150}}).json()["data"]["results"]["criteria"]
    assert d["monthly_cash_flow_target"] == 150 and d["monthly_cash_flow_target_is_default"] is False
    assert d["monthly_cash_flow_target_source"] == "deal" and d["dscr_target_source"] == "default"
    # NULL cash flow default -> built-in, DSCR default kept
    _set(client, h, None, 1.35)
    d = _put(client, h, eid, rev + 1, {"criteria": {"monthly_cash_flow_target": None}}).json()["data"]["results"]["criteria"]
    assert (d["monthly_cash_flow_target"], d["monthly_cash_flow_target_source"]) == (300.0, "built_in")
    assert (d["dscr_target"], d["dscr_target_source"]) == (1.35, "default")


def test_zero_default_is_a_value_not_unset(client, h):
    eid, _ = _filled(client, h)
    _set(client, h, 0, 0)
    c = _res(client, h, eid)["criteria"]
    assert (c["monthly_cash_flow_target"], c["dscr_target"]) == (0, 0)
    assert (c["monthly_cash_flow_target_source"], c["dscr_target_source"]) == ("default", "default")


def test_owner_default_equal_to_built_in_still_reports_default(client, h):
    eid, _ = _filled(client, h)
    _set(client, h, 300, 1.2)
    assert _res(client, h, eid)["criteria"]["monthly_cash_flow_target_source"] == "default"


def _nested(client, h, strategy, inputs):
    d = client.post(URL, headers=h, json={"name": "S", "address": "9 Elm St", "strategy": strategy}).json()["data"]
    return d["id"], _put(client, h, d["id"], 1, inputs).json()["data"]


@pytest.mark.parametrize("strategy,inputs,key", [("str", S_INPUTS, "str_criteria"), ("multifamily", M_INPUTS, "multifamily_criteria")])
def test_str_and_multifamily_matrix(client, h, strategy, inputs, key):
    eid, d = _nested(client, h, strategy, inputs)
    c = d["results"]["criteria"]
    assert c["monthly_cash_flow_target"] == {"value": 300.0, "is_default": True, "source": "built_in"}
    _set(client, h, 500, 1.35)
    c = _res(client, h, eid)["criteria"]
    assert c["monthly_cash_flow_target"] == {"value": 500, "is_default": True, "source": "default"}
    assert c["dscr_target"]["value"] == 1.35
    c = _put(client, h, eid, d["revision"], {key: {"monthly_cash_flow_target": 150}}).json()["data"]["results"]["criteria"]
    assert c["monthly_cash_flow_target"] == {"value": 150, "is_default": False, "source": "deal"}
    assert c["dscr_target"]["source"] == "default"
    _set(client, h, 0, None)
    c = _res(client, h, eid)["criteria"]
    assert c["dscr_target"] == {"value": 1.2, "is_default": True, "source": "built_in"}


def test_quick_matrix(client, h):
    c = client.post(QUICK, headers=h, json=QUICK_BODY).json()["data"]["criteria"]
    assert c["monthly_cash_flow_target_source"] == "built_in" and c["monthly_cash_flow_target"] == 300.0
    _set(client, h, 0, 1.35)
    d = client.post(QUICK, headers=h, json=QUICK_BODY).json()["data"]
    c = d["criteria"]
    assert (c["monthly_cash_flow_target"], c["monthly_cash_flow_target_source"]) == (0, "default")
    assert (c["dscr_target"], c["dscr_target_source"]) == (1.35, "default")
    assert c["monthly_cash_flow_target_is_default"] is True


def test_missing_fields_and_blocks_invariant_under_defaults():
    from tests.test_strategies import _profile
    p = _profile(200000)
    a = vs.evaluate_deal_assessment(p).missing_fields
    b = vs.evaluate_deal_assessment(p, default_monthly_cash_flow_target=500, default_dscr_target=1.35).missing_fields
    assert a == b
    from app.services.calc import results_blocks as rb
    assert rb.build_market_block(p) == rb.build_market_block(copy.deepcopy(p))


def test_calc_functions_use_passed_defaults_with_zero():
    from tests.test_strategies import _profile
    p = _profile(200000)
    a = vs.build_assessment(p, default_monthly_cash_flow_target=0.0, default_dscr_target=0.0)
    assert (a.monthly_cash_flow_target, a.dscr_target) == (0.0, 0.0)
    a = vs.build_assessment(p)
    assert (a.monthly_cash_flow_target, a.dscr_target) == (BUILT_IN_MONTHLY_CASH_FLOW_TARGET, BUILT_IN_DSCR_TARGET)


def test_other_strategies_ignore_defaults(client, h):
    d = client.post(URL, headers=h, json={"name": "F", "address": "9 Elm", "strategy": "flip"}).json()["data"]
    before = d["results"]
    _set(client, h, 999, 3)
    assert client.get(f"{URL}/{d['id']}", headers=h).json()["data"]["results"] == before


def test_single_definition_of_built_ins():
    pat = re.compile(r"\b(?:300\.0|1\.20)\b")
    hits = [
        str(f.relative_to(BACKEND)) for f in (BACKEND / "app").rglob("*.py")
        if f.name != "criteria_defaults.py" and any(
            pat.search(line) and re.search(r"(cash_flow_target|dscr_target|DEFAULT_)", line) and not line.lstrip().startswith("#")
            for line in f.read_text().splitlines())
    ]
    assert hits == []


def test_sensitivity_and_compare_and_readiness_use_default(client, h):
    eid, _ = _filled(client, h)
    _set(client, h, 100000, None)
    body = {"axes": [{"input": "monthly_rent", "steps": [0]}]}
    cells = client.post(f"{URL}/{eid}/sensitivity", headers=h, json=body).json()["data"]["cells"]
    cf = next(c for c in cells if c["col_index"] == 0)
    assert cf["pass_state"] in {"fail", "unknown"}  # a $100,000 target cannot pass
    assert _res(client, h, eid)["verdict"]["status"] != "meets_criteria"
    other, _ = _filled(client, h)
    r = client.get(f"{URL}/compare", headers=h, params=[("ids", eid), ("ids", other), ("metric", "monthly_cash_flow")])
    assert r.status_code == 200


def test_sensitivity_service_forwards_defaults_to_every_cell(monkeypatch):
    from app.services import strategies
    from app.models.schemas.evaluations import EvaluationInputs
    from app.services import evaluation_service as svc

    profile = svc.apply_inputs(svc.build_new_profile("", "1 Oak St"), EvaluationInputs(**FILLED))

    entry = strategies.STRATEGIES["ltr"]
    real = entry.compute_results
    seen = []

    def spy(profile, **kw):
        seen.append(kw)
        return real(profile, **kw)

    monkeypatch.setitem(strategies.STRATEGIES, "ltr", type(entry)(**{**entry.__dict__, "compute_results": spy}))
    sens_run(profile, "ltr", [{"input": "monthly_rent", "steps": [0, 1]}], None, check_base=False,
             default_monthly_cash_flow_target=500.0, default_dscr_target=1.35)
    assert len(seen) == 3 and all(k == {"default_monthly_cash_flow_target": 500.0, "default_dscr_target": 1.35} for k in seen)


# ---- REQ-2605 history ---------------------------------------------------------------------------

def test_history_immutable_and_decisions_use_default(client, h, engine):
    eid, rev = _filled(client, h)
    snap = _save(client, h, eid, rev).json()["data"]
    assert snap["payload"]["assumptions"]["criteria"] == {"monthly_cash_flow_target": 300.0, "dscr_target": 1.2}
    counts = [_rows(engine, m) for m in (AnalysisSnapshot, DealVerdict, ActivityEvent)]
    _set(client, h, 500, 1.35)
    assert [_rows(engine, m) for m in (AnalysisSnapshot, DealVerdict, ActivityEvent)] == counts
    assert client.get(f"{URL}/{eid}", headers=h).json()["data"]["revision"] == rev
    again = client.get(f"{URL}/{eid}/analyses/{snap['id']}", headers=h).json()["data"]
    assert again["payload"] == snap["payload"]
    new = _save(client, h, eid, rev).json()["data"]
    assert new["payload"]["assumptions"]["criteria"] == {"monthly_cash_flow_target": 500, "dscr_target": 1.35}
    assert "monthly_cash_flow_target_source" not in str(new["payload"]["assumptions"])
    dec = _decide(client, h, eid, rev, "pursue", acknowledged_warnings=[])
    assert dec.status_code == 200, dec.text
    shown = _res(client, h, eid)["verdict"]["status"]
    with Session(engine) as s:
        v = s.exec(select(DealVerdict).where(DealVerdict.deal_id == eid)).all()
    assert v and v[-1].verdict_status == shown


@pytest.mark.parametrize("strategy,inputs", [("str", S_INPUTS), ("multifamily", M_INPUTS)])
def test_snapshot_records_resolved_target_per_strategy(client, h, strategy, inputs):
    eid, d = _nested(client, h, strategy, inputs)
    _set(client, h, 500, 1.35)
    snap = _save(client, h, eid, d["revision"]).json()["data"]
    assert snap["payload"]["assumptions"]["criteria"] == {"monthly_cash_flow_target": 500, "dscr_target": 1.35}


# ---- NFR-2601 migration -------------------------------------------------------------------------

def test_migration_up_down_up(tmp_path, monkeypatch):
    path = tmp_path / "mig.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{path}")
    eng = create_engine(f"sqlite:///{path}")
    command.upgrade(cfg, "0002")
    assert "user_criteria_defaults" not in inspect(eng).get_table_names()
    command.upgrade(cfg, "head")
    insp = inspect(eng)
    assert {c["name"] for c in insp.get_columns("user_criteria_defaults")} == {
        "id", "user_id", "monthly_cash_flow_target", "dscr_target", "created_at", "updated_at"}
    assert [u["name"] for u in insp.get_unique_constraints("user_criteria_defaults")] == ["uq_user_criteria_defaults_user_id"]
    assert [c["name"] for c in insp.get_check_constraints("user_criteria_defaults")] == ["ck_user_criteria_defaults_dscr"]
    with eng.begin() as c:
        c.execute(text("INSERT INTO users (id,email,display_name,is_active,created_at) VALUES ('u','a@b.co','A',1,'2026-01-01')"))
        c.execute(text("INSERT INTO user_criteria_defaults VALUES ('i','u',0,NULL,'2026-01-01','2026-01-01')"))
        with pytest.raises(Exception):
            c.execute(text("INSERT INTO user_criteria_defaults VALUES ('j','u',1,1.0,'2026-01-01','2026-01-01')"))
    with pytest.raises(Exception), eng.begin() as c:
        c.execute(text("INSERT INTO users (id,email,display_name,is_active,created_at) VALUES ('v','v@b.co','A',1,'2026-01-01')"))
        c.execute(text("INSERT INTO user_criteria_defaults VALUES ('k','v',1,101,'2026-01-01','2026-01-01')"))
    command.downgrade(cfg, "0002")
    insp = inspect(eng)
    assert "user_criteria_defaults" not in insp.get_table_names() and {"deals", "analysis_snapshots", "users"} <= set(insp.get_table_names())
    command.upgrade(cfg, "head")
    assert "user_criteria_defaults" in inspect(eng).get_table_names()
    eng.dispose()
