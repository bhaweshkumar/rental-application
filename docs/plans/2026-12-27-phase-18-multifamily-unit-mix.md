# Phase 18 Multifamily Unit Mix Implementation Plan

## Goal

Add `multifamily` as the fifth enabled strategy: unit-mix inputs, backend-only calculation, a Unit mix step, Analysis variant, snapshot and decision support. No migration, no dependency, other strategies unchanged.

## Source Specification

- `docs/specs/phase-18-multifamily-unit-mix-spec.md`

Deviation (agent instruction, recorded here): `ENGINE_VERSION` is NOT bumped in this branch (spec D10 asks for a bump). The merger bumps it; existing version pins stay as they are.

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `backend/app/services/calc/multifamily_service.py` | Framework-free inputs, missing fields, warnings, results | Create |
| `backend/app/services/strategies.py` | Registry entry | Modify |
| `backend/app/models/schemas/evaluations.py` | `MultifamilyInputs`, `MultifamilyCriteriaInputs`, step and strategy literals | Modify |
| `backend/app/models/schemas/decisions.py` | `MF_*` warning codes | Modify |
| `backend/app/services/evaluation_service.py` | Group storage, results, echo | Modify |
| `backend/app/services/calc/analysis_history.py` | Multifamily snapshot payload | Modify |
| `backend/tests/calc/test_multifamily_service.py`, `backend/tests/test_evaluation_multifamily_api.py` | Calc and API tests | Create |
| `frontend/src/steps.ts`, `stepFields.ts`, `format.ts`, `stores/evaluation.ts`, `api/schema.d.ts`, `api/client.ts` | Step list, labels, strategy name, types | Modify |
| `frontend/src/components/steps/UnitMixStep.vue`, `MultifamilyAnalysisStep.vue` | New screens | Create |
| `frontend/src/components/StrategyPicker.vue`, `ChangeStrategy.vue`, `views/EvaluationStepView.vue`, `EvaluateNewView.vue`, `SnapshotView.vue`, `PropertyStep.vue` | Wiring | Modify |
| `frontend/src/**/__tests__/*Multifamily*`, `frontend/e2e/phase18-multifamily.spec.ts` | Tests | Create |

## Ordered Tasks

### Task 1: Calculation service

- Requirements: REQ-1903, REQ-1904, REQ-1905, REQ-1906
- Dependencies: none
- Files: `multifamily_service.py`, `backend/tests/calc/test_multifamily_service.py`
- Steps: write failing tests (worked example, zero denominators, vacancy fallback, unknown vs 0, verdict boundaries, warnings, 25 rows); implement by the STR service pattern.
- Tests and expected results: worked example gives exactly 35,640 NOI, 7.13 cap, 8.33 GRM, 38.08 break-even; `pytest tests/calc/test_multifamily_service.py` passes.

### Task 2: Registry, schema, API, snapshot

- Requirements: REQ-1901, REQ-1902, REQ-1906, REQ-1910, NFR-1901, NFR-1904
- Dependencies: Task 1
- Files: backend files in the File Map, `backend/tests/test_evaluation_multifamily_api.py`
- Steps: failing API tests (create, 422 with row index, 26 rows, switch round trip, snapshot, warnings acknowledgment, 409); wire the registry, schemas, storage and snapshot. Confirm no file added in `alembic/versions/`. Regenerate `schema.d.ts` from OpenAPI.
- Tests and expected results: full backend suite passes; Alembic head unchanged.

### Task 3: Frontend wiring and routes

- Requirements: REQ-1907, REQ-1911
- Dependencies: Task 2
- Files: `steps.ts`, `stepFields.ts`, `format.ts`, `stores/evaluation.ts`, picker, ChangeStrategy, `EvaluateNewView.vue`, `PropertyStep.vue`, `EvaluationStepView.vue`
- Steps: tests first in `stepsByStrategy.spec.ts`, picker and redirect specs; implement.
- Tests and expected results: step list, redirects with `replace`, picker card, existing specs green.

### Task 4: Unit mix, Analysis and Snapshot screens

- Requirements: REQ-1908, REQ-1909, REQ-1910
- Dependencies: Task 3
- Files: `UnitMixStep.vue`, `MultifamilyAnalysisStep.vue`, `SnapshotView.vue`, `metricFormulas.ts`, component specs
- Steps: component tests (default labels, add and remove row, server error on `units[1].count`, vacancy placeholder, method toggle, keyboard); implement with `PageSection`, `FieldRow` and tokens; frontend computes no money.
- Tests and expected results: component specs and `noMoney` test pass.

### Task 5: E2E and release verification

- Requirements: NFR-1902, NFR-1903
- Dependencies: Task 4
- Files: `frontend/e2e/phase18-multifamily.spec.ts`
- Steps: main journey and axe check; run only this spec through a temporary isolated config (ports 5318 and 8318), then delete the config.
- Tests and expected results: results reported as run.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-1901 | 2 | create and 409 API tests, no new migration file |
| REQ-1902 | 2 | 422 tests, round-trip test, schema.d.ts |
| REQ-1903 | 1 | table-driven missing-field tests, A1 coverage test |
| REQ-1904 | 1 | worked example and None-denominator tests |
| REQ-1905 | 1 | boundary tests |
| REQ-1906 | 1, 2 | warning and acknowledgment tests |
| REQ-1907 | 3 | steps and redirect specs |
| REQ-1908 | 4 | UnitMixStep component spec |
| REQ-1909 | 4 | Analysis component spec |
| REQ-1910 | 2, 4 | snapshot API and view tests |
| REQ-1911 | 3 | picker, Change strategy, round-trip tests |
| NFR-1901 | 2, 5 | `git diff` shows no package, requirements or migration change |
| NFR-1902 | 5 | existing suites green |
| NFR-1903 | 4, 5 | axe e2e spec |
| NFR-1904 | 1, 2 | 25-row calc test, 26-row 422 |

## Release Verification

- Exact commands: `cd backend && .venv/bin/python -m pytest tests/`; repo root `pytest tests -q`; from `frontend/`: `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`, `build`.
- Expected results: all pass; e2e only the new spec via the isolated config.
- Data or migration checks: no file under `backend/alembic/versions/` changes; `ENGINE_VERSION` unchanged (merger bumps).
