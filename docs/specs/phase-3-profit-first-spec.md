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
