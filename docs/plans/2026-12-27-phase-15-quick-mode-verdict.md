# Phase 15 Quick Mode 60-Second Verdict Implementation Plan

## Goal

Add a stateless Quick verdict (about five inputs, visible Suggested defaults, "Go deeper" into the Full wizard) without changing any existing output.

## Source Specification

- `docs/specs/phase-15-quick-mode-verdict-spec.md`

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `backend/app/services/quick_defaults.py` | The five defaults with REQ ids | Create |
| `backend/app/models/schemas/quick.py` | Strict request model | Create |
| `backend/app/services/quick_service.py` | `build_quick_profile`, `compute_quick_results` | Create |
| `backend/app/routers/v1/evaluations.py` | `POST /quick-analyze` route (before `/{id}` routes) | Modify |
| `backend/tests/test_quick_*.py` | Defaults, service, API, regression tests | Create |
| `frontend/src/api/schema.d.ts`, `client.ts` | Typed quick-analyze call | Modify |
| `frontend/src/views/QuickView.vue` | Quick screen, Go deeper | Create |
| `frontend/src/router/index.ts` | `/app/deals/quick` before `:id` routes | Modify |
| `frontend/src/views/EvaluateNewView.vue` | Quick link | Modify |
| `frontend/src/views/__tests__/QuickView.spec.ts` | Unit tests | Create |
| `frontend/e2e/phase15-quick.spec.ts` | Journey and axe e2e | Create |

## Ordered Tasks

### Task 1: Defaults, schema and quick service

- Requirements: REQ-1603, REQ-1604 to REQ-1608, REQ-1613
- Dependencies: none
- Files: `quick_defaults.py`, `schemas/quick.py`, `quick_service.py`, `tests/test_quick_service.py`
- Steps: failing tests first; defaults tuple; strict request model; `build_quick_profile` (build_new_profile, apply_inputs, blank vacancy, suggestions on the throwaway copy); `compute_quick_results` (evaluate_assessment plus rent, expenses and financing step gaps; property fields to `deferred_fields`).
- Tests and expected results: each default with suggestions on, off and explicit 0; cash versus financed; price missing gives null financing and `investigate`; wizard-equality test; vacancy `None` pinned.

### Task 2: Route and regression guard

- Requirements: REQ-1603, REQ-1612, NFR-1601
- Dependencies: Task 1
- Files: `routers/v1/evaluations.py`, `tests/test_quick_api.py`, `tests/test_quick_regression.py`
- Steps: capture literal `compute_ltr_results` dicts for one complete and one empty profile from the unchanged code first; add the route; 422 `strategy_not_available` and `mode_not_supported`; auth.
- Tests and expected results: row and snapshot counts unchanged; unauth rejected; regression literals equal; `git diff --stat` shows no change to `evaluation_service.py`, `verdict_service.py`, `domain.py`.

### Task 3: Quick screen

- Requirements: REQ-1602, REQ-1609, REQ-1610, NFR-1602, NFR-1603, NFR-1604
- Dependencies: Task 2
- Files: `schema.d.ts`, `client.ts`, `QuickView.vue`, router, `QuickView.spec.ts`
- Steps: tests first (ghost state, tags as text, edit and reset, label, aria-live, 400 ms debounce, no money math, CSS tokens); view; route.
- Tests and expected results: vitest passes; type-check, lint and build clean.

### Task 4: Go deeper

- Requirements: REQ-1611
- Dependencies: Task 3
- Files: `QuickView.vue`, `QuickView.spec.ts`
- Steps: create then update with user values only; first incomplete step from `missing_fields_by_step`; Retry (update only) and Cancel (archive).
- Tests and expected results: mocked client covers create fails, update fails then retry, update fails then cancel archives.

### Task 5: New analysis link

- Requirements: REQ-1601
- Dependencies: Task 3
- Files: `EvaluateNewView.vue`, its unit test
- Steps: add the link "Quick verdict (about 1 minute)"; the form is untouched.
- Tests and expected results: existing New analysis tests pass unchanged; new link test.

### Task 6: E2E and verification

- Requirements: NFR-1603, REQ-1601 to REQ-1611
- Dependencies: Tasks 1 to 5
- Files: `frontend/e2e/phase15-quick.spec.ts`
- Steps: journey (inputs, verdict, edit, Go deeper) and axe scan via a temporary isolated config on ports 5315 and 8315.
- Tests and expected results: only the new spec runs; temporary config and results deleted.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-1601 | 5, 6 | New analysis link test, e2e |
| REQ-1602 | 3 | QuickView unit tests |
| REQ-1603 | 1, 2 | `test_quick_service.py`, `test_quick_api.py` |
| REQ-1604 to REQ-1608 | 1 | per-default tests |
| REQ-1609, REQ-1610 | 3 | unit tests, e2e |
| REQ-1611 | 4 | mocked client tests |
| REQ-1612 | 2 | `test_quick_regression.py`, diff stat |
| REQ-1613 | 1 | price-missing test |
| NFR-1601 | 2, 6 | package and Alembic diff empty |
| NFR-1602 | 3 | no-money-math test |
| NFR-1603 | 3, 6 | static test, axe e2e |
| NFR-1604 | 3 | disclaimer test |

## Release Verification

- Exact commands: `cd backend && .venv/bin/python -m pytest tests/`; root `pytest tests -q`; in `frontend/`: `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`, `build`; isolated e2e for `phase15-quick.spec.ts` only.
- Expected results: all pass; existing test ids unchanged.
- Data or migration checks: none; `package*.json`, `backend/alembic/`, `ENGINE_VERSION` unchanged.
