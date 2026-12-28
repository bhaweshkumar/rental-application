"""Phase 23 local MCP server tests (REQ-2401 to REQ-2412, NFR-2401, NFR-2402). No network, no real client."""
import asyncio
import hashlib
import json
import os
import re
import socket
import sqlite3
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest

pytest.importorskip("mcp")

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.encoders import jsonable_encoder  # noqa: E402
from mcp.shared.memory import create_connected_server_and_client_session  # noqa: E402
from sqlmodel import Session, create_engine, select  # noqa: E402

import app.database  # noqa: E402
from app.auth.dependencies import LocalPrincipal  # noqa: E402
from app.config import Settings  # noqa: E402
from app.mcp_server import db as mcp_db  # noqa: E402
from app.mcp_server.privacy import DISCLAIMER, finalize  # noqa: E402
from app.mcp_server.server import build_server  # noqa: E402
from app.models.db.analysis_snapshot import AnalysisSnapshot  # noqa: E402
from app.models.db.deal import Deal  # noqa: E402
from app.models.schemas.evaluations import EvaluationCreate, EvaluationUpdate  # noqa: E402
from app.models.schemas.quick import QuickRequest  # noqa: E402
from app.routers.v1 import deals as deals_router, evaluations as ev  # noqa: E402
from app.services import evaluation_service as svc  # noqa: E402
from app.services.quick_service import compute_quick_results  # noqa: E402
from tests.test_evaluations_api import FILLED  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]
README = BACKEND.parent / "README.md"
SECRET = "unit-test-secret-key-0123456789"
LEAD = {"received_at": "2026-12-01T00:00:00Z", "contact_name": "Zed Seller", "contact_phone": "555-0100"}
TOOLS = {"list_deals", "get_deal", "list_analyses", "get_analysis", "quick_analyze"}
QUICK_FINANCED = dict(use_suggestions=False, purchase_price=210000, monthly_rent=1900, monthly_expenses=700,
                      purchase_mode="financed", down_payment=42000, interest_rate_pct=7, term_years=30)
QUICK_CASH = dict(use_suggestions=True, purchase_price=150000, monthly_rent=1400, monthly_expenses=500, purchase_mode="cash")


def _migrate(path: Path) -> None:
    engine = create_engine(f"sqlite:///{path}")
    cfg = Config()
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    with engine.connect() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")
        connection.commit()
    engine.dispose()


def _settings(path: Path, **kw) -> Settings:
    base = dict(database_url=f"sqlite:///{path}", deployment_mode="local", secret_key=SECRET,
                local_credential_path=str(path.parent / "cred" / "credential"))
    return Settings(_env_file=None, **{**base, **kw})


@pytest.fixture(name="seed")
def seed_fixture(tmp_path):
    """Throwaway database at the Alembic head: complete deal (with lead, 25 saves), incomplete deal, archived deal."""
    path = tmp_path / "rental.db"
    _migrate(path)
    engine = create_engine(f"sqlite:///{path}")
    ids = {}
    with Session(engine) as s:
        who = LocalPrincipal()
        for key, name in (("full", "12 Elm St"), ("empty", "Incomplete"), ("arch", "Archived")):
            created = ev.create_evaluation(request=EvaluationCreate(name=name, address=f"{name} Rd"), db=s, current_user=who)["data"]
            ids[key] = created["id"]
        ev.update_evaluation(
            evaluation_id=ids["full"], db=s, current_user=who,
            request=EvaluationUpdate.model_validate({"expected_revision": 1, "inputs": FILLED}),
        )
        for key in ("full", "arch"):
            deal = s.get(Deal, ids[key])
            data = json.loads(json.dumps(deal.deal_data))
            data.setdefault("other_details", {})
            if key == "full":
                data["other_details"]["lead"] = dict(LEAD)
            deal.deal_data = data
            deal.archived = key == "arch"
            s.add(deal)
        s.commit()
        for i in range(25):
            s.add(AnalysisSnapshot(deal_id=ids["full"], assessment_revision=1, payload={
                "origin": "save", "n": i, "inputs": {"lead": {"contact_name": "Zed"}, "x": 1},
                "rows": [{"lead_unread": True, "keep": i}]}))
        s.commit()
    engine.dispose()
    return path, ids


@pytest.fixture(name="server")
def server_fixture(seed):
    path, _ = seed
    return build_server(_settings(path), path.resolve())


def call(server, name, arguments=None):
    async def go():
        async with create_connected_server_and_client_session(server) as client:
            return await client.call_tool(name, arguments or {})
    return asyncio.run(go())


