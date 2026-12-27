# Phase 8 Flip Strategy Specification

## Status

Implemented, pending acceptance (e2e not run). Approved by the owner on 2026-12-27 (decisions D1 to D8 stand as
written). It is spec 2 of 4 under roadmap Task 4
(`docs/plans/2026-12-25-platform-roadmap.md`) and builds on the strategy foundation
(`phase-6-strategy-foundation-spec.md`, REQ-701 to REQ-707) and the workspace shell
(`phase-7-workspace-shell-spec.md`, REQ-801 to REQ-809). Wholesale and short-term
rental (STR) follow in their own specs. No code starts until the owner approves this
spec and its plan.

## Problem and Goals

An investor who buys, renovates and sells a property cannot analyze it today. Every
evaluation is a long-term rental (LTR), and the Flip card on New analysis reads
"Coming soon". This spec turns Flip on as the second strategy: the investor enters
the purchase, rehab, hold and sale assumptions, sees the net profit, return on
investment (ROI) and maximum allowable offer (MAO), and records Pursue, Pass or
Investigate further in the same decision loop.

Goals:

- Enable `flip` in the strategy registry with its own required fields, results,
  warnings, criteria and verdict.
- Reuse what exists: the property and financing steps, the value-add rehab model
  (`rehab_service`, `value_add_service`), snapshots, decisions and history.
- Place every Flip screen inside the Phase 7 route tree. No new top-level route.
- Keep every LTR result, route and test unchanged.

## Scope

### In scope

- Registry entry `flip`: enabled, with `missing_fields` and `compute_results`.
- A `flip` input group (hold, holding costs, selling costs, hard-money terms) and a
  `flip_criteria` group, both stored per evaluation.
- Flip results: cost breakdown, net profit, ROI, annualized ROI, MAO, total cash
  needed, verdict, warnings.
- A Flip step list and one new step, `flip` ("Flip plan"), on
  `/app/deals/:id/:step`.
- Flip results in the Analysis step and in saved snapshots.
- A "Change strategy" control on an evaluation (the control the foundation spec
  deferred).
- The Deals pipeline shows each row's strategy. Compare excludes Flip rows with a
  stated reason.

### Out of scope

- Wholesale, STR, multifamily unit mix, scenarios, sensitivity, Quick mode, comps
  and ARV tools, draws, a hard-money loan that also funds rehab, a conventional
  amortizing loan, sale-price scenarios, tax on flip profit, a flip projection or
  discounted cash flow, and refinance or Profit First blocks for Flip.
- Comparing Flip with LTR, or Flip with Flip, on the Compare page.
- Any new route other than the step `flip`, any new dependency (roadmap C7), and any
  change to LTR formulas.
- Market-data providers for ARV. ARV is a user input.

## Users and Scenarios

- **Investor pricing a flip:** on New analysis, picks Flip, enters address and
  property facts, rehab level, ARV, financing (cash or hard money) and the hold and
  selling assumptions. Analysis shows net profit, ROI, annualized ROI, MAO and cash
  needed, and a verdict against the criteria.
- **Investor deciding:** with all required inputs present and warnings
  acknowledged, records Pursue or Pass. Investigate further is always allowed and
  stores the missing list.
- **Investor who changes their mind:** opens an LTR deal, chooses Change strategy,
  picks Flip, and keeps all inputs. Rent and expense inputs stay stored and unused.
- **Investor with a saved Flip snapshot:** opens History, and the snapshot shows the
  Flip figures it recorded, even after the deal switches back to LTR.

## Assumptions and Decisions

Owner decisions (2026-12-26 and 2026-12-27):

- Financing is cash or one hard-money loan (loan amount or loan-to-value (LTV),
  rate, points, interest-only during the hold). No conventional loan.
- Rehab reuses the value-add model: rehab level or rate per square foot, contingency
  percent, and ARV.
- Holding costs are one monthly total.
- Criteria default to the 70% rule, a $25,000 minimum net profit and a 15% minimum
  ROI. They are labeled assumptions and editable per evaluation.
- Switching strategy keeps all inputs. Criteria are per strategy.

My calls in this spec (the owner can overturn any of them):

