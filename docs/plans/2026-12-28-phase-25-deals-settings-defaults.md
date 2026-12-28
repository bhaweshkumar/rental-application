# Phase 25 Deals Settings: Default Criteria Implementation Plan

## Goal

Let the owner store default monthly cash flow and DSCR targets on `/app/deals/settings`. Resolution order is deal value, then owner default, then built-in, for LTR, STR, multifamily and Quick. History never changes.

## Source Specification

- `docs/specs/phase-25-deals-settings-defaults-spec.md`

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `backend/app/constants/criteria_defaults.py` | Built-in targets, defined once | Create |
| `backend/alembic/versions/0003_user_criteria_defaults.py` | Table migration with downgrade | Create |
| `backend/app/models/db/user_criteria_defaults.py`, `models/db/__init__.py` | ORM model | Create, edit |
| `backend/app/repositories/criteria_defaults_repo.py` | `get_for_user`, `upsert_for_user` | Create |
| `backend/app/services/criteria_defaults_service.py` | `resolve_criteria_defaults` | Create |
| `backend/app/models/schemas/criteria_defaults.py`, `routers/v1/deal_settings.py`, `routers/router.py` | Settings API | Create, edit |
| `backend/app/services/calc/*`, `evaluation_service.py`, `quick_service.py`, `strategies.py`, `routers/v1/evaluations.py` | Thread resolved defaults, add `*_source` | Edit |
| `backend/tests/test_criteria_defaults_*.py` | Backend tests | Create |
| `frontend/src/**` (api, settings view, router, Deals list link, `CriteriaPanel.vue`) | Settings page and source labels | Create, edit |
| `frontend/e2e/deal-settings.spec.ts` | Main journey and axe | Create |

## Ordered Tasks

### Task 1: Constants, model, migration, repository

- Requirements: REQ-2601, NFR-2601
- Dependencies: none
- Files: constants module, model, migration `0003`, repo
- Steps: write migration test first (up, down, up on a throwaway sqlite file); add model, migration, repo.
- Tests and expected results: table, columns, unique constraint and CHECK exist after upgrade and vanish after downgrade; other tables untouched.

### Task 2: Settings API

- Requirements: REQ-2602, REQ-2603
- Dependencies: Task 1
- Files: schema, router, router registration
- Steps: tests first for 401, no-row GET creates nothing, 422 cases, 0 versus null, upsert once per user.
- Tests and expected results: pass.

### Task 3: Resolution through calc, services and routes

- Requirements: REQ-2601, REQ-2602, REQ-2606
- Dependencies: Task 2
- Files: calc, services, strategies, evaluations router, sensitivity
- Steps: resolution matrix tests per storage location and Quick; single-definition grep test; add keyword-only parameters and `*_source`; update whole-dict `criteria` assertions.
- Tests and expected results: existing tests pass; matrix passes.

### Task 4: History immutability and recorded verdicts

- Requirements: REQ-2605
- Dependencies: Task 3
- Files: tests only, plus `_snapshot_builder`
- Steps: snapshot byte-identity test, deal_verdicts test, no rows written by PUT, revision unchanged.
- Tests and expected results: pass.

### Task 5: Frontend page, route, link, CriteriaPanel

- Requirements: REQ-2604, REQ-2606, NFR-2603
- Dependencies: Task 2, Task 3
- Files: frontend files in the File Map
- Steps: unit tests first (empty vs 0 vs value, 422, reset, source labels, router order); implement.
- Tests and expected results: vitest, type-check, lint, build pass.

### Task 6: E2E

- Requirements: REQ-2604, NFR-2603
- Dependencies: Task 5
- Files: `frontend/e2e/deal-settings.spec.ts`
- Steps: set default, open a new deal, see the target; axe scan. Run only through an isolated config on ports 5325 and 8325.
- Tests and expected results: pass.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-2601 | 1, 3 | resolution matrix, grep test |
| REQ-2602 | 2, 3 | 0 versus null tests |
| REQ-2603 | 2 | API tests |
| REQ-2604 | 5, 6 | vitest, e2e |
| REQ-2605 | 4 | immutability tests |
| REQ-2606 | 3, 5 | source tests, panel tests |
| NFR-2601 | 1 | migration test |
| NFR-2603 | 5, 6 | axe |

## Release Verification

- Exact commands: `cd backend && .venv/bin/python -m pytest tests/`; root `pytest tests -q`; in `frontend/`: `type-check`, `lint`, `test:unit`, `build`.
- Expected results: all pass.
- Data or migration checks: `DATABASE_URL=sqlite:////tmp/p25-mig.db` upgrade head, downgrade -1, upgrade head. Never the owner's database. `ENGINE_VERSION` is unchanged.
