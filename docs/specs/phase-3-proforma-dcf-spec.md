# Phase 3: Proforma and DCF Specification

## Status

Approved

## Problem and Goals

Extend the existing 1–10 year proforma with discounted cash flow and IRR.
Preserve existing growth projections and make unavailable/ambiguous outputs explicit.

## Scope

### In scope

- 1–10 year rent, expense, NOI, debt service, and cash-flow-before-tax projections.
- Editable rent growth, expense growth, holding period, discount rate, and exit cap rate.
- Terminal sale value based on final-year NOI divided by exit cap rate.
- Estimated outstanding loan payoff using existing loan amount, rate, and term.
- NPV and IRR calculations.
- Unavailable and invalid state handling.

### Out of scope

- Refinance model implementation.
- Tax optimization implementation.
- Profit First allocation implementation.
- External market data or tax advice.
- Selling costs not entered by the investor.

## Users and Scenarios

An investor projects operating performance over a selected holding period,
discounts annual cash flows, estimates terminal sale proceeds, and inspects IRR
when the cash-flow series has a valid unique solution.

## Assumptions and Decisions

- Initial investment equals total initial cash required.
- Discount rate starts at 5%.
- Exit cap rate starts at 5%.
- Terminal sale value equals final-year NOI divided by the exit cap rate.
- Terminal proceeds subtract estimated outstanding loan principal.
- Cash purchases have zero outstanding principal and no debt service.
- No selling costs are assumed because no first-release input exists.
- Existing rental growth, expense growth, vacancy, and debt-service behavior is reused.

## Functional Requirements

### REQ-001: Projections

- Behavior: Generate annual GPR, vacancy loss, EGI, OpEx, NOI, debt service,
  and CFBT for each year from 1 through the holding period.
- Acceptance: Existing 3-year 3% rent / 2% expense example remains correct.
  1–10 years are supported. Negative or unknown growth/period inputs are rejected.

### REQ-002: Terminal sale

- Behavior: Final-year NOI divided by exit cap gives terminal sale value.
  Subtract estimated outstanding loan principal for the terminal proceeds.
- Acceptance: Unknown exit cap or unknown final NOI returns unavailable terminal
  sale and terminal proceeds. Exit cap must be positive and not exceed 100%.

### REQ-003: Discounted cash flow

- Behavior: Discount each annual CFBT and terminal proceeds by the discount rate.
- Acceptance: NPV is unavailable for unknown annual cash flows or invalid discount
  rate. Known inputs produce auditable annual present values and total NPV.

### REQ-004: IRR

- Behavior: Initial investment is a negative first-period cash flow. Annual CFBT
  and final-period terminal proceeds follow it.
- Acceptance: IRR is unavailable for missing/invalid inputs, no sign change,
  or ambiguous multiple roots. Known ordinary cash flows return a unique result.

### REQ-005: Result state

- Behavior: The UI distinguishes available, unavailable, and invalid values.
- Acceptance: Unknown initial cash, rent, OpEx, debt, or terminal assumptions
  never display fabricated 0%/0-dollar results.

## Non-Functional Requirements

### NFR-001: Compatibility

- Behavior: Preserve existing proforma formulas and callers.
- Acceptance: Existing proforma tests pass unchanged.

### NFR-002: Transparency

- Behavior: Show formula inputs, units, holding period, discount rate, exit
  cap, outstanding loan estimate, and unavailable reasons.
- Acceptance: Every projected dollar and return is auditable.

## Errors, Data, and State

Missing values remain unknown; explicit zero values remain explicit.
Invalid holding period, rates, cash flow, or loan inputs produce actionable
validation messages. No external data or network call is required.

## Financial Constraints

- Units: USD/year, percentage/year, years.
- Initial investment: total initial cash required.
- DCF discount rate: 5% default, editable.
- Exit cap rate: 5% default, editable.
- Loan payoff: amortized outstanding principal estimate based on existing loan
  amount, annual rate, term, and holding period.
