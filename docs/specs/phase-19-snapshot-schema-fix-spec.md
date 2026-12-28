# Phase 19 Snapshot Schema Version Fix Specification

## Status

Approved by agent review under the owner's delegation of 2026-12-27 (the owner can overturn it); not yet implemented.

This is a bug fix of behavior already specified in `docs/specs/2026-12-22-vue-redesign-slice-2-spec.md`
(server-built snapshots use `schema_version: 2`; readers branch on version; v1 rows stay valid; no
migration). It adds no feature, route, field or stored-data change. No code starts until the
owner approves this spec and its plan.

## Problem and Goals

The Slice 2 spec says server-built snapshots are `schema_version: 2`. The code is out of step
[Evidence: grep of `backend/app` on 2026-12-27]:

- `services/calc/analysis_history.py:26` sets `SNAPSHOT_SCHEMA_VERSION = 2`; the server-built
  builders write it.
- Server-built saves do NOT hit the bug. They go through `save_analysis_server_built`
  (`deal_repo.py:860`) from the evaluation routes, which never call `_validate_snapshot_payload`.
  That is why existing API tests that save v2 (`test_evaluation_decisions_api.py:78`,
  `test_evaluation_strategy_api.py:146`, `test_evaluation_str_api.py:74`) pass.
- `_validate_snapshot_payload` (`deal_repo.py:57`) is called only at `deal_repo.py:191`, inside
  `_save_analysis_snapshot`, reached via `save_analysis_snapshot`. Its callers are the
  client-supplied-payload routes in `routers/v1/deals.py`: `POST /api/v1/deals/with-analysis`
  (line 227), `POST /api/v1/deals/{deal_id}/revision-analysis` (line 334) and the deprecated
  `POST /api/v1/deals/{deal_id}/analyses` (line 673).
- Those routes take `AnalysisCreate` / `AnalysisSnapshotPayload`
  (`models/schemas/deals.py:12`, `schema_version: Literal[1]`), so a client-supplied v2 payload
  gets Pydantic 422; the repo check `!= 1` (`deal_repo.py:69`) is a second, deeper rejection of 2.
- `restore_snapshot` (`services/calc/analysis_history.py:234`) accepts only 1. Intentional: v2
  has no `inputs.profile` (Slice 2 spec, snapshot decision). It is not called by any route
  (Slice 2 spec line 577); only tests call it.

So the defect is: the client-supplied save path and the repo validator reject the current
version 2 while the server-built path writes it. The three client routes cannot store a v2
snapshot, and the repo would reject one even if the schema allowed it.

Goals:

- The repository and the request schema accept the current version (2) and the legacy version (1).
- Unknown versions (0, 3, a string, missing) are still rejected.
- Old v1 rows stay readable and restorable; no data is rewritten.

## Scope

### In scope

- One shared definition of the accepted versions, used by `deal_repo.py` and `schemas/deals.py`.
- A failing test first, then the validator and schema fix.
- Tests for accept (1, 2), reject (others), and v1 restore unchanged.
- A clear restore error for v2 (see D4).

### Out of scope

- A v3 payload, any payload shape change, or upgrading stored v1 rows (no migration, owner rule).
- Changing `make_snapshot` (legacy v1 writer kept for restore fixtures) or the legacy reader.
- Enabling restore for v2 (needs a product decision; v2 has no stored profile).
- Frontend changes, including regenerating `frontend/src/api/schema.d.ts` (see Risks, Decided).

## Users and Scenarios

- **Client-supplied v2 payload (API caller, wizard create or revision):** posts a v2 snapshot
  to `with-analysis`, `revision-analysis` or `{deal_id}/analyses`; today it gets 422, after the
  fix it is stored. The Owner's normal Save on the Analysis step uses the server-built path and
  is already working; it must not regress.
- **Owner opening old history:** v1 rows open in the legacy reader and "Restore as draft" still
  works for them.
- **Owner opening a v2 row and trying to restore:** gets the existing "lacks a complete editable
  draft" message, not a crash.

## Assumptions and Decisions

| ID | Call | Reason |
| --- | --- | --- |
| D1 | Accepted versions are the set `{1, 2}`, defined once next to `SNAPSHOT_SCHEMA_VERSION` and imported by the repo and schema. | One source of truth stops the next version bump from repeating this bug. |
| D2 | `AnalysisSnapshotPayload.schema_version` becomes `Literal[1, 2]`. | Keeps Pydantic's 422 on bad values; smallest change. |
| D3 | The repo check stays as a runtime check (`ValueError`), now `not in {1, 2}`. | Same error path and message as today; the repo is the last trust boundary. |
| D4 | `restore_snapshot` stays v1-only; its error for v2 is unchanged. [Assumption] Owner wants no v2 restore now. | Slice 2 documents it; v2 has no `inputs.profile`. Restoring from `inputs.evaluation` is a new feature. |
| D5 | No migration; v1 rows are never rewritten. | Owner rule; Slice 2 spec says readers branch on version. |
| D6 | Order of work: failing test, observe failure, fix, observe pass. | AGENTS.md TDD and bug-fix rules. |

