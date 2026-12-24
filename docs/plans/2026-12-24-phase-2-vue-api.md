# Phase 2 Market, Rehab, and Comparison (Vue and API) Implementation Plan

**Status:** Implemented, pending acceptance. All tasks done on branch agents/vue-redesign. The e2e acceptance run has NOT been executed: the owner's local servers occupy ports 8000 and 5173. After stopping them, run `NODE_USE_SYSTEM_CA=1 npm run test:e2e` from frontend/. Approved 2026-12-24 (owner approved Amendment A1 and this plan). Supersedes `2026-12-20-phase-2-market-rehab-comparison.md` (Streamlit pages, never built for the Vue UI).

**Deferred items** (review minors accepted, not fixed): a negative purchase price silently yields unknown, and financed total capital is still computed at price 0 by design (Task 1); no tests for 0 and 100 boundaries or extra-field rejection inside value_add, no snapshot-shape-without-value_add test (Task 2); market phase defaults to Expansion and year built to 2000 and are never reported missing, so the unconfirmed default phase and its 5% vacancy show as chosen (Task 3); the compare router imports the private `_METRIC_DIRECTIONS`, `CompareRow.metrics` is an untyped dict in `schema.d.ts`, the unauthenticated test accepts 401 or 403 (Task 4); Value-add purchase price and down payment labels are inlined, the unavailable text is not aria-associated, the `num` helper is local, the rate-mismatch note says "Saved rate" but reads the draft, and axe and keyboard checks are unverified until the e2e run (Tasks 5a and 5b); a tautological assertion and no explicit-0 test in `CompareView.spec.ts`, the Compare view fails whole if only the archived list errors, and the results region may be re-read by screen readers (Task 6).

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans. Steps use checkbox syntax.

## Goal

Deliver REQ-001 to REQ-010 through the FastAPI backend and the Vue app: visible market and risk assumptions, an optional Value-add step (rehab, ARV, refinance, total capital needed, all-in versus ARV chart), and read-only comparison of saved evaluations.

## Source Specification

- `docs/specs/phase-2-market-rehab-comparison-spec.md` (original REQ-001 to REQ-005, NFR-001, NFR-002, and Amendment A1: D-A1-1 to D-A1-6, REQ-006 to REQ-010)
- Related: `docs/specs/product-north-star-spec.md` (section 8, Features 1 and 2, Phase 2 release gate)
- Existing calculation code `[Evidence]`: `rental_platform/services/market_service.py`, `rehab_service.py`, `brrrr_service.py`, `comparison_service.py`; constants in `rental_platform/constants/real_estate.py`.

## Global Constraints

- Preserve formulas, presets, and the 5% and 8% vacancy defaults. Do not change the verdict, criteria, or decision gating.
- Unknown and explicit zero stay distinct (`None` vs `0`). Never display an unavailable result as zero.
- Domain defaults for ARV, rehab level, and contingency are never echoed as confirmed values (D-A1-1). Mirror the Phase 1 pattern: `inputs_view` for snapshots, a detail view that nulls unconfirmed values.
- `rental_platform/` stays framework-free. API changes go through `backend/app/models/schemas/`; regenerate `frontend/src/api/schema.d.ts`.
- No new dependencies (the chart uses what the frontend already ships, or plain SVG/CSS). No schema migration; Alembic head stays `0001_initial_schema`.
- Never stop the owner's backend (:8000) or Vite (:5173) servers, never run `test:e2e`, never touch `backend/rental_platform.db`. Alembic checks run on a copy via an explicit `DATABASE_URL`.
- Every task is test-first. Outputs are estimates for decision support.

## Review Focus

1. Evaluation saved before this change: opens unchanged, stays complete, value-add shows unavailable, no revision change on open.
2. Switching market phase with and without a vacancy override, then clearing the override.
3. Light and heavy examples to the dollar, including negative equity capture (-11,000).
4. Cash purchase total capital needed; closing costs unknown makes it unavailable, not zero.
5. Compare with duplicates, a foreign id, an unknown metric value, and exactly 1 and 7 ids.

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `rental_platform/services/value_add_service.py` | Pure value-add calculation: partial/unavailable semantics, total capital needed, warnings | Create |
| `rental_platform/services/comparison_service.py` | Expose a pure ranking function over metric dicts; keep the file loader | Modify |
| `rental_platform/services/verdict_service.py` | `ENGINE_VERSION` to `2026.12.4`; readiness unchanged | Modify |
| `backend/app/models/schemas/evaluations.py` | `ValueAddInputs`, `Step` gains `value_add`, compare response models | Modify |
| `backend/app/services/evaluation_service.py` | Persist value-add inputs (confirmed only), market and value-add result blocks, detail view | Modify |
| `backend/app/routers/v1/evaluations.py` | `GET /evaluations/compare` (declared before `/{id}` routes) | Modify |
| `frontend/src/steps.ts`, `stepFields.ts`, `components/StepNav.vue` | New `value_add` step, optional | Modify |
| `frontend/src/components/steps/ValueAddStep.vue`, `ValueAddChart.vue` | Inputs, outputs, chart | Create |
| `frontend/src/components/steps/PropertyStep.vue`, `AnalysisStep.vue` | Risk label with date and disclaimer; results market block | Modify |
| `frontend/src/views/CompareView.vue`, `router/index.ts`, `AppShell.vue` | Compare view, route, nav link | Create / Modify |
| `frontend/src/api/schema.d.ts` | Regenerated | Modify |
| `tests/`, `backend/tests/`, `frontend/src/**/__tests__/`, `frontend/e2e/` | Tests per task | Modify / Create |
| `README.md`, `docs/plans/README.md`, `docs/specs/README.md` | Docs and indexes | Modify |

