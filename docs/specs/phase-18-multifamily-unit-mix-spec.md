# Phase 18 Multifamily Unit Mix Specification

## Status

Draft, awaiting review. No code starts until the owner approves this spec and its plan. This is a
behavior change (a fifth strategy), so it needs this spec. It builds on the strategy foundation
(`phase-6-strategy-foundation-spec.md`) and follows the pattern of the STR spec
(`phase-11-str-strategy-spec.md`). It implements the "Multifamily unit mix" item of north-star
Amendment A1 (`product-north-star-spec.md`, section 2.1) and roadmap decision C19. Platform
sources read for ideas: `platform/goals-and-build-spec.md` (M25.1, Table B, `multifamily_service`),
`platform/ux-routes-flows-spec.md` (section 5.3 Strategy step, section 6 KPIs) and
`platform/mcp-connectors-spec.md` (`unit_mix` tool input).

## Problem and Goals

Today a property with several rentable units can only be analyzed as one rent and one vacancy
figure under Long-term rental (LTR) [Evidence: `strategies.py` registry holds `ltr`, `flip`,
`wholesale`, `str`; the LTR income step takes a single monthly rent]. A 2-unit to 20-unit
investor cannot enter rent by unit type, see vacancy per type, or read per-door metrics
(price per unit, NOI per unit) and the expense ratio that multifamily buyers use.

Goals:

- Add `multifamily` as a fifth enabled strategy with a unit-mix table (count, monthly rent and
  optional vacancy per unit type), other income, and an expense input (ratio or total).
- Compute, on the backend only (ADR-6): gross potential rent, vacancy loss, effective gross
  income, NOI, per-door metrics, gross rent multiplier (GRM), expense ratio, cap rate, DSCR,
  cash flow, cash-on-cash and break-even occupancy.
- Keep unknown and explicit 0 distinct, keep LTR, Flip, Wholesale and STR unchanged, and add no
  migration and no dependency.

## Scope

### In scope

- `multifamily` in `STRATEGIES` with `missing_fields`, `missing_by_step` and `compute_results`.
- A `multifamily` input group and a `multifamily_criteria` group on `EvaluationInputs`.
- A framework-free `multifamily_service.py` under `backend/app/services/calc/`.
- A "Unit mix" step (`multifamily`) on `/app/deals/:id/:step`, an Analysis variant, snapshot and
  decision support, and "Multifamily" in the strategy picker and Change strategy.
- The Property step, Financing step and Decision step are reused.

### Out of scope

- Per-unit leases, tenant data, rent rolls with named tenants, unit-level expenses, renovation
  by unit, and any property-management workflow (north-star exclusions; roadmap P1 to P6).
- Commercial multifamily underwriting beyond the same math: no CAM, no tenant reimbursement,
  no lease-up schedule.
- Scenarios, sensitivity, Quick mode and the MCP `unit_mix` tool input (separate specs; the
  field names here are chosen to be mappable, see D9).
- Rent-by-unit-type market comps, a bedroom or bath model, and a unit-count cap beyond D3.
- Refinance, projection and Profit First blocks for this strategy (as STR; they stay LTR-only).
- Any new package, route family, migration or provider call.

## Users and Scenarios

- **Small multifamily investor:** picks Multifamily, enters price and financing, then a table
  such as "2 x 1BR at 1,100" and "2 x 2BR at 1,400", other income (laundry), and an expense
  ratio, and reads NOI, price per unit and break-even occupancy.
- **Investor with an operating statement:** enters actual total monthly operating expenses
  instead of a ratio.
- **Investor comparing strategies:** switches a 2-unit deal from LTR to Multifamily; every LTR
  input stays stored and results are recomputed.
- **Screen reader and keyboard user:** edits the unit-mix table cell by cell with labeled
  inputs and adds or removes rows by keyboard.

## Assumptions and Decisions

Owner decisions already on record: multifamily is in scope as its own spec after Flip, Wholesale
and STR (roadmap C19); unit mix is an optional extension and property-level totals stay valid
(Amendment A1); the multifamily required set is "LTR, with the unit mix replacing monthly rent
and vacancy" (goals spec, M25.1). No new scoping answers exist for this item, so the calls
below are mine and the owner can overturn any of them.

