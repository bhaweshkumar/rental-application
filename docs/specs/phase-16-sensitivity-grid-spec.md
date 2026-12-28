# Phase 16 Sensitivity Grid Specification

## Status

Implemented, pending acceptance (e2e partly run). Approved by agent review under the owner's delegation of 2026-12-27 (the owner can overturn it).

This is a behavior change (new
read-only endpoint and a new evaluation tab), so it needs this spec. It adds no migration, no stored data and no dependency.
It resolves roadmap item C27 (charting decided here per C7) and keeps C26 (decisions stay tied to the base case).

## Problem and Goals

An owner sees one verdict for one set of inputs. Price, rent, rate and vacancy are estimates, so the owner cannot see how
fragile a verdict is. Source ideas: goals M25.1 `sensitivity_service`; north-star Amendment A1. [Evidence: roadmap C7, C26, C27]

Goals:

- Show how key outputs move when one input is flexed (one-way) or two inputs are flexed together (two-way grid).
- Compute on demand from the stored evaluation; persist nothing.
- Render with PrimeVue `DataTable` as a heat grid (no chart library).
- Never change the saved decision, snapshot or verdict. The base case stays the decision basis (C26).

## Scope

### In scope

- A framework-free service `backend/app/services/calc/sensitivity_service.py` that re-runs the strategy engine on deep copies of
  the profile with flexed inputs.
- One read-only endpoint under `/api/v1/evaluations/{evaluation_id}/sensitivity` using `ResponseEnvelope`.
- A "Sensitivity" tab registered through `registerEvaluationTab` (route `/app/deals/:id/sensitivity`), plus an optional `strategies` filter on `EvaluationTab` (`evaluationTabs.ts`) honored by `EvaluationTabs.vue`, with their specs.
- Unit tests, API tests and a frontend component test.

### Out of scope

- Saving a grid, a scenario or a flexed case; Monte Carlo; a chart library or any new dependency; any migration.
- Changing a verdict, decision, criteria or snapshot from a grid cell.
- Exports (PDF, CSV) of the grid; flexing inputs other than the four named in D2.
- Strategies other than long-term rental (D1).
- Hosted, multi-user or public-API features.

## Users and Scenarios

- **Single owner, Analysis done:** opens the Sensitivity tab, picks "Purchase price" by "Monthly rent", reads a grid of monthly
  cash flow with cells that fail the saved criteria marked, and sees where the deal stops working.
- **Owner with an incomplete evaluation:** sees which fields are missing instead of a grid.
- **Keyboard and screen-reader user:** reads the grid as a real table with text values and a non-color pass or fail marker.

## Assumptions and Decisions