def ok(server, name, arguments=None) -> dict:
    result = call(server, name, arguments)
    assert not result.isError, result.content
    return result.structuredContent


def err(server, name, arguments=None) -> dict:
    result = call(server, name, arguments)
    assert result.isError
    body = json.loads(result.content[0].text)
    assert set(body) == {"code", "message"}
    return body


def _handler_data(seed, fn, **kw):
    path, _ = seed
    engine = create_engine(f"sqlite:///{path}")
    with Session(engine) as s:
        data = jsonable_encoder(fn(db=s, current_user=LocalPrincipal(), **kw)["data"])
    engine.dispose()
    return data


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _no_key(value, banned):
    if isinstance(value, dict):
        assert not banned & set(value)
        [_no_key(v, banned) for v in value.values()]
    elif isinstance(value, list):
        [_no_key(v, banned) for v in value]


LEAD_KEYS = {"lead", "lead_received_at", "lead_unread", "unread_leads"}


# REQ-2402
def test_list_deals_default_archived_parity_and_lead_scrub(seed, server):
    out = ok(server, "list_deals")
    assert len(out["items"]) == 2
    assert out["counts"]["total"] == 2
    assert ok(server, "list_deals", {"archived": True})["counts"]["total"] == 1
    api = _handler_data(seed, ev.list_evaluations, archived=False)
    for item in api["items"]:
        item.pop("lead_received_at"), item.pop("lead_unread")
    api["counts"].pop("unread_leads")
    assert {k: v for k, v in out.items() if k not in ("engine_version", "disclaimer")} == api
    _no_key(out, LEAD_KEYS)


def test_list_deals_empty_database_does_not_insert_local_user(tmp_path):
    path = tmp_path / "empty.db"
    _migrate(path)
    before = _digest(path)
    out = ok(build_server(_settings(path), path.resolve()), "list_deals")
    assert out["items"] == [] and _digest(path) == before


# REQ-2403
def test_get_deal_results_equal_engine_and_no_lead(seed, server):
    _, ids = seed
    out = ok(server, "get_deal", {"deal_id": ids["full"]})
    api = _handler_data(seed, ev.get_evaluation, evaluation_id=ids["full"])
    assert out["results"] == api["results"] and out["revision"] == api["revision"]
    _no_key(out, LEAD_KEYS)
    assert "lead" in api["inputs"]


def test_get_deal_incomplete_has_missing_and_null_not_zero(seed, server):
    _, ids = seed
    out = ok(server, "get_deal", {"deal_id": ids["empty"]})
    assert out["results"] == _handler_data(seed, ev.get_evaluation, evaluation_id=ids["empty"])["results"]


def test_get_deal_unknown_id_not_found(server):
    body = err(server, "get_deal", {"deal_id": "nope"})
    assert body == {"code": "not_found", "message": "Deal not found"}


# REQ-2404
def test_list_analyses_paging(seed, server):
    _, ids = seed
    first = ok(server, "list_analyses", {"deal_id": ids["full"]})
    assert (len(first["items"]), first["has_more"], first["next_offset"]) == (20, True, 20)
    second = ok(server, "list_analyses", {"deal_id": ids["full"], "offset": 20})
    assert (len(second["items"]), second["has_more"]) == (5, False)
    for bad in (0, 101):
        assert err(server, "list_analyses", {"deal_id": ids["full"], "limit": bad})["code"] == "invalid_input"
    assert err(server, "list_analyses", {"deal_id": "nope"})["code"] == "not_found"


# REQ-2405 and REQ-2408(a)
def test_get_analysis_scrubs_only_lead_keys(seed, server):
    path, ids = seed
    snap = ok(server, "list_analyses", {"deal_id": ids["full"]})["items"][0]
    out = ok(server, "get_analysis", {"deal_id": ids["full"], "snapshot_id": snap["id"]})
    _no_key(out, LEAD_KEYS)
    n = out["payload"]["n"]
    assert out["payload"] == {"origin": "save", "n": n, "inputs": {"x": 1}, "rows": [{"keep": n}]}
    assert err(server, "get_analysis", {"deal_id": ids["empty"], "snapshot_id": snap["id"]})["code"] == "not_found"


# REQ-2406
def test_quick_analyze_parity_and_no_writes(seed, server):
    path, _ = seed
    before = _digest(path)
    for args in (QUICK_CASH, QUICK_FINANCED, {**QUICK_FINANCED, "down_payment": 70000, "term_years": 15}):
        out = ok(server, "quick_analyze", args)
        expected = jsonable_encoder(compute_quick_results(QuickRequest(mode="QUICK", strategy="ltr", **args)))
        assert {k: v for k, v in out.items() if k != "disclaimer"} == {**expected, "engine_version": expected["engine_version"]}
    assert _digest(path) == before