| ID | Call | Reason |
| --- | --- | --- |
| D1 | Hard-money terms live in the new `flip` group (`loan_mode`, `loan_ltv_pct`, `loan_amount`, `loan_rate_pct`, `points_pct`), not in the shared financing group. | A hard-money rate must not overwrite the LTR mortgage rate when the strategy switches. `purchase_mode` and `closing_costs_pct` stay shared. |
| D2 | The loan covers the purchase price only; a loan amount above the purchase price is rejected with 422 (`loan_amount`) once both are known. Rehab, closing and holding costs are paid in cash. | Smallest first version. Rehab draws are out of scope. |
| D3 | Interest is `loan × rate ÷ 12 × hold months`, paid monthly (interest-only). Points are `loan × points %`, paid at closing. The principal is repaid from sale proceeds. | Matches "interest-only during the hold". |
| D4 | Annualized ROI is `ROI × 12 ÷ hold months` (simple, not compounded). It is labeled "simple annualized". | Simple is what flip underwriting sheets show. Compounding can come later. |
| D5 | `ENGINE_VERSION` becomes `2026.12.8`. LTR results are byte-for-byte unchanged. | Flip adds calculations. Snapshot `schema_version` stays 2. |
| D6 | A Flip evaluation does not require year built or market phase. It requires square feet. | Rehab is rate per square foot. Rent-based market phase does not apply. |
| D7 | MAO is informational and an optional criterion, not a hard stop. | Same rule as the platform spec: optional criteria downgrade to `near`, never to `misses_criteria`. |
| D8 | The step `flip` is added to the backend `STEPS` tuple and used only by strategies that list it. | The LTR step list stays the same seven steps. |

## Functional Requirements

### REQ-901: Flip in the strategy registry

- Behavior: `STRATEGIES["flip"]` becomes `enabled=True` with `missing_fields` and
  `compute_results` for Flip. `strategies.get("flip")` returns it. Creating an
  evaluation with `strategy: "flip"` succeeds. `wholesale` and `str` stay disabled.
- Acceptance criteria:
  - Create with `flip` returns 200, as for LTR, and the response has `strategy == "flip"`. Create
    with `wholesale` still returns 422 `strategy_not_available`.
  - The enabled-strategy list the New analysis screen reads includes `flip`.
  - Every LTR test passes unmodified.

### REQ-902: Flip inputs

- Behavior: `EvaluationInputs` gets two optional groups. Only sent values are stored.
  Explicit null removes a value. Unknown and explicit `0` stay distinct.
  - `flip`: `hold_months` (integer 1 to 60), `monthly_holding_costs` (money),
    `selling_costs_pct` (0 to 100), `loan_mode` (`"LTV %"` or `"Loan amount $"`),
    `loan_ltv_pct` (1 to 100), `loan_amount` (money), `loan_rate_pct` (0 to 100),
    `points_pct` (0 to 100).
  - `flip_criteria`: `mao_pct` (1 to 100), `min_net_profit` (money), `min_roi_pct`
    (percent, may be negative).
- Existing groups are reused unchanged for Flip: `property` (address, state, square
  feet, purchase price), `financing` (`purchase_mode`, `closing_costs_pct`) and
  `value_add` (`rehab_level`, `rehab_rate_per_sqft`, `contingency_pct`, `arv`).
- Acceptance criteria:
  - Out-of-range values return 422 with the field named, as for existing groups.
  - Inputs for the other strategy stay stored after a switch and are never deleted.
  - The OpenAPI schema and `frontend/src/api/schema.d.ts` carry the new groups.
  - `loan_*` fields are ignored when `purchase_mode == "cash"`.

### REQ-903: Required fields for Flip

- Behavior: `missing_fields` for a Flip evaluation lists, by API field name, every
  required input that is unknown: address, state, square feet, purchase price,
  `purchase_mode`, `closing_costs_pct`, rehab level or rate per square foot,
  `contingency_pct`, `arv`, `hold_months`, `monthly_holding_costs`,
  `selling_costs_pct`. When `purchase_mode == "financed"` it also lists the loan
  amount or LTV (per `loan_mode`), `loan_rate_pct` and `points_pct`. Rent, vacancy,
  expenses, year built and market phase are never required. A value of `0` that the
  user entered is present, not missing. A non-positive purchase price or ARV counts
  as missing, as for LTR.
- `missing_fields_by_step` maps each field to its step (`property`, `financing`,
  `value_add`, `flip`).
- Acceptance criteria:
  - A table-driven test covers each required field as missing, as `0`, and as present.
  - A cash Flip evaluation never lists loan fields.
  - An LTR evaluation's `missing_fields` are unchanged.

### REQ-904: Flip results

