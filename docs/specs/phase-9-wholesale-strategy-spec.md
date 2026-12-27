# Phase 9 Wholesale Strategy Specification

## Status

Implemented, pending acceptance (e2e not run). Approved by the owner on 2026-12-27 (decisions D1 to D8 stand as written). It is spec 3 of 4 under roadmap Task 4
(`docs/plans/2026-12-25-platform-roadmap.md`, scoping answers of 2026-12-27). It builds
on the strategy foundation (`phase-6-strategy-foundation-spec.md`), the workspace shell
(`phase-7-workspace-shell-spec.md`) and the Flip spec (`phase-8-flip-strategy-spec.md`),
whose patterns it follows. Short-term rental (STR) follows in its own spec. No code
starts until the owner approves this spec and its plan.

## Problem and Goals

A wholesaler contracts a property, then assigns the contract to an end buyer for a fee.
The investor needs to know the most an end buyer can pay, whether the spread leaves room
for the fee they want, and what they keep after marketing and closing costs. The
Wholesale card on New analysis reads "Coming soon" today.

Goals:

- Enable `wholesale` in the strategy registry with its own required fields, results,
  warnings, criteria and verdict.
- Reuse what exists: the registry, snapshots, decisions, history, Change strategy, the
  Flip 70% rule, and the shared Property, ARV and purchase-price inputs.
- Keep every screen inside the Phase 7 route tree, with no new top-level route.
- Keep every LTR and Flip result, route and test unchanged.

## Scope

### In scope

- Registry entry `wholesale`: enabled, with `missing_fields` and `compute_results`.
- A `wholesale` input group and a `wholesale_criteria` group, stored per evaluation.
- Wholesale results: end-buyer maximum allowable offer, spread, fee achievability, net
  wholesale profit, end-buyer profit estimate, verdict, warnings.
- A Wholesale step list and one new step, `wholesale` ("Wholesale plan"), on
  `/app/deals/:id/:step`.
- Wholesale results in Analysis and in saved snapshots, and Wholesale in Change strategy.

### Out of scope

- STR, multifamily, scenarios, sensitivity, Quick mode, comps and ARV tools, buyer-list
  or CRM features, double-close costs and transfer taxes, earnest money tracking,
  assignment-contract documents, and state wholesaling-license rules.
- Comparing Wholesale deals on the Compare page (it stays LTR-only).
- Any new route, any new dependency (roadmap C7), any change to LTR or Flip formulas.

## Users and Scenarios

- **Wholesaler pricing a contract:** picks Wholesale, enters address, contract price,
  ARV, repair estimate, target assignment fee, marketing and closing costs. Analysis shows
  the end-buyer maximum offer, the spread, whether the fee fits, the net profit and a
  verdict.
- **Wholesaler deciding:** records Pursue or Pass when required inputs are present and
  warnings are acknowledged. Investigate further is always allowed.
- **Investor switching a flip to a wholesale:** uses Change strategy. Property, price and
  ARV carry over; flip-only inputs stay stored and unused.

## Assumptions and Decisions

Owner decisions (2026-12-27): a single repair estimate, no square feet needed; the
assignment fee is an input; net wholesale profit = fee - marketing - closing costs
(earnest money is not a cost); criteria defaults are a 70% target, a $10,000 minimum net
profit, and the spread must cover the fee.

My calls in this spec (the owner can overturn any of them):

