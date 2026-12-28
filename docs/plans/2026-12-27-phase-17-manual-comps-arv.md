# Phase 17 Manual Comps and ARV Range Implementation Plan

## Goal

Let the investor enter sold comps with signed dollar adjustments, see a backend-computed ARV suggestion, range
and confidence, and explicitly accept it into `value_add.arv` with provenance that survives in snapshots.

## Source Specification

- `docs/specs/phase-17-manual-comps-arv-spec.md`

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `backend/app/services/calc/comps_service.py` | Pure Decimal calc (REQ-1801, NFR-1801) | Create |
| `backend/app/models/schemas/evaluations.py` | Comps request and response models (D15) | Modify |
| `backend/app/services/evaluation_service.py` | `detail_inputs_view` adds `comps_accepted` | Modify |
| `backend/app/routers/v1/evaluations.py` | GET, PUT, accept routes; duplicate drops `accepted`; snapshot comps | Modify |
| `backend/app/services/calc/analysis_history.py` | Snapshot carries `comps` key (D14) | Modify |
| `backend/tests/calc/test_comps_service.py`, `backend/tests/test_comps_api.py` | Backend tests | Create |
| `frontend/src/api/client.ts`, `frontend/src/router/index.ts` | Comps API types, route before step catch-all (D13) | Modify |
| `frontend/src/views/CompsView.vue` | Comps screen (REQ-1804) | Create |
| `frontend/src/components/FieldInput.vue`, `frontend/src/components/ArvCompsHint.vue`, `frontend/src/views/SnapshotView.vue` | ARV link and label, snapshot comps block (REQ-1805) | Modify, Create |
| `frontend/src/**/__tests__/`, `frontend/e2e/phase17-comps.spec.ts` | Unit and e2e tests | Create |

## Ordered Tasks

### Task 1: Comps calculation

- Requirements: REQ-1801, NFR-1801
- Dependencies: none
- Files: `comps_service.py`, `tests/calc/test_comps_service.py`
- Steps: write vector tests first; implement Decimal calc, type 7 percentiles, confidence.
- Tests and expected results: pytest passes; import test shows no framework imports.

### Task 2: Schemas and API routes

- Requirements: REQ-1802, NFR-1802, NFR-1803
- Dependencies: Task 1
- Files: `schemas/evaluations.py`, `routers/v1/evaluations.py`, `tests/test_comps_api.py`
- Steps: tests for validation, 404, archived, openapi; models; GET and PUT; duplicate drops `accepted`.
- Tests and expected results: PUT leaves ARV and `missing_fields` unchanged; 422 saves nothing.

### Task 3: Accept as ARV and snapshot evidence

- Requirements: REQ-1803, REQ-1805 (snapshot part)
- Dependencies: Task 2
- Files: `routers/v1/evaluations.py`, `evaluation_service.py`, `analysis_history.py`, `tests/test_comps_api.py`
- Steps: accept route through `apply_inputs`; `comps_accepted` in view; snapshot `comps` key.
- Tests and expected results: accept equals typed ARV path; half-cent rounding; no activity event; forbid body.

### Task 4: Frontend API, comps screen, route

- Requirements: REQ-1804
- Dependencies: Task 3
- Files: `client.ts`, `router/index.ts`, `CompsView.vue`, view unit tests
- Steps: unit tests for validation text, live region, disabled accept; build screen with tokens only.
- Tests and expected results: vitest, type-check, lint, build pass; no frontend money math.

### Task 5: ARV link, label, snapshot view, e2e

- Requirements: REQ-1805, NFR-1804
- Dependencies: Task 4
- Files: `FieldInput.vue`, `ArvCompsHint.vue`, `SnapshotView.vue`, unit tests, `e2e/phase17-comps.spec.ts`
- Steps: link and label rules; snapshot block; e2e journey and axe at 320 and 1280 on the isolated config.
- Tests and expected results: unit tests pass; e2e specs pass on ports 5317 and 8317.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-1801, NFR-1801 | 1 | `test_comps_service.py` |
| REQ-1802, NFR-1802, NFR-1803 | 2 | `test_comps_api.py`, unchanged package and requirements files |
| REQ-1803 | 3 | `test_comps_api.py` accept tests |
| REQ-1804, NFR-1804 | 4, 5 | `CompsView.spec.ts`, e2e axe |
| REQ-1805 | 3, 5 | snapshot test, `ArvCompsHint.spec.ts` |

## Release Verification

- Exact commands: `cd backend && .venv/bin/python -m pytest tests/`; root `pytest tests -q`; in `frontend/`
  `npm run type-check`, `lint`, `test:unit`, `build`; isolated e2e of `phase17-comps.spec.ts` only.
- Expected results: all pass.
- Data or migration checks: no Alembic revision; `ENGINE_VERSION` unchanged.