| ID | Call | Reason |
| --- | --- | --- |
| D1 | Multifamily is a new strategy value `multifamily`, not a mode of LTR. `deals.strategy` is a plain string column, so no migration is needed. [Assumption] | `0002_deal_strategy` adds `strategy` as `String` with default `ltr` and no enum or check constraint; I read the migration, not the live schema. The plan confirms with the Alembic head and a round-trip test. |
| D2 | Inputs live in a `multifamily` group: `units` (list of rows), `other_monthly_income`, `vacancy_pct` (flat fallback), `expense_method` (`ratio` or `total`), `expense_ratio_pct`, `monthly_operating_expenses`. Criteria live in `multifamily_criteria`. Each row: `label` (optional text, up to 40 characters), `count` (integer 1 to 500), `monthly_rent` (0 or more), `vacancy_pct` (null or 0 to 100). | Same storage pattern as Flip, Wholesale and STR (`_saved_group`). Row fields mirror the MCP `unit_mix` shape. |
| D3 | A deal holds 1 to 25 unit-type rows. Total door count is the sum of `count`. | Bounds the table and the payload; 25 types covers any realistic mix. [Assumption] The limit is my choice, not an owner figure. |
| D4 | A row's `vacancy_pct` overrides the flat `vacancy_pct`. A row with null vacancy uses the flat value; if both are null, vacancy is unknown and so are the results that depend on it. No market-phase default is applied. | Unknown is not 0 (AGENTS.md). LTR's market-phase vacancy default is not reused because multifamily vacancy differs by type and the owner set no default. |
| D5 | Other income (laundry, parking) is a monthly total, is not reduced by vacancy, and is optional input that is required to be answered (an explicit 0 is valid). | Smallest model that matches the UX spec's "other income" line. [Assumption] Treating it as not vacancy-reduced is a simplification. |
| D6 | Expenses are one of two methods, never both: `ratio` (percent of effective gross income) or `total` (dollars per month). Property taxes, insurance and the like are inside that figure; the seven-line itemized expenses of the LTR step are not used. | Matches the UX spec ("expense-ratio helper") and the STR choice to keep the LTR Expenses step unused. The expense ratio shown in results is always computed. |
| D7 | Financing reuses the LTR Financing step and rules (cash or one mortgage, DSCR on NOI), as STR does. Closing costs go to total cash invested. | Consistency; no new financing math. |
| D8 | Criteria reuse the LTR defaults as labeled assumptions: `monthly_cash_flow_target` 300 and `dscr_target` 1.20, in `multifamily_criteria`, plus no per-door target. The verdict order is the STR order (REQ-1905). | The owner scoped no multifamily numbers. [Assumption] A flat $300 total for several doors may be low; the owner can set it, and the default is always labeled. |
| D9 | API names align with the MCP spec where they exist: `units` rows carry `label`, `count`, `monthly_rent`, `vacancy_pct` (the MCP spec writes `vacancy_percent`). Mapping is the MCP spec's job later. [Assumption] | Keeps a later MCP tool a thin mapping; naming is not an owner decision. |
| D10 | `ENGINE_VERSION` becomes the next value after the current `2026.12.10` at implementation time. LTR, Flip, Wholesale and STR results are unchanged. Snapshot `schema_version` stays 2. | New calculations, as in STR D7. |
| D11 | The Property step hides "Rent-ready repairs" for Multifamily, as for STR; price, address and state are required, and square feet, year built and market phase are not. [Assumption] | Mirrors STR D6. A multifamily rehab model is out of scope, so the field would have no use here. |
| D12 | Flat-rate period: 12 months per year, no day-count. | Rents are monthly; deterministic. |

## Functional Requirements

### REQ-1901: Multifamily in the strategy registry

- Behavior: `STRATEGIES["multifamily"]` is added enabled, with `missing_fields`,
  `missing_by_step` and `compute_results`, lazily importing the service as the other entries do.
  Creating an evaluation with `strategy: "multifamily"` succeeds.
- Acceptance criteria:
  - Create with `multifamily` returns 200 with `strategy == "multifamily"`.
  - The enabled list the New analysis screen reads includes it and its card is selectable.
  - `StrategyNotAvailable` still maps to 409 `strategy_not_available` for an unknown value.
  - Alembic head is unchanged and no file is added under `backend/alembic/versions/`.
  - Every LTR, Flip, Wholesale and STR test passes.

### REQ-1902: Multifamily inputs

- Behavior: `EvaluationInputs` gets two optional groups, `multifamily` and
  `multifamily_criteria`. Only sent values are stored; explicit null removes a value; unknown
  and explicit 0 stay distinct. `units` is replaced as a whole list when sent (D2, D3). Ranges:
  `count` integer 1 to 500, `monthly_rent` 0 or more, per-row and flat `vacancy_pct` 0 to 100,
  `expense_ratio_pct` 0 to 100, money fields 0 or more, `expense_method` one of `ratio` or
  `total`. The `property` and `financing` groups are reused unchanged.
