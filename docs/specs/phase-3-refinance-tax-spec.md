# Phase 3: Refinance and Tax Specification

## Status

Approved

## Problem and Goals

Complete refinance cash recapture and depreciation modeling without presenting
tax-free cash, infinite returns, lender approval, or tax advice as guarantees.

## Scope

### In scope

- Refinance LTV, refinance interest, stabilization timeline, and closing costs.
- Estimated outstanding original-loan payoff.
- New loan amount, cash pulled out, and remaining capital.
- Standard residential depreciation.
- 5-year and 15-year cost-segregation estimates.
- Explicit unavailable, invalid, and zero-result states.

### Out of scope

- Tax-filing advice or tax savings rates.
- Lender approval or guaranteed loan proceeds.
- External provider estimates.
- Selling costs or tax basis not entered or clearly derived by the model.

## Users and Scenarios

An investor estimates cash available after a cash-out refinance and reviews
depreciation assumptions for planning. The results remain estimates and do not
replace lender, tax, or legal guidance.

## Assumptions and Decisions

- New loan amount is ARV multiplied by refinance LTV.
- Original payoff uses the estimated outstanding principal from the existing loan.
- Refinance closing costs are unknown until the investor enters an explicit amount.
- Cash pulled out is floored at zero.
- Capital left is initial total cash invested minus cash pulled out.
- Capital left at zero or below is displayed as “No capital remaining.”
- Depreciation is a planning estimate, not tax liability or tax savings.
- Cost-segregation 5-year and 15-year percentages must sum to 100% or less.

## Functional Requirements

### REQ-001: Refinance inputs

- Behavior: Capture ARV, refinance LTV, refinance interest rate, stabilization
  timeline, original loan payoff assumptions, closing costs, and initial cash.
- Acceptance: Missing or invalid required inputs produce unavailable or invalid
  fields. Explicit zero closing costs remain known and valid.

### REQ-002: Refinance outputs

- Behavior: Calculate new loan amount, cash pulled out, and capital left.
- Acceptance: ARV and LTV produce a known new loan. Negative computed cash pulled
  becomes zero and is visibly explained. Unknown ARV, payoff, closing costs,
  or initial cash prevents the affected output from displaying 0 or Pass.

### REQ-003: Remaining capital

- Behavior: Capital left equals initial total cash minus cash pulled out.
- Acceptance: Positive capital remains displayed. Zero or negative capital displays
  “No capital remaining.” No infinite, guaranteed, or tax-free return label is used.

### REQ-004: Standard depreciation

- Behavior: Improvement basis equals purchase price minus land value.
  Annual standard depreciation uses the 27.5-year residential period.
- Acceptance: Unknown or nonpositive purchase/improvement basis is unavailable.
  Land percentage must be from 0 through 100.

### REQ-005: Cost segregation

- Behavior: 5-year and 15-year percentage allocations apply to improvement basis.
  Remaining basis uses standard depreciation.
- Acceptance: Each percentage is 0–100, their sum is 100% or less, and bonus
  depreciation is displayed as an estimate. No tax savings or tax-free claim is generated.

## Non-Functional Requirements

### NFR-001: Transparency

- Behavior: Show formula inputs, units, assumptions, zero/warning states,
  missing fields, and estimate/disclaimer text.
- Acceptance: Every refinance and depreciation result is auditable.

### NFR-002: Compatibility

- Behavior: Reuse existing DealProfile, total initial cash, loan, and
  outstanding-principal calculations.
- Acceptance: Existing capital markets, underwriting, and DCF outputs remain
  unchanged.

## Errors, Data, and State

Missing values remain unknown; explicit zero values remain explicit.
Invalid LTV, payoff, closing costs, initial cash, depreciation basis,
land percentage, or cost-segregation percentages produce actionable validation.

## Financial Constraints

- Units: USD, percentage, years, months.
- Refinance LTV range: 0–100; typical UI values remain user-editable.
- Depreciation period: 27.5 years for standard residential rental.
- Cost-segregation percentages: 5-year and 15-year categories, sum at most 100%.
- Refinance results and depreciation are estimates for decision support.

## Testing and Validation

- Cash-out above payoff and closing costs.
- Cash pulled floored at zero.
- Unknown and explicit zero ARV, payoff, closing costs, and initial cash.
- Positive, zero, and negative capital remaining.
- 27.5-year standard depreciation.
- 5-year and 15-year cost-segregation allocation totals.
- Invalid cost-segregation sums and land percentages.
- Existing DCF and underwriting regression suites.
- Run `pytest tests/`.
- Run `cd backend && pytest tests/` only if persistence/API contracts change.