- Behavior: `compute_results` for Flip returns the strategy results block below, with
  `None` (shown as Unknown) for any value whose inputs are missing. No value is
  guessed. Amounts are rounded to cents with `round_to_cents` at the end only.
  - Formulas are in "Financial Constraints".
  - The block has `engine_version`, `complete`, `missing_fields`,
    `missing_fields_by_step`, `criteria` (each target with an `is_default` flag),
    `costs` (purchase, closing, rehab base, contingency, rehab total, holding,
    points, interest, financing total, selling, all-in), `net_profit`, `roi_pct`,
    `annualized_roi_pct`, `max_allowable_offer`, `total_cash_needed`, `hold_months`,
    `verdict` and `warnings`.
- Acceptance criteria:
  - The worked example in "Financial Constraints" produces exactly the stated
    figures.
  - Zero ARV, zero cash invested and a missing hold each yield `None`, never `0`,
    `inf` or `nan`.
  - A cash purchase has zero points and zero interest, not `None`.
  - The frontend never computes any of these values (ADR-6).

### REQ-905: Verdict and criteria

- Behavior: the Flip verdict follows the platform order. `incomplete` when any
  required input is missing. Otherwise `misses_criteria` when `net_profit < 0`, or
  when `net_profit < min_net_profit`. Otherwise `near` when the optional ROI or MAO
  criterion fails or cannot be evaluated (unknown), else `meets_criteria`. Each criterion returns `pass`, `fail` or
  `cannot_evaluate`. Defaults are `mao_pct` 70, `min_net_profit` 25000 and
  `min_roi_pct` 15, each flagged `is_default` until the user sets a value, and shown
  in the UI as "Default (assumption)" with its requirement ID.
- Acceptance criteria:
  - Boundary tests at exactly `min_net_profit`, exactly `min_roi_pct`, and a price
    exactly at MAO each pass.
  - A negative net profit is `misses_criteria` even when criteria are unset.
  - Setting a criterion to explicit `0` stores `0` and is not the default.

### REQ-906: Warnings

- Behavior: warnings do not block analysis. Pursue and Pass require every current
  warning to be acknowledged, as for LTR. Flip warning codes: `FLIP_REHAB_ZERO`,
  `FLIP_HOLDING_COSTS_ZERO`, `FLIP_SELLING_COSTS_ZERO`, each raised when the user
  entered an explicit `0` for that input. `FLIP_REHAB_ZERO` is raised for an explicit `0` rehab rate
  per square foot or an explicit `0` square feet; a rehab level of None does not raise it.
- Acceptance criteria: each code appears for explicit `0` and not for unknown or a
  positive value. Pursue without acknowledging returns the existing
  `WARNINGS_NOT_ACKNOWLEDGED` error.

### REQ-907: Flip steps and routes

- Behavior: the Flip step list is `property`, `financing`, `value_add`, `flip`,
  `analysis`, `decision`. Labels for Flip: Property, Financing ("Purchase and loan"),
  Value-add ("Rehab and ARV"), Flip ("Flip plan"), Analysis, Decision. All use the
  existing route `/app/deals/:id/:step`. `income` and `expenses` are not Flip steps.
  - `STEPS` (backend) and `Step` (frontend) gain `flip`. `stepsFor("flip")` returns
    the list above. `stepsFor("ltr")` is unchanged.
  - A deep link to a step the evaluation's strategy does not have (for example
    `/app/deals/<id>/income` on a Flip deal) redirects with `replace` to the first
    step of that strategy. `/app/deals/<id>/flip` on an LTR deal redirects to
    `property`. An unknown step still redirects to `property`.
  - The step navigation, the breadcrumb section label and the document title use the
    strategy's labels.
  - `value_add` is a required step for Flip (it holds rehab and ARV). It is not
    optional there.
- Acceptance criteria:
  - Walking the Flip steps in order reaches Decision with no LTR-only step.
  - Each redirect case above lands on the stated step with the history entry
    replaced.
  - The LTR flow is unchanged.

### REQ-908: Flip plan and financing screens

- Behavior:
  - The `flip` step shows hold months, monthly holding costs, selling cost percent,
    and, when financed, the loan fields (mode, LTV or amount, rate, points). It has a
    criteria panel for `mao_pct`, `min_net_profit` and `min_roi_pct` with the
    defaults labeled.
  - The Financing step for Flip shows only purchase mode and closing costs. It links
    to the Flip plan for loan terms. Mortgage fields (term, LTV, DSCR text) are
    hidden for Flip.
  - Value-add for Flip shows rehab level, rate, contingency and ARV, and hides
    refinance fields.
  - Fields follow the existing form patterns: labels, errors, source labels,
    unknown shown as empty, and the save and conflict behavior of the other steps.
