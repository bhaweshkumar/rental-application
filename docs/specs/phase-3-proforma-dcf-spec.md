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
