# Phase 3: Profit First Specification

## Status

Approved

## Problem and Goals

Complete Profit First allocation planning with exact TAP validation,
operating-expense limits, and a clear twice-monthly sweep guide.

## Scope

### In scope

- Profit, owner pay, tax, and operating-expense TAPs.
- Exact 100% TAP validation.
- Annual allocation totals.
- Monthly and twice-monthly sweep amounts.
- True OpEx comparison against the modeled OpEx limit.
- Unknown and invalid result states.

### Out of scope

- Bank account integration.
- Automated transfers or external financial institutions.
- Tax filing or tax advice.
- External payroll or tax-rate calculations.

## Users and Scenarios

An investor assigns gross rental revenue to four allocation buckets and receives
an auditable deposit schedule. The system warns when real operating expenses
exceed the modeled Profit First OpEx limit.

## Assumptions and Decisions

- Four TAP categories must sum to exactly 100%.
- Annual gross revenue is the Year 1 gross rent plus other income.
- Annual Profit First allocation = annual gross revenue × category TAP.
- OpEx limit = annual gross revenue × OpEx TAP.
- Monthly sweep = annual allocation divided by 12.
- Default sweep schedule is twice monthly on the 10th and 25th.
- True OpEx is the annual operating expense from underwriting.
- Unknown gross or true OpEx produces unavailable results.

## Functional Requirements

### REQ-001: Allocation inputs

- Behavior: Capture profit, owner pay, tax, and OpEx TAP percentages.
- Acceptance: Each TAP is from 0 through 100. Their sum must equal 100 exactly.
  An invalid sum blocks allocation calculations with a field-level explanation.

### REQ-002: Annual allocations

- Behavior: Calculate annual profit, owner pay, tax reserve, and OpEx allocations
  from annual gross revenue.
- Acceptance: Known gross revenue produces exact USD allocations that sum to gross
  revenue. Unknown gross revenue shows unavailable allocations rather than zero.

### REQ-003: Operating-expense limit

- Behavior: Compare true annual OpEx with annual gross revenue × OpEx TAP.
- Acceptance: True OpEx above the limit is “Operationally Bloated.” True OpEx at
  or below the limit is within the modeled limit. Unknown OpEx status is unavailable.

### REQ-004: Sweep guide

- Behavior: Provide monthly allocations and split each monthly sweep in half.
- Acceptance: The default guide identifies 10th and 25th of each month. The guide
  is unavailable when its allocation inputs are unavailable. Display the monthly
  amount in cents and split it into two cent amounts that sum to that displayed
  amount; assign any extra cent to the 25th.

## Non-Functional Requirements

### NFR-001: Transparency

- Behavior: Show TAPs, annual gross revenue, true OpEx, OpEx limit, units,
  unavailable reasons, and warnings.
- Acceptance: Every allocation and status is auditable.

### NFR-002: Compatibility

- Behavior: Reuse existing DealProfile and annual underwriting data.
- Acceptance: Existing proforma, DCF, and refinance workflows remain unchanged.

## Errors, Data, and State

Missing gross revenue or true OpEx remains unknown.
Invalid TAP percentages or totals produce validation errors and block allocation.
The UI does not silently derive a TAP to hide an invalid total.

## Financial Constraints

- Units: USD/year, USD/month, percentage.
- Annual gross revenue: rent and other income only.
- True OpEx: existing annual underwriting operating expense.
- Sweep schedule: 10th and 25th by default.
- Allocations are planning estimates, not investment, tax, or banking advice.

## Testing and Validation

- Four TAPs sum exactly 100.
- Sum below 100 and sum above 100 are rejected.
- Individual TAP outside 0–100 is rejected.
- Known gross revenue produces exact allocations.
- Unknown gross revenue produces unavailable allocations.
- OpEx below, equal to, and above the limit.
- Unknown true OpEx produces unavailable limit status.
- Monthly and twice-monthly sweep totals equal annual allocations.
- Existing Phase 3 and full suites show no regressions.

## Amendment A1 (2026-12-24): Vue and API delivery

The calculation layer (`profit_first_service.py`, `ProfitFirstInputs`,
`ProfitFirstOutputs`) predates the Vue redesign and the FastAPI evaluation API.
This amendment delivers the same calculations through the API and the Analysis
step. REQ-001 to REQ-004 and the formulas are unchanged. Owner decisions on
2026-12-24: a save that leaves the TAP sum off 100 is stored and reported as
invalid; the sweep days stay fixed at the 10th and 25th.

### Decisions

| ID | Decision | Alternatives rejected |
| --- | --- | --- |
| D-A1-1 | A "Profit First" section in the Analysis step, below Depreciation, same pattern as Projection, Refinance and Depreciation. Inputs are saved per evaluation in the existing evaluation JSON (`inputs.profit_first`). No migration. Completeness and the decision gate are unchanged. | New step; separate page |
| D-A1-2 | The four TAPs (`profit_tap_pct`, `owners_pay_tap_pct`, `tax_tap_pct`, `opex_tap_pct`) are integers 0 to 100. Defaults 5, 15, 10, 70 are shown as suggestions and labeled "default" until saved. A sum other than 100 (including a mix of saved and default values) is saved as typed; results show `invalid` with a field-level explanation and no allocations. Nothing is auto-adjusted. | 422 on a bad sum |
| D-A1-3 | Sweep days are fixed at the 10th and 25th and shown as the schedule. No input. | Editable days |
| D-A1-4 | Annual gross revenue is Year 1 monthly rent plus other income times 12, before vacancy, as the approved spec states. True OpEx is the existing annual operating expense. | Revenue after vacancy |
| D-A1-5 | Snapshots gain an additive `profit_first` result key and saved-only `inputs.profit_first`; `schema_version` stays 2. `ENGINE_VERSION` becomes `2026.12.7`. | Snapshot version bump |

### Requirements

- REQ-005 (inputs): the PATCH accepts a `profit_first` group with the four TAPs
  (integer 0 to 100). Explicit null removes a saved value and reverts it to the
  default suggestion.
- REQ-006 (results): `results.profit_first` carries `status`
  (`available`, `unavailable`, `invalid`), the four TAPs with `source` of
  `saved` or `default`, `tap_sum`, annual gross revenue, true OpEx, OpEx limit,
  `opex_status` (`within_limit`, `operationally_bloated`, `unavailable`),
  annual allocations, monthly sweep, the 10th and 25th amounts in cents with any
  extra cent on the 25th, and `reasons`. Unknown values are null, never 0. An
  invalid sum blocks allocations with the field-level reason; it is never
  silently corrected.
- REQ-007 (snapshot): saved snapshots record the block and saved inputs.
  Existing snapshots reopen unchanged.
- REQ-008 (Vue): the Analysis step shows the four TAP inputs with default
  suggestions and source labels, the live sum with an explicit message when it
  is not 100, the allocations, the OpEx limit comparison, and the sweep
  schedule. Unavailable and invalid states show their reasons, never 0. Copy
  states the figures are planning estimates, not investment, tax or banking
  advice.
- REQ-009 (non-regression): existing Profit First, proforma, DCF and refinance
  tests pass unchanged; verdict, criteria, completeness and the decision gate do
  not change.

### Amendment A1 constraints

- No migration; Alembic head stays `0001_initial_schema`.
- Profit First never gates completeness or the decision.

**Confidence:** High; formulas are implemented and tested. **Open questions:** none.
