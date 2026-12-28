# Phase 28 Scenarios and Financing Extras Specification

## Status

Draft, awaiting review. It follows the owner's held-item scoping answers of 2026-12-27 in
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

- A scenario store (one table, Alembic revision 0003) and CRUD routes under a deal.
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
| D2 | Overridable inputs in v1: `purchase_price`, `monthly_rent`, `interest_rate_pct`, `vacancy_pct` (the Phase 16 `INPUTS`) plus `ltv_pct`, `pmi_rate_pct`, `points_pct`, `heloc_amount`, `heloc_rate_pct`, `capex_reserve_pct`. Other inputs are not overridable. | Reuses `_read`, `_write` and `_flexed` validation. [Assumption] The list covers the owner's "what if" cases; more can be added later without a migration (overrides are JSON). |
| D3 | A scenario compare calls `sensitivity_service._flex_run`-style deep copy plus the registry `compute_results`. No formula is added to the scenario or sensitivity modules. | "Build on Phase 16, do not duplicate". |
| D4 | The Sensitivity tab gains a "Save as scenario" action only for one-way cells with a non-null value, creating a scenario with that single override. | Answers the Phase 16 open question with the smallest change. [Assumption] Two-way cells are not saved in v1. |
| D5 | Limit: 10 scenarios per deal, 8 overrides each, name 1 to 60 characters, unique per deal (case-insensitive). | Bounds the compare cost; [Assumption] 10 is enough for a single-user tool. |
| D6 | PMI applies only to a financed purchase with `ltv_pct` above 80. Monthly PMI = `loan_amount * pmi_rate_pct / 100 / 12`. It is added to the monthly obligation and to `annual_debt_service_incl_extras`, not to the lender's principal and interest. PMI drops off with no schedule logic in v1 (flat, first-year view). | [Assumption] Conventional 80% LTV rule; auto-drop at 78% needs a schedule and is deferred. |
| D7 | Loan points: `points_cost = loan_amount * points_pct / 100`, paid at closing and added to `total_cash_required`. They do not change the rate; the owner enters the bought-down rate separately. | Rate-for-points pricing is lender data the app does not have. |
| D8 | HELOC: a second lien drawn at purchase, `heloc_amount` at `heloc_rate_pct`, interest-only. Monthly interest = `heloc_amount * heloc_rate_pct / 100 / 12`. The drawn amount reduces `down_payment` cash required (its proceeds fund the down payment). | [Assumption] Interest-only draw period; amortizing HELOC repayment is a later change. Combined LTV (`(loan + heloc) / price`) must be at most 100%. |
| D9 | CapEx reserve: `capex_reserve_pct` percent of effective gross income, taken as an operating expense line in NOI. It is separate from the existing `monthly_maintenance_reserve`. | [Assumption] Percent of EGI is the common rule of thumb; a dollar-per-month form is deferred. |
| D10 | Horizon: raise the `holding_period_years` validation cap from 10 to 30 in `proforma_service` and `dcf_service`; default stays unchanged. | Smallest change for "30-year option". [Assumption] Loop cost at 30 years is negligible; the plan measures it. |
| D11 | Unknown versus zero: every extra defaults to `None` (not set). `None` leaves the result identical to today. An explicit `0` is a real value (no PMI, no points). Null and 0 stay distinct in storage, API and UI. | ADR-8 and AGENTS.md. |
| D12 | New outputs need an `ENGINE_VERSION` bump: from `2026.12.11` to `2026.12.12` (a date-sequence bump, new outputs added). Results for profiles with no extras are numerically identical. | Bump rule: new outputs or changed formulas bump; this adds outputs. |
| D13 | `SNAPSHOT_SCHEMA_VERSION` stays 2. New outputs sit as additive keys inside the existing `results` and `inputs` objects, which validation treats as free-form objects. Old snapshots stay readable; old snapshots lack the keys and show "Not available". | Justification: `_validate_snapshot_payload` checks shape, not keys. [Assumption] The snapshot compare view tolerates missing keys; the plan verifies it. If it does not, the plan raises a version bump and stops for owner review. |
| D14 | The frontend computes no money (ADR-6): compare columns show backend values and a backend-supplied `delta` against the base. | ADR-6. |

## Functional Requirements

### REQ-2901: Financing extras in the engine

- Behavior: five optional inputs (D6 to D9) on the LTR profile and new outputs in `compute_results`: `pmi_monthly`,
  `points_cost`, `heloc_monthly_interest`, `capex_reserve_monthly`, `combined_ltv_pct`. Existing outputs include the extras
  when set: NOI deducts the CapEx reserve; monthly cash flow deducts PMI and HELOC interest; DSCR denominator is first-lien
  debt service plus PMI plus HELOC interest [Assumption: lenders count the second lien; the owner can overturn]; total cash
  required adds points and subtracts the HELOC draw. All amounts are rounded to cents once, at the end.
