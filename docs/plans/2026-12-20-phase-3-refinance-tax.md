# Phase 3 Refinance and Tax Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Complete refinance cash recapture and depreciation estimates without guaranteed or tax-free claims.

**Architecture:** Add pure refinance and tax validation services. Extend canonical DealProfile with refinance assumptions and outputs. Keep rendering in `rental_platform/pages/tax_optimizer.py`. Reuse the existing outstanding-loan estimate service from DCF.

**Tech Stack:** Python, Streamlit, pytest, existing dataclasses.

**Source Specification:** [Phase 3 Refinance and Tax specification](../specs/phase-3-refinance-tax-spec.md)

**REQ-001–003 bug fix:** Track manual initial cash separately from a derived
verdict total. Refresh the derived total whenever the verdict or acquisition
evidence changes; preserve explicit entries, including zero. Existing stored
assumptions without provenance are treated as derived because their source
cannot be distinguished reliably; users must re-enter legacy manual amounts.
Regression coverage: `tests/test_phase3_refinance_workflow.py`.

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `rental_platform/models/domain.py` | Canonical domain models | Add refinance assumptions and outputs |
| `rental_platform/models/__init__.py` | Domain exports | Export refinance types |
| `rental_platform/services/refinance_service.py` | Refinance calculations | Create |
| `rental_platform/services/tax_service.py` | Depreciation validation and estimates | Modify |
| `rental_platform/services/dcf_service.py` | Outstanding-loan helper reuse | Reuse |
| `rental_platform/services/__init__.py` | Service exports | Modify |
| `rental_platform/pages/tax_optimizer.py` | Refinance and tax UI | Modify |
| `tests/test_refinance.py` | Refinance service tests | Create |
| `tests/test_tax.py` | Depreciation validation tests | Modify |
| `tests/test_phase3_refinance_workflow.py` | UI/workflow integration tests | Create |

## Ordered Tasks

### Task 1: Refinance domain and calculation service

- Requirements: REQ-001, REQ-002, REQ-003
- Dependencies: None
- Files:
  - Modify `rental_platform/models/domain.py`
  - Modify `rental_platform/models/__init__.py`
  - Create `rental_platform/services/refinance_service.py`
  - Create `tests/test_refinance.py`
- Steps:
  - [ ] Add `RefinanceAssumptions` and `RefinanceOutputs` dataclasses with optional values.
  - [ ] Add failing tests for ARV 300,000; 75% LTV; payoff 150,000; closing 5,000; initial cash 55,000.
  - [ ] Add failing tests for unknown ARV/payoff/closing/initial cash and explicit zero values.
  - [ ] Add failing tests for cash pulled floored at zero and positive/zero/negative remaining capital.
  - [ ] Implement new loan as `ARV * LTV`.
  - [ ] Implement cash pulled as `max(0, new loan - payoff - closing costs)`.
  - [ ] Implement remaining capital as `initial cash - cash pulled`.
  - [ ] Display status as `No capital remaining` when remaining capital is 0 or below.
- Tests:

```bash
.venv313/bin/python -m pytest tests/test_refinance.py -q
```

Expected: known positive and negative capital cases pass; unknown/invalid inputs do not become numeric success.

### Task 2: Tax/depreciation validation

- Requirements: REQ-004, REQ-005
- Dependencies: None
- Files:
  - Modify `rental_platform/services/tax_service.py`
  - Modify `tests/test_tax.py`
- Steps:
  - [ ] Add failing tests for unknown/nonpositive purchase basis and unknown improvement basis.
  - [ ] Add failing tests for land percentage outside 0–100.
  - [ ] Add failing tests for 5-year and 15-year percentages outside 0–100 and sums above 100.
  - [ ] Preserve the 27.5-year standard depreciation formula.
  - [ ] Keep cost-segregation output labeled as estimated depreciation, without tax savings.
  - [ ] Use explicit unavailable/invalid states rather than zeroing invalid inputs.
- Tests:

```bash
.venv313/bin/python -m pytest tests/test_tax.py -q
```

Expected: standard and cost-segregation calculations pass; invalid allocations reject with field-specific errors.

### Task 3: Tax and Refinance page integration

- Requirements: REQ-001 through REQ-005
- Dependencies: Tasks 1 and 2
- Files:
  - Modify `rental_platform/models/domain.py`
  - Modify `rental_platform/pages/tax_optimizer.py`
  - Modify `rental_platform/services/__init__.py`
  - Create `tests/test_phase3_refinance_workflow.py`
- Steps:
  - [ ] Add failing page tests for missing/explicit-zero ARV, closing costs, payoff, and initial cash.
  - [ ] Add Refinance LTV, refinance interest, stabilization months, closing costs, and original payoff inputs.
  - [ ] Render new loan, cash pulled, and capital left with units and unavailable labels.
  - [ ] Render “No capital remaining” for zero or negative remaining capital.
  - [ ] Add estimate and disclaimer text for depreciation and refinance results.
  - [ ] Persist assumptions and outputs in `DealProfile`; re-seed controls from persisted values.
- Tests:

```bash
.venv313/bin/python -m pytest tests/test_phase3_refinance_workflow.py tests/test_refinance.py tests/test_tax.py -q
```

Expected: valid and unknown refinance/tax states render correctly; no infinite or tax-free labels appear.

### Task 4: Release verification

- Requirements: REQ-001 through REQ-005
- Dependencies: Tasks 1–3
- Files:
  - Add no backend/API files unless tests reveal a persistence contract gap
- Steps:
  - [ ] Run focused Refinance/Tax tests.
  - [ ] Run full frontend suite.
  - [ ] Run backend suite for compatibility.
  - [ ] Verify no credential, API, migration, or lender-provider changes.
- Tests:

```bash
.venv313/bin/python -m pytest tests/test_phase3_refinance_workflow.py tests/test_refinance.py tests/test_tax.py -q
.venv313/bin/python -m pytest tests/
cd backend && ../.venv313/bin/python -m pytest tests/
```

Expected: focused and full suites pass; no infrastructure or tax-claim regressions.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-001 refinance inputs | 1, 3 | Unknown/invalid/zero input tests |
| REQ-002 refinance outputs | 1, 3 | New-loan/cash-pulled tests |
| REQ-003 remaining capital | 1, 3 | Positive/zero/negative capital tests |
| REQ-004 standard depreciation | 2, 3 | 27.5-year calculation tests |
| REQ-005 cost segregation | 2, 3 | Allocation sum and estimate tests |
| NFR-001 transparency | 3, 4 | Units, warnings, disclaimers |
| NFR-002 compatibility | 1–4 | Full frontend/backend suites |

## Release Verification

- Exact commands:
  - `.venv313/bin/python -m pytest tests/test_phase3_refinance_workflow.py tests/test_refinance.py tests/test_tax.py -q`
  - `.venv313/bin/python -m pytest tests/`
  - `cd backend && ../.venv313/bin/python -m pytest tests/`
- Expected results: no tax-free/infinite/guarantee claims; valid and unavailable results remain distinct.
- Data checks: no database/API migration, credentials, or external provider calls.