| ID | Call | Reason |
| --- | --- | --- |
| D1 | Phase 16 covers the `ltr` strategy only. Other strategies return 409 `sensitivity_not_supported`. | [Assumption] LTR holds the four named levers; flip, wholesale and STR have different levers. Per-strategy support is a later spec. |
| D2 | Flexed inputs and where each is read and written on the deep-copied `DealProfile`: `purchase_price` = `acquisition_details.purchase_price` (Optional, None = unset); `monthly_rent` = `verdict_inputs.monthly_rent` (float, default 0.0, not Optional); `interest_rate_pct` = `capital_markets_details.interest_rate_pct` (float, default 7.5); `vacancy_pct` = `verdict_inputs.vacancy_pct` (float, default 5.0). Price and rent flex by a signed percent of the base value; rate and vacancy flex by percentage points. | [Evidence: domain.py:45, 67, 109-111] Paths are the model fields the engine reads (`compute_ltr_results` refreshes calculations from these). `VersionedAssessment` (domain.py:141-144) is an engine-internal view built from them, not a write target. Points suit rates; percent suits price and rent. |
| D3 | Default steps: price and rent -10, -5, 0, +5, +10 percent; rate -1, -0.5, 0, +0.5, +1 points; vacancy -2, -1, 0, +1, +2 points. The request may override with up to 9 steps per axis. | [Assumption] Common underwriting ranges; the owner can change them. |
| D4 | One-way output is a row set per flexed input: step, flexed value, and the metrics in D5. Two-way output is a grid for any two different inputs and one chosen metric. | Matches the goals item. |
| D5 | Metrics: monthly cash flow, DSCR, and cap rate, read from the engine result `outputs`. Pass state exists only for the two metrics that have a criterion in `evaluate_criteria` (verdict_service.py:635): cash flow and DSCR. Each cell's `pass_state` is read from that run's own `criteria_results` entry (`met` -> `pass`, `not_met` -> `fail`, `cannot_evaluate` -> `unknown`, `not_applicable` -> `not_applicable`). Cap rate has no criterion, so its cells always carry `pass_state: "none"` and show no pass or fail marker, only a rank-based heat class. | [Evidence: evaluate_criteria returns only `monthly_cash_flow` and `dscr`; `compute_ltr_results` returns `criteria_results` per run] Reuses existing numbers and rules; no new benchmark, no new cap-rate threshold. |
| D6 | The service calls the registry entry (`strategies.get(name).compute_results`) on a deep copy of the profile for each cell. It does not reimplement formulas. | One source of truth for money; the engine version stays the same. |
| D7 | Rendering is a PrimeVue `DataTable` with a heat scale from design tokens, plus a text marker per cell. No SVG chart in this phase. | [Assumption] The grid is tabular, so a table is simpler and more accessible than SVG; avoids a dependency (C7). |
| D8 | Cell count is capped: at most 9 by 9 for two-way and 9 rows per input for one-way; the request is rejected above it. | [Assumption] Each cell is a full engine run; the cap bounds latency. Measure in the plan. |
| D9 | A flexed value that is invalid (price at or below 0, rate below 0, vacancy outside 0 to 100) yields a null cell with reason `invalid_input`, not 0. | AGENTS.md: unknown and explicit 0 stay distinct. |
| D10 | An archived evaluation is readable (the endpoint is read-only). The endpoint uses `_load` in `routers/v1/evaluations.py`, which calls `deal_repo.get_by_id_for_user`; that filters only `DealStatus.deleted`, so archived does not 409. | [Evidence: evaluations.py:53, deal_repo.py:699-712] A read-only view changes no archived data. |
| D11 | Cash purchase (no financing) rate flex: `interest_rate_pct` always holds a value (default 7.5) so "unset" cannot occur; the rate axis is instead judged by whether the base case has debt. If the base case has no loan (cash purchase), every rate-axis cell is null with reason `not_applicable`, never a computed value and never a no-op copy of the base. | Flexing a rate with no debt changes nothing; showing identical numbers would imply sensitivity that does not exist. |
| D12 | Unset versus explicit 0 per lever: price unset (None) is `missing_input`; rent, rate and vacancy have non-null model defaults so unset is not detectable on the profile. Rent 0 is a valid explicit 0 and flexes to 0 (a percent step of 0 is 0), producing a computed cell, not `missing_input`. A rent the base evaluation reports as missing already fails the base-complete check (REQ-1702) before any cell runs. | [Evidence: VerdictInputs.monthly_rent defaults 0.0, domain.py:109] Keeps unknown and explicit 0 distinct where the model allows it. |
| D13 | Cell schema (the contract the UI relies on). Each cell: `row_index`, `col_index`, `step_label` (text, for example `-5%` or `+0.5 pts`), `flexed_value` (number or null), `value` (metric value or null), `reason` (null, `invalid_input`, `missing_input`, `not_applicable` or `incomplete`), `pass_state` (`pass`, `fail`, `unknown`, `not_applicable` or `none`), `rank` (integer 0 to 4, quintile of non-null `value` within the grid, 0 worst, 4 best; null when `value` is null), `is_base` (true only for the all-zero-step cell). The frontend picks heat class from `rank` and the marker from `pass_state`, and computes nothing (ADR-6). One-way rows carry the same fields per metric. | [Assumption] Quintile rank is a simple backend-side bucket; the plan may change the bucket count without changing the field names. |

## Functional Requirements