## Functional Requirements

### REQ-2001: Repository accepts v1 and v2

- Behavior: `_validate_snapshot_payload` accepts `schema_version` 1 and 2 and rejects every other
  value, including `True`, `"2"`, `0`, `3` and missing. The repository rejects with
  `ValueError("Unsupported analysis snapshot schema version")`; on the deprecated
  `POST /api/v1/deals/{deal_id}/analyses` route a repo `ValueError` maps to
  404 today (`deals.py:687`) and stays unchanged.
- Acceptance criteria:
  - A repository-level test calls `save_analysis_snapshot` with a v2 payload (from
    `build_snapshot_payload`) and succeeds; it fails on current `main` before the fix.
  - A test saving a v1 payload still succeeds.
  - Tests for 0, 3, `"2"` and missing each raise `ValueError` "Unsupported analysis snapshot
    schema version".
  - Boolean `True` is rejected (`True == 1` in Python; the check uses an explicit type check).

### REQ-2002: Request schema accepts v1 and v2

- Behavior: `AnalysisSnapshotPayload` accepts 1 and 2. Any other value is rejected by Pydantic
  with HTTP 422 before the repository runs, so a repo `ValueError` for a bad version is not
  reachable through these routes after the fix.
- Acceptance criteria: API tests post a payload to `POST /api/v1/deals/{deal_id}/analyses` with
  `schema_version` 1 and 2 and get 200 with the snapshot in the envelope; 3 and `"2"` get 422.
  The failing-first test is the 2 case on this route (422 on `main` today). A second test posts
  v2 to `POST /api/v1/deals/with-analysis` and gets 200.

### REQ-2003: One definition of supported versions

- Behavior: the supported set lives beside `SNAPSHOT_SCHEMA_VERSION` and the writer constant is a
  member of it.
- Acceptance criteria: a test asserts `SNAPSHOT_SCHEMA_VERSION` is in the supported set, so a
  future bump without updating the set fails the suite.

### REQ-2004: Restore and reading unchanged

- Behavior: v1 restore works as today; a v2 restore request returns the existing
  "This historical analysis lacks a complete editable draft." error; reading v1 and v2 rows
  through history and snapshot views is unchanged.
- Acceptance criteria: existing restore and history tests pass unmodified; one new test calls
  `restore_snapshot` directly (`services/calc/analysis_history.py:234`, the only entry point; no
  route calls it) in `backend/tests/calc/test_analysis_history.py` with a v2 payload and asserts
  `ValueError("This historical analysis lacks a complete editable draft.")`.

## Non-Functional Requirements

### NFR-2001: No migration, dependency or shape change

- Behavior: no Alembic revision, new package, new route, or payload field.
- Acceptance criteria: `backend/alembic/`, `package.json` and `requirements*.txt` are
  unchanged; no new file appears in
  `backend/alembic/versions/` (it holds `0001_initial_schema.py` and `0002_deal_strategy.py`), so
  the Alembic head stays `0002` (`down_revision` chain 0001 -> 0002; confirm with `alembic heads`).

### NFR-2002: Non-regression

- Behavior: no calculation, verdict or money value changes.
- Acceptance criteria: `cd backend && pytest tests/` and root `pytest tests/` pass; existing
  tests change only where they asserted that version 2 is rejected (none expected).

## Errors, Data, and State

- Unsupported version, request layer: Pydantic 422 on all three client routes.
- Unsupported version, repository (direct callers, tests): `ValueError`. Via the deprecated
  `{deal_id}/analyses` route a repo `ValueError` is mapped to 404 (`deals.py:687`); this mapping is
  not changed. `with-analysis` and `revision-analysis` have no `ValueError` handler; not changed.
- Stored data: rows are append-only and immutable; v1 and v2 rows coexist.
- Retried saves with the same `operation_id` and content still return the existing row.

## Financial Constraints

- Formulas: none touched.
- Units and periods: none touched.
- Defaults and benchmarks: none touched.
- Estimate and disclaimer requirements: unchanged.

## Testing and Validation

- Backend (from `backend/`): `pytest tests/test_repositories.py`, the evaluation API tests, then
  `pytest tests/`. Report the failing-first run and the passing run with exact commands.
- Root: `pytest tests/` (SDD gate). No frontend or e2e run is needed.

## Risks and Open Questions

- Resolved: the failing path is the client-supplied save (see Problem). If the failing-first
  test unexpectedly passes on `main`, the plan stops and reports instead of changing code.
- Open: should v2 restore be built later from `inputs.evaluation`? Deferred; separate spec.
- Decided: `frontend/src/api/schema.d.ts` is out of scope for this backend fix. Reason [Assumption, unverified]: the
  frontend never sends a client-built snapshot (it uses server-built saves), so the stale type
  has no runtime effect. The existing command `cd frontend && npm run gen:api` can refresh it in a
  later frontend change; it is not run here.
- Risk: widening the set lets a client post a v2 payload with a v1 shape. Mitigation: shape
  checks stay as today; per-version shape validation is out of scope and noted for a later phase.
