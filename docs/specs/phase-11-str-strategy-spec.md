# Phase 11 Short-Term Rental Strategy Specification

## Status

Implemented, pending acceptance (e2e not run). Approved by the owner on 2026-12-27. It is spec 4 of 4 under roadmap Task 4
(`docs/plans/2026-12-25-platform-roadmap.md`, scoping answers of 2026-12-27). It builds on
the strategy foundation (`phase-6-strategy-foundation-spec.md`), the workspace shell
(`phase-7-workspace-shell-spec.md`), the Flip and Wholesale specs (`phase-8-...`,
`phase-9-...`) and the UI polish spec (`phase-10-ui-polish-spec.md`), whose patterns it
follows. No code starts until the owner approves this spec and its plan.

## Problem and Goals

A host buys a property to rent by the night. Revenue depends on the average daily rate
(ADR), occupancy and stay length, and costs depend on turnovers, platform and management
fees and taxes. Long-term rental (LTR) rent and vacancy do not describe that. The Short-term
rental card on New analysis reads "Coming soon" today.

Goals:

- Enable `str` in the strategy registry with its own required fields, results, warnings,
  criteria and verdict.
- Reuse the Financing step and its inputs, snapshots, decisions, history, Change strategy
  and the Phase 10 design system.
- Keep every screen inside the Phase 7 route tree, with no new top-level route.
- Keep every LTR, Flip and Wholesale result, route and test unchanged.

## Scope

### In scope

- Registry entry `str`: enabled, with `missing_fields` and `compute_results`.
- An `str` input group (revenue and cost inputs, optional 12-month table) and an
  `str_criteria` group, stored per evaluation.
- STR results: annual revenue, operating expenses, net operating income (NOI), average
  monthly cash flow, total cash needed, cash-on-cash return (CoC), cap rate, debt service
  coverage ratio (DSCR), break-even occupancy, verdict and warnings.
- A STR step list and one new step, `str` ("STR plan"), on `/app/deals/:id/:step`. The
  existing Financing step is part of the list.
- STR results in Analysis and in saved snapshots, and STR in Change strategy.

### Out of scope

- Booking-platform integrations, dynamic pricing, mid-term rentals, guest-paid cleaning
  fees, lodging-tax pass-through accounting, permits and licensing rules, multi-unit
  properties, and revenue projections beyond one year.
- Comparing STR deals on the Compare page (it stays LTR-only).
- Any new route, any new dependency (roadmap C7), any change to LTR, Flip or Wholesale
  formulas.

## Users and Scenarios

- **Host pricing a purchase:** picks Short-term rental, enters price and financing, ADR,
  occupancy, stay length, fees and monthly costs, and the furnishing cost. Analysis shows
  revenue, NOI, cash flow, CoC, cap rate, DSCR and the occupancy needed to break even.
- **Host in a seasonal market:** opens the 12-month table and sets occupancy and ADR for the
  months that differ. Months left blank use the flat values.
- **Investor switching an LTR to STR:** uses Change strategy. Property and financing carry
  over; rent and expense inputs stay stored and unused.

## Assumptions and Decisions

Owner decisions (2026-12-27): flat occupancy and ADR with an optional 12-month override
table; reuse the LTR Financing step (cash or one mortgage, DSCR on NOI); STR cost lines on
the STR step, with the LTR Expenses step unused; furnishing and setup cost is added to
total cash invested and does not reduce NOI.

My calls in this spec (the owner can overturn any of them):