| ID | Call | Reason |
| --- | --- | --- |
| D1 | The contract price is the shared `purchase_price`. ARV is the shared `value_add.arv`. | A switch to or from Flip or LTR keeps both. |
| D2 | New inputs live in a `wholesale` group: `repair_estimate`, `assignment_fee`, `marketing_cost`, `closing_costs` (all dollars). Criteria live in `wholesale_criteria`: `investor_target_pct`, `min_net_profit`. | Same storage pattern as Flip. Closing costs here are dollars, so they do not collide with the financing percent used by LTR and Flip. |
| D3 | The spread must cover the fee is a hard criterion: failing it gives `misses_criteria`. The target percent has no pass or fail of its own; it sets the end-buyer maximum. | The owner listed it as a deal requirement. |
| D4 | There is no `near` verdict for a complete Wholesale deal, because every criterion is known once inputs are complete. | Avoids an empty state. `incomplete`, `misses_criteria` and `meets_criteria` remain. |
| D5 | The end-buyer profit estimate is `ARV - (contract price + fee) - repairs`, before the buyer's own holding and selling costs, and is labeled that way. | The buyer's carrying costs are theirs to model (use a Flip evaluation). |
| D6 | Marketing and closing costs are required (unknown is not 0). An explicit 0 is allowed with a warning. | Net profit depends on both. |
| D7 | `ENGINE_VERSION` becomes `2026.12.9`. LTR and Flip results are unchanged. Snapshot `schema_version` stays 2. | Wholesale adds calculations. |
| D8 | Create returns 200 and the other API shapes follow the Flip spec (REQ-902, REQ-910, REQ-911). | Consistency. |

## Functional Requirements

### REQ-1001: Wholesale in the strategy registry

- Behavior: `STRATEGIES["wholesale"]` becomes enabled with `missing_fields` and
  `compute_results`. Creating an evaluation with `strategy: "wholesale"` succeeds. `str`
  stays disabled.
- Acceptance criteria:
  - Create with `wholesale` returns 200 with `strategy == "wholesale"`. Create with `str`
    still returns 422 `strategy_not_available`.
  - The enabled-strategy list the New analysis screen reads includes `wholesale`.
  - Every LTR and Flip test passes unmodified except lists of enabled strategies.

### REQ-1002: Wholesale inputs

- Behavior: `EvaluationInputs` gets two optional groups. Only sent values are stored.
  Explicit null removes a value. Unknown and explicit 0 stay distinct.
  - `wholesale`: `repair_estimate`, `assignment_fee`, `marketing_cost`, `closing_costs`
    (money, 0 or more).
  - `wholesale_criteria`: `investor_target_pct` (1 to 100), `min_net_profit` (money).
- The existing `property` group (address, purchase price) and `value_add.arv` are reused.
- Acceptance criteria:
  - Out-of-range values return 422 with the field named.
  - Inputs for the other strategies stay stored after a switch.
  - The OpenAPI schema and `frontend/src/api/schema.d.ts` carry the new groups.

### REQ-1003: Required fields for Wholesale

- Behavior: `missing_fields` lists, by API field name, each unknown required input:
  address, purchase price (the contract price), `arv`, `repair_estimate`,
  `assignment_fee`, `marketing_cost`, `closing_costs`. Square feet, state, year built,
  market phase, financing, rent and expenses are never required. A user-entered `0` is
  present. A non-positive purchase price or ARV counts as missing.
  `missing_fields_by_step` maps each field to `property` or `wholesale`.
- Acceptance criteria:
  - A table-driven test covers each field missing, as 0 and present.
  - LTR and Flip `missing_fields` are unchanged.

### REQ-1004: Wholesale results

- Behavior: `compute_results` returns, with `None` (shown as Unknown) for any value whose
  inputs are missing, the same envelope fields as Flip (`engine_version`, `complete`,
  `missing_fields`, `missing_fields_by_step`, `criteria` with `is_default` flags,
  `verdict`, `warnings`) plus `costs` and the figures defined in "Financial Constraints".
  Amounts round to cents with `round_to_cents` at the end only.
- Acceptance criteria:
  - The worked example produces exactly the stated figures.
  - Missing inputs give `None`, never 0, `inf` or `nan`.
  - The frontend computes none of these values (ADR-6).

### REQ-1005: Verdict and criteria

