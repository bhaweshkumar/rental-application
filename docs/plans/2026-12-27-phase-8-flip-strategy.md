# Phase 8 Flip Strategy Implementation Plan

## Goal

Turn on Flip as the second strategy: inputs, required fields, results, verdict,
warnings, steps, screens, snapshots, Change strategy, and pipeline and compare
labels. LTR stays unchanged.

## Source Specification

- `docs/specs/phase-8-flip-strategy-spec.md` (REQ-901 to REQ-912, NFR-901 to
  NFR-903). Status: approved by the owner on 2026-12-27.

## Global Constraints

- US English. No new dependency. No new route (NFR-901).
- Unknown stays distinct from explicit `0`. The frontend never computes money (ADR-6).
- Floats follow the existing engine rounding: `round_to_cents` at the end only.
- LTR results, snapshots and routes are byte-for-byte unchanged (NFR-902).
- The agent never runs e2e or touches `~/.rental-platform` or the owner's database.
  Alembic is not involved (no migration).
- API paths stay `/api/v1/evaluations/...`, snake_case, `ResponseEnvelope`,
  `expected_revision`.

## Tasks

### Task 1: Flip calculation service (REQ-904, REQ-905, REQ-906)

- Create `backend/app/services/calc/flip_service.py`, framework-free: costs, net
  profit, ROI, annualized ROI, MAO, total cash needed, criteria with `is_default`,
  verdict, warnings.
- Tests in `backend/tests/calc/test_flip_service.py`: the worked example from the spec
  with exact figures, each formula, `None` for unknown inputs and zero denominators,
  cash purchase gives zero points and interest, boundary cases at exactly
  `min_net_profit`, `min_roi_pct` and MAO, negative profit is `misses_criteria`.

### Task 2: Inputs and required fields (REQ-902, REQ-903)

- `backend/app/models/schemas/evaluations.py`: `FlipInputs`, `FlipCriteriaInputs`,
  the new `flip` step in `STEPS`, and the two groups on `EvaluationInputs`.
- `evaluation_service.apply_inputs` and the input views store and return the groups.
- A Flip `missing_fields` function with `missing_fields_by_step` mapping.
- Tests: validation ranges, partial writes, explicit null removal, switch keeps the
  other strategy's inputs, table-driven required fields (missing, `0`, present),
  cash Flip never lists loan fields.

### Task 3: Registry, results, snapshots, decisions (REQ-901, REQ-910, D5)

- `strategies.py`: enable `flip` with its `missing_fields` and `compute_results`.
- `ENGINE_VERSION` to `2026.12.8` after a grep for tests that pin `2026.12.7`.
- `build_snapshot_payload` records the Flip block, inputs and the strategy's missing
  list. Decision readiness and `enforce_decision_rules` use Flip's list.
- Tests: create with `flip` returns 201, `wholesale` still 422, a Flip snapshot
  payload, an LTR payload unchanged, mixed LTR and Flip decision-gap counts,
  switch and switch-back. Regenerate `frontend/src/api/schema.d.ts` with the repo's
  existing command and review the diff.

### Task 4: Frontend steps, redirects, Change strategy (REQ-907, REQ-911)

- `steps.ts`: add `flip` to `Step`, labels, `stepsFor("flip")`, per-strategy labels,
  `value_add` required for Flip.
- `EvaluationStepView.vue`: redirect with `replace` for a step the strategy lacks;
  `StepNav`, crumb and title use strategy labels. Add a "Change strategy" action to
  the page header with a confirm dialog and a `PUT` carrying `expected_revision`.
- Tests: step list per strategy, each redirect case, conflict message, archived
  disabled, header chip updates, LTR flow unchanged.

### Task 5: Flip screens, Analysis and Decision (REQ-908, REQ-909)

- New `FlipPlanStep.vue` (hold, holding costs, selling cost, loan fields when
  financed, criteria panel with labeled defaults). Adjust Financing and Value-add
  steps for Flip visibility.
- Flip Analysis view: six KPI tiles with formula popovers, verdict chip, cost
  breakdown, warnings. Decision uses the Flip readiness list.
- Tests: cash versus financed visibility, default labels, server error on the right
  field, Unknown tiles, keyboard operation. `noMoney` test stays green.

### Task 6: Pipeline, compare, snapshot view, e2e specs, docs (REQ-910, REQ-912, NFR-903)

- Deals pipeline strategy label. Compare disables non-LTR rows with the stated message
  and handles a direct URL with a Flip id. The snapshot view renders Flip figures.
- Add a Flip journey and the redirect cases to the e2e specs, and the new step and
  dialog to the accessibility spec. The owner runs e2e.
- Update `README.md` and `frontend/README.md`, and mark the spec "implemented, pending
  acceptance" with the e2e caveat.

## Review Focus

- A Flip deal with `sq_ft` unknown must list it as missing, not compute rehab as `0`.
- A financed Flip with `loan_mode` unset must list the loan fields, not guess LTV.
- Switching LTR to Flip and back must keep every stored input and mark snapshots outdated.
- A Flip snapshot opened after the deal switches back to LTR must still show Flip figures.
- A direct compare URL with a Flip id must show a message, not a server error.

## Verification

From `frontend/`: `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`,
`build`. From `backend/`: `pytest tests/`. From the repo root: `pytest tests/`.
`git diff main --stat -- frontend/package.json frontend/package-lock.json` is empty.
