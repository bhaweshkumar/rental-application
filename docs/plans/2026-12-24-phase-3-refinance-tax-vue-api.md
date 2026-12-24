# Phase 3 Refinance and Tax (Vue and API) Implementation Plan

**Goal:** Deliver the existing refinance and depreciation calculations through
the API and the Analysis step.

**Spec:** `docs/specs/phase-3-refinance-tax-spec.md`, Amendment A1 (REQ-006 to
REQ-010). Reuse `calculate_refinance_outputs`, `calculate_depreciation_from_purchase`
and the `Refinance*`/`TaxOptimization*` models unchanged.

## Global constraints

- No migration, no formula change to existing outputs, no verdict or
  completeness change.
- Never touch `backend/rental_platform.db`; never run Playwright or stop servers
  on :8000 and :5173.
- Snapshots stay `schema_version` 2 with additive keys. `ENGINE_VERSION`
  becomes `2026.12.6`.

## Tasks

1. **Month-based payoff.** Add a month-based remaining-principal function next
   to `estimate_outstanding_principal` in `rental_platform/services/dcf_service.py`
   (or financing_service; follow where the year-based one lives). Tests: known
   amortization example, 0 months equals the loan amount, month 12 equals the
   year-based figure, zero rate, term shorter than months (0), unknown inputs
   (None), invalid inputs. Existing tests unchanged.
2. **Backend inputs and results (REQ-006, REQ-007, REQ-010).** Add
   `RefinanceInputs` and `DepreciationInputs` groups to
   `backend/app/models/schemas/evaluations.py`; store in
   `other_details["refinance"]` and `other_details["depreciation"]` in
   `apply_inputs` (null removes). Add `build_refinance_block` and
   `build_depreciation_block` in `rental_platform/services/results_blocks.py`
   using the existing services (ARV and LTV from saved value_add, price from the
   assessment, initial cash from total cash required, payoff from Task 1,
   0 for cash purchases). Wire into `compute_results`; bump `ENGINE_VERSION`.
   Tests: spec examples, floored cash with flag, unknown vs explicit zero
   closing costs, cash purchase, land percentage unavailable until entered,
   cost segregation off by default, sum above 100 is invalid, 422 bounds,
   completeness and verdict unchanged, value_add keys unchanged.
3. **Snapshot (REQ-008).** Additive `refinance` and `depreciation` in
   `build_snapshot_payload` and `inputs_view` (saved keys only). Tests: new
   snapshot carries them, legacy snapshot reopens unchanged, determinism.
4. **Vue (REQ-009).** Add `RefinanceSection.vue` and `DepreciationSection.vue`
   in `frontend/src/components/steps/`, render in `AnalysisStep.vue` after
   Projection, add fields to `stepFields.ts`, label the value-add cash-out
   "before payoff and closing costs". Vitest for each state; sections absent
   when the block is absent.
5. **Docs and e2e.** Write (do not run) an e2e journey; update
   `frontend/README.md`, `docs/plans/README.md`, `docs/specs/README.md`.

## Review focus

Unknown must never display as 0 or Pass; no tax-free, infinite or guaranteed
wording; cash purchases have no payoff; closing costs never zero-filled;
completeness, verdict and Phase 2 value_add keys unchanged.