@pytest.mark.parametrize("args", [
    {**QUICK_CASH, "purchase_price": 0},
    {**QUICK_FINANCED, "down_payment": None},
    {**QUICK_CASH, "interest_rate_pct": 5},
    {**QUICK_CASH, "use_suggestions": "yes"},
    {k: v for k, v in QUICK_CASH.items() if k != "use_suggestions"},
    {**QUICK_CASH, "mode": "QUICK"},
])
def test_quick_analyze_rejects_invalid_input(server, args):
    args = {k: v for k, v in args.items() if v is not None}
    assert err(server, "quick_analyze", args)["code"] == "invalid_input"


# REQ-2412
def test_tools_list_schemas(server):
    async def go():
        async with create_connected_server_and_client_session(server) as client:
            return (await client.list_tools()).tools
    tools = {t.name: t for t in asyncio.run(go())}
    assert set(tools) == TOOLS
    for t in tools.values():
        assert t.inputSchema["additionalProperties"] is False and t.outputSchema is None
    p = tools["list_analyses"].inputSchema
    assert p["required"] == ["deal_id"]
    assert (p["properties"]["limit"]["minimum"], p["properties"]["limit"]["maximum"], p["properties"]["limit"]["default"]) == (1, 100, 20)
    assert p["properties"]["offset"]["minimum"] == 0 and p["properties"]["deal_id"]["maxLength"] == 64
    assert tools["get_analysis"].inputSchema["required"] == ["deal_id", "snapshot_id"]
    assert tools["list_deals"].inputSchema["properties"]["archived"]["default"] is False
    q = tools["quick_analyze"].inputSchema
    assert set(q["properties"]) == set(QuickRequest.model_fields) - {"mode", "strategy"}
    assert set(q["required"]) == {"use_suggestions", "purchase_price", "monthly_rent", "monthly_expenses", "purchase_mode"}
    assert q["properties"]["purchase_mode"]["enum"] == ["cash", "financed"]
    assert q["properties"]["purchase_price"]["exclusiveMinimum"] == 0 and q["properties"]["purchase_price"]["maximum"] == 1e12
    assert q["properties"]["closing_costs_pct"]["type"] == "integer" and q["properties"]["name"]["maxLength"] == 120
    assert q["properties"]["address"]["maxLength"] == 300 and q["properties"]["term_years"]["maximum"] == 100


def test_extra_property_and_oversized_input_rejected(seed, server):
    _, ids = seed
    assert err(server, "list_deals", {"archived": False, "x": 1})["code"] == "invalid_input"
    assert err(server, "get_deal", {"deal_id": "x" * 65})["code"] == "invalid_input"
    assert err(server, "get_deal", {})["code"] == "invalid_input"


# REQ-2407
def test_session_cannot_write_and_file_unchanged(seed):
    path, ids = seed
    before = _digest(path)
    engine = mcp_db.make_readonly_engine(path.resolve())
    with mcp_db.readonly_session(engine) as s:
        s.add(Deal(user_id="x", address="a", asset_type="b", deal_data={}))
        with pytest.raises(RuntimeError):
            s.commit()
    with mcp_db.readonly_session(engine) as s, pytest.raises(Exception, match="readonly|read-only"):
        s.connection().exec_driver_sql("DELETE FROM deals")
    assert _digest(path) == before


def test_full_tool_suite_leaves_file_hash_and_never_uses_module_engine(seed, monkeypatch):
    path, ids = seed
    before = _digest(path)

    class Boom:
        def __getattr__(self, _):
            raise AssertionError("module engine used")

    def boom(*a, **k):
        raise AssertionError("get_db used")

    monkeypatch.setattr(app.database, "engine", Boom())
    monkeypatch.setattr(app.database, "get_db", boom)
    server = build_server(_settings(path), path.resolve())
    snap = ok(server, "list_analyses", {"deal_id": ids["full"]})["items"][0]["id"]
    ok(server, "list_deals"), ok(server, "get_deal", {"deal_id": ids["full"]})
    ok(server, "get_analysis", {"deal_id": ids["full"], "snapshot_id": snap})
    ok(server, "quick_analyze", QUICK_CASH)
    assert _digest(path) == before