- Acceptance criteria:
  - An out-of-range value, a non-integer count, more than 25 rows or an unknown
    `expense_method` returns 422 naming the field, including the row index.
  - Inputs for the other strategies stay stored after a switch, in both directions.
  - The OpenAPI schema and `frontend/src/api/schema.d.ts` carry the new groups.

### REQ-1903: Required fields for Multifamily

- Behavior: `missing_fields` lists, by API name: address, state, purchase price (positive),
  `purchase_mode`, `closing_costs_pct`, and when financed the loan amount, rate and term by
  the LTR Financing rules; `units` (when no row exists); for each row its `count` and
  `monthly_rent` (named as `units[i].monthly_rent`); a vacancy source for each row (the row
  value or the flat value, else `vacancy_pct`); `other_monthly_income`; `expense_method` and,
  by the method, `expense_ratio_pct` or `monthly_operating_expenses`. Square feet, year built,
  market phase, LTR rent, LTR vacancy and LTR expenses are never required. A user-entered 0
  is present. `missing_fields_by_step` maps to `property`, `financing` or `multifamily`.
- Acceptance criteria:
  - A table-driven test covers each field missing, as 0 and present, and the vacancy
    fallback cases (row set, flat only, neither).
  - Amendment A1 coverage check: a test asserts the complete-assessment input set above is the
    one the spec states, that each default is labeled with a requirement ID (D8, REQ-1905), and
    that a snapshot records the strategy (REQ-1910), per north-star A1 item 6.
  - LTR, Flip, Wholesale and STR `missing_fields` are unchanged.

### REQ-1904: Multifamily results

- Behavior: `compute_results` returns the Flip and STR envelope (`engine_version`, `complete`,
  `missing_fields`, `missing_fields_by_step`, `criteria` with `is_default`, `verdict`,
  `warnings`) plus: `unit_count`, `gross_potential_rent`, `vacancy_loss`,
  `other_income`, `effective_gross_income`, `operating_expenses`, `expense_ratio_pct`, `noi`,
  `annual_debt_service`, `annual_cash_flow`, `monthly_cash_flow`, `total_cash_needed`,
  `cash_on_cash_pct`, `cap_rate_pct`, `dscr`, `grm`, `price_per_unit`, `noi_per_unit`,
  `avg_rent_per_unit`, `break_even_occupancy_pct`, and a `by_unit_type` list (label, count,
  monthly rent, annual gross, vacancy percent used, vacancy loss, effective rent). Any value
  whose inputs are missing is `None`. Amounts round to cents with `round_to_cents` at the end
  only. Loan and debt service come from the existing financing service.
- Acceptance criteria:
  - The worked example in Financial Constraints produces exactly the stated figures.
  - A zero price, zero cash invested, zero gross rent, zero debt service or a missing input
    gives `None` for the dependent ratio, never 0, `inf` or `nan`. DSCR is `None` for cash.
  - Per-type rounding does not drift: totals are computed from unrounded values, then rounded.
  - The frontend computes none of these values (ADR-6); the `noMoney` test stays green.

### REQ-1905: Verdict and criteria

- Behavior: `incomplete` when a required input is missing. Otherwise `misses_criteria` when
  `monthly_cash_flow < 0`; `meets_criteria` when `monthly_cash_flow >= monthly_cash_flow_target`
  and (cash purchase, or `dscr >= dscr_target`); otherwise `near`. Comparisons use
  cents-rounded values (DSCR to two decimals). Defaults 300 and 1.20 are flagged `is_default`
  and shown as "Default (assumption)" with the requirement ID until the user sets a value.
- Acceptance criteria: exactly at each target passes; cash flow of exactly 0 is `near`; a
  negative cash flow is `misses_criteria` with criteria unset; an explicit 0 criterion is
  stored and is not the default.

### REQ-1906: Warnings

- Behavior: warnings never block analysis; Pursue and Pass require them acknowledged. Codes
  added to `decisions.py`: `MF_RENT_ZERO` (explicit 0 rent on any row), `MF_VACANCY_ZERO`
  (explicit 0 vacancy on any row or the flat value), `MF_EXPENSES_ZERO` (explicit 0 expense
  ratio or total), `MF_VACANCY_HIGH` (any used vacancy above 30 percent; [Assumption] the
  threshold is mine and informational only).
- Acceptance criteria: each code appears for its case and not for unknown or a normal value.
  Pursue without acknowledgment returns `WARNINGS_NOT_ACKNOWLEDGED`.

### REQ-1907: Steps and routes

