# Phase 23 Local MCP Server Implementation Plan

## Goal

Add a read-only local MCP server (`python -m app.mcp_server`, stdio) with five tools that reuse the existing router handlers and `compute_quick_results`. No route, calculation, migration, `ENGINE_VERSION` or frontend change.

## Source Specification

- `docs/specs/phase-23-local-mcp-server-spec.md`

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `backend/requirements.txt` | One new pinned line `mcp==1.30.0` | Modify |
| `backend/app/mcp_server/__init__.py` | Package marker | Create |
| `backend/app/mcp_server/__main__.py` | Entry point: startup checks, then `run(transport="stdio")` | Create |
| `backend/app/mcp_server/db.py` | Read-only engine, startup checks (REQ-2407, REQ-2409) | Create |
| `backend/app/mcp_server/privacy.py` | `finalize()`: lead scrub, secret guard, disclaimer (REQ-2408) | Create |
| `backend/app/mcp_server/server.py` | `FastMCP` server, five tools, error mapping (REQ-2401 to 2406, 2412) | Create |
| `backend/tests/test_mcp_server.py` | All MCP tests (REQ-2410) | Create |
| `backend/README.md` | Client config block, privacy sentence | Modify |
| `docs/specs/phase-23-local-mcp-server-spec.md` | Status line | Modify |

## Ordered Tasks

### Task 1: Dependency, license and handler probe (REQ-2411, D3)

- Requirements: REQ-2411, D3
- Dependencies: none
- Files: `backend/requirements.txt`, this plan (recorded results below)
- Steps: pick the newest `mcp` release that installs without moving a pinned package; record license, Python requirement, new transitive packages and size; probe a direct handler call with explicit `db` and `LocalPrincipal()`.
- Tests and expected results: clean-venv install, then the full backend suite unchanged.

Recorded results (run 2026-12-28, clean Python 3.13.16 venv):

- `mcp==2.4.1` (latest) was rejected: it moves `anyio` from 4.9.0 to 4.16.0 and `starlette` from 0.46.2 to 1.11.2, which conflicts with the pins (REQ-2411 forbids moving a pin). `mcp==1.30.0` (MIT, `Requires-Python >=3.10`) installs with no existing pin changed.
- New packages (8): `mcp 1.30.0` (MIT), `httpx-sse 0.4.3` (MIT), `jsonschema 4.26.0` (MIT), `jsonschema-specifications 2025.9.1` (MIT), `referencing 0.37.0` (MIT), `rpds-py 2026.12.2` (MIT), `PyJWT 2.15.1` (MIT), `sse-starlette 3.0.3` (BSD-3-Clause). All on the accepted list. `rpds-py` ships a compiled wheel (not pure Python).
- Site-packages size: 141 MB before, 146 MB after (about +5 MB).
- Install steps for a test venv: `python3.13 -m venv /tmp/p23-venv && /tmp/p23-venv/bin/pip install -r backend/requirements.txt`.

Further recorded results (build, 2026-12-28):

- Handlers are callable directly with keyword arguments `db=` and `current_user=LocalPrincipal()`; D3 holds and no extraction commit was needed.
- SDK names in `mcp==1.30.0`: `mcp.server.fastmcp.FastMCP` (`tool`, `run(transport="stdio")`), in-memory client `mcp.shared.memory.create_connected_server_and_client_session`. FastMCP already calls the low-level `call_tool(validate_input=False)`, so the `_Server` subclass validates arguments against the declared `inputSchema` itself and returns `{code, message}`. Tools return `CallToolResult`, so no `outputSchema` is generated and the REQ-2408 dict is the `structuredContent`.
- `mcp 2.x` was not used (see above); `mcp==1.30.0` is the newest 1.x.
- Import time of `app.mcp_server.server` was not measured separately; `list_deals` on 500 deals and 5,000 snapshots took 0.11 s in the NFR-2402 test.