def test_write_inside_tool_is_blocked(seed, monkeypatch):
    path, ids = seed
    before = _digest(path)

    def writer(evaluation_id, db, current_user):
        db.connection().exec_driver_sql("UPDATE deals SET archived = 1")
        return {"data": {}}

    monkeypatch.setattr(ev, "get_evaluation", writer)
    server = build_server(_settings(path), path.resolve())
    assert err(server, "get_deal", {"deal_id": ids["full"]})["code"] == "internal_error"
    assert _digest(path) == before


def test_relative_url_becomes_absolute_ro_uri_and_missing_file_not_created(tmp_path, monkeypatch):
    folder = tmp_path / "with space"
    folder.mkdir()
    (folder / "x.db").write_bytes(b"")
    monkeypatch.chdir(folder)
    path = mcp_db.database_path(Settings(_env_file=None, database_url="sqlite:///./x.db"))
    assert path.is_absolute()
    url = str(mcp_db.make_readonly_engine(path).url)
    assert "file:" in url and "mode=ro" in url and "uri=true" in url and "%20" in url
    monkeypatch.chdir(tmp_path)
    missing = Settings(_env_file=None, database_url="sqlite:///./nope.db", deployment_mode="local")
    with pytest.raises(mcp_db.StartupError):
        mcp_db.check_startup(missing)
    assert not (tmp_path / "nope.db").exists()


def test_non_sqlite_and_memory_urls_refused():
    for url in ("postgresql://u:p@h/db", "sqlite://", "sqlite:///:memory:"):
        with pytest.raises(mcp_db.StartupError):
            mcp_db.database_path(Settings(_env_file=None, database_url=url))


def test_wal_database_read_outcome(seed):
    """Records whether a read-only server can read a WAL database while a writer stays open."""
    path, ids = seed
    writer = sqlite3.connect(path)
    writer.execute("PRAGMA journal_mode=WAL")
    writer.execute("BEGIN IMMEDIATE")
    try:
        server = build_server(_settings(path), path.resolve())
        result = call(server, "list_deals")
        outcome = "reads" if not result.isError else json.loads(result.content[0].text)["message"]
    finally:
        writer.rollback()
        writer.close()
    assert outcome == "reads" or outcome in ("The server could not read this data.", "The database is busy; try again.")
    print("WAL outcome:", outcome)


# REQ-2408
def test_finalize_scrubs_nested_leads_and_adds_fields():
    out = finalize({"a": [{"lead_unread": 1, "k": {"lead": {}, "v": 2}}], "unread_leads": 3}, ())
    assert out["a"] == [{"k": {"v": 2}}] and "unread_leads" not in out
    assert out["disclaimer"] == DISCLAIMER and out["engine_version"] == svc.ENGINE_VERSION


def test_finalize_free_text_is_not_rejected():
    note = {"notes": "/Users/someone/x token here", "name": "/Users/someone/"}
    assert finalize(note, (SECRET,))["notes"] == note["notes"]


@pytest.mark.parametrize("payload", [{"Database_URL": "x"}, {"x": [{"api_key": 1}]}, {"x": f"see {SECRET} here"}])
def test_finalize_rejects_secrets(payload):
    from app.mcp_server.privacy import SecretLeak
    with pytest.raises(SecretLeak):
        finalize(payload, (SECRET,))


def test_secret_in_deal_text_returns_fixed_error(seed):
    path, ids = seed
    engine = create_engine(f"sqlite:///{path}")
    with Session(engine) as s:
        deal = s.get(Deal, ids["empty"])
        deal.address = f"{SECRET} street"
        s.add(deal)
        s.commit()
    engine.dispose()
    body = err(build_server(_settings(path), path.resolve()), "list_deals")
    assert body == {"code": "internal_error", "message": "The server could not read this data."}


def test_no_secret_or_path_in_any_result_and_every_result_has_disclaimer(seed, server):
    path, ids = seed
    snap = ok(server, "list_analyses", {"deal_id": ids["full"]})["items"][0]["id"]
    results = [call(server, n, a) for n, a in (
        ("list_deals", {}), ("get_deal", {"deal_id": ids["full"]}), ("list_analyses", {"deal_id": ids["full"]}),
        ("get_analysis", {"deal_id": ids["full"], "snapshot_id": snap}), ("quick_analyze", QUICK_CASH),
        ("get_deal", {"deal_id": "nope"}))]
    for r in results:
        text = json.dumps(r.model_dump(mode="json"))
        for banned in (SECRET, str(path), str(path.resolve()), str(path.parent / "cred")):
            assert banned not in text
        if not r.isError:
            assert r.structuredContent["engine_version"] == svc.ENGINE_VERSION and r.structuredContent["disclaimer"]