- Behavior: the Multifamily step list is `property`, `financing`, `multifamily`, `analysis`,
  `decision`, labeled Property, Financing, "Unit mix", Analysis, Decision, on
  `/app/deals/:id/:step`. `ALL_STEPS`, the backend `STEPS` and `STEPS_BY_STRATEGY` gain the key
  `multifamily`. A deep link to a step the strategy lacks (`income`, `expenses`, `value_add`)
  redirects with `replace` to `property`; `/app/deals/<id>/multifamily` on another strategy
  redirects to that strategy's first step. No new route family.
- Acceptance criteria: walking the steps reaches Decision with no other strategy's step; each
  redirect lands as stated with history replaced; existing flows are unchanged.

### REQ-1908: Unit mix screen

- Behavior: the `multifamily` step uses `PageSection` and `FieldRow` and the Phase 10 tokens.
  Sections: Unit mix (a real table: label, count, rent per unit, vacancy percent with the
  flat value as placeholder; add row and remove row buttons; a footer showing door count read
  from server results, not summed in the browser), Other income and vacancy (other monthly
  income, flat vacancy), Operating expenses (method choice, then ratio or total), and a
  criteria panel with labeled defaults. Buttons and inputs meet `--target-min`.
- Acceptance criteria: component tests cover default labels, add and remove row, a server
  error on the right cell (`units[1].count`), the blank-vacancy fallback display, the method
  toggle, and keyboard operation; accessibility checks pass.

### REQ-1909: Analysis and decision

- Behavior: Analysis shows six tiles (Monthly cash flow, NOI, Cap rate, Cash-on-cash, DSCR,
  Break-even occupancy), a second row of per-door figures (Price per unit, NOI per unit, GRM,
  Expense ratio), the verdict chip with reasons, the by-type table, the income and expense
  breakdown and warnings. Each tile has a formula popover. No refinance, projection or Profit
  First blocks. Decision uses the existing component with a Multifamily readiness list.
  Unknown reads "Unknown" with the missing list; DSCR on cash reads "Not applicable".
- Acceptance criteria: with every input present the tiles show the server's figures; with one
  missing the dependent tiles read "Unknown"; Pursue is blocked when fields are missing.

### REQ-1910: Snapshots and history

- Behavior: a Multifamily snapshot records `strategy: "multifamily"`, the group, criteria,
  results and the strategy's own `missing_fields`. The snapshot view renders the figures and
  the by-type table. After switching strategy the snapshot still opens and is marked outdated.
- Acceptance criteria: a Multifamily payload carries the block and strategy; other payloads
  are unchanged; an older snapshot reads as before.

### REQ-1911: Change strategy, pipeline and Compare

- Behavior: Change strategy and the picker list Multifamily. Switching keeps all inputs and
  navigates with `replace` to the first step of the new strategy. The Deals pipeline row shows
  the strategy label. Compare keeps excluding non-LTR rows with its stated message.
- Acceptance criteria: LTR to Multifamily and back keeps every stored input, including `units`;
  the header chip updates; Compare behavior is unchanged.

## Non-Functional Requirements

### NFR-1901: No dependency, migration or route move

- Behavior: no new package, font, icon, migration, or route other than the REQ-1907 redirects.
- Acceptance criteria: `package.json`, `package-lock.json`, backend requirements and
  `backend/alembic/versions/` are unchanged.

### NFR-1902: Non-regression

- Behavior: LTR, Flip, Wholesale and STR inputs, results, snapshots, decisions and routes are
  unchanged.
- Acceptance criteria: existing suites pass with only additions and the version-pin edit (D10);
  fixture results are equal except `engine_version`.

### NFR-1903: Accessibility and design system

- Behavior: the unit-mix table has labeled cells, row-scoped add and remove names (for example
  "Remove unit type 2"), and keyboard-reachable inputs; it uses Phase 10 tokens and primitives
  and no new hard-coded pixels; new `.vue` files are not added to the token-use baseline; the
  table stays inside its container at 320px (Phase 13 REQ-1405).
- Acceptance criteria: the new step is added to the accessibility e2e spec; the owner runs e2e.

### NFR-1904: Input bounds and performance

- Behavior: payload validation caps rows (D3) and counts (REQ-1902); calculation is linear in
  rows.
- Acceptance criteria: a 25-row deal computes in a unit test with no timing assertion needed;
  a 26-row request returns 422.

## Errors, Data, and State

- No database migration (D1). Inputs live in the existing profile store under `multifamily` and
  `multifamily_criteria`, handled by `_saved_group` and the group list in `evaluation_service.py`.
- Errors use the existing ResponseEnvelope: 422 with the field path, 409
  `strategy_not_available`, 409 for archived evaluations (read-only).
