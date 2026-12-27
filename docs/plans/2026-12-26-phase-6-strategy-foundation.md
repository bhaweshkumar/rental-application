# Phase 6 Strategy Foundation Implementation Plan

## Goal

Add the shared strategy layer (column, registry, API field, snapshot field, picker)
with no new strategy and no change to long-term rental behavior.

## Source Specification

- `docs/specs/phase-6-strategy-foundation-spec.md` (REQ-701 to REQ-707, NFR-701,
  NFR-702). Status: approved by the owner on 2026-12-26.

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `backend/app/models/db/deal.py` | Add `strategy` column | Modify |
| `backend/alembic/versions/0002_deal_strategy.py` | Add and drop the column (batch mode) | Create |
| `backend/app/services/strategies.py` | Registry: name, enabled, missing-fields check, results function | Create |
| `backend/app/services/evaluation_service.py` | Dispatch `_missing`, `is_complete`, `compute_results`, `build_new_profile` through the registry | Modify |
| `backend/app/models/schemas/evaluations.py` | `strategy` on create, update and read schemas | Modify |
| `backend/app/routers/v1/evaluations.py` | Pass strategy through create, update, duplicate, list, snapshots, readiness | Modify |
| `backend/app/routers/v1/deals.py` | Review the parallel decision check at about lines 502-520 | Modify only if it affects evaluations |
| `backend/app/services/decision_service.py` | `enforce_decision_rules` uses registry missing fields | Modify |
| `rental_platform/services/analysis_history.py` | `build_snapshot_payload` writes `strategy`; read default `ltr` | Modify |
| `backend/app/routers/v1/` strategies endpoint (inside `evaluations.py`) | `GET /evaluations/strategies` lists strategies with `enabled` | Modify |
| `frontend/src/steps.ts` | Steps keyed by strategy; `ltr` list unchanged | Modify |
| `frontend/src/views/EvaluateNewView.vue` | Strategy cards | Modify |
| `frontend/src/components/StrategyPicker.vue` | Card group, disabled "Coming soon" state | Create |
| `frontend/src/api/schema.d.ts` | Regenerated or edited API types | Modify |
| Tests | New and extended tests named per task | Create/Modify |

## Ordered Tasks

### Task 1: Column and migration

- Requirements: REQ-701, NFR-702.
- Dependencies: none.
- Files: `deal.py`, `0002_deal_strategy.py`, `backend/tests/test_migration_strategy.py`.
- Steps:
  1. Confirm the repository layer is the only writer of `deals` (spec assumption).
  2. Write failing tests: on a copy of a `0001` database, upgrade gives every row
     `strategy == "ltr"` and keeps other values; downgrade restores `0001`.
  3. Add the model column and the batch migration.
- Tests and expected results: new tests pass; `alembic upgrade head` on a copy only,
  with an explicit `DATABASE_URL`; `backend/rental_platform.db` untouched.

### Task 2: Registry and dispatch

- Requirements: REQ-703, REQ-705.
- Dependencies: Task 1.
- Files: `strategies.py`, `evaluation_service.py`, `decision_service.py`, `deals.py`
  (review), `backend/tests/test_strategies.py`.
- Steps:
  1. Failing tests: a test-registered strategy changes `missing_fields`, results and
     pursue readiness for its evaluations; LTR is unchanged.
  2. Implement the registry with one enabled entry, `ltr`, delegating to current
     functions. Provide a test-only registration helper that is not importable from
     app startup paths.
  3. Route `_missing`, `is_complete`, `compute_results` and `enforce_decision_rules`
     through it. Read the parallel check in `deals.py` and either route it or record
     why it is unaffected.
- Tests and expected results: the existing backend suite passes unmodified.

### Task 3: API field, snapshot field, strategies list

- Requirements: REQ-702, REQ-704.
- Dependencies: Tasks 1 and 2.
- Files: `schemas/evaluations.py`, `routers/v1/evaluations.py`,
  `analysis_history.py`, `backend/tests/test_evaluation_strategy_api.py`,
  `tests/test_snapshot_builder.py` (extend).
- Steps:
  1. Failing tests for every REQ-702 and REQ-704 criterion, including 422 codes, the
     stale `expected_revision` conflict, duplicate, switch with a test strategy,
     and the read default for a snapshot without the key.
  2. Add the field to create, update and read schemas; reject non-enabled values with
     `strategy_not_available`; copy on duplicate; write and default `strategy` in
     snapshots; add `GET /evaluations/strategies`.
- Tests and expected results: new tests pass; `schema_version` is still 2 and
  `ENGINE_VERSION` is unchanged.

### Task 4: Frontend picker, label, strategy-keyed steps

- Requirements: REQ-706.
- Dependencies: Task 3.
- Files: `StrategyPicker.vue`, `EvaluateNewView.vue`, `steps.ts`, `schema.d.ts`,
  matching `__tests__` files, evaluation header component.
- Steps:
  1. Failing unit tests: four cards, one selectable, disabled cards unselectable by
     click and keyboard with "Coming soon" in the accessible name; strategy-keyed
     step lookup returns the current seven steps for `ltr`.
  2. Implement, fetching enabled strategies from the API; show the strategy name on
     the evaluation header.
  3. Add an a11y e2e assertion for the picker (written, not run by the agent).
- Tests and expected results: `type-check`, `lint`, `test:unit`, `build` pass.

### Task 5: Non-regression and docs

- Requirements: REQ-707, NFR-701.
- Dependencies: Tasks 1 to 4.
- Files: README indexes, roadmap status line.
- Steps: run the full verification below; confirm no change to `package.json`,
  `package-lock.json` or backend requirements; update the two README rows.
- Tests and expected results: see Release Verification.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-701 | 1 | `test_migration_strategy.py` |
| REQ-702 | 3 | `test_evaluation_strategy_api.py` |
| REQ-703 | 2 | `test_strategies.py`, unmodified existing suite |
| REQ-704 | 3 | snapshot builder and API tests |
| REQ-705 | 2 | existing decision tests plus new registry-driven tests |
| REQ-706 | 4 | picker and steps unit tests, a11y e2e (owner runs) |
| REQ-707 | 5 | both Python suites and frontend checks |
| NFR-701 | 5 | empty diff on dependency files |
| NFR-702 | 1, 5 | migration run on a copy only |

## Release Verification

- Exact commands: `pytest tests/`; `cd backend && pytest tests/`; from `frontend/`
  `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`, `build`;
  `git diff main --stat -- frontend/package.json frontend/package-lock.json`.
  The owner runs `test:e2e` with servers stopped and a temporary database.
- Expected results: both Python suites pass (856 passed and 1 xfailed at root, 585
  passed in backend before this work, plus new tests); frontend checks pass; empty
  dependency diff.
- Data or migration checks: upgrade and downgrade on a copy of the database with an
  explicit `DATABASE_URL`; the real database file is untouched; `~/.rental-platform`
  is not created.
