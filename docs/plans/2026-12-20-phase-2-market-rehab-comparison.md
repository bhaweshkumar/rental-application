# Phase 2 Market, Rehab, and Comparison Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Complete market context, rehab/value-add modeling, and saved-assessment comparison.

**Architecture:** Extend canonical DealProfile fields and existing rehab/BRRRR services. Put market, rehab, value-add, and comparison calculations in `rental_platform/services/`. Keep Streamlit rendering in pages. Preserve saved DealProfiles as immutable comparison sources.

**Tech Stack:** Python, Streamlit, pytest, existing dataclasses and CRM JSON persistence.

**Source Specification:** [Phase 2 specification](../specs/phase-2-market-rehab-comparison-spec.md)

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `rental_platform/models/domain.py` | Canonical domain models | Extend nullable and assumption fields |
| `rental_platform/models/__init__.py` | Domain exports | Export new result types |
| `rental_platform/constants/real_estate.py` | State, phase, rehab constants | Add dated assumption metadata |
| `rental_platform/services/market_service.py` | Market phase and state risk logic | Create |
| `rental_platform/services/rehab_service.py` | Rehab cost calculations | Modify |
| `rental_platform/services/brrrr_service.py` | Value-add calculations | Modify |
| `rental_platform/services/comparison_service.py` | Saved-assessment comparison | Create |
| `rental_platform/pages/market_regulatory_intake.py` | Market and regulatory UI | Modify |
| `rental_platform/pages/acquisition_rehab_modeler.py` | Rehab and ARV UI | Modify |
| `rental_platform/pages/property_comparison.py` | Property comparison UI | Create |
| `rental_platform/services/__init__.py` | Service exports | Modify |
| `tests/test_market_service.py` | Market assumption tests | Create |
| `tests/test_rehab.py` | Rehab edge tests | Modify |
| `tests/test_brrrr.py` | Value-add edge tests | Modify |
| `tests/test_comparison_service.py` | Comparison tests | Create |
| `tests/test_phase2_workflow.py` | Page/workflow integration tests | Create |
| `docs/specs/README.md` | Spec index | Link completed plan/spec |

## Ordered Tasks

### Task 1: Market and state domain contracts

- Requirements: REQ-001, REQ-002
- Dependencies: None
- Files:
  - Modify `rental_platform/models/domain.py`
  - Modify `rental_platform/constants/real_estate.py`
  - Create `tests/test_market_service.py`
- Steps:
  - [ ] Write failing tests for 5% Recovery/Expansion vacancy and 8% Hyper-Supply/Recession vacancy.
  - [ ] Test explicit vacancy override preservation and unknown-state risk.
  - [ ] Add dated assumption metadata for the existing state-risk map.
  - [ ] Implement `market_service.py` without changing existing verdict formulas.
- Tests:

```bash
.venv313/bin/python -m pytest tests/test_market_service.py -q
```

Expected: market tests pass and existing property phase behavior remains stable.

### Task 2: Market page integration

- Requirements: REQ-001, REQ-002
- Dependencies: Task 1
- Files:
  - Modify `rental_platform/pages/market_regulatory_intake.py`
  - Modify `rental_platform/models/domain.py`
  - Modify `rental_platform/services/verdict_service.py`
- Steps:
  - [ ] Add explicit/implicit vacancy state to the canonical profile.
  - [ ] Show the selected default, state risk, assumption date, and override control.
  - [ ] Preserve explicit override when changing market phase.
  - [ ] Refresh verdict calculations after state or phase changes.
- Tests:

```bash
.venv313/bin/python -m pytest tests/test_live_state_pages.py tests/test_market_service.py -q
```

Expected: phase changes update implicit vacancy and explicit overrides remain unchanged.

### Task 3: Rehab input validation

- Requirements: REQ-003
- Dependencies: None
- Files:
  - Modify `rental_platform/services/rehab_service.py`
  - Modify `tests/test_rehab.py`
- Steps:
  - [ ] Add failing tests for negative/zero square footage, negative/over-100% contingency, unknown rehab level, and explicit zero rehab.
  - [ ] Return `None` for unavailable required inputs and a validation reason for invalid inputs.
  - [ ] Preserve the existing successful formula for known positive inputs.
- Tests:

```bash
.venv313/bin/python -m pytest tests/test_rehab.py -q
```

Expected: 100%+ contingency and negative values fail validation; valid values preserve existing totals.

### Task 4: Value-add and ARV validation

- Requirements: REQ-004
- Dependencies: Task 3
- Files:
  - Modify `rental_platform/services/brrrr_service.py`
  - Modify `rental_platform/models/domain.py`
  - Modify `tests/test_brrrr.py`
