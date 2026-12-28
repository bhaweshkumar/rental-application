# Phase 24 Estimated vs Actual Implementation Plan

## Goal

Let the owner record actual monthly income and expenses per deal and compare them with the pinned underwriting snapshot, with all variance math in the backend.

## Source Specification

- `docs/specs/phase-24-estimated-vs-actual-spec.md`

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `backend/app/services/calc/actuals_service.py` | Baseline mapping, variance, totals, YTD (framework-free) | Create |
| `backend/tests/calc/test_actuals_service.py` | REQ-2503 calc tests, import check | Create |
| `backend/app/models/db/deal_actuals.py`, `models/db/__init__.py` | Two SQLModel tables | Create, edit |
| `backend/alembic/versions/0003_deal_actuals.py` | Migration with downgrade | Create |
| `backend/tests/test_migration_actuals.py` | Upgrade, downgrade, re-upgrade, metadata match | Create |
| `backend/app/repositories/actuals_repo.py` | Persistence, atomic revision bump | Create |
| `backend/app/routers/v1/actuals.py`, `routers/v1/__init__.py` | Four endpoints | Create, edit |
| `backend/tests/test_evaluation_actuals_api.py` | REQ-2501, 2502, 2504, 2505, NFR-2502 | Create |
| `frontend/src/views/ActualsView.vue`, router, `evaluationTabs.ts`, store/api types | Tab and screen | Create, edit |
| `frontend/src/**/__tests__/`, `frontend/e2e/phase24-actuals.spec.ts` | Unit, e2e, axe | Create |

## Ordered Tasks

### Task 1: Variance calc (and D7 check against a real payload)

- Requirements: REQ-2503, NFR-2503
- Dependencies: none
- Files: `actuals_service.py`, its test
- Steps: write tests first; confirm D7 units on a real saved payload (EGI and NOI annual, cash flow monthly: confirmed, 27636 / 19536 / 630.05 for the test deal).
- Tests and expected results: `pytest tests/calc/test_actuals_service.py` passes.

### Task 2: Models and migration 0003

- Requirements: NFR-2501
- Dependencies: Task 1 not required
- Files: model module, `__init__.py`, migration, migration test
- Steps: tables per spec; `down_revision = '0002'` (single head at build time); test on a throwaway SQLite file.
- Tests and expected results: upgrade, downgrade to 0002, upgrade; one head; metadata matches.

### Task 3: Repository and endpoints

- Requirements: REQ-2501, REQ-2502, REQ-2504, REQ-2505, NFR-2502
- Dependencies: Tasks 1, 2
- Files: repo, router, API tests
- Steps: exact Decimal money parse from the raw body; failure order 404, 409 archived, 422 strategy, 409 baseline, 409 revision, 422 validation; atomic conditional revision bump.
- Tests and expected results: API tests cover unknown vs 0 for all ten lines, parse rules, conflicts, archive, foreign user.

### Task 4: Frontend tab, route and view

- Requirements: REQ-2506, REQ-2507
- Dependencies: Task 3
- Files: view, router, tabs, api types
- Steps: tab after History; month list, line table, add-month form; no money arithmetic; all states.
- Tests and expected results: vitest for blank vs 0, partial badge, empty, error, archived, conflict, notice, unsupported strategy, tab and route.

### Task 5: E2E and accessibility

- Requirements: REQ-2506, REQ-2507
- Dependencies: Task 4
- Files: `frontend/e2e/phase24-actuals.spec.ts`
- Steps: add-month journey and axe scan through a temporary isolated config (ports 5324, 8324).
- Tests and expected results: both specs pass; temporary config deleted.

### Task 6: Release verification

- Requirements: all
- Dependencies: Tasks 1 to 5
- Steps: run the suites below; confirm dependency files and `ENGINE_VERSION` unchanged.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-2501, REQ-2504, REQ-2505 | 3 | `test_evaluation_actuals_api.py` |
| REQ-2502, NFR-2502 | 3 | same |
| REQ-2503, NFR-2503 | 1 | `test_actuals_service.py` |
| NFR-2501 | 2 | `test_migration_actuals.py` |
| REQ-2506, REQ-2507 | 4, 5 | vitest, e2e, axe |

## Release Verification

- Exact commands: `cd backend && .venv/bin/python -m pytest tests/`; root `pytest tests -q`; frontend `type-check`, `lint`, `test:unit`, `build`.
- Expected results: all pass; no change to `package*.json`, backend requirements, `ENGINE_VERSION`.
- Data or migration checks: `DATABASE_URL=sqlite:////tmp/p24-mig.db` upgrade head, downgrade -1, upgrade head; never against `~/.rental-platform`.