- Switching strategy keeps every group; results are recomputed and old snapshots keep theirs.

## Financial Constraints

- Units: dollars (cents on output), percentages as 0 to 100, rents monthly, results annual
  unless named monthly.
- Formulas (engine is the source of truth; `[Assumption]` until the owner confirms, per
  roadmap C12). For row `t`: `count_t`, `rent_t`, `vac_t` (row value, else flat value).
  - `gross_potential_rent = 12 x sum(count_t x rent_t)`
  - `vacancy_loss = sum(12 x count_t x rent_t x vac_t / 100)`
  - `effective_gross_income = gross_potential_rent - vacancy_loss + 12 x other_monthly_income`
  - `operating_expenses = effective_gross_income x expense_ratio_pct / 100` (ratio) or
    `12 x monthly_operating_expenses` (total)
  - `expense_ratio_pct = operating_expenses / effective_gross_income x 100`
  - `noi = effective_gross_income - operating_expenses`
  - `cap_rate_pct = noi / purchase_price x 100`; `grm = purchase_price / gross_potential_rent`
  - `price_per_unit = purchase_price / unit_count`; `noi_per_unit = noi / unit_count`;
    `avg_rent_per_unit = 12-month-free average = sum(count_t x rent_t) / unit_count`
  - `annual_cash_flow = noi - annual_debt_service`; `monthly_cash_flow = annual_cash_flow / 12`
  - `total_cash_needed = down_payment + closing_costs` (cash purchase: price + closing costs)
  - `cash_on_cash_pct = annual_cash_flow / total_cash_needed x 100`; `dscr = noi / annual_debt_service`
  - `break_even_occupancy_pct = (operating_expenses + annual_debt_service) / (gross_potential_rent + 12 x other_monthly_income) x 100`
- Worked example (the plan fixes it as the test): price 500,000 cash-free of loan terms
  shown here as all-cash for simplicity; closing costs 2 percent (10,000); rows: 2 x 1,100 and
  2 x 1,400, flat vacancy 5 percent; other income 200 per month; expense ratio 40 percent.
  - `gross_potential_rent = 12 x (2,200 + 2,800) = 60,000`; `vacancy_loss = 3,000`;
    `effective_gross_income = 60,000 - 3,000 + 2,400 = 59,400`
  - `operating_expenses = 23,760`; `noi = 35,640`; `cap_rate_pct = 7.13`; `grm = 8.33`
  - `price_per_unit = 125,000`; `noi_per_unit = 8,910`; `avg_rent_per_unit = 1,250`
  - `total_cash_needed = 510,000`; `cash_on_cash_pct = 6.99`; `dscr = None` (cash);
    `break_even_occupancy_pct = 23,760 / 62,400 x 100 = 38.08`
- Defaults and benchmarks: only D8 (labeled). No default vacancy, ratio or rent.
- Estimate and disclaimer: results are estimates for decision support, not guaranteed returns
  or legal, tax or investment advice; the existing disclaimer is shown unchanged.

## Testing and Validation

- Backend: `cd backend && pytest tests/` with new calc tests in `backend/tests/calc/` (formulas,
  zero and negative denominators, percent boundaries, vacancy fallback, missing inputs, unknown
  versus 0) and API tests (create, 422 paths, switch round trip, snapshot, warnings, 409).
- Frontend (from `frontend/`): `type-check`, `lint`, `test:unit`, `build`; component tests per
  REQ-1908. Root `pytest tests/` for the SDD gate.
- E2E: written, run by the owner only. Agents do not run Playwright.
- Report exact commands and results; claim nothing unrun.

## Risks and Open Questions

- D1: the no-migration claim is unverified against the live schema; the plan checks it first and
  stops if a constraint exists.
- Shared files (`strategies.py`, `domain.py`, `steps.ts`, `stepFields.ts`, `evaluation_service.py`,
  the schema) are also edited by other strategy specs; the plan must rebase on whichever merges
  first and re-run the non-regression suites.
- Vacancy and expense-ratio conventions (D4 to D6) vary by lender and market; wrong defaults
  could mislead, which is why none are applied silently.
- Open: should `other_monthly_income` be vacancy-reduced (D5)? Should the $300 total target be
  per-door (D8)? Does the owner want a 25-row cap (D3)?
- Open: a plan for 5+ units financed by commercial loans (balloon, amortization over 25 years)
  is not covered; the LTR financing rules apply as is.
- Amendment A1 item 6 requires the input set, defaults, verdict mapping and snapshot behavior to
  be defined; REQ-1903, D8, REQ-1905 and REQ-1910 do so, and the coverage test enforces it.