- Steps:
  - [ ] Add failing tests for unknown ARV, explicit zero ARV, unknown purchase price, invalid LTV, positive equity, and trapped equity.
  - [ ] Represent unknowns explicitly instead of converting them to zero.
  - [ ] Preserve existing formulas for positive known inputs.
- Tests:

```bash
.venv313/bin/python -m pytest tests/test_brrrr.py -q
```

Expected: unknown ARV-dependent results are unavailable; explicit zero remains visible.

### Task 5: Acquisition and rehab page integration

- Requirements: REQ-003, REQ-004
- Dependencies: Tasks 3 and 4
- Files:
  - Modify `rental_platform/pages/acquisition_rehab_modeler.py`
  - Modify `rental_platform/models/domain.py`
- Steps:
  - [ ] Add testable widgets or keys for purchase price, rehab level, contingency, ARV, and refinance LTV.
  - [ ] Render validation, unavailable values, and explicit-zero warnings.
  - [ ] Render all-in cost, equity capture, refinance loan, and cash-out with units.
  - [ ] Preserve existing legacy rehab and BRRRR metrics for known inputs.
- Tests:

```bash
.venv313/bin/python -m pytest tests/test_rehab.py tests/test_brrrr.py tests/test_live_state_pages.py -q
```

Expected: valid scenarios render and unknown/invalid inputs do not appear as fabricated success.

### Task 6: Saved-assessment comparison

- Requirements: REQ-005
- Dependencies: Tasks 1–5
- Files:
  - Create `rental_platform/services/comparison_service.py`
  - Create `rental_platform/pages/property_comparison.py`
  - Create `tests/test_comparison_service.py`
- Steps:
  - [ ] Add failing tests for complete, unknown, malformed, and duplicate saved assessments.
  - [ ] Implement a read-only comparison of all-in cost, equity capture, monthly cash flow, cap rate, and DSCR.
  - [ ] Exclude unknown ranking inputs and label their source rows Unknown.
  - [ ] Add no-match and malformed-record UI states.
  - [ ] Do not rewrite source DealProfile or snapshot JSON.
- Tests:

```bash
.venv313/bin/python -m pytest tests/test_comparison_service.py tests/test_crm.py -q
```

Expected: valid properties rank correctly; unknown/malformed/duplicate rows are handled without mutation.

### Task 7: Cross-page workflow and release verification

- Requirements: REQ-001 through REQ-005
- Dependencies: Tasks 1–6
- Files:
  - Create `tests/test_phase2_workflow.py`
  - Modify `app.py` if the comparison page needs navigation registration
  - Modify Phase 2 spec index if implementation status changes
- Steps:
  - [ ] Test market-to-rehab-to-comparison state flow.
  - [ ] Test 5% and 8% market defaults.
  - [ ] Test unknown ARV, explicit zero ARV, positive equity, trapped equity, malformed saved rows, and duplicate IDs.
  - [ ] Run frontend suite and backend suite because Phase 2 crosses persistence/UI boundaries.
- Tests:

```bash
.venv313/bin/python -m pytest tests/test_phase2_workflow.py tests/test_market_service.py tests/test_rehab.py tests/test_brrrr.py tests/test_comparison_service.py tests/test_crm.py -q
.venv313/bin/python -m pytest tests/
cd backend && ../.venv313/bin/python -m pytest tests/
```

Expected: Phase 2 focused tests pass; full frontend suite has no regressions; backend suite stays green.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-001 market assumptions | 1, 2, 7 | 5%/8% tests, explicit override test |
| REQ-002 regulatory risk | 1, 2 | Low/High/Unknown and visible source date |
| REQ-003 rehab calculation | 3, 5, 7 | Formula and validation tests |
| REQ-004 value-add outputs | 4, 5, 7 | Known/unknown/explicit-zero equity tests |
| REQ-005 saved comparison | 6, 7 | Duplicate/malformed/unknown ranking tests |
| NFR-001 transparency | 2, 5, 6 | Unit, assumption, unavailable, warning checks |
| NFR-002 compatibility | 7 | Full frontend/backend suites |

## Release Verification

- Exact commands:
  - `.venv313/bin/python -m pytest tests/`
  - `cd backend && ../.venv313/bin/python -m pytest tests/`
- Expected results: both suites pass; no unrelated snapshot or formula changes.
- Data checks: save and reload known, unknown, and malformed saved assessments; verify source JSON and IDs remain unchanged.
- Final-review regression checks: round-trip verdict and nested market state;
  synchronize vacancy edits across wizard, underwriting, and market; preserve
  explicit zero comparison values, unknown purchase price, zero/negative NOI,
  and saved refinance LTV (REQ-001, REQ-004, REQ-005, NFR-001, NFR-002).