- Behavior: `incomplete` when a required input is missing. Otherwise `misses_criteria`
  when `net_wholesale_profit < min_net_profit` (including negative), or when the spread is
  less than the assignment fee. Otherwise `meets_criteria`. Comparisons use cents-rounded
  values. Defaults: `investor_target_pct` 70 and `min_net_profit` 10000, each flagged
  `is_default` until the user sets a value and shown as "Default (assumption)" with its
  requirement ID.
- Acceptance criteria:
  - Exactly at `min_net_profit`, and a spread exactly equal to the fee, each pass.
  - A negative net profit is `misses_criteria` with criteria unset.
  - An explicit 0 criterion is stored and is not the default.

### REQ-1006: Warnings

- Behavior: warnings do not block analysis. Pursue and Pass require them acknowledged.
  Codes: `WHOLESALE_REPAIRS_ZERO` (explicit 0 repair estimate) and
  `WHOLESALE_COSTS_ZERO` (explicit 0 marketing or closing costs). The code list in
  `decisions.py` gains both.
- Acceptance criteria: each code appears for an explicit 0 and not for unknown or a
  positive value. Pursue without acknowledging returns `WARNINGS_NOT_ACKNOWLEDGED`.

### REQ-1007: Wholesale steps and routes

- Behavior: the Wholesale step list is `property`, `wholesale`, `analysis`, `decision`,
  with labels Property, "Wholesale plan", Analysis, Decision, all on
  `/app/deals/:id/:step`. `STEPS` and `stepsFor("wholesale")` gain the step key
  `wholesale`. A deep link to a step the strategy lacks (for example `financing` or
  `income`) redirects with `replace` to `property`. `/app/deals/<id>/wholesale` on an LTR
  or Flip deal redirects to its first step. Step navigation, crumbs and titles use the
  strategy's labels.
- Acceptance criteria: walking the steps reaches Decision with no LTR or Flip-only step;
  each redirect case lands as stated with history replaced; LTR and Flip flows unchanged.

### REQ-1008: Wholesale plan screen

- Behavior: the `wholesale` step shows ARV, repair estimate, assignment fee, marketing
  cost, closing costs and a criteria panel (`investor_target_pct`, `min_net_profit`) with
  labeled defaults. Fields follow the existing form patterns (labels, errors, unknown
  shown empty, save and conflict behavior). ARV writes to the shared `value_add.arv`.
- Acceptance criteria: component tests cover default labels, a server error on the right
  field, ARV round-trip shared with Flip, and keyboard operation; accessibility checks
  pass.

- Note (fix wave): on a Wholesale deal the Property step labels the purchase price "Contract price" and hides
  rent-ready repairs (stored data untouched). A net wholesale profit below 0 is `misses_criteria` with the reason
  "Net wholesale profit is negative.", whatever `min_net_profit` is.

### REQ-1009: Wholesale analysis and decision

- Behavior: Analysis shows five KPI tiles (Assignment fee, End-buyer MAO, Spread vs
  contract, Net wholesale profit, End-buyer profit estimate), the verdict chip with
  reasons, the cost breakdown and warnings. Each tile has a formula popover. No
  financing, projection, refinance or Profit First blocks. Decision uses the existing
  component with the Wholesale readiness list. Unknown reads "Unknown" with the missing
  list.
- Acceptance criteria: with every input present the tiles show the server's figures; with
  one missing the dependent tiles read "Unknown"; Pursue is blocked when fields are
  missing. The `noMoney` test stays green.

### REQ-1010: Snapshots and history

- Behavior: a Wholesale snapshot records `strategy: "wholesale"`, the Wholesale inputs,
  criteria, results and the strategy's own `missing_fields`. The snapshot view renders
  the Wholesale figures. Decision-gap counts read the stored list as today.
- Acceptance criteria: a Wholesale payload carries the block and strategy; LTR and Flip
  payloads are unchanged; after switching away the snapshot still opens with its figures
  and is marked outdated.

### REQ-1011: Change strategy and pipeline

