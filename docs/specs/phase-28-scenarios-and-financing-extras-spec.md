# Phase 28 Scenarios and Financing Extras Specification

## Status

Approved by agent review under the owner's delegation of 2026-12-28 (the owner can overturn it); implemented, pending acceptance (e2e partly run).

Background: It follows the owner's held-item scoping answers of 2026-12-27 in
`docs/plans/2026-12-25-platform-roadmap.md` ("Held-item scoping answers"): Alembic migrations are allowed with guardrails
(this spec names tables, columns, constraints, indexes and the downgrade), and no new dependency is approved for this item.
It builds on the Phase 16 sensitivity grid (`phase-16-sensitivity-grid-spec.md`) and amends its C26 rule ("decisions stay on
the base case"): a scenario is never a decision and never a snapshot. No code starts until the owner approves this spec and its
plan. This is a behavior change (new calc inputs and outputs, a new table, new API routes, a new UI tab).

## Problem and Goals

Today an owner can flex one or two inputs in a read-only grid (Phase 16) but cannot keep a "what if" case, name it, reopen it
or compare several cases side by side. The loan model also covers only principal and interest: it has no mortgage insurance
(PMI), no loan points, no second-lien HELOC, no capital-expense (CapEx) reserve, and the multi-year proforma and DCF stop at 10
years [Evidence: `proforma_service.py` line 23 and `dcf_service.py` line 28 reject `holding_period_years` outside 1 to 10].

Goals:

- Save named scenarios per deal: a set of overridden inputs, compared side by side with the base case.
- Add financing extras to the engine as optional inputs: PMI, loan points, HELOC, CapEx reserve, and a 30-year horizon.
- Reuse the Phase 16 flex machinery (`sensitivity_service._flex_run`, `compute_results`) instead of a second engine path.
- Leave every existing result unchanged when no extra and no scenario is set.

## Scope

### In scope

- A scenario store (one table, one Alembic revision; id per D15) and CRUD routes under a deal.
- A compare route that runs the engine on the base profile and each selected scenario and returns side-by-side metrics.
- Five financing extras as optional profile inputs, with engine outputs, and a horizon cap raise from 10 to 30 years.
- A "Scenarios" tab (LTR only, like Sensitivity) and extras fields in the Financing step.
- `ENGINE_VERSION` bump, backend and frontend tests.

### Out of scope

- Saving a scenario as a decision, snapshot or analysis; decisions stay on the base case.
- Scenario edits to non-LTR strategies (Flip, Wholesale, STR, multifamily) [Assumption: LTR first, as Phase 16 did].
- Sharing, exporting or printing scenarios; a PDF section; Monte Carlo or probability ranges.
- Adjustable-rate loans, interest-only periods on the first lien, refinance of the HELOC, tax effects of points or PMI.
- Any new dependency, auth model, organization, payment or public API.

## Users and Scenarios

- **Solo investor, base deal done:** saves "Rate 6.5%" and "Rent +8%" scenarios and sees cash flow, DSCR and cap rate next to the
  base case.
- **Investor with 10% down:** enters a PMI rate and sees cash flow drop while LTV is above 80%.
- **Investor buying down the rate:** enters 1 point and sees the extra cash required and the rate flex side by side.
- **Long-hold planner:** sets a 30-year holding period and reads the proforma and DCF over 30 years.

## Assumptions and Decisions

| ID | Decision | Reason |
| --- | --- | --- |
| D1 | A scenario stores overrides only: `{input_name: value}` over the Phase 16 input set plus the five extras. The base profile is read at compare time, never copied. | Keeps one source of truth; the base case edit flows into every scenario. [Assumption] Owner accepts that editing the base changes scenario results. |
| D2 | Overridable inputs in v1: `purchase_price`, `monthly_rent`, `interest_rate_pct`, `vacancy_pct` (the Phase 16 `INPUTS`) plus `ltv_pct`, `pmi_rate_pct`, `points_pct`, `heloc_amount`, `heloc_rate_pct`, `capex_reserve_pct`. Other inputs are not overridable. Overrides are absolute values, not Phase 16 steps. Profile location and bounds are in the table after this one. | [Evidence] Phase 16 `_read`, `_write` and `_flexed` in `sensitivity_service.py` are hardcoded to the four `INPUTS` names and `_flexed` applies a step to a base, so they are not reused as is. The scenario code adds one allow-list table (name, profile path, bound) and reuses `_flex_run`'s deep-copy-then-`compute` pattern and the existing `_flexed` bound rules for the four Phase 16 names. The owner's "what if" list can grow later without a migration (overrides are JSON). |
| D2a | See the override table below the decisions table. | Names each read and write location and each bound. |
| D3 | A scenario compare calls `sensitivity_service._flex_run`-style deep copy plus the registry `compute_results`. No formula is added to the scenario or sensitivity modules. | "Build on Phase 16, do not duplicate". |
| D4 | The Sensitivity tab gains a "Save as scenario" action only for one-way cells with a non-null value, creating a scenario with that single override. | Answers the Phase 16 open question with the smallest change. [Assumption] Two-way cells are not saved in v1. |
| D5 | Limit: 10 scenarios per deal, 8 overrides each, name 1 to 60 characters, unique per deal (case-insensitive). Compare shows at most 5 scenario columns plus base (REQ-2904). | Bounds the compare cost; [Assumption] 10 is enough for a single-user tool. |
| D6 | PMI applies only to a financed purchase whose first-lien `ltv_pct` is above 80; the HELOC does not count toward the gate (first-lien LTV gates PMI, combined LTV is reported only). Monthly PMI = `loan_amount * pmi_rate_pct / 100 / 12`. It is added to the monthly obligation and to `annual_debt_service_incl_extras`, not to the lender's principal and interest. PMI drops off with no schedule logic in v1 (flat, first-year view). | [Assumption] Conventional 80% LTV rule; auto-drop at 78% needs a schedule and is deferred. |
| D7 | Loan points: `points_cost = loan_amount * points_pct / 100`, paid at closing and added to `total_cash_required`. They do not change the rate; the owner enters the bought-down rate separately. | Rate-for-points pricing is lender data the app does not have. |
| D8 | HELOC: a second lien drawn at purchase, `heloc_amount` at `heloc_rate_pct`, interest-only. Monthly interest = `heloc_amount * heloc_rate_pct / 100 / 12`. The drawn amount reduces `down_payment` cash required (its proceeds fund the down payment). | [Assumption] Interest-only draw period; amortizing HELOC repayment is a later change. Combined LTV (`(loan + heloc) / price`) must be at most 100%. |
| D9 | CapEx reserve: `capex_reserve_pct` percent of effective gross income, taken as an operating expense line in NOI. It is separate from the existing `monthly_maintenance_reserve`. | [Assumption] Percent of EGI is the common rule of thumb; a dollar-per-month form is deferred. |
| D10 | Horizon: raise the `holding_period_years` validation cap from 10 to 30 in `proforma_service` and `dcf_service`; default stays unchanged. | Smallest change for "30-year option". [Assumption] Loop cost at 30 years is negligible; the plan measures it. |
| D11 | Unknown versus zero: every extra defaults to `None` (not set). `None` leaves the result identical to today. An explicit `0` is a real value (no PMI, no points). Null and 0 stay distinct in storage, API and UI. | ADR-8 and AGENTS.md. |
| D12 | `ENGINE_VERSION` bumps to the next date-sequence value after the version on `main` at merge time (at the time of writing `main` has `2026.12.11` [Evidence: `evaluation_service.py`]; other pending specs also bump, so the builder rebases and re-picks). The trigger is new outputs in `compute_results` (REQ-2901 lists them). Results for profiles with no extras are numerically identical. | Bump rule: new outputs or changed formulas bump; this adds outputs. A hardcoded target would collide with sibling specs. |
| D13 | `SNAPSHOT_SCHEMA_VERSION` stays 2. New outputs sit as additive keys inside the existing `results` and `inputs` objects, which validation treats as free-form objects. Old snapshots stay readable; old snapshots lack the keys and show "Not available". | Justification: `_validate_snapshot_payload` checks shape, not keys. [Assumption] The snapshot compare view tolerates missing keys; the plan verifies it. If it does not, the plan raises a version bump and stops for owner review. |
| D15 | Migration id: the revision id is the next free id after the current Alembic head on `main` at merge time, and `down_revision` is that head. Branches p25, p26, p28 and p29 each add one migration, so none may hardcode `0003`. The builder rebases onto `main`, renumbers the revision and file name, and a test asserts `alembic heads` returns exactly one head after the rebase. Migrations merge one at a time. | Same rule as the p26 spec D9. Single head is a merge-time property, not a property of a branch tested alone. |
| D16 | Deal removal: deals are only soft-deleted (`DealStatus.deleted`, `deal_repo.soft_delete`; [Evidence] no hard-delete path for deals exists in `app/`), and the backend sets no `PRAGMA foreign_keys` [Evidence: `app/database.py` has none], so SQLite does not enforce foreign keys or `ON DELETE`. Scenarios are kept on soft delete and are unreachable because every scenario route first resolves the deal with the existing `status != deleted` filter. If a hard-delete path is ever added, the repository must delete that deal's scenarios explicitly in the same transaction. The migration declares the foreign keys without `ON DELETE CASCADE` (plain `foreign_key=` like existing models). | Matches existing models and avoids relying on an unenforced constraint. |
| D14 | The frontend computes no money (ADR-6): compare columns show backend values and a backend-supplied `delta` against the base. | ADR-6. |

### Override table (D2a)

Overrides are absolute values. Bounds are checked on create, edit and at compare time (the base may have changed).

| Override | Read and written at | Bound | Notes |
| --- | --- | --- | --- |
| `purchase_price` | `profile.acquisition_details.purchase_price` (whole dollars, rounded as in Phase 16 `_write`) | greater than 0 | |
| `monthly_rent` | `profile.verdict_inputs.monthly_rent` | 0 or more | |
| `interest_rate_pct` | `profile.capital_markets_details.interest_rate_pct` | 0 or more | `not_applicable` on a cash purchase |
| `vacancy_pct` | `profile.verdict_inputs.vacancy_pct` | 0 to 100 | |
| `ltv_pct` | `profile.acquisition_details.ltv_pct` (an `int` in `domain.py`; API type `LtvPct` is an int 1 to 100) | whole number 1 to 100 | A float or bool is rejected; `not_applicable` on a cash purchase |
| `pmi_rate_pct` | new optional field `profile.verdict_inputs.pmi_rate_pct` [Assumption: beside the other LTR rate inputs; the plan confirms the location] | 0 to 5 | |
| `points_pct` | new optional `profile.capital_markets_details.points_pct` | 0 to 5 | |
| `heloc_amount` | new optional `profile.capital_markets_details.heloc_amount` | 0 or more, and combined LTV at most 100 | |
| `heloc_rate_pct` | new optional `profile.capital_markets_details.heloc_rate_pct` | 0 to 25 | |
| `capex_reserve_pct` | new optional `profile.verdict_inputs.capex_reserve_pct` | 0 to 30 | |

Phase 16 flex path: [Evidence] `_read` and `_write` raise `KeyError` or fall into the vacancy branch for any name outside `INPUTS`, so it does not support other keys. REQ-2903 therefore adds a scenario resolver with this table; the Phase 16 grid code is not changed.

## Functional Requirements

### REQ-2901: Financing extras in the engine

- Behavior: five optional inputs (D6 to D9) on the LTR profile and new outputs in `compute_results`: the outputs in the table below.
  Existing outputs include the extras when set: NOI deducts the CapEx reserve; monthly cash flow deducts PMI and HELOC interest;
  DSCR denominator is `annual_debt_service_incl_extras` (first-lien debt service plus 12 times PMI plus 12 times HELOC
  interest) [Assumption: lenders count the second lien and PMI; the owner can overturn]; total cash required adds points and
  subtracts the HELOC draw. All amounts are rounded to cents once, at the end.
- Representation (one shape for every new output): each new output is a JSON number or `null`, and the results object gains
  one sibling `extras_state` object mapping each new output name to a string: `set`, `unknown` or `not_applicable`.
  `null` plus `unknown` means an input is missing; a number (0.00) plus `not_applicable` means the extra does not apply; a number
  plus `set` is a computed value. An explicit 0 input gives 0.00 plus `set`. `extras_missing_fields` is a list of profile
  field names (for example `["heloc_rate_pct"]`), empty when nothing is missing.

| New output | Type | Unit | Notes |
| --- | --- | --- | --- |
| `pmi_monthly` | number or null | dollars per month | `not_applicable` at first-lien `ltv_pct` 80 or below or cash purchase |
| `points_cost` | number or null | dollars, one time | |
| `heloc_monthly_interest` | number or null | dollars per month | `unknown` when `heloc_amount` is set above 0 and `heloc_rate_pct` is `None` |
| `capex_reserve_monthly` | number or null | dollars per month | |
| `combined_ltv_pct` | number or null | percent | null when loan or price is 0 or less |
| `annual_debt_service_incl_extras` | number or null | dollars per year | first-lien annual debt service plus 12 times PMI plus 12 times HELOC interest; null if any needed term is `unknown` |
| `extras_state` | object | string per output | `set`, `unknown` or `not_applicable` |
| `extras_missing_fields` | list of string | field names | |

  Changed existing outputs when extras are set (unchanged when all `None`): `noi` (and annual NOI), `monthly_cash_flow`,
  `annual_cash_flow`, `dscr`, `cash_on_cash`, `total_cash_required`, and `cap_rate` (via NOI). When any needed extra is
  `unknown`, the outputs that depend on it return `null` (not computed without it) and `extras_missing_fields` names the field,
  never a silent 0.
- Acceptance criteria:
  - With every extra `None`, a profile's outputs equal the pre-change outputs (golden test on at least three existing fixtures).
  - Worked examples 1 to 3 below match to the cent, including the DSCR and the total cash required of example 3.
  - PMI with `ltv_pct <= 80` or a cash purchase returns `pmi_monthly` 0.00 with state `not_applicable`; with `pmi_rate_pct` `None` and `ltv_pct` above 80 it returns `null` with state `unknown` and `pmi_rate_pct` in `extras_missing_fields`.
  - A HELOC cannot trigger PMI: first-lien `ltv_pct` 75 with a HELOC to 83% combined has no PMI (example 2).
  - `loan_amount <= 0` or a zero `purchase_price` returns `None` for `combined_ltv_pct`, never a division error.
  - `heloc_amount > 0` with a `None` `heloc_rate_pct` returns `heloc_monthly_interest` `null`, state `unknown`, `heloc_rate_pct` in `extras_missing_fields`, and `null` for the outputs that depend on it; not zero interest.
  - `combined_ltv_pct > 100` returns a validation error naming `heloc_amount`.
  - A DSCR whose denominator is 0 stays `None` (unchanged rule).

### REQ-2902: 30-year horizon

- Behavior: `holding_period_years` accepts 1 to 30 in the proforma and DCF services.
- Acceptance criteria: 30 returns 30 yearly rows and a DCF with a 30-year schedule; 31, 0, a bool and a float stay rejected;
  existing 1 to 10 results are unchanged; the API schema accepts 30 and the UI field offers it.

### REQ-2903: Scenario storage and routes

- Behavior: routes under a deal, with the owner check used by sibling routes, returning the `ResponseEnvelope`:
  `GET /api/v1/evaluations/{id}/scenarios`, `POST` (create), `PATCH /{scenario_id}` (rename or change overrides),
  `DELETE /{scenario_id}`. Creation and edit validate each override with the `_flexed`-style rules (D2) and D5 limits.
- Acceptance criteria:
  - Create returns 201 with the stored name and overrides; list returns them in creation order.
  - One status per case: a duplicate name (case-insensitive) returns 409 `scenario_name_taken`; an 11th scenario on a deal returns 422 `scenario_limit_reached`; a 9th override returns 422 `override_limit_reached`; an unknown input name returns 422 `unknown_override`; a value outside its bound returns 422 `invalid_override` naming the input; a bad name length or request shape returns 422 `invalid_request`.
  - Another owner's deal or scenario returns the sibling 404. A non-LTR deal returns 409 `scenarios_not_supported`.
  - Delete is a hard delete of the scenario only; the deal, snapshots, decisions and activity feed are unchanged.
  - Soft-deleting a deal (`DealStatus.deleted`) keeps its scenarios rows; scenario routes for that deal return the sibling 404 (D16). No cascade is relied on. A test inserts a scenario, soft-deletes the deal and asserts 404 on list, create and compare and that the row still exists.

### REQ-2904: Compare

- Behavior: `POST /api/v1/evaluations/{id}/scenarios/compare` with `{scenario_ids: [...]}`. Explicit ids: at most 5; more than 5 returns 422 `compare_limit_exceeded`. An unknown or foreign id returns the sibling 404. Empty or omitted means "the first 5 scenarios in creation order" and the response carries `truncated: true` and `total_scenarios` when the deal has 6 to 10 scenarios (false otherwise), so the UI says "Showing 5 of N; pick which to compare". The response has the base column plus the selected scenarios returns `base` and one column per scenario with metrics `monthly_cash_flow`, `dscr`, `cap_rate`, `cash_on_cash`,
  `total_cash_required`, `pmi_monthly`, `points_cost`, `heloc_monthly_interest`, `annual_debt_service_incl_extras`, `extras_state`, a `delta` per metric against base, the
  `pass_state` for cash flow and DSCR (Phase 16 mapping) and `engine_version`.
- Acceptance criteria:
  - The base column equals `compute_results` on the stored profile; a scenario with no overrides equals base with all deltas 0.
  - A scenario whose override is invalid on the current base (the base later changed) returns a null column with a reason (`invalid_input`, `missing_input`, `incomplete`), never 0.
  - An incomplete base returns 409 `evaluation_incomplete` with `missing_fields`.
  - A delta is `None` when either side is `None`.
  - After any call the evaluation row, snapshots, decisions and activity feed are unchanged.

### REQ-2905: Scenarios tab

- Behavior: a tab registered with `registerEvaluationTab` (key `scenarios`, route `deal-scenarios`, path
  `/app/deals/:id/scenarios`, `strategies: ['ltr']`) showing a side-by-side table (base plus scenarios), a create/edit form and
  delete with confirmation.
- Acceptance criteria:
  - The tab shows for LTR only; a direct visit on non-LTR shows the 409 message.
  - Null values show "Unknown" with the reason; an explicit 0 shows `$0` or `0%`. Each pass-state cell has a text marker, not color alone.
  - The table scrolls inside its own focusable, named wrapper at 320px; colors come from tokens with no new token-baseline entry.
  - The tab has no Save-as-decision or Snapshot action (component test).
  - Text on the tab: "Scenarios are estimates for decision support. Decisions stay on the base case."
  - Sensitivity tab "Save as scenario" (D4) creates a scenario and links to the Scenarios tab.

### REQ-2906: Financing extras in the UI

- Behavior: the Financing step shows optional fields for PMI rate, points, HELOC amount and rate, and CapEx reserve percent,
  each blank by default, with a "not set" state distinct from 0.
- Acceptance criteria: a blank field saves as `null`, a typed 0 saves as 0 (round trip tested); the results view shows the new
  outputs only when set; the frontend computes no money.

### NFR-2901: Single dependency-free change

- Behavior: no package is added. One Alembic revision (id per D15) with a working downgrade.
- Acceptance criteria: `package.json`, lock files and `backend/pyproject`/requirements are unchanged; `alembic heads` shows exactly one head after the rebase onto `main` at merge time (D15).

### NFR-2902: Non-regression and performance

- Acceptance criteria: existing backend and frontend suites pass with only new tests added; a compare with 5 scenarios finishes
  within 1 second locally [Assumption: budget; each run is one engine pass, so cost is about 6 engine runs; the plan measures
  and lowers the cap if exceeded].

## Formulas and Worked Examples

All examples are [Assumption] illustrations, not benchmarks. Amounts in dollars, rates in percent per year, periods per month
unless stated. Rounding to cents happens once at the end of each output.

1. **PMI.** Price 250,000, `ltv_pct` 90, loan 225,000, `pmi_rate_pct` 0.6. `pmi_monthly = 225000 * 0.6 / 100 / 12 = 112.50`.
   With `ltv_pct` 75 (loan 187,500) PMI is `not_applicable`, 0.00.
2. **Points, HELOC, CapEx.** Price 250,000, `ltv_pct` 75, loan 187,500; `points_pct` 1: `points_cost = 1,875.00`. HELOC 20,000 at
   9%: `heloc_monthly_interest = 20000 * 9 / 100 / 12 = 150.00`; `combined_ltv_pct = (187500 + 20000) / 250000 * 100 = 83.00`.
   PMI is `not_applicable` here: the gate is first-lien `ltv_pct` 75 (80 or below), and the 83.00 combined LTV does not trigger
   PMI. CapEx 5% with rent 2,000, vacancy 5%: EGI per month = 1,900.00, `capex_reserve_monthly = 95.00`. First-lien P&I at
   7.5%, 30 years on 187,500 is 1,311.03 (existing formula).
3. **Full result with all extras (cents-exact).** Inputs [Assumption: illustrative, no other expense lines]: price 250,000,
   `ltv_pct` 90 (loan 225,000), rate 7.5%, 30 years, rent 2,000, vacancy 5%, property tax 250.00, insurance 100.00 and
   maintenance reserve 100.00 per month, closing costs 3% of price (7,500.00), `pmi_rate_pct` 0.6, `points_pct` 1,
   `heloc_amount` 20,000 at 9%, `capex_reserve_pct` 5.
   - First-lien P&I = 1,573.23 per month (18,878.79 per year).
   - EGI = 2,000 * 0.95 = 1,900.00 per month; `capex_reserve_monthly` = 95.00; NOI = 1,900.00 - 250.00 - 100.00 - 100.00 - 95.00
     = 1,355.00 per month, 16,260.00 per year.
   - `pmi_monthly` = 225,000 * 0.6 / 100 / 12 = 112.50, applies because first-lien `ltv_pct` 90 is above 80.
   - `heloc_monthly_interest` = 150.00; `combined_ltv_pct` = (225,000 + 20,000) / 250,000 * 100 = 98.00 (at most 100, valid).
   - `annual_debt_service_incl_extras` = 18,878.79 + 12 * 112.50 + 12 * 150.00 = 22,028.79.
   - DSCR = 16,260.00 / 22,028.79 = 0.74 (0.7381 before rounding to 2 decimals).
   - `monthly_cash_flow` = 1,355.00 - 1,573.23 - 112.50 - 150.00 = -480.73 (annual -5,768.79); computed from unrounded P&I
     (1,573.2326) then rounded once.
   - `points_cost` = 225,000 * 1 / 100 = 2,250.00.
   - `total_cash_required` = down payment 25,000.00 + closing 7,500.00 + points 2,250.00 - HELOC draw 20,000.00 = 14,750.00
     (without extras: 32,500.00).
4. **Unknown versus zero.** `pmi_rate_pct` `None`: PMI output `None`, the compare table shows "Unknown". `pmi_rate_pct` 0: output 0.00.
5. **Zero denominator.** Loan 0 (cash purchase): `pmi_monthly` 0.00 not applicable, `combined_ltv_pct` `None`, DSCR `None`.

## Errors, Data, and State

- Envelope errors, one status each: 404 `not_found`; 409 `scenarios_not_supported`, `evaluation_incomplete`, `scenario_name_taken`;
  422 `scenario_limit_reached`, `override_limit_reached`, `unknown_override`, `invalid_override`, `compare_limit_exceeded`, `invalid_request`.
- Profile data: the five extras are new optional fields in the existing `deal_data` JSON (`DealProfile`); no migration needed
  for them. Defaults are `None`; missing keys in old rows read as `None` [Assumption: `domain.py` dataclass defaults cover old rows; the plan verifies].
- **Migration `deal_scenarios`** (id per D15) (guardrails: tested only on a throwaway SQLite database; merged one at a time with a single head per D15;
  agents never run it on the owner's database). Table `deal_scenarios`:

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | String | primary key, uuid4 string (matches `deals.id`) |
| `deal_id` | String | not null, foreign key `deals.id`, no `ON DELETE` action (D16: not enforced; the repository deletes explicitly if ever needed) |
| `user_id` | String | not null, foreign key `users.id` (owner check parity with `deals`) |
| `name` | String(60) | not null |
| `overrides` | JSON | not null, default `{}` |
| `created_at` | DateTime | not null, server default now (UTC) |
| `updated_at` | DateTime | not null, server default now (UTC) |

  - Unique index `ux_deal_scenarios_deal_name` on (`deal_id`, `lower(name)`) [Assumption: SQLite supports the expression index; else store a `name_key` column].
  - Index `ix_deal_scenarios_deal_id` on `deal_id`; index `ix_deal_scenarios_user_id` on `user_id`.
  - `revision` is the next free id after the head on `main` at merge time and `down_revision` is that head (D15); do not hardcode. Downgrade drops the three indexes then the table. Use `batch_alter_table` patterns of 0002 where altering; this is a create only.
  - The SQLModel class lives in `backend/app/models/db/` beside `deal.py`; the repository follows `deal_repo.py` patterns.
- State: a scenario has no lifecycle beyond create, edit, delete. Results are computed on read, never stored.

## Financial Constraints

- Formulas: section above; the existing P&I formula is unchanged. Extras add monthly terms; no existing benchmark or default changes.
- Units and periods: dollars; rates in percent per year; PMI, HELOC interest and CapEx reserve are monthly outputs; points are one-time.
- Defaults: extras `None`. Limits: `pmi_rate_pct` 0 to 5, `points_pct` 0 to 5, `heloc_rate_pct` 0 to 25, `capex_reserve_pct` 0 to 30
  [Assumption: sanity bounds, not benchmarks].
- Disclaimer: results are estimates for decision support, not guaranteed returns or financial, tax or lending advice.

## Security and Privacy

- Single local user; all routes use the existing auth and the owner check (`user_id` on every query). No new secret, network
  call or PII. Scenario names are free text: render as text, never HTML (XSS), cap length (D5), and bind all SQL parameters.
- Overrides JSON is validated against the D2 allow-list before storage; unknown keys never persist (no mass assignment).

## Testing and Validation

- Backend `tests/calc/`: golden no-extras equality; each worked example; PMI at LTV 80 and 81; zero and negative loan, price and
  rent; `None` versus 0 per extra; HELOC without rate; combined LTV over 100; horizon 1, 10, 30, 31, 0; delta with `None`;
  scenario with no overrides equals base; rounding at the end only.
- Backend API: CRUD, limits, duplicate name, other-owner 404, non-LTR 409, compare 200 and 409, unchanged-database check,
  soft-delete keeps scenario rows and routes return 404 (D16), a repository test that explicit scenario deletion for a deal works and leaves other deals' scenarios, 422 codes per case, compare 6 to 10 scenarios (explicit more than 5 is 422; empty is truncated with `truncated: true`), migration upgrade and downgrade on a throwaway SQLite file (downgrade drops indexes then table and leaves `deals` intact), and a test that `alembic heads` returns one head after rebase.
- Frontend: tab registration and strategy filter, table text and markers, Unknown versus 0, no decision action, extras blank
  versus 0 round trip, 320px wrapper.
- Commands: `cd backend && pytest tests/`, `pytest tests/`, from `frontend/` `type-check`, `lint`, `test:unit`, `build`. No e2e in the agent run.
  Migration tests use a temporary SQLite path only.

## Risks and Open Questions

| Risk or question | Mitigation or owner call |
| --- | --- |
| Editing the base silently changes scenario results (D1). | Show base values in the compare header; list stale overrides as null with a reason. |
| Extras change DSCR and cash flow meaning for existing users. | Extras default to unset; no change without input. |
| A snapshot compare view may not tolerate new keys (D13). | Plan verifies first; bump to schema 3 only with owner review. |
| Lender DSCR rules differ on HELOC and PMI (REQ-2901). | Labeled assumption; owner may overturn. |
| Open: auto-drop PMI at 78% LTV, amortizing HELOC, two-way "save as scenario", non-LTR scenarios. | Deferred to later specs. |

**Confidence:** Medium. The calc and storage fit the code read (`financing_service`, `sensitivity_service`, `verdict_service`,
`deal.py`, migration 0002); the formulas, bounds and lender conventions are assumptions awaiting owner review.

## Traceability and Shared Files

- Plan: `docs/plans/<date>-phase-28-scenarios-and-financing-extras.md` (written after approval; traces REQ-2901 to REQ-2906 and NFR-2901, NFR-2902).
- Index: the orchestrator adds the `docs/specs/README.md` row.
- Shared files touched by implementation: `backend/app/services/evaluation_service.py` (`ENGINE_VERSION`, date-sequence per D12), `domain.py`,
  `verdict_service.py`, `proforma_service.py`, `dcf_service.py`, `sensitivity_service.py`, `frontend/src/evaluationTabs.ts`,
  `backend/alembic/versions/<next-id>_deal_scenarios.py` (id per D15).