# REQ-2409
def _run(env, cwd=BACKEND, stdin=b""):
    full = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "SYSTEMROOT")}
    full.update(env)
    return subprocess.run([sys.executable, "-m", "app.mcp_server"], cwd=cwd, env=full, input=stdin,
                          capture_output=True, timeout=60)


def test_startup_failures_exit_2_and_change_nothing(tmp_path, seed):
    path, _ = seed
    before = _digest(path)
    hosted = _run({"DATABASE_URL": f"sqlite:///{path}"})
    missing = _run({"DEPLOYMENT_MODE": "local", "DATABASE_URL": f"sqlite:///{tmp_path}/none.db"})
    stale = tmp_path / "stale.db"
    sqlite3.connect(stale).executescript("create table alembic_version(version_num varchar(32)); insert into alembic_version values ('old');")
    stale_run = _run({"DEPLOYMENT_MODE": "local", "DATABASE_URL": f"sqlite:///{stale}"})
    for r in (hosted, missing, stale_run):
        assert r.returncode == 2 and r.stdout == b"" and r.stderr
    assert not (tmp_path / "none.db").exists() and _digest(path) == before


# REQ-2401 and REQ-2410: README config block drives a real subprocess
def _readme_config() -> dict:
    block = re.search(r"```json\n(\{\n  \"mcpServers\".*?)```", README.read_text(), re.S).group(1)
    return json.loads(block)["mcpServers"]["rental-application"]


def test_readme_block_starts_server_and_initialize_answers(seed):
    path, _ = seed
    cfg = _readme_config()
    assert set(cfg) == {"command", "args", "cwd", "env"} and cfg["args"] == ["-m", "app.mcp_server"]
    assert set(cfg["env"]) == {"DEPLOYMENT_MODE", "DATABASE_URL"} and cfg["env"]["DEPLOYMENT_MODE"] == "local"
    env = {"DEPLOYMENT_MODE": "local", "DATABASE_URL": cfg["env"]["DATABASE_URL"].replace("/ABS/PATH/TO/rental_platform.db", str(path))}
    assert cfg["env"]["DATABASE_URL"].startswith("sqlite:////ABS/PATH/TO/")
    frames = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    ]
    result = _run(env, stdin="".join(json.dumps(f) + "\n" for f in frames).encode())
    lines = [json.loads(line) for line in result.stdout.decode().splitlines() if line.strip()]  # every stdout line is a frame
    assert lines[0]["result"]["serverInfo"]["name"] == "rental-application" and "tools" in lines[0]["result"]["capabilities"]
    assert {t["name"] for t in lines[1]["result"]["tools"]} == TOOLS


# NFR-2401
def test_tools_work_with_sockets_disabled(seed, monkeypatch):
    path, ids = seed

    def no_socket(*a, **k):
        raise AssertionError("socket used")

    # The in-memory event loop needs a socketpair, so block the network verbs instead of the class.
    for verb in ("connect", "connect_ex", "bind", "listen"):
        monkeypatch.setattr(socket.socket, verb, no_socket)
    server = build_server(_settings(path), path.resolve())
    assert ok(server, "get_deal", {"deal_id": ids["full"]})["id"] == ids["full"]


def test_static_scan_of_mcp_package():
    src = "\n".join(p.read_text() for p in (BACKEND / "app" / "mcp_server").glob("*.py"))
    assert not re.search(r"^\s*(from|import)\s+(app\.main|app\.routers\.v1\.providers|httpx|requests)\b", src, re.M)
    assert not re.search(r"\b(commit|add|delete)\(|\.exec\(", src)


# NFR-2402
def test_performance_on_large_database(tmp_path):
    path = tmp_path / "big.db"
    _migrate(path)
    engine = create_engine(f"sqlite:///{path}")
    with Session(engine) as s:
        owner = ev.create_evaluation(request=EvaluationCreate(name="seed", address="1 Seed"), db=s, current_user=LocalPrincipal())["data"]
        template = s.get(Deal, owner["id"])
        for i in range(499):
            s.add(Deal(user_id=template.user_id, address=f"{i} Bulk St", asset_type=template.asset_type, deal_data=template.deal_data))
        s.flush()
        for i, deal in enumerate(s.exec(select(Deal)).all()):
            for j in range(10):
                s.add(AnalysisSnapshot(deal_id=deal.id, assessment_revision=1, payload={"origin": "save", "n": j}))
        s.commit()
    engine.dispose()
    server = build_server(_settings(path), path.resolve())
    start = time.perf_counter()
    ok(server, "list_deals")
    elapsed = time.perf_counter() - start
    print("list_deals on 500 deals:", round(elapsed, 3), "s")
    assert elapsed < 2.0