- Behavior: Change strategy lists LTR, Flip and Wholesale. Switching keeps all inputs and
  navigates, with `replace`, to the new strategy's first step. The Deals pipeline row
  shows the strategy label. Compare still excludes non-LTR rows with its stated message.
- Acceptance criteria: LTR to Wholesale and back keeps every stored input; the header
  chip updates; Compare behavior is unchanged.

## Non-Functional Requirements

### NFR-1001: No new dependencies and no route moves

- Behavior: no new package and no route other than the redirects in REQ-1007.
- Acceptance criteria: `package.json`, `package-lock.json` and backend requirements are
  unchanged.

### NFR-1002: Non-regression

- Behavior: LTR and Flip inputs, results, snapshots, decisions and routes are unchanged.
- Acceptance criteria: existing suites pass with only additions; LTR and Flip results for
  the fixtures are byte-for-byte equal except `engine_version`.

### NFR-1003: Accessibility

- Behavior: new controls meet the earlier rules (labels, focus order, visible focus,
  errors tied to fields, focus to the page `h1` on step change).
- Acceptance criteria: the new step is added to the accessibility e2e spec. The owner runs
  e2e.

## Errors, Data, and State

- No database migration. Inputs live in the existing stores under their own keys.
- Switching strategy keeps every group. Archived evaluations stay read-only (409).

## Financial Constraints

- Units: dollars (cents on output), percentages as 0 to 100 values.
- Formulas (engine is the source of truth; `[Assumption]` until the owner confirms, per
  roadmap C12):
  - `end_buyer_max_price = ARV × investor_target_pct ÷ 100 − repair_estimate`
    (the 70% rule, the same as the Flip MAO)
  - `max_contract_price = end_buyer_max_price − assignment_fee`
  - `end_buyer_price = contract_price + assignment_fee`
  - `spread = end_buyer_max_price − contract_price`; the fee is achievable when
    `spread >= assignment_fee`
  - `net_wholesale_profit = assignment_fee − marketing_cost − closing_costs`
  - `end_buyer_profit_estimate = ARV − end_buyer_price − repair_estimate`
- Worked example (a test fixture): ARV 300,000; target 70%; repairs 40,000; contract price
  150,000; fee 12,000; marketing 500; closing costs 1,000. Then end-buyer max price
  170,000; max contract price 158,000; end-buyer price 162,000; spread 20,000 (covers the
  12,000 fee); net wholesale profit 10,500; end-buyer profit estimate 98,000. Against the
  defaults the net profit (10,500) is at least 10,000 and the spread covers the fee, so
  the verdict is `meets_criteria`.
- Defaults: `investor_target_pct` 70 and `min_net_profit` 10,000, labeled assumptions tied
  to REQ-1005.
- Estimate and disclaimer: results are estimates for decision support, not guaranteed
  returns or legal, tax or investment advice. Wholesaling rules vary by state; the app
  does not check them.

## Testing and Validation

- Backend (`cd backend && pytest tests/`): table-driven tests in `backend/tests/calc/` for
  each formula and the worked example, boundaries, required fields, warnings, API create
  and update, snapshot payload, switch and switch-back.
- Frontend (from `frontend/`: `type-check`, `lint`, `test:unit`, `build`): step list and
  redirects, the Wholesale plan step, Analysis view, Change strategy options.
- E2E: a Wholesale journey and the redirect cases. The agent cannot run e2e; the owner runs
  it with servers stopped. Root `pytest tests/` still passes.

## Risks and Open Questions

- The formulas are `[Assumption]`. The owner should check D3 (spread as a hard criterion)
  and D5 (the end-buyer estimate excludes the buyer's own costs).
- Confirm no test pins `2026.12.8` before the version bump (D7).
- State rules for wholesaling and double-close costs are out of scope and unmodeled.

**Confidence:** Medium. Scope matches the owner's answers and the Flip pattern. The
formulas and verdict shape are my proposals and need review.