### REQ-1701: Sensitivity service

- Behavior: `sensitivity_service` takes a profile, a strategy name and a flex request, and returns base values, one-way rows
  or a two-way grid. It deep-copies the profile per cell, applies the flex (D2), calls the registry `compute_results` (D6) and
  never mutates the input profile. It imports no web or ORM framework.
- Acceptance criteria:
  - The step 0 cell equals the base-case metrics exactly.
  - The input profile is unchanged after a call.
  - Per D12: an unset price returns a null cell with reason `missing_input`; rent 0 flexes to 0 and returns a computed cell (not `missing_input`); rate, vacancy and rent are never reported `missing_input` because the model cannot represent them as unset.
  - Per D11: with no loan on the base case, every rate-axis cell is null with reason `not_applicable`.
  - A flex that turns a base-complete profile incomplete in one cell (the engine returns `complete: false` for that run) returns null metrics with reason `incomplete` for that cell only; other cells are unaffected and the response stays 200.
  - Each cell carries the D13 fields; `pass_state` is read from the run's `criteria_results`; cap-rate cells carry `pass_state: "none"` (D5).
  - An invalid flexed value returns a null cell with reason `invalid_input` (D9).
  - A cell the engine reports incomplete returns null metrics, never 0.

### REQ-1702: Sensitivity endpoint

- Behavior: `POST /api/v1/evaluations/{evaluation_id}/sensitivity` (POST because the request carries axes and steps; it is
  read-only and writes nothing). It loads the evaluation with the owner check used by sibling routes and returns a
  `ResponseEnvelope`.
- Acceptance criteria:
  - A valid request returns 200 with `success: true` and `data` holding `base`, `mode` (`one_way` or `two_way`), axes and cells, and every cell has exactly the D13 fields (a test asserts the keys and value domains).
  - The base-case check reads `compute_results` on the stored profile (`complete`, `missing_fields`); the owner check is `_load` (D10).
  - An unknown or other-owner evaluation returns the same 404 as sibling routes.
  - A non-`ltr` strategy returns 409 `sensitivity_not_supported` (D1); an incomplete base case (`complete: false` from `compute_results`) returns 409
    `evaluation_incomplete` with that result's `missing_fields`.
  - More than the D8 cap, duplicate axes in two-way, or an unknown input name returns 422.
  - After any call the evaluation row, snapshots, decisions and activity feed are unchanged (test compares before and after).

### REQ-1703: Decisions stay on the base case

- Behavior: the response and the UI label the base case, and no endpoint or button saves a flexed case as an analysis or
  decision (C26).
- Acceptance criteria:
  - The response carries `base` with the engine version; the grid's step 0 cell is marked "Base case" in text.
  - The tab has no Save, Decide or Snapshot action; a component test asserts none is rendered.

### REQ-1704: Sensitivity tab and grid

- Behavior: a tab registered with `registerEvaluationTab` (key `sensitivity`, route name `deal-sensitivity`, path
  `/app/deals/:id/sensitivity`, placed before the `/app/deals/:id/:step` catch-all). The view lets the owner pick one or two
  inputs and a metric, runs the request and shows a `DataTable` heat grid (D7).
- Acceptance criteria:
  - The route exists. The tab shows in the tab bar for LTR evaluations only: `EvaluationTab` in `frontend/src/evaluationTabs.ts` gains an optional `strategies?: string[]` filter (absent means all strategies, so existing tabs are unchanged); `EvaluationTabs.vue` hides a tab whose `strategies` does not include the evaluation's strategy. The Sensitivity tab registers `strategies: ['ltr']`. A component test covers a visible LTR case, a hidden non-LTR case, and an unchanged tab with no filter.
  - If a non-LTR evaluation reaches the route directly, the view shows the 409 `sensitivity_not_supported` message instead of a grid.
  - The grid renders text values formatted by the existing formatters; the frontend computes no money (ADR-6), it only
    shows backend values and picks a heat class from the D13 `rank` and the marker from `pass_state`. Cap-rate cells show no pass or fail marker (D5).
  - Each cell shows a text marker for pass, fail or unknown, so color is never the only signal (WCAG 1.4.1).
  - Null cells show "Unknown" with the reason, never 0.
  - At 320px the grid scrolls inside its own wrapper, not the page, and the wrapper is keyboard focusable with a name.
  - Colors come from tokens; the token-use test adds no baseline entry.
  - Estimate text is shown: "Estimates for decision support, not guaranteed returns."

