# Phase 3 Proforma and DCF (Vue and API) Implementation Plan

**Goal:** Deliver the existing proforma and DCF calculations through the API and
the Analysis step.

**Spec:** `docs/specs/phase-3-proforma-dcf-spec.md`, Amendment A1 (REQ-006 to
REQ-010). Reuse `generate_proforma`, `calculate_dcf` and the `Proforma*`/`Dcf*`
models unchanged.

## Global constraints

- No migration, no formula change, no verdict or completeness change.
- Never touch `backend/rental_platform.db`; never run Playwright or stop servers
  on :8000 and :5173.
- Snapshots stay `schema_version` 2 with an additive `projection` key.

## Tasks

1. **Backend inputs and results (REQ-006, REQ-007, REQ-010).** Add
   `ProjectionInputs` (`backend/app/models/schemas/evaluations.py`) and an
   `inputs.projection` group; store in `other_details["projection"]` in
   `apply_inputs` (null removes). Add `build_projection_block(deal)` in
   `rental_platform/services/results_blocks.py` using `generate_proforma` and
   `calculate_dcf` with saved values over defaults, returning the shape in
   REQ-007 and catching `ValueError` as status `invalid` with the message.
   Wire into `compute_results`; bump `ENGINE_VERSION` to `2026.12.5`. Tests:
   defaults vs saved source, cash vs financed, 1 and 10 year bounds, unknown
   rent, invalid values (422), null reverts, existing proforma tests unchanged.
2. **Snapshot (REQ-008).** Add the `projection` block and saved inputs to
   `build_snapshot_payload` and `inputs_view`, additive only. Tests: new
   snapshot carries it, legacy snapshot reopens unchanged, determinism holds.
3. **Vue (REQ-009).** Regenerate `frontend/src/api/schema.d.ts` with `npm run
   gen:api`. Add `ProjectionSection.vue` under `frontend/src/components/steps/`
   and render it in `AnalysisStep.vue`; add the five fields to `stepFields.ts`
   with default suggestions. Vitest: states available, unavailable with
   reasons, invalid, default vs saved source labels, never 0 for unknown.
4. **Docs and e2e.** Write (do not run) an e2e journey; update
   `frontend/README.md`, `docs/plans/README.md`, `docs/specs/README.md`.

## Review focus

Unknown inputs must never appear as 0 or 0%; default assumptions must be
labeled; cash purchases must show no loan payoff; completeness and decision
gating must be unchanged.