| ID | Call | Reason |
| --- | --- | --- |
| D1 | Inputs live in an `str` group (all money fields 0 or more): `adr`, `occupancy_pct`, `avg_stay_nights`, `cleaning_cost_per_turn`, `platform_fee_pct`, `management_pct`, `str_tax_pct`, `monthly_supplies`, `monthly_utilities`, `monthly_insurance`, `monthly_property_taxes`, `monthly_hoa`, `monthly_software`, `monthly_other_fixed`, `furnishing_cost`, plus `occupancy_by_month` and `adr_by_month` (12 nullable entries each). Criteria live in `str_criteria`. | Same storage pattern as Flip and Wholesale. |
| D2 | Cleaning cost per turn is the host's net cost. Any fee the guest pays is out of scope; the host enters the net figure. | Keeps one input and avoids a revenue line that may be a pass-through. |
| D3 | The STR tax percent is deducted as a percent of gross revenue. It is labeled as an assumption because lodging taxes are often collected from guests and remitted. | Smallest model that makes the cost visible. |
| D4 | Nights booked use a 365-night year for the flat rate. The 12-month table uses fixed non-leap month lengths (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31). | Deterministic, testable. |
| D5 | Criteria reuse the LTR defaults as labeled assumptions: `monthly_cash_flow_target` 300 and `dscr_target` 1.20, in the `str_criteria` group. The verdict follows the platform order (see REQ-1205). | The owner scoped no STR numbers; matching LTR keeps behavior familiar. |
| D6 | The Property step hides "Rent-ready repairs" for STR (the furnishing cost is the setup input). Price, address and state are required; square feet, year built and market phase are not. | Same reasoning as the Wholesale Property step. |
| D7 | `ENGINE_VERSION` becomes `2026.12.10`. LTR, Flip and Wholesale results are unchanged. Snapshot `schema_version` stays 2. | STR adds calculations. |
| D8 | Create returns 200; API shapes follow the Flip spec (REQ-902, REQ-910, REQ-911). | Consistency. |
| D9 | `avg_stay_nights` is 0.5 to 365; stays over a year are not meaningful. | Upper bound added in implementation. |

## Functional Requirements

### REQ-1201: STR in the strategy registry

- Behavior: `STRATEGIES["str"]` becomes enabled with `missing_fields` and `compute_results`.
  Creating an evaluation with `strategy: "str"` succeeds. No strategy remains disabled.
- Acceptance criteria:
  - Create with `str` returns 200 with `strategy == "str"`.
  - The enabled-strategy list the New analysis screen reads includes `str`, and every
    strategy card is selectable.
  - Tests that used `str` as the example of a disabled strategy now register a test-only
    disabled entry through the existing monkeypatch approach.
  - Every LTR, Flip and Wholesale test passes.

### REQ-1202: STR inputs

- Behavior: `EvaluationInputs` gets two optional groups, `str` and `str_criteria`. Only sent
  values are stored. Explicit null removes a value. Unknown and explicit 0 stay distinct.
  `occupancy_pct`, `platform_fee_pct`, `management_pct` and `str_tax_pct` are 0 to 100.
  `avg_stay_nights` is 0.5 to 365 (D9). Each month entry in `occupancy_by_month` is null or 0 to
  100; each entry in `adr_by_month` is null or 0 or more. Both lists have exactly 12 entries.
- The existing `property` group and the `financing` group are reused unchanged.
- Acceptance criteria:
  - Out-of-range values and a list of the wrong length return 422 with the field named.
  - Inputs for the other strategies stay stored after a switch.
  - The OpenAPI schema and `frontend/src/api/schema.d.ts` carry the new groups.

### REQ-1203: Required fields for STR

- Behavior: `missing_fields` lists, by API field name, each unknown required input: address,
  state, purchase price (positive), `purchase_mode`, `closing_costs_pct`, and when financed
  the loan amount (from LTV or down payment), interest rate and term, by the same rules as
  the LTR Financing step; and `avg_stay_nights`, `cleaning_cost_per_turn`,
  `platform_fee_pct`, `management_pct`, `str_tax_pct`, `monthly_supplies`,
  `monthly_utilities`, `monthly_insurance`, `monthly_property_taxes`, `monthly_hoa`,
  `monthly_software`, `monthly_other_fixed` and `furnishing_cost`. Revenue is known when
  `adr` and `occupancy_pct` are both entered, or when every one of the 12 months has both a
  value or falls back to a known flat value. When neither holds, `adr` and `occupancy_pct`
  are listed. Square feet, year built, market phase, rent, vacancy and LTR expenses are
  never required. A user-entered 0 is present.
  `missing_fields_by_step` maps each field to `property`, `financing` or `str`.