- Outputs are estimates for decision support, not guarantees or investment advice.

## Testing and Validation

- Existing 3-year proforma growth example.
- 1-year and 10-year boundaries.
- Zero and unknown growth, vacancy, rent, OpEx, debt, initial cash, discount,
  exit cap, and loan term.
- Cash purchase terminal value and debt payoff.
- Financed purchase amortized payoff.
- Valid, unavailable, and ambiguous IRR.
- DCF present-value and NPV examples.
- Run `pytest tests/`.
- Run `cd backend && pytest tests/` only if persistence/API contracts change.

## Amendment A1 (2026-12-24): Vue and API delivery

The original specification and its calculation layer (`proforma_service.py`,
`dcf_service.py`) predate the Vue redesign and the FastAPI evaluation API. This
amendment delivers the same calculations through the API and the Vue Analysis
step. Formulas, defaults, and requirements REQ-001 to REQ-005 are unchanged.
Owner decisions on 2026-12-24: the projection lives in the Analysis step;
inputs are saved per evaluation; no selling costs are added.

### Decisions

| ID | Decision | Alternatives rejected |
| --- | --- | --- |
| D-A1-1 | A "Projection" section in the Analysis step, below the results. No new wizard step; completeness, step order, and the decision gate are unchanged. | New optional step; separate page |
| D-A1-2 | Five inputs are saved per evaluation under `inputs.projection`: `holding_period_years`, `rent_growth_pct`, `expense_growth_pct`, `discount_rate_pct`, `exit_cap_rate_pct`. They are stored in the existing evaluation JSON, so there is no migration. | Page-only controls |
| D-A1-2a | Defaults (5 years, 3% rent growth, 2% expense growth, 5% discount rate, 5% exit cap) are shown as suggestions. The projection is computed with them and labeled "default assumptions" until the user saves each value. Unsaved defaults are never reported as user-entered. | Hide the projection until all five are saved |
| D-A1-3 | No selling costs. The page states that none are included. | Optional selling-cost percentage |
| D-A1-4 | Results gain `results.projection`. Snapshots gain an additive `projection` key; `schema_version` stays 2. `ENGINE_VERSION` becomes `2026.12.5`. | Snapshot version bump |

### Requirements

- REQ-006 (inputs): `PATCH` accepts a `projection` group. Holding period is an
  integer 1 to 10; growth rates are 0 to 100 (negative growth is rejected, per REQ-001); discount rate
  is 0 to 100; exit cap rate is greater than 0 and at most 100. Explicit null
  removes a saved value and reverts it to the default suggestion.
- REQ-007 (results): `results.projection` carries `status`
  (`available`, `unavailable`, `invalid`), the assumptions used with a
  `source` of `saved` or `default` per value, the annual rows (GPR, vacancy loss,
  EGI, OpEx, NOI, debt service, CFBT, present value), and the DCF figures
  (terminal sale value, outstanding loan principal, terminal proceeds, NPV, IRR
  percent) plus `reasons` for every unavailable value. Unknown inputs are null,
  never 0. Cash purchases have no debt service and no loan payoff.
- REQ-008 (snapshot): a saved snapshot records the projection block and its
  saved inputs. Existing snapshots reopen unchanged.
- REQ-009 (Vue): the Analysis step shows the five inputs with their default
  suggestion and source, the annual table, and the NPV, IRR, terminal value, and
  loan payoff figures. Unavailable and invalid states show their reasons, never
  0 or 0%. Copy states that figures are estimates with no selling costs.
- REQ-010 (non-regression): existing proforma and DCF tests pass unchanged;
  verdict, criteria, benchmarks, and completeness do not change.

### Amendment A1 constraints

- No migration; Alembic head stays `0001_initial_schema`.
- Projection results never gate completeness or the decision.
- Estimates only: not guarantees or advice.

**Confidence:** High for formulas (already implemented and tested); Medium for
the Vue presentation. **Open questions:** none.