## Ordered Tasks

### Task 0: Baseline and storage check

- Requirements: AGENTS.md validation rule; Amendment A1 constraint "no migration".
- Dependencies: none.
- Files: none.
- Steps: run the suites on a clean tree. Confirm evaluation inputs persist as JSON in the existing deal record (`other_details`) so value-add needs no column. Run `alembic upgrade head` on a copy only.
- Tests and expected results: `pytest tests/`, `cd backend && pytest tests/`, frontend `type-check`, `lint`, `test:unit`. Record counts. Known environmental failure: `test_failed_start_reports_log_and_removes_pid` while the owner's Vite holds :5173. Any other failure blocks Task 1. If JSON storage is not viable, stop and ask the owner (migration is irreversible).

### Task 1: Value-add calculation service

- Requirements: REQ-003, REQ-004, REQ-008, D-A1-1, D-A1-3.
- Dependencies: Task 0.
- Files: `rental_platform/services/value_add_service.py`, `tests/test_value_add_service.py`, `rental_platform/services/verdict_service.py` (ENGINE_VERSION only).
- Steps: add `calculate_value_add(sq_ft, purchase_price, rehab_rate_per_sqft, contingency_pct, arv, refinance_ltv_pct, purchase_mode, down_payment, closing_costs, rent_ready_repairs)` returning a dataclass with each output as `Optional[float]`, `status`, `warnings`, `missing`. Reuse `calculate_brrrr_metrics` formulas; do not duplicate them. Rate is the saved rate, not the level preset. Level None with rate 0 is explicit zero rehab. Overlap warning when rent-ready repairs and rehab are both above zero.
- Tests and expected results: light example (33,000; 233,000; 17,000); heavy example (161,000; 311,000; -11,000); custom rate; level None; sq_ft unknown; ARV unknown vs explicit zero (warning); LTV 0 and 100 valid, 101 and negative invalid; cash and financed total capital needed; closing costs unknown makes total capital needed unavailable only; ENGINE_VERSION is `2026.12.4`.

### Task 2: API inputs and persistence

- Requirements: REQ-008, D-A1-1, D-A1-5, NFR-002.
- Dependencies: Task 1.
- Files: `backend/app/models/schemas/evaluations.py`, `backend/app/services/evaluation_service.py`, `backend/tests/test_evaluation_value_add.py`.
- Steps: add `ValueAddInputs` with Phase 1 validation types (Money, Pct 0 to 100). Add `value_add` to `EvaluationInputs` and to `Step`. Store only user-sent values; sending `null` clears; domain defaults are not written. A no-op PATCH (same stored value, empty object, `null` on nothing stored) never bumps the revision (Phase 1 lesson). Detail view returns `null` for unconfirmed fields. Snapshots keep `inputs_view` semantics.
- Tests and expected results: round trip; defaults never echoed; clear with null; no-op patches keep revision; archived evaluation rejects writes (409, as today); legacy evaluation unchanged in revision and completeness; Alembic head unchanged.

### Task 3: Results blocks and snapshot

- Requirements: REQ-001, REQ-002, REQ-007, REQ-008, D-A1-5, D-A1-6.
- Dependencies: Task 2.
- Files: `backend/app/services/evaluation_service.py`, `rental_platform/services/verdict_service.py` (payload builder only), `backend/tests/test_evaluation_market_results.py`.
- Steps: add `results.market` (phase, state, risk label, label date, label source, vacancy percent, override flag) from `get_market_assumptions`/`apply_market_assumptions`, and `results.value_add` from Task 1. Add both additively to new snapshot payloads; readers tolerate absence. Completeness and `missing_fields` ignore value-add.
- Tests and expected results: Texas/Indiana/Alabama Low Risk, California/New Jersey High Risk, other and none Unknown; 5% and 8% defaults; override survives phase switch and clears back to default; vacancy shown equals the vacancy used in the verdict inputs; old snapshots reopen byte-identical; evaluation completeness and decision gating unchanged with and without value-add.

### Task 4: Comparison API