- Acceptance criteria: component tests cover cash versus financed visibility, the
  default labels, a server error shown against the right field, and keyboard
  operation. Accessibility checks pass for the new step.

### REQ-909: Flip analysis and decision

- Behavior: for Flip, the Analysis step shows six KPI tiles (Net profit, ROI,
  Annualized ROI, Max allowable offer, Total cash needed, Hold months), the verdict
  chip with reasons, the cost breakdown table and the warnings. Refinance,
  depreciation, projection and Profit First blocks are not shown for Flip. Each tile
  has a formula popover (existing pattern). Decision uses the existing component with
  the Flip readiness list. Unknown values read "Unknown" with the missing list.
- Acceptance criteria:
  - With every input present the six tiles and the breakdown show the server's
    figures. With one missing, dependent tiles read "Unknown".
  - Pursue is blocked with the missing list when fields are missing, and allowed when
    complete and warnings acknowledged.
  - A test asserts that no money value is computed in `frontend/src` (the existing
    `noMoney` test stays green).

### REQ-910: Snapshots and history for Flip

- Behavior: `build_snapshot_payload` for a Flip evaluation records `strategy:
  "flip"`, the Flip inputs, criteria, the Flip results block and the strategy's
  `missing_fields`. The snapshot view renders the Flip figures from the payload. The
  decision-gap counts (`deal_repo`) keep reading the missing list stored with each
  snapshot, so Flip decisions count against Flip's own required set.
- Acceptance criteria:
  - A Flip snapshot payload carries the Flip block and `strategy == "flip"`.
  - An LTR snapshot payload is unchanged.
  - After the deal switches to LTR, the Flip snapshot still opens at
    `/app/deals/:id/history/analysis/:recordId` with its Flip figures and is marked
    outdated.

### REQ-911: Change strategy control

- Behavior: an evaluation page has a "Change strategy" action in the page header
  actions. It lists enabled strategies (LTR, Flip), states in one sentence that all
  inputs are kept and saved snapshots become outdated, and sends `PUT` with
  `strategy` and `expected_revision`. On success it navigates, with `replace`, to
  the first step of the new strategy's list. It is disabled on archived evaluations.
- Acceptance criteria:
  - Switching LTR to Flip and back preserves every stored input.
  - A stale revision shows the existing conflict message.
  - The control is keyboard operable and announces the result.
  - The header strategy chip updates.

### REQ-912: Pipeline and compare for Flip rows

- Behavior: the Deals pipeline row shows a strategy label. Compare disables
  selecting a non-LTR row and says "Compare supports long-term rentals only." A
  `/app/deals/compare?ids=` link that contains a Flip id returns the existing
  validation message for non-comparable ids, not a server error.
- Acceptance criteria: labels render for both strategies. A direct compare URL with
  a Flip id shows the message. LTR compare tests pass unmodified.

## Non-Functional Requirements

### NFR-901: No new dependencies and no route moves

- Behavior: no new Python or npm package, and no route other than the redirect
  behavior in REQ-907.
- Acceptance criteria: `package.json`, `package-lock.json` and backend requirements
  are unchanged.

### NFR-902: LTR non-regression

- Behavior: LTR inputs, results, snapshots, decisions and routes are unchanged.
- Acceptance criteria: the existing backend and frontend suites pass with only
  additions. LTR `missing_fields` and `results` for the test fixtures are
  byte-for-byte equal to before.

### NFR-903: Accessibility

- Behavior: new controls meet the Phase 6 and Phase 7 rules: labels, focus order,
  visible focus, errors tied to fields, and focus moved to the page `h1` on step
  change.
- Acceptance criteria: the new step and the Change strategy dialog are added to the
  existing accessibility e2e specs. The owner runs e2e.

## Errors, Data, and State

- No database migration. Flip inputs live in the existing `deal_data` and
  `other_details` stores under their own keys. Existing rows are unaffected.
- A Flip evaluation that is switched to LTR keeps its Flip inputs; the LTR missing
  fields then apply. The same holds in reverse.
- The `flip` step key is rejected (422 or redirect) for non-Flip evaluations only
  where the step is validated today; stored data is untouched.
- Archived evaluations stay read-only (409), including Change strategy.

