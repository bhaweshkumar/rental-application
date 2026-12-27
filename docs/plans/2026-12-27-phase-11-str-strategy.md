# Phase 11 Short-Term Rental Strategy Implementation Plan

## Goal

Turn on Short-term rental (`str`) as the fourth strategy: inputs, required fields,
results, verdict, warnings, steps, screens, snapshots and Change strategy. LTR, Flip and
Wholesale stay unchanged.

## Source Specification

- `docs/specs/phase-11-str-strategy-spec.md` (REQ-1201 to REQ-1211, NFR-1201 to
  NFR-1203). Status: approved by the owner on 2026-12-27. It follows the Flip and
  Wholesale pattern (`docs/plans/2026-12-27-phase-8-flip-strategy.md`,
  `docs/plans/2026-12-27-phase-9-wholesale-strategy.md`); read the merged code first and
  mirror its structure and naming.

## Global Constraints

- US English. No new dependency, font, image or icon file. No new route (NFR-1201).
- Unknown stays distinct from explicit `0`. The frontend never computes money (ADR-6).
- `round_to_cents` at the end only; compare cents-rounded values (DSCR to two decimals).
- LTR, Flip and Wholesale results, snapshots and routes are unchanged (NFR-1202).
- New screens use the Phase 10 tokens and primitives; no new `.vue` file enters the
  token-use baseline (NFR-1203). Never open or reference the Fiduciary Manager folder.
- The agent never runs e2e or touches `~/.rental-platform` or the owner's database. No
  migration and no Alembic.
- API paths stay `/api/v1/evaluations/...`, snake_case, `ResponseEnvelope`,
  `expected_revision`. Create returns 200.
- Stage commits by explicit path only.

## Tasks

### Task 1: STR calculation service (REQ-1204, REQ-1205, REQ-1206)

- Create `backend/app/services/calc/str_service.py`, framework-free: nights booked,
  revenue (flat and 12-month table with the fixed month lengths and flat fallback),
  turnovers, each cost line, NOI, cash flow, total cash needed, cash-on-cash, cap rate,
  DSCR, break-even occupancy, criteria with `is_default`, verdict, warnings. Debt service
  comes from `financing_service`.
- Tests in `backend/tests/calc/test_str_service.py`: the spec worked example with exact
  figures, each formula, monthly table and fallback, `None` for unknown inputs, zero cash
  invested, zero contribution per night, cash purchase DSCR `None`, boundaries (cash flow
  exactly 0 is `near`; exactly at each target passes), float-noise case, a financed
  example computed from the financing service, explicit-0 criterion not default.

### Task 2: Inputs and required fields (REQ-1202, REQ-1203)

- `backend/app/models/schemas/evaluations.py`: `StrInputs` (12-entry nullable month
  lists, ranges per REQ-1202), `StrCriteriaInputs`, the `str` step in `STEPS`, and the two
  groups on `EvaluationInputs`.
- `evaluation_service.apply_inputs` and the input views store and return the groups.
- An STR `missing_fields` function with the by-step mapping and the monthly-fallback rule.
- Tests: ranges, wrong list length 422 naming the field, partial writes, null removal,
  switch keeps other strategies' inputs, table-driven required fields (missing, `0`,
  present, monthly fallback cases).

### Task 3: Registry, results, snapshots, decisions (REQ-1201, REQ-1210, D7)

- `strategies.py`: enable `str`. `ENGINE_VERSION` to `2026.12.10`; update the plain
  version pins in `backend/app/services/evaluation_service.py` (if a literal),
  `backend/tests/test_engine_version.py`, `test_evaluation_provider_sources.py`,
  `test_evaluation_strategy_api.py`, `test_evaluation_flip_api.py`,
  `test_evaluation_wholesale_api.py`, `frontend/src/components/__tests__/FlipScreens.spec.ts`
  and `WholesaleScreens.spec.ts` (and any other grep hit for `2026.12.9`), after confirming
  each is only a version string.
- Snapshot payload, decision readiness and `enforce_decision_rules` use STR's list and
  by-step map. Add `STR_REVENUE_ZERO` and `STR_COSTS_ZERO` to `decisions.py`. Dispatch on
  strategy.
- Tests: create with `str`, STR snapshot payload, LTR, Flip and Wholesale payloads
  unchanged, mixed decision-gap counts, switch and switch-back for every pair involving
  STR. The tests that used `str` as the disabled example register a test-only disabled
  entry through the existing monkeypatch approach. Regenerate `schema.d.ts` with
  `npm run gen:api` and review the diff.

### Task 4: Frontend steps, redirects, Change strategy (REQ-1207, REQ-1211)

- `steps.ts`: `str` step, labels, `stepsFor("str")`. Redirect rules in
  `EvaluationStepView.vue`. Change strategy lists Short-term rental. The New analysis
  card becomes selectable. Property step hides "Rent-ready repairs" for STR. Pipeline row
  shows the strategy label.
- Tests: step list, each redirect case, Change strategy options, Property step copy, LTR,
  Flip and Wholesale flows unchanged.

### Task 5: STR screens, Analysis and Decision (REQ-1208, REQ-1209)

- New `StrPlanStep.vue` (Revenue with an expandable 12-month table, per-stay and
  per-revenue costs, monthly costs, setup, criteria panel with labeled defaults). STR
  Analysis view: six KPI tiles with formula popovers, verdict chip, cost breakdown,
  warnings. Decision uses the readiness list. Use `PageSection`, `FieldRow`, `KpiGrid`.
- Tests: default labels, server error on the right field including a month cell,
  blank-month placeholder, Unknown tiles, "Not applicable" DSCR for cash, keyboard
  operation. `noMoney` and the token-use test stay green.

### Task 6: Snapshot view, e2e specs, docs (REQ-1210, NFR-1203)

- The snapshot view renders STR figures. Add an STR journey and redirect cases to the e2e
  specs, and the new step to the accessibility spec. The owner runs e2e.
- Update `README.md` and `frontend/README.md`; mark the spec "implemented, pending
  acceptance (e2e not run)" and update the index rows.

## Review Focus

- A blank month must fall back to the flat value, and a blank month with no flat value
  must list `adr` and `occupancy_pct` as missing, not silently use 0.
- Break-even occupancy must be `None`, never negative, `inf` or above-range nonsense,
  when contribution per night is not positive.
- A cash STR deal must show DSCR "Not applicable" and still reach `meets_criteria`.
- Total cash needed must include furnishing, and NOI must not.
- Switching LTR to STR and back must keep every stored input and mark snapshots outdated;
  an STR snapshot stays readable afterward.
- Pursue on an incomplete STR must return STR's own by-step grouping.

## Verification

From `frontend/`: `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`,
`build`. From `backend/`: `pytest tests/`. From the repo root: `pytest tests/`.
`git diff main --stat -- frontend/package.json frontend/package-lock.json` is empty.