- Acceptance criteria:
  - A table-driven test covers each field missing, as 0 and present, and the monthly
    fallback cases (flat known, all months known, one month blank with no flat value).
  - LTR, Flip and Wholesale `missing_fields` are unchanged.

### REQ-1204: STR results

- Behavior: `compute_results` returns the same envelope as Flip (`engine_version`,
  `complete`, `missing_fields`, `missing_fields_by_step`, `criteria` with `is_default`,
  `verdict`, `warnings`) plus `revenue`, `costs` (platform fees, management, STR tax,
  cleaning, supplies, utilities, each fixed line, operating expenses total), `noi`,
  `annual_debt_service`, `annual_cash_flow`, `monthly_cash_flow`, `total_cash_needed`,
  `cash_on_cash_pct`, `cap_rate_pct`, `dscr`, `break_even_occupancy_pct`, `nights_booked`
  and `turnovers`. Any value whose inputs are missing is `None`. Amounts round to cents with
  `round_to_cents` at the end only. Debt service and loan values come from the existing
  financing service, as for LTR.
- Acceptance criteria:
  - The worked example produces exactly the stated figures.
  - Zero cash invested, a missing input, zero contribution per night and zero debt service
    give `None` for the dependent ratio, never 0, `inf` or `nan`. DSCR is `None` for a cash
    purchase.
  - The frontend computes none of these values (ADR-6).

### REQ-1205: Verdict and criteria

- Behavior: `incomplete` when a required input is missing. Otherwise `misses_criteria`
  when `monthly_cash_flow < 0`. Otherwise `meets_criteria` when `monthly_cash_flow >=
  monthly_cash_flow_target` and (the purchase is cash, or `dscr >= dscr_target`). Otherwise
  `near`. Comparisons use cents-rounded values (DSCR to two decimals). Defaults 300 and
  1.20 are flagged `is_default` until the user sets a value, and shown as "Default
  (assumption)" with the requirement ID.
- Acceptance criteria:
  - Exactly at each target passes; cash flow of exactly 0 is `near`, not `misses_criteria`;
    a negative cash flow is `misses_criteria` with criteria unset.
  - An explicit 0 criterion is stored and is not the default.

### REQ-1206: Warnings

- Behavior: warnings do not block analysis. Pursue and Pass require them acknowledged. Codes:
  `STR_REVENUE_ZERO` (explicit 0 ADR or occupancy, flat or in a month) and `STR_COSTS_ZERO`
  (explicit 0 for platform fee, management, cleaning cost, supplies or utilities). The code
  list in `decisions.py` gains both.
- Acceptance criteria: each code appears for an explicit 0 and not for unknown or a positive
  value. Pursue without acknowledging returns `WARNINGS_NOT_ACKNOWLEDGED`.

### REQ-1207: STR steps and routes

- Behavior: the STR step list is `property`, `financing`, `str`, `analysis`, `decision`, with
  labels Property, Financing, "STR plan", Analysis, Decision, all on `/app/deals/:id/:step`.
  `STEPS` and `stepsFor("str")` gain the step key `str`. A deep link to a step the strategy
  lacks (for example `income`, `expenses` or `value_add`) redirects with `replace` to
  `property`. `/app/deals/<id>/str` on another strategy redirects to that strategy's first
  step. Step navigation, crumbs and titles use the strategy's labels.
- Acceptance criteria: walking the steps reaches Decision with no other strategy's step; each
  redirect case lands as stated with history replaced; existing flows are unchanged.

### REQ-1208: STR plan screen

- Behavior: the `str` step uses `PageSection` and `FieldRow`. Sections: Revenue (ADR,
  occupancy, average stay, an expandable 12-month table for occupancy and ADR), Costs per
  stay and per revenue (cleaning per turn, platform fee, management, STR tax), Monthly
  operating costs (supplies, utilities, insurance, taxes, HOA, software, other), Setup
  (furnishing cost) and a criteria panel with labeled defaults. A month left blank shows the
  flat value as placeholder text. Fields follow the existing form patterns.
