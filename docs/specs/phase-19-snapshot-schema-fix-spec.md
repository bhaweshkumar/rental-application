# Phase 19 Snapshot Schema Version Fix Specification

## Status

Draft, awaiting review.

This is a bug fix of behavior already specified in `docs/specs/2026-12-22-vue-redesign-slice-2-spec.md`
(server-built snapshots use `schema_version: 2`; readers branch on version; v1 rows stay valid; no
migration). It adds no feature, route, field or stored-data change. No code starts until the
owner approves this spec and its plan.

## Problem and Goals

The Slice 2 spec says server-built snapshots are `schema_version: 2`. The code is out of step
[Evidence: grep of `backend/app` on 2026-12-27]:

- `analysis_history.py:26` sets `SNAPSHOT_SCHEMA_VERSION = 2`, and `build_snapshot_payload` and the
  flip, wholesale and STR builders write it.
- `deal_repo.py:69` (`_validate_snapshot_payload`, called from `_save_analysis_snapshot`) rejects
  any `schema_version` other than 1 with "Unsupported analysis snapshot schema version".
- `schemas/deals.py:12` types `AnalysisSnapshotPayload.schema_version` as `Literal[1]`, so the
  client-supplied path (`AnalysisCreate`) also rejects 2.
- `analysis_history.py:238` (`restore_snapshot`) accepts only 1. That one is intentional: v2 has
  no `inputs.profile` (Slice 2 spec, snapshot decision).

[Assumption] The save endpoints in `routers/v1/evaluations.py` (lines near 485, 547, 622) reach
`_validate_snapshot_payload`, so saving a v2 snapshot fails today. Tests may mask this by using
v1 fixtures. Task 1 of the plan proves or disproves this with a failing test before any fix.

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
- Frontend changes. `frontend/src/api/schema.d.ts` is generated; regenerate only if the repo's
  existing generation step is part of the plan, and only for the `schema_version` type.

## Users and Scenarios

- **Owner saving an analysis:** presses Save on the Analysis step; the server builds a v2
  snapshot and the save succeeds, with one Activity event.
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
  value, including `True`, `"2"`, `0`, `3` and missing.
- Acceptance criteria:
  - A test saving a server-built v2 payload (from `build_snapshot_payload`) through the
    repository succeeds; it fails on current `main` before the fix.
  - A test saving a v1 payload still succeeds.
  - Tests for 0, 3, `"2"` and missing each raise `ValueError` "Unsupported analysis snapshot
    schema version".
  - Boolean `True` is rejected (`True == 1` in Python; the check uses an explicit type check).

### REQ-2002: Request schema accepts v1 and v2

- Behavior: `AnalysisSnapshotPayload` accepts 1 and 2; other values give HTTP 422 in the
  standard `ResponseEnvelope` error shape.
- Acceptance criteria: an API test posting each of 1 and 2 to the save route gets success; 3
  gets 422.

### REQ-2003: One definition of supported versions

- Behavior: the supported set lives beside `SNAPSHOT_SCHEMA_VERSION` and the writer constant is a
  member of it.
- Acceptance criteria: a test asserts `SNAPSHOT_SCHEMA_VERSION` is in the supported set, so a
  future bump without updating the set fails the suite.

### REQ-2004: Restore and reading unchanged

- Behavior: v1 restore works as today; a v2 restore request returns the existing
  "This historical analysis lacks a complete editable draft." error; reading v1 and v2 rows
  through history and snapshot views is unchanged.
- Acceptance criteria: existing restore and history tests pass unmodified; one new test covers
  v2 restore returning the error.

## Non-Functional Requirements

### NFR-2001: No migration, dependency or shape change

- Behavior: no Alembic revision, new package, new route, or payload field.
- Acceptance criteria: `backend/alembic/`, `package.json` and `requirements*.txt` are
  unchanged; Alembic head stays `0001_initial_schema`.

### NFR-2002: Non-regression

- Behavior: no calculation, verdict or money value changes.
- Acceptance criteria: `cd backend && pytest tests/` and root `pytest tests/` pass; existing
  tests change only where they asserted that version 2 is rejected (none expected).

## Errors, Data, and State

- Unsupported version: repo raises `ValueError`; API maps it as today (422 or 409 per existing
  handling; the plan confirms the mapping and does not change it).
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

- [Assumption] Saves of v2 are broken in production code paths; if the failing test passes on
  `main`, the bug is elsewhere (for example the router bypasses the repo). The plan stops and
  reports instead of changing code.
- Open: should v2 restore be built later from `inputs.evaluation`? Deferred; separate spec.
- Open: `frontend/src/api/schema.d.ts` still says `schema_version: 1`; regenerate or hand-skip
  depends on the repo's generation step (confidence Medium).
- Risk: widening the set lets a client post a v2 payload with a v1 shape. Mitigation: shape
  checks stay as today; per-version shape validation is out of scope and noted for a later phase.