## Non-Functional Requirements

### NFR-1701: No new dependency, migration or stored data

- Behavior: no package, Alembic revision, table, column or file is added for storage.
- Acceptance criteria: `package.json`, `package-lock.json` and `backend/alembic/` are unchanged.

### NFR-1702: Performance bound

- Behavior: a maximum request (D8) finishes within a measured budget on a local machine.
- Acceptance criteria: the plan measures one engine run and the 9 by 9 case and records them; if the 9 by 9 case exceeds 2
  seconds [Assumption: budget], the plan lowers the cap and reports it.

### NFR-1703: Non-regression

- Behavior: no existing result, route or response changes.
- Acceptance criteria: existing backend and frontend suites pass with only new tests added.

## Errors, Data, and State

- No state. Errors use the envelope: 404 `not_found`, 409 `sensitivity_not_supported` and `evaluation_incomplete`, 422 for
  request shape.
- Request: `{ axes: [{ input, steps? }], metric }` with one axis (one-way) or two (two-way). One-way returns all D5 metrics per row.
- Data read: the evaluation's stored profile only. Nothing is written.

## Financial Constraints

- Formulas: none new. Every cell is the existing engine output on a modified copy (D6).
- Units and periods: price in dollars, rent per month, rate and vacancy in percent; steps are percent of base or percentage
  points (D2). Cash flow is monthly, DSCR is a ratio, cap rate is a percent.
- Defaults and benchmarks: step ranges (D3) are labeled assumptions; the pass marker uses the owner's saved criteria or the
  existing labeled defaults. No benchmark changes.
- Estimate and disclaimer requirements: REQ-1704 text; results are estimates, not advice.

## Testing and Validation

- Backend `tests/calc/`: step 0 equals base; profile not mutated; missing, invalid and incomplete cells are null; zero and
  negative denominators; cap enforcement; DSCR with zero debt service stays unknown.
- Backend API: 200, 404, 409 (both), 422, and an unchanged-database check.
- Frontend: tab registration, `strategies` filter (LTR visible, non-LTR hidden, no filter unchanged), grid text and markers, no cap-rate pass marker, no Save action, 320px wrapper.
- Commands: `cd backend && pytest tests/`, `pytest tests/`, and from `frontend/` `type-check`, `lint`, `test:unit`, `build`.
  No e2e in the agent run.

## Risks and Open Questions

- Engine cost per cell may make 9 by 9 slow (D8, NFR-1702); the plan measures first.
- Rate flex on a cash purchase is a no-op; D11 resolves it (null, `not_applicable`). The plan still checks the other levers for silent no-ops.
- A heat grid can be mistaken for a forecast; the disclaimer and base-case label mitigate it.
- Open: should a later phase let the owner save a flexed case as a scenario? Deferred; it would need its own spec and a migration.
- D2 paths are now sourced from domain.py; the plan re-verifies them against the code before implementing.

## Traceability and Shared Files

- Plan: `docs/plans/2026-12-27-phase-16-sensitivity-grid.md` (to be written after this spec is approved; it must trace REQ-1701 to
  REQ-1704 and NFR-1701 to NFR-1703).
- Index: add a row to `docs/specs/README.md` when the spec is approved: `Phase 16 Sensitivity grid (phase-16-sensitivity-grid-spec.md):
  approved <date>, not yet implemented (REQ-1701 to REQ-1704)`.
- Shared files touched by implementation: `docs/specs/README.md`, the plan above, `frontend/src/evaluationTabs.ts`,
  `frontend/src/components/EvaluationTabs.vue` [Assumption: path to confirm in the plan].
