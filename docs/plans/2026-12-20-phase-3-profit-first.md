# Phase 3 Profit First Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Complete exact Profit First allocations, OpEx limit checks, and twice-monthly sweep guidance.

**Architecture:** Add four-TAP validation and result status fields to the existing Profit First domain/service. Keep Streamlit rendering in `profit_first_allocator.py`. Reuse annual gross income and underwriting annual OpEx.

**Tech Stack:** Python, Streamlit, pytest, existing dataclasses.

**Source Specification:** [Phase 3 Profit First specification](../specs/phase-3-profit-first-spec.md)

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `rental_platform/models/domain.py` | Canonical domain models | Add OpEx TAP and result status fields |
| `rental_platform/models/__init__.py` | Domain exports | Export unchanged model names |
| `rental_platform/services/profit_first_service.py` | TAP validation and allocation calculations | Modify |
| `rental_platform/pages/profit_first_allocator.py` | Four TAP controls and sweep guide | Modify |
| `tests/test_profit_first.py` | Allocation and validation tests | Modify |
| `tests/test_phase3_profit_first_workflow.py` | Page/workflow integration tests | Create |

## Ordered Tasks

### Task 1: Profit First domain and allocation service

- Requirements: REQ-001, REQ-002, REQ-003
- Dependencies: None
- Files:
  - Modify `rental_platform/models/domain.py`
  - Modify `rental_platform/services/profit_first_service.py`
  - Modify `tests/test_profit_first.py`
- Steps:
  - [ ] Add `opex_tap_pct` to `ProfitFirstInputs`.
  - [ ] Add `opex_limit`, `opex_status`, `monthly_sweeps`, and `twice_monthly_sweeps` result fields to `ProfitFirstOutputs`.
  - [ ] Add failing tests for TAP totals exactly 100, below 100, above 100, and individual TAP outside 0–100.
  - [ ] Add failing tests for known gross revenue allocations, unknown gross revenue, and explicit zero gross revenue.
  - [ ] Add failing tests for OpEx below, equal to, above limit, and unknown true OpEx.
  - [ ] Implement exact 100% TAP validation with field-specific `ValueError`.
  - [ ] Implement annual allocations, monthly sweeps, 10th/25th guide, and OpEx limit.
- Tests:

```bash
.venv313/bin/python -m pytest tests/test_profit_first.py -q
```

Expected: valid TAPs allocate exactly to gross revenue; invalid TAPs and unknown gross/OpEx do not become fabricated success.

### Task 2: Profit First page integration

- Requirements: REQ-001 through REQ-004
- Dependencies: Task 1
- Files:
  - Modify `rental_platform/pages/profit_first_allocator.py`
  - Modify `rental_platform/models/domain.py` if result persistence is needed
  - Create `tests/test_phase3_profit_first_workflow.py`
- Steps:
  - [ ] Add four TAP controls including OpEx.
  - [ ] Persist TAPs and derived outputs in `DealProfile`.
  - [ ] Block allocation and show field-level validation when TAP sum is not 100.
  - [ ] Render annual allocations, OpEx limit, Operationally Bloated status, and unavailable reasons.
  - [ ] Render monthly and 10th/25th twice-monthly sweep amounts, splitting
        displayed cents exactly and assigning an extra cent to the 25th (REQ-004).
  - [ ] Never render 0 or success for unknown gross revenue or true OpEx.
- Tests:

```bash
.venv313/bin/python -m pytest tests/test_phase3_profit_first_workflow.py tests/test_profit_first.py -q
```

Expected: exact TAPs render allocations and sweep guide; invalid/unavailable states remain blocked.

### Task 3: Release verification

- Requirements: REQ-001 through REQ-004
- Dependencies: Tasks 1 and 2
- Files:
  - No backend/API files unless tests reveal a persistence contract gap
- Steps:
  - [ ] Run focused Profit First tests.
  - [ ] Run full frontend suite.
  - [ ] Run backend suite for compatibility.
  - [ ] Verify no account integration, external provider, or tax-advice behavior was added.
- Tests:

```bash
.venv313/bin/python -m pytest tests/test_phase3_profit_first_workflow.py tests/test_profit_first.py -q
.venv313/bin/python -m pytest tests/
cd backend && ../.venv313/bin/python -m pytest tests/
```

Expected: valid allocations and sweep totals pass; invalid/unavailable cases do not display success.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-001 allocation inputs | 1, 2 | Exact 100%, range, and field-level validation tests |
| REQ-002 annual allocations | 1, 2 | Exact gross allocation and unknown gross tests |
| REQ-003 OpEx limit | 1, 2 | Below/equal/above/unknown OpEx tests |
| REQ-004 sweep guide | 1, 2 | Monthly and 10th/25th totals, including odd-cent rendering |
| NFR-001 transparency | 1–3 | Units, warnings, unavailable states |
| NFR-002 compatibility | 1–3 | Existing and full suites |

## Release Verification

- Exact commands:
  - `.venv313/bin/python -m pytest tests/test_phase3_profit_first_workflow.py tests/test_profit_first.py -q`
  - `.venv313/bin/python -m pytest tests/`
  - `cd backend && ../.venv313/bin/python -m pytest tests/`
- Expected results: allocations sum to gross revenue, sweep guide totals match, invalid TAP sums block, unavailable OpEx stays unavailable.
- Data checks: no backend, credential, bank, or external provider changes.