## Financial Constraints

- Units: dollars (cents on output), percentages as 0 to 100 values, months as
  integers. Periods: holding and interest accrue per month over `hold_months`.
- Formulas (engine is the source of truth; `[Assumption]` until re-verified by tests
  and the owner, per roadmap C12):
  - `closing = purchase × closing_costs_pct ÷ 100`
  - `rehab_base = sq_ft × rate_per_sqft` (the rate comes from `rehab_rate_per_sqft`,
    or from the `rehab_level` preset when no rate is set, as in value-add)
  - `contingency = rehab_base × contingency_pct ÷ 100`, `rehab_total = rehab_base + contingency`
  - `holding = monthly_holding_costs × hold_months`
  - `loan = purchase × loan_ltv_pct ÷ 100` (LTV mode) or `loan_amount`; `0` for cash
  - `points = loan × points_pct ÷ 100`, `interest = loan × loan_rate_pct ÷ 100 ÷ 12 × hold_months`,
    `financing = points + interest`
  - `selling = ARV × selling_costs_pct ÷ 100`
  - `all_in = purchase + closing + rehab_total + holding + financing`
  - `net_profit = ARV − selling − all_in`
  - `total_cash_needed = all_in − loan`
  - `roi_pct = net_profit ÷ total_cash_needed × 100`, `None` if `total_cash_needed <= 0`
  - `annualized_roi_pct = roi_pct × 12 ÷ hold_months`
  - `max_allowable_offer = ARV × mao_pct ÷ 100 − rehab_total`
- Worked example (a test fixture): purchase 200,000; closing 3%; 1,500 sq ft at
  $30/sq ft with 10% contingency; ARV 330,000; hold 6 months at $1,500 a month;
  selling 8%; hard money 80% LTV, 12% rate, 2 points. Then closing 6,000; rehab base
  45,000, contingency 4,500, rehab total 49,500; holding 9,000; loan 160,000, points
  3,200, interest 9,600, financing 12,800; selling 26,400; all-in 277,300; net profit
  26,300; total cash needed 117,300; ROI 22.42%; annualized ROI 44.84%; MAO 181,500
  (70% of 330,000 minus 49,500). Against the defaults, net profit (26,300) and ROI
  (22.42%) pass, but the purchase price (200,000) is above MAO, so the optional MAO
  criterion fails and the verdict is `near`.
- Defaults and benchmarks: `mao_pct` 70, `min_net_profit` 25,000, `min_roi_pct` 15.
  Each is a labeled assumption tied to REQ-905, never silent.
- Estimate and disclaimer: results are estimates for decision support, not
  guaranteed returns or investment, tax or legal advice. The Flip analysis shows the
  same disclaimer line as LTR.

## Testing and Validation

- Backend (`cd backend && pytest tests/`): table-driven calculation tests in
  `backend/tests/calc/` for each formula and the worked example, boundary tests for
  criteria, required-field tests for REQ-903, warnings, API create and update with
  `flip`, snapshot payload, switch and switch-back keeping inputs, strategy list.
- Frontend (from `frontend/`: `type-check`, `lint`, `test:unit`, `build`): step list
  and redirect tests, the Flip plan step, Analysis Flip view, Change strategy,
  pipeline label, compare exclusion.
- E2E: a Flip journey from New analysis to Pursue, and the redirect cases. The agent
  cannot run e2e (it writes to the owner's database); the owner runs it with servers
  stopped. Manual: open a Flip deep link in the dev server.
- Root `pytest tests/` still passes.

## Risks and Open Questions

- The formulas are `[Assumption]` taken from the platform spec and common underwriting
  practice. The owner should check the worked example, especially D4 (simple
  annualized ROI) and D2 (the loan covers the purchase only).
- `ENGINE_VERSION` bump (D5): confirm no test pins `2026.12.7` before changing it.
- The `schema.d.ts` client is generated; regenerate it with the repo's existing
  command and review the diff.
- `deal_repo` decision-gap counts read each snapshot's stored missing list. REQ-910
  makes Flip snapshots store the Flip list. Verify with a test that mixed LTR and Flip
  decisions count correctly.
- The stale `schema_version` 1 validators stay untouched.
- Open: should Flip rows show a headline number in the pipeline (net profit) in a
  later spec? This spec shows only the strategy label.

**Confidence:** Medium. The scope matches the owner's answers and the existing
registry. The formulas and the step and redirect design are my proposals and need
the owner's review.
