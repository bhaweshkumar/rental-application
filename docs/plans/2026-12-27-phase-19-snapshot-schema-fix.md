# Phase 19 Snapshot Schema Version Fix Implementation Plan

## Goal

Let the client-supplied analysis save path and the repository validator accept snapshot
`schema_version` 1 and 2, reject everything else, and keep v1 restore and v2 restore errors as they are.

## Source Specification

- `docs/specs/phase-19-snapshot-schema-fix-spec.md`

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `backend/app/services/calc/analysis_history.py` | Define `SUPPORTED_SNAPSHOT_SCHEMA_VERSIONS` beside `SNAPSHOT_SCHEMA_VERSION` | Modify |
| `backend/app/repositories/deal_repo.py` | Validator uses the set and an explicit int type check | Modify |
| `backend/app/models/schemas/deals.py` | `schema_version: Literal[1, 2]` | Modify |
| `backend/tests/test_repositories.py` | Repo accept/reject tests | Modify |
| `backend/tests/test_wizard_analysis_creation.py` | API tests for v2 on `with-analysis` | Modify |
| `backend/tests/test_deal_history_api.py` | API tests for `{deal_id}/analyses` 1, 2, 3, "2" | Modify |
| `backend/tests/calc/test_analysis_history.py` | Set membership test, v2 restore error | Modify |

## Ordered Tasks

### Task 1: Failing tests first

- Requirements: REQ-2001, REQ-2002, REQ-2003, REQ-2004, D6
- Dependencies: none
- Files: the four test files above
- Steps: add tests; run them on unchanged code and record the failures.
- Tests and expected results: v2 repo save, v2 API saves, and the set test fail; v1, reject, and v2 restore tests pass already.

### Task 2: Shared supported-version set

- Requirements: REQ-2003, D1
- Dependencies: Task 1
- Files: `analysis_history.py`
- Steps: add the frozenset `{1, 2}` next to the writer constant.
- Tests and expected results: set membership test passes.

### Task 3: Repository validator

- Requirements: REQ-2001, D3
- Dependencies: Task 2
- Files: `deal_repo.py`
- Steps: reject unless `type(v) is int and v in SUPPORTED`; same `ValueError` message.
- Tests and expected results: accept 1, 2; reject 0, 3, "2", missing, True.

### Task 4: Request schema

- Requirements: REQ-2002, D2
- Dependencies: Task 3
- Files: `schemas/deals.py`
- Steps: widen the Literal to `1, 2`.
- Tests and expected results: 200 for 1 and 2, 422 for 3 and "2" on the routes tested.

### Task 5: Non-regression and no-change checks

- Requirements: REQ-2004, NFR-2001, NFR-2002
- Dependencies: Task 4
- Files: none
- Steps: run full suites; confirm no change to alembic, package files, requirements, ENGINE_VERSION.
- Tests and expected results: all pass; `git diff --stat` on those paths is empty.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-2001 | 1, 3 | repo tests |
| REQ-2002 | 1, 4 | API tests |
| REQ-2003 | 1, 2 | membership test |
| REQ-2004 | 1, 5 | v2 restore test; existing restore tests unmodified |
| NFR-2001 | 5 | empty diff on alembic, package, requirements |
| NFR-2002 | 5 | full suites pass |

## Release Verification

- Exact commands: `cd backend && .venv/bin/python -m pytest tests/`; root `pytest tests -q`; frontend type-check, lint, test:unit, build (unchanged code, regression only).
- Expected results: all pass. No frontend or e2e work is specified (spec Testing section); none is added.
- Data or migration checks: no Alembic revision; v1 rows untouched.