- Requirements: REQ-005, REQ-010, D-A1-4.
- Dependencies: Task 3.
- Files: `rental_platform/services/comparison_service.py`, `backend/app/routers/v1/evaluations.py`, `backend/app/models/schemas/evaluations.py`, `tests/test_comparison_service.py`, `backend/tests/test_evaluation_compare.py`.
- Steps: extract the existing ranking into a pure function over metric dicts (keep the legacy file loader and its tests). Add `GET /evaluations/compare?ids=&metric=`. Declare it before `/{evaluation_id}` so the path does not capture it. Dedupe ids, 2 to 6 unique, owner-scoped load, `not_found` for foreign or missing ids, no writes.
- Tests and expected results: direction per metric; unknown metric rows unranked and sorted last, never zero or Pass; explicit zero income and expenses are known; duplicates once; foreign id excluded without leaking; 1 and 7 ids return 422; unknown metric name returns 422; revisions unchanged after a call; archived evaluations included.

### Task 5: Regenerate schema, add the Value-add step and market label

- Requirements: REQ-007, REQ-009, D-A1-2, D-A1-5.
- Dependencies: Tasks 2 and 3.
- Files: `frontend/src/api/schema.d.ts`, `steps.ts`, `stepFields.ts`, `StepNav.vue`, `ValueAddStep.vue`, `ValueAddChart.vue`, `PropertyStep.vue`, `AnalysisStep.vue`, tests under `__tests__/`.
- Steps: regenerate types from the OpenAPI schema produced from code (not from the owner's server). Step order: property, income, expenses, financing, value_add, analysis, decision. Optional step shows "Optional" and never blocks Analysis or Decision. Suggest-and-confirm pattern from FinancingStep for level, rate, contingency. Chart compares all-in cost to ARV and renders only when both are available, with a text equivalent for accessibility. Risk label shows date and the disclaimer text.
- Tests and expected results: unit tests for suggestion not saved until confirmed, unavailable states with missing field names, chart present or absent, risk labels for each state class, archived read-only; `type-check`, `lint`, `test:unit`, `build` clean.

### Task 6: Compare view

- Requirements: REQ-010.
- Dependencies: Tasks 4 and 5.
- Files: `frontend/src/views/CompareView.vue`, `router/index.ts`, `AppShell.vue`, `PropertiesView.vue` (entry point), tests.
- Steps: pick 2 to 6 evaluations and a metric; call the compare endpoint; table with Unknown rows after ranked rows and an Archived badge; error state for 422.
- Tests and expected results: selection bounds, ranking order, Unknown display, no zero or Pass for unknown, keyboard operable, axe clean in unit tests where supported.

### Task 7: e2e specs, docs, release verification

- Requirements: all; Phase 2 release gate in the north-star spec.
- Dependencies: Tasks 1 to 6.
- Files: `frontend/e2e/phase2-journeys.spec.ts`, `README.md`, `docs/plans/README.md`, `docs/specs/README.md`, this plan's status line.
- Steps: write e2e journeys (value-add light and heavy, market switch with override, compare). Write them but do not run them; the owner runs them with servers stopped. Document the new step, compare endpoint, and the no-migration fact. Update the index entries.
- Tests and expected results: see Release Verification.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-001 | 3, 5 | Vacancy default, override, clear tests (API and unit) |
| REQ-002 | 3, 5 | Risk label tests per state class; label date and disclaimer visible |
| REQ-003 | 1 | Rehab example and invalid-input tests |
| REQ-004 | 1, 3 | Equity, refinance loan, cash out, unknown versus zero ARV tests |
| REQ-005 | 4 | Ranking and exclusion tests |
| REQ-006 | 2, 4, 5 | No UI outside `frontend/`; schema in sync |
| REQ-007 | 3, 5 | `results.market` contract test; Property step label test |
| REQ-008 | 1, 2, 3 | Examples to the dollar; persistence and legacy tests |
| REQ-009 | 5, 7 | Step and chart unit tests; e2e written, not run |
| REQ-010 | 4, 6 | Compare API and view tests |
| NFR-001, NFR-002 | 2, 3, 5 | Unknown versus zero display tests; legacy evaluation tests; suites green |

## Release Verification

- Exact commands: `pytest tests/`; `cd backend && pytest tests/`; from `frontend/` `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`, `build`.
- Expected results: all pass except the known port-5173 environmental test while the owner's Vite is running. `test:e2e` is the owner's acceptance run after stopping servers on :8000 and :5173.
- Data or migration checks: `alembic upgrade head` on a copy of the database leaves head `0001_initial_schema`; `git diff <base>..HEAD -- backend/alembic backend/app/models/db` is empty; an evaluation created before the change reopens with the same revision and completeness.
- Decisions to record in the ledger as rulings if the owner does not answer open questions: optional step (D-A1-5); cash total capital needed; archived evaluations selectable in compare.
