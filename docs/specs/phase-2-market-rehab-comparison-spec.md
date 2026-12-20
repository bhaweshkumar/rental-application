# Phase 2: Market, Rehab, and Comparison Specification

## Status

Approved

## Problem and Goals

Help investors assess a property's market context and physical renovation needs,
then compare saved assessments using the same assumptions and unavailable-result
rules.

## Scope

### In scope

- Market and regulatory intake.
- Acquisition and rehab modeling.
- Manual ARV entry.
- Saved-assessment property comparison.

### Out of scope

- External ARV lookup.
- Hosted market-data providers.
- Forward projections and DCF.
- Portfolio management.

## Users and Scenarios

Users evaluate a residential property and compare saved assessments. The system
must preserve saved snapshot inputs and never silently replace unknown values
with assumed values.

## Assumptions and Decisions

- Architecture: extend DealProfile; keep calculations in
  `rental_platform/services/`; keep rendering in
  `rental_platform/pages/`; compare saved DealProfiles.
- Recovery and Expansion use 5% vacancy.
- Hyper-Supply and Recession use 8% vacancy.
- Vacancy changes only when an investor has not explicitly overridden vacancy.
- Existing state labels are user-visible assumptions, not verified legal facts.
- Unknown ARV and unknown ranking inputs remain unavailable.
- Comparison rows exclude properties that lack the selected ranking metric.

## Functional Requirements

### REQ-001: Market assumptions

- Behavior: Select market phase and state. Recovery/Expansion default to 5%
  vacancy. Hyper-Supply/Recession default to 8% vacancy.
- Acceptance: Switching market phase updates only an implicit vacancy default.
  An explicit investor override survives market-phase changes. Unknown state
  displays a clearly labeled Unknown risk. Vacancy edits in the wizard or
  underwriting are explicit overrides; displayed market vacancy matches the
  shared calculation input.

### REQ-002: Regulatory risk

- Behavior: Texas, Indiana, and Alabama display Low Risk. California and New
  Jersey display High Risk. Other states display Unknown until a reviewed
  source is supplied.
- Acceptance: Risk labels are dated and visible with the property assessment.
  No numeric risk label implies a lender decision or legal guarantee.

### REQ-003: Rehab calculation

- Behavior: `base rehab = square footage * rehab rate`; `contingency = base
  rehab * contingency percent`; `total rehab = base rehab + contingency`.
- Acceptance: Zero, negative, and unknown required inputs produce unavailable
  or invalid results. No negative square footage or rehabilitation rate is
  accepted.

### REQ-004: Value-add outputs

- Behavior: `all-in cost = purchase price + total rehab`; `equity capture =
  ARV - all-in cost`; `refi loan = ARV * refinance LTV`; `cash out = refi loan -
  all-in cost`.
- Acceptance: Unknown ARV produces unavailable ARV-dependent outputs. Explicit
  zero ARV is retained and warnings are shown. Positive and negative equity
  produce exact testable values. Refinance LTV is retained in saved assessments.

### REQ-005: Saved-assessment comparison

- Behavior: Select saved assessments and choose a ranking metric.
- Acceptance: The comparison is read-only; source assessments are not mutated.
  Properties missing the selected metric remain visible as Unknown. Missing
  properties are excluded from ranking and never display zero or Pass. Explicit
  zero income and expenses are known values, not missing fields.

## Non-Functional Requirements

### NFR-001: Transparency

- Behavior: Show formula inputs, units, assumptions, source date, and warnings.
- Acceptance: The UI distinguishes Unknown, Explicit Zero, and unavailable
  calculated metrics.

### NFR-002: Compatibility

- Behavior: Preserve existing DealProfile pages and legacy verdict behavior.
- Acceptance: Existing frontend and backend suites pass without changing
  historical formula results. Saving and loading restores verdict inputs,
  expenses, outputs, and nested market assumptions.

## Errors, Data, and State

Malformed saved assessments remain outside comparison. Duplicate IDs are not
compared twice. Vacancy, ARV, rehab, and market assumptions remain reversible
draft values until the investor saves or records a decision.

## Financial Constraints

- Units: USD, square feet, percentage.
- Vacancy: percentage of gross rent and other income using existing Phase 1
  calculation behavior.
- Rehab, ARV, all-in cost, and equity capture use USD.
- Outputs are estimates for decision support, not verified market facts or
  investment guarantees.

## Testing and Validation

- 5% and 8% vacancy defaults and explicit override preservation.
- Unknown and explicit zero ARV.
- Light, medium, and heavy rehab examples.
- Positive and negative equity capture.
- Invalid square footage, contingency, and LTV.
- Saved assessment comparison with complete, unknown, malformed, and duplicate
  records.
- Run `pytest tests/`.
- Run `cd backend && pytest tests/` if persistence/API contracts change.
