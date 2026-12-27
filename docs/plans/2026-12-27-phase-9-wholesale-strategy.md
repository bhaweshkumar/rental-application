# Phase 9 Wholesale Strategy Implementation Plan

## Goal

Turn on Wholesale as the third strategy: inputs, required fields, results, verdict,
warnings, steps, screens, snapshots and Change strategy. LTR and Flip stay unchanged.

## Source Specification

- `docs/specs/phase-9-wholesale-strategy-spec.md` (REQ-1001 to REQ-1011, NFR-1001 to
  NFR-1003). Status: approved by the owner on 2026-12-27. It follows the Flip pattern in
  `docs/plans/2026-12-27-phase-8-flip-strategy.md`; read the merged Flip code first and
  mirror its structure and naming.

## Global Constraints

- US English. No new dependency. No new route (NFR-1001).
- Unknown stays distinct from explicit `0`. The frontend never computes money (ADR-6).
- `round_to_cents` at the end only; compare cents-rounded values (as the Flip fix wave).
- LTR and Flip results, snapshots and routes are unchanged (NFR-1002).
- The agent never runs e2e or touches `~/.rental-platform` or the owner's database. No
  migration and no Alembic.
- API paths stay `/api/v1/evaluations/...`, snake_case, `ResponseEnvelope`,
  `expected_revision`. Create returns 200.

## Tasks

### Task 1: Wholesale calculation service (REQ-1004, REQ-1005, REQ-1006)

- Create `backend/app/services/calc/wholesale_service.py`, framework-free: end-buyer
  max price, max contract price, end-buyer price, spread, fee achievability, net
  wholesale profit, end-buyer profit estimate, criteria with `is_default`, verdict,
  warnings.
- Tests in `backend/tests/calc/test_wholesale_service.py`: the worked example with exact
  figures, each formula, `None` for unknown inputs, boundaries (net profit exactly at
  `min_net_profit`, spread exactly equal to the fee), float-noise case, negative profit,
  explicit-0 criterion stored and not default.

### Task 2: Inputs and required fields (REQ-1002, REQ-1003)

- `backend/app/models/schemas/evaluations.py`: `WholesaleInputs`, `WholesaleCriteriaInputs`,
  the `wholesale` step in `STEPS`, and the two groups on `EvaluationInputs`.
- `evaluation_service.apply_inputs` and the input views store and return the groups.
  ARV is read from and written to `value_add.arv`.
- A Wholesale `missing_fields` function with the by-step mapping.
- Tests: ranges, partial writes, null removal, switch keeps other strategies' inputs,
  table-driven required fields (missing, `0`, present).

### Task 3: Registry, results, snapshots, decisions (REQ-1001, REQ-1010, D7)

- `strategies.py`: enable `wholesale`. `ENGINE_VERSION` to `2026.12.9`; update the plain
  version pins in `backend/tests/test_engine_version.py`, `test_evaluation_provider_sources.py`,
  `test_evaluation_strategy_api.py`, `test_evaluation_flip_api.py` and
  `frontend/src/components/__tests__/FlipScreens.spec.ts` (and any other grep hit for
  `2026.12.8`), after confirming each is only a version string.
- Snapshot payload, decision readiness and `enforce_decision_rules` use Wholesale's list
  and by-step map. Add `WHOLESALE_*` codes to `decisions.py`. Dispatch on strategy.
- Tests: create with `wholesale`, `str` still 422, Wholesale snapshot payload, LTR and
  Flip payloads unchanged, mixed decision-gap counts, switch and switch-back. The
  existing strategy-list and disabled-strategy tests move to `str`. Regenerate
  `schema.d.ts` with `npm run gen:api` and review the diff.

### Task 4: Frontend steps, redirects, Change strategy (REQ-1007, REQ-1011)

- `steps.ts`: `wholesale` step, labels, `stepsFor("wholesale")`. Redirect rules in
  `EvaluationStepView.vue`. Change strategy lists Wholesale.
- Tests: step list, each redirect case, Change strategy options, LTR and Flip flows
  unchanged.

### Task 5: Wholesale screens, Analysis and Decision (REQ-1008, REQ-1009)

- New `WholesalePlanStep.vue` (ARV, repair estimate, fee, marketing, closing costs,
  criteria panel with labeled defaults). Wholesale Analysis view: five KPI tiles with
  formula popovers, verdict chip, cost breakdown, warnings. Decision uses the readiness
  list.
- Tests: default labels, server error on the right field, ARV shared with Flip, Unknown
  tiles, keyboard operation. `noMoney` stays green.

### Task 6: Snapshot view, e2e specs, docs (REQ-1010, NFR-1003)

- The snapshot view renders Wholesale figures. Add a Wholesale journey and redirect cases
  to the e2e specs, and the new step to the accessibility spec. The owner runs e2e.
- Update `README.md` and `frontend/README.md`; mark the spec "implemented, pending
  acceptance (e2e not run)" and update the index rows.

## Review Focus

- ARV entered on the Wholesale step must show on the Flip step after a switch, and the
  reverse.
- A Wholesale deal with `sq_ft`, state or financing unknown must still be complete.
- A spread equal to the fee and net profit equal to `min_net_profit` must pass despite
  float noise.
- Switching to Wholesale and back must keep every stored input and mark snapshots
  outdated; a Wholesale snapshot stays readable afterward.
- Pursue on an incomplete Wholesale must return Wholesale's own by-step grouping.

## Verification

From `frontend/`: `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`,
`build`. From `backend/`: `pytest tests/`. From the repo root: `pytest tests/`.
`git diff main --stat -- frontend/package.json frontend/package-lock.json` is empty.