- Acceptance criteria: component tests cover default labels, a server error on the right
  field including a month cell, the blank-month fallback display, and keyboard operation;
  accessibility checks pass.

### REQ-1209: STR analysis and decision

- Behavior: Analysis shows six tiles (Monthly cash flow, Annual revenue, Occupancy
  break-even, Cash-on-cash, Cap rate, DSCR), the verdict chip with reasons, the cost
  breakdown and warnings, using the Phase 10 primitives and status tokens. Each tile has a
  formula popover. No refinance, projection or Profit First blocks. Decision uses the
  existing component with the STR readiness list. Unknown reads "Unknown" with the missing
  list; DSCR on a cash purchase reads "Not applicable".
- Acceptance criteria: with every input present the tiles show the server's figures; with
  one missing the dependent tiles read "Unknown"; Pursue is blocked when fields are
  missing. The `noMoney` test stays green.

### REQ-1210: Snapshots and history

- Behavior: an STR snapshot records `strategy: "str"`, the STR inputs, criteria, results and
  the strategy's own `missing_fields`. The snapshot view renders the STR figures.
  Decision-gap counts read the stored list as today.
- Acceptance criteria: an STR payload carries the block and strategy; other payloads are
  unchanged; after switching away the snapshot still opens with its figures and is marked
  outdated.

### REQ-1211: Change strategy, Property step and pipeline

- Behavior: Change strategy lists LTR, Flip, Wholesale and Short-term rental. Switching keeps
  all inputs and navigates, with `replace`, to the new strategy's first step. On an STR deal
  the Property step hides "Rent-ready repairs" (D6). The Deals pipeline row shows the
  strategy label. Compare still excludes non-LTR rows with its stated message.
- Acceptance criteria: LTR to STR and back keeps every stored input; the header chip updates;
  Compare behavior is unchanged.

## Non-Functional Requirements

### NFR-1201: No new dependencies and no route moves

- Behavior: no new package, font, image or icon file, and no route other than the redirects
  in REQ-1207.
- Acceptance criteria: `package.json`, `package-lock.json` and backend requirements are
  unchanged.

### NFR-1202: Non-regression

- Behavior: LTR, Flip and Wholesale inputs, results, snapshots, decisions and routes are
  unchanged.
- Acceptance criteria: existing suites pass with only additions and the version-pin and
  disabled-strategy test edits named in REQ-1201 and D7; results for the fixtures are
  byte-for-byte equal except `engine_version`.

### NFR-1203: Accessibility and design system

- Behavior: new screens meet the earlier rules and use the Phase 10 tokens and primitives;
  new `.vue` files are not added to the token-use baseline. The 12-month table is a real
  table with labeled cells and keyboard-reachable inputs.
- Acceptance criteria: the new step is added to the accessibility e2e spec. The owner runs
  e2e.

## Errors, Data, and State

- No database migration. Inputs live in the existing stores under their own keys.
- Switching strategy keeps every group. Archived evaluations stay read-only (409).

## Financial Constraints

