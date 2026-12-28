# Phase 16 Sensitivity Grid Implementation Plan

## Goal

Add a read-only sensitivity grid for long-term rental evaluations: a framework-free service, one POST endpoint and a
"Sensitivity" tab with a PrimeVue `DataTable` heat grid. No dependency, migration, stored data or engine change.

## Source Specification

- `docs/specs/phase-16-sensitivity-grid-spec.md`

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `backend/app/services/calc/sensitivity_service.py` | Flex, run registry `compute_results` per cell, rank, pass state | Create |
| `backend/app/models/schemas/sensitivity.py` | Request model (axes, steps, metric) | Create |
| `backend/app/routers/v1/evaluations.py` | `POST /{id}/sensitivity` | Edit |
| `backend/tests/calc/test_sensitivity_service.py` | Service tests | Create |
| `backend/tests/test_evaluation_sensitivity_api.py` | API tests incl. unchanged-database check | Create |
| `frontend/src/api/client.ts` | `runSensitivity` and types | Edit |
| `frontend/src/evaluationTabs.ts`, `frontend/src/components/EvaluationTabs.vue` | Optional `strategies` filter; optional `strategy` prop | Edit |
| `frontend/src/views/SensitivityView.vue` | Tab view and grid; registers the tab | Create |
| `frontend/src/router/index.ts` | Route `deal-sensitivity` before the `:step` catch-all | Edit |
| `frontend/src/**/__tests__/*` | Component and view tests | Create/Edit |
| `frontend/e2e/phase16-sensitivity.spec.ts` | Journey and axe scan | Create |

## Ordered Tasks

### Task 1: Sensitivity service (REQ-1701, NFR-1701)

- Requirements: REQ-1701, D2, D5 to D6, D9, D11 to D13.
- Dependencies: none.
- Files: `sensitivity_service.py`, `tests/calc/test_sensitivity_service.py`.
- Steps: write failing tests; implement flex on deep copies (paths re-verified against `domain.py`: price
  `acquisition_details.purchase_price`, rent and vacancy `verdict_inputs`, rate `capital_markets_details.interest_rate_pct`);
  quintile rank (ties share a rank; all-equal values take the middle rank 2, [Assumption]); measure one run and a 9 by 9 run.
- Tests and expected results: step 0 equals base; input not mutated; unset price `missing_input`; rent 0 computed; no-loan
  rate axis `not_applicable`; invalid values null; incomplete cell null; cap-rate `pass_state` `none`.

### Task 2: Endpoint (REQ-1702, REQ-1703, NFR-1703)

- Requirements: REQ-1702, REQ-1703.
- Dependencies: Task 1.
- Files: `sensitivity.py` schema, `evaluations.py`, `test_evaluation_sensitivity_api.py`.
- Steps: request model (1 or 2 distinct axes, at most 9 steps, known input names); `_load` owner check; 409
  `sensitivity_not_supported` and `evaluation_incomplete`; response carries `base` with engine version.
- Tests and expected results: 200 shape and D13 key and domain assertions, 404, both 409s, 422 cases, rows, snapshots,
  decisions and activity unchanged after a call.

### Task 3: Tab registry filter (REQ-1704)

- Requirements: REQ-1704 (tab visibility).
- Dependencies: none.
- Files: `evaluationTabs.ts`, `EvaluationTabs.vue`, `EvaluationTabs.spec.ts`.
- Steps: add optional `strategies?: string[]` and an optional `strategy` prop on `EvaluationTabs`; a tab with a filter shows only when the strategy is listed. Existing callers are unchanged (no filter, no prop).
- Tests and expected results: LTR visible, non-LTR hidden, unfiltered tab unchanged, existing tests still pass.

### Task 4: API client, route and view (REQ-1703, REQ-1704)

- Requirements: REQ-1703, REQ-1704.
- Dependencies: Tasks 2 and 3.
- Files: `client.ts`, `SensitivityView.vue`, `router/index.ts`, view test.
- Steps: pick inputs and metric, run, render `DataTable` with a heat class from `rank`, text marker from `pass_state`,
  "Base case" text, "Unknown" plus reason for null, disclaimer, focusable named scroll wrapper, 409 message, no Save/Decide
  action; tab registered with `strategies: ['ltr']`; colors from tokens only.
- Tests and expected results: grid text and markers, no cap-rate marker, no Save action, 409 message, token-use and money gates pass.

### Task 5: E2E journey and axe (REQ-1704)

- Requirements: REQ-1704, NFR-1703.
- Dependencies: Task 4.
- Files: `frontend/e2e/phase16-sensitivity.spec.ts`.
- Steps: run only this spec through a temporary isolated config on ports 5316 and 8316; delete the config and results afterwards.
- Tests and expected results: main journey and axe scan pass or are reported as failed.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-1701 | 1 | `test_sensitivity_service.py` |
| REQ-1702 | 2 | `test_evaluation_sensitivity_api.py` |
| REQ-1703 | 2, 4 | API `base` test; view test: no Save, Decide or Snapshot action |
| REQ-1704 | 3, 4, 5 | `EvaluationTabs.spec.ts`, `SensitivityView.spec.ts`, e2e spec |
| NFR-1701 | 1 to 5 | `git diff --stat` shows no `package*.json`, requirements or `backend/alembic/` change |
| NFR-1702 | 1 | Measured timings recorded in the final report; cap lowered if 9 by 9 exceeds 2 s |
| NFR-1703 | 2, 3 | Existing suites pass with only new tests added |

## Release Verification

- Exact commands: `cd backend && .venv/bin/python -m pytest tests/`; `pytest tests -q` from the repo root; from `frontend/`:
  `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`, `build`; the new e2e spec only, through an isolated config.
- Expected results: all pass; `ENGINE_VERSION` unchanged.
- Data or migration checks: none; nothing is stored. `package.json`, `package-lock.json`, requirements and `ENGINE_VERSION` unchanged.
