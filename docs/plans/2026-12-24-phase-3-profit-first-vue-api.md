# Phase 3 Profit First (Vue and API) Implementation Plan

**Goal:** Deliver the existing Profit First calculations through the API and
the Analysis step.

**Spec:** `docs/specs/phase-3-profit-first-spec.md`, Amendment A1 (REQ-005 to
REQ-009). Reuse `calculate_profit_first_allocations` and its models unchanged.

## Global constraints

- No migration, no formula change, no verdict or completeness change.
- Never touch `backend/rental_platform.db`; never run Playwright or stop servers
  on :8000 and :5173.
- Snapshots stay `schema_version` 2 with additive keys; `ENGINE_VERSION`
  becomes `2026.12.7`.

## Tasks

1. **Backend inputs, results and snapshot (REQ-005 to REQ-007, REQ-009).** Add
   `ProfitFirstInputs`-style schema group `profit_first` (four integer TAPs 0 to
   100, strict) in `backend/app/models/schemas/evaluations.py`; store in
   `other_details["profit_first"]` in `apply_inputs` (null removes). Add
   `build_profit_first_block` in `rental_platform/services/results_blocks.py`
   (gross revenue and true OpEx from the assessment, saved TAPs over defaults,
   `source` per TAP, status `invalid` with a field-level reason when the sum is
   not 100, `unavailable` with reasons for unknown revenue or OpEx, `purchase`
   mode irrelevant). Wire into `compute_results`; bump `ENGINE_VERSION`; add the
   block and saved-only inputs to snapshots and `inputs_view`. Tests: direct
   service equality for a known case, sum 99/101 invalid with no allocations,
   boundary TAPs 0 and 100, unknown rent, OpEx below/equal/above the limit,
   extra cent on the 25th, defaults vs saved source, null reverts, 422 bounds,
   completeness and verdict unchanged, legacy snapshot reopens, determinism.
2. **Vue (REQ-008).** Add `ProfitFirstSection.vue` in
   `frontend/src/components/steps/`, render in `AnalysisStep.vue` after
   Depreciation; four fields in `stepFields.ts` with default suggestions; live
   sum message; absent when the block is absent. Vitest per state, never 0 for
   unknown, no forbidden wording ("guaranteed", "tax advice" only in the
   disclaimer).
3. **Docs and e2e.** Write (do not run) an e2e journey; update
   `frontend/README.md`, `docs/plans/README.md`, `docs/specs/README.md`.

## Review focus

Unknown never shown as 0; an invalid sum never auto-corrected; allocations sum
to gross revenue exactly in cents; completeness and decision gate unchanged.