### Task 2: Read-only engine and startup checks (REQ-2407, REQ-2409)

- Requirements: REQ-2407, REQ-2409
- Dependencies: Task 1
- Files: `backend/app/mcp_server/db.py`, `backend/tests/test_mcp_server.py`
- Steps: write failing tests (hosted mode, missing file, stale revision exit 2; relative URL becomes absolute `mode=ro` URI; write blocked; file hash unchanged; WAL outcome); implement.
- Tests and expected results: tests pass. WAL outcome: with a throwaway database switched to WAL by a separate writer that stayed open (inside `BEGIN IMMEDIATE`), the read-only server read `list_deals` successfully. The case with no `-shm` file and the app stopped was not tested [Assumption]; the README keeps the "keep the database out of WAL mode" advice.

### Task 3: Privacy filter (REQ-2408)

- Requirements: REQ-2408
- Dependencies: Task 1
- Files: `backend/app/mcp_server/privacy.py`, tests
- Steps: tests for recursive scrub, secret guard (key and value rules), no false positives on `/Users/...` or "token" text, disclaimer and `engine_version`; implement `finalize`.
- Tests and expected results: pass.

### Task 4: Five tools (REQ-2402 to REQ-2406, REQ-2412)

- Requirements: REQ-2402, REQ-2403, REQ-2404, REQ-2405, REQ-2406, REQ-2412
- Dependencies: Tasks 2 and 3
- Files: `backend/app/mcp_server/server.py`, tests
- Steps: tests (parity with handlers, pagination, not_found, validation, quick parity and no writes, schema table, no `outputSchema`); implement tools with error mapping (`not_found`, `invalid_input`, `internal_error`).
- Tests and expected results: pass over the SDK in-memory client session.

### Task 5: Entry point, stdio and subprocess smoke (REQ-2401, REQ-2410, NFR-2401)

- Requirements: REQ-2401, REQ-2410, NFR-2401
- Dependencies: Task 4
- Files: `backend/app/mcp_server/__main__.py`, tests
- Steps: subprocess test from the README config block; clean stdout; no sockets; static scan; NFR-2402 timing test.
- Tests and expected results: `pytest tests/test_mcp_server.py` under 30 s.

### Task 6: README and non-regression (REQ-2401, NFR-2403)

- Requirements: REQ-2401, NFR-2403
- Dependencies: Task 5
- Files: `backend/README.md`
- Steps: add the config block and the data-leaves-the-machine sentence; run full suites.
- Tests and expected results: backend and root suites pass with the same counts plus the new tests.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-2401 | 5, 6 | subprocess initialize test from the README block; stdout and socket tests |
| REQ-2402 | 4 | `list_deals` tests incl. parity and lead scrub |
| REQ-2403 | 4 | `get_deal` tests |
| REQ-2404 | 4 | `list_analyses` pagination tests |
| REQ-2405 | 4 | `get_analysis` tests |
| REQ-2406 | 4 | `quick_analyze` parity and no-write tests |
| REQ-2407 | 2 | read-only guard tests |
| REQ-2408 | 3 | privacy tests |
| REQ-2409 | 2, 5 | startup failure tests |
| REQ-2410 | 5 | the test file itself |
| REQ-2411 | 1 | recorded results above |
| REQ-2412 | 4 | `tools/list` schema tests |
| NFR-2401 | 5 | static scan, sockets-disabled run |
| NFR-2402 | 5 | timing test |
| NFR-2403 | 6 | full suites |

## Release Verification

- Exact commands: `cd backend && .venv/bin/python -m pytest tests/test_mcp_server.py` (venv with `mcp`), `cd backend && pytest tests/`, `pytest tests/`; frontend type-check, lint, test:unit, build.
- Expected results: all pass; `package*.json` unchanged; `requirements.txt` has exactly one new line.
- Data or migration checks: none; no migration, no schema change, no `ENGINE_VERSION` change.
