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

## Amendment A1 (2026-12-24): Vue and API delivery

The calculation layer (`refinance_service.py`, `tax_service.py`,
`estimate_outstanding_principal`) predates the Vue redesign and the FastAPI
evaluation API. This amendment delivers the same calculations through the API
and the Analysis step. REQ-001 to REQ-005 and the formulas are unchanged except
where stated. Owner decisions on 2026-12-24: extend the value-add inputs; two
Analysis sections; land value unavailable until entered; payoff by exact
months.

### Decisions

| ID | Decision | Alternatives rejected |
| --- | --- | --- |
| D-A1-1 | Refinance reuses the saved Value-add `arv` and `refinance_ltv_pct`. It adds three saved inputs: `refinance_interest_rate_pct`, `stabilization_months`, `closing_costs`. One refinance answer: `results.refinance` is authoritative. | Independent ARV and LTV inputs; keep two parallel refinance numbers |
| D-A1-1a | `results.value_add.refi_loan` and `cash_out` keep their keys and formulas for compatibility. The UI labels the value-add cash-out figure "before payoff and closing costs" and points to the Refinance section for the full result. `[Ruling]` this keeps Phase 2 contracts and snapshots intact. | Remove or redefine the Phase 2 keys |
| D-A1-2 | Two sections in the Analysis step, below Projection: Refinance and Depreciation. Inputs are saved per evaluation in the existing evaluation JSON (`inputs.refinance`, `inputs.depreciation`). No migration. Completeness and the decision gate are unchanged. | Refinance inside the Value-add step |
| D-A1-3 | Land percentage has no default. Depreciation is `unavailable` with a reason until a land percentage is entered. | Suggest 20% |
| D-A1-4 | Original-loan payoff is the remaining amortized principal after `stabilization_months` exact months. A month-based calculation is added next to the year-based `estimate_outstanding_principal`; existing outputs are unchanged. | Round months up to whole years |
| D-A1-5 | Refinance closing costs are never zero-filled: unknown until the user enters an amount (explicit 0 stays known). This is excluded from the scoped-zero rule of Phase 2 A2 because REQ-001 requires it. | Zero-fill |
| D-A1-6 | Cost segregation is off by default. Its 5-year and 15-year percentages show 15 and 10 as suggestions, saved only when the user sets them. | Enabled by default |
| D-A1-7 | Snapshots gain additive `refinance` and `depreciation` keys; `schema_version` stays 2. `ENGINE_VERSION` becomes `2026.12.6`. | Snapshot version bump |

### Requirements

- REQ-006 (inputs): the PATCH accepts `refinance` (`refinance_interest_rate_pct`
  0 to 100, `stabilization_months` integer 0 to 120, `closing_costs` money) and
  `depreciation` (`land_value_pct` 0 to 100, `enable_cost_segregation` boolean,
  `cost_seg_5_year_pct` and `cost_seg_15_year_pct` each 0 to 100). A cost
  segregation sum above 100 is reported as `invalid` with a reason, not a 500.
  Explicit null removes a saved value.
- REQ-007 (results): `results.refinance` carries `status`, `new_loan_amount`,
  `original_loan_payoff`, `closing_costs`, `cash_pulled_out`, `capital_remaining`,
  per-output states, a `cash_floored` flag with an explanation when the
  computed cash pulled was negative, and `reasons`. `results.depreciation`
  carries `status`, improvement basis, year-1 standard and bonus depreciation,
  total year 1, remaining basis, annual after year 1, and `reasons`. Unknown
  values are null, never 0. Cash purchases have no original loan, so payoff is 0.
- REQ-008 (snapshot): a saved snapshot records both blocks and the saved
  inputs. Existing snapshots reopen unchanged.
- REQ-009 (Vue): the Analysis step shows both sections with the saved inputs,
  default suggestions where D-A1-6 applies, per-value states, and the reasons.
  "No capital remaining" appears when capital left is zero or below. No
  "infinite", "tax-free", "guaranteed", or tax-savings wording. Copy states the
  figures are estimates, not lender, tax or legal advice.
- REQ-010 (non-regression): existing refinance, tax, DCF and underwriting tests
  pass unchanged; verdict, criteria, completeness and the decision gate do not
  change.

### Amendment A1 constraints

- No migration; Alembic head stays `0001_initial_schema`.
- Refinance and depreciation never gate completeness or the decision.
- Estimates only: not guarantees, tax filing advice, or lender approval.

**Confidence:** High for formulas (implemented and tested); Medium for the
month-based payoff and the Value-add compatibility ruling D-A1-1a.
**Open questions:** none.