- Acceptance criteria:
  - With every extra `None`, a profile's outputs equal the pre-change outputs (golden test on at least three existing fixtures).
  - Worked example 1 (PMI) and 2 (points, HELOC, CapEx) below match to the cent.
  - PMI with `ltv_pct <= 80` or a cash purchase returns `pmi_monthly` 0.00 with state `not_applicable`; with `pmi_rate_pct` `None` it returns `None` (unknown).
  - `loan_amount <= 0` or a zero `purchase_price` returns `None` for `combined_ltv_pct`, never a division error.
  - `heloc_amount > 0` with a `None` `heloc_rate_pct` marks `heloc_rate_pct` missing and the outputs incomplete, not zero interest.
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
  - An unknown input name, a value that fails validation, a duplicate name, an 11th scenario or a 9th override returns 422 (409 for the duplicate name, `scenario_name_taken`).
  - Another owner's deal or scenario returns the sibling 404. A non-LTR deal returns 409 `scenarios_not_supported`.
  - Delete is a hard delete of the scenario only; the deal, snapshots, decisions and activity feed are unchanged.
  - Deleting a deal removes its scenarios (cascade) [Assumption: matches deal deletion; the plan checks whether deals are soft-deleted, `DealStatus.deleted`, and then keeps scenarios].

### REQ-2904: Compare

- Behavior: `POST /api/v1/evaluations/{id}/scenarios/compare` with `{scenario_ids: [...]}` (empty means all, at most 5 columns
  plus base) returns `base` and one column per scenario with metrics `monthly_cash_flow`, `dscr`, `cap_rate`, `cash_on_cash`,
  `total_cash_required`, `pmi_monthly`, `points_cost`, `heloc_monthly_interest`, a `delta` per metric against base, the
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

- Behavior: no package is added. One Alembic revision (0003) with a working downgrade.
- Acceptance criteria: `package.json`, lock files and `backend/pyproject`/requirements are unchanged; `alembic heads` shows one head.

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
   9%: `heloc_monthly_interest = 20000 * 9 / 100 / 12 = 150.00`; `combined_ltv_pct = (187500 + 20000) / 250000 * 100 = 83.00`. CapEx
   5% with rent 2,000, vacancy 5%: EGI per month = 1,900.00, `capex_reserve_monthly = 95.00`.
3. **Cash flow with extras.** First-lien P&I at 7.5%, 30 years on 187,500 is about 1,311.04 per month (existing formula). With
   the HELOC and CapEx above, monthly cash flow falls by 150.00 (HELOC) and 95.00 (CapEx, via NOI) versus the base.
4. **Unknown versus zero.** `pmi_rate_pct` `None`: PMI output `None`, the compare table shows "Unknown". `pmi_rate_pct` 0: output 0.00.
5. **Zero denominator.** Loan 0 (cash purchase): `pmi_monthly` 0.00 not applicable, `combined_ltv_pct` `None`, DSCR `None`.

## Errors, Data, and State

- Envelope errors: 404 `not_found`, 409 `scenarios_not_supported`, `evaluation_incomplete`, `scenario_name_taken`, 422 request shape.
- Profile data: the five extras are new optional fields in the existing `deal_data` JSON (`DealProfile`); no migration needed
  for them. Defaults are `None`; missing keys in old rows read as `None` [Assumption: `domain.py` dataclass defaults cover old rows; the plan verifies].
- **Migration 0003 `scenarios`** (guardrails: tested only on a throwaway SQLite database; merged alone; agents never run it
  on the owner's database). Table `deal_scenarios`:

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | String | primary key, uuid4 string (matches `deals.id`) |
| `deal_id` | String | not null, foreign key `deals.id`, `ON DELETE CASCADE` [Assumption: SQLite foreign keys must be enabled; the plan checks] |
| `user_id` | String | not null, foreign key `users.id` (owner check parity with `deals`) |
| `name` | String(60) | not null |
| `overrides` | JSON | not null, default `{}` |
| `created_at` | DateTime | not null, server default now (UTC) |
| `updated_at` | DateTime | not null, server default now (UTC) |

  - Unique index `ux_deal_scenarios_deal_name` on (`deal_id`, `lower(name)`) [Assumption: SQLite supports the expression index; else store a `name_key` column].
  - Index `ix_deal_scenarios_deal_id` on `deal_id`; index `ix_deal_scenarios_user_id` on `user_id`.
  - `revision = '0003'`, `down_revision = '0002'`. Downgrade drops the three indexes then the table. Use `batch_alter_table` patterns of 0002 where altering; this is a create only.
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
  cascade or soft-delete behavior, migration upgrade and downgrade on a throwaway SQLite file, single `alembic heads`.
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
- Shared files touched by implementation: `backend/app/services/evaluation_service.py` (`ENGINE_VERSION`), `domain.py`,
  `verdict_service.py`, `proforma_service.py`, `dcf_service.py`, `sensitivity_service.py`, `frontend/src/evaluationTabs.ts`,
  `backend/alembic/versions/0003_deal_scenarios.py`.