- Units: dollars (cents on output), percentages as 0 to 100 values, nights as numbers.
- Formulas (engine is the source of truth; `[Assumption]` until the owner confirms, per
  roadmap C12). Let `occ_m` and `adr_m` be the month's value or the flat fallback, and
  `days_m` the month length (D4). With no monthly table, use one period of 365 nights.
  - `nights_booked = Σ days_m × occ_m ÷ 100` (flat: `365 × occupancy_pct ÷ 100`)
  - `revenue = Σ adr_m × days_m × occ_m ÷ 100` (flat: `adr × nights_booked`)
  - `turnovers = nights_booked ÷ avg_stay_nights`
  - `platform_fees = revenue × platform_fee_pct ÷ 100`; `management = revenue × management_pct ÷ 100`;
    `str_tax = revenue × str_tax_pct ÷ 100`
  - `cleaning = turnovers × cleaning_cost_per_turn`
  - `fixed_annual = 12 × (supplies + utilities + insurance + property_taxes + hoa + software + other_fixed)`
  - `operating_expenses = platform_fees + management + str_tax + cleaning + fixed_annual`
  - `noi = revenue − operating_expenses`
  - `annual_debt_service` from the existing financing service (0 for a cash purchase)
  - `annual_cash_flow = noi − annual_debt_service`; `monthly_cash_flow = annual_cash_flow ÷ 12`
  - `total_cash_needed = down payment (or price for cash) + closing costs + furnishing_cost`
  - `cash_on_cash_pct = annual_cash_flow ÷ total_cash_needed × 100`, `None` if the
    denominator is not positive
  - `cap_rate_pct = noi ÷ purchase_price × 100`; `dscr = noi ÷ annual_debt_service`, `None`
    for a cash purchase
  - Break-even occupancy: `avg_adr = revenue ÷ nights_booked`;
    `contribution_per_night = avg_adr × (1 − (platform_fee_pct + management_pct + str_tax_pct) ÷ 100) − cleaning_cost_per_turn ÷ avg_stay_nights`;
    `break_even_nights = (fixed_annual + annual_debt_service) ÷ contribution_per_night`;
    `break_even_occupancy_pct = break_even_nights ÷ 365 × 100`. `None` when
    `contribution_per_night <= 0` or `nights_booked` is 0.
- Worked example (a test fixture, cash purchase, flat rates): price 300,000; closing 3%
  (9,000); furnishing 25,000; ADR 200; occupancy 65%; average stay 3 nights; cleaning cost
  80 per turn; platform fee 3%; management 20%; STR tax 8%; supplies 150, utilities 300,
  insurance 200, property taxes 350, HOA 0, software 40, other fixed 0 (all per month).
  Then nights booked 237.25; revenue 47,450.00; turnovers 79.0833; platform fees 1,423.50;
  management 9,490.00; STR tax 3,796.00; cleaning 6,326.67; fixed annual 12,480.00;
  operating expenses 33,516.17; NOI 13,933.83; annual cash flow 13,933.83; monthly cash flow
  1,161.15; total cash needed 334,000.00; cash-on-cash 4.17%; cap rate 4.64%; DSCR `None`
  (cash); contribution per night 111.33 (200 × 0.69 − 80 ÷ 3); break-even nights 112.10;
  break-even occupancy 30.71%. Against the defaults the monthly cash flow (1,161.15) is at
  least 300 and the purchase is cash, so the verdict is `meets_criteria`.
- Defaults: `monthly_cash_flow_target` 300 and `dscr_target` 1.20, labeled assumptions tied to
  REQ-1205.
- Estimate and disclaimer: results are estimates for decision support, not guaranteed returns
  or legal, tax or investment advice. Short-term rental rules and taxes vary by city and
  state; the app does not check them.

## Testing and Validation

- Backend (`cd backend && pytest tests/`): table-driven tests in `backend/tests/calc/` for each
  formula and the worked example, the monthly table and fallback, boundaries, break-even edge
  cases, required fields, warnings, API create and update, snapshot payload, switch and
  switch-back through every strategy pair involving STR.
- Frontend (from `frontend/`: `type-check`, `lint`, `test:unit`, `build`): step list and
  redirects, the STR plan step including the 12-month table, Analysis view, Change strategy
  options, Property step copy.
- E2E: an STR journey and the redirect cases. The agent cannot run e2e; the owner runs it
  with servers stopped. Root `pytest tests/` still passes.

## Risks and Open Questions

- The formulas are `[Assumption]`. The owner should check D2 (net cleaning cost), D3 (STR tax
  as a percent of revenue), D4 (365-night year) and D5 (LTR default criteria).
- Confirm no test pins `2026.12.9` before the version bump (D7). The plan lists the files.
- The financed case relies on the existing financing service. The worked example is a cash
  purchase so its figures are exact; the financed tests use that service's own outputs.
- Seasonality is optional by decision. A market where occupancy varies widely will look
  better or worse than reality when only flat values are entered.

**Confidence:** Medium. Scope matches the owner's answers and the Flip and Wholesale
patterns. The formulas, field list and criteria defaults are my proposals and need review.
