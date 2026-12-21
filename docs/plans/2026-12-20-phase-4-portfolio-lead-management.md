# Phase 4 Portfolio and Lead Management Implementation Plan

## Goal

Complete the manual local deal pipeline and status transitions for Portfolio and Lead Management.

## Source Specification

- `docs/specs/2026-12-20-phase-4-portfolio-lead-management-spec.md`

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `rental_platform/services/crm_service.py` | Pipeline status constants, normalization, grouping, status updates | Modify |
| `rental_platform/pages/crm_funnel.py` | Pipeline overview and status controls | Modify |
| `tests/test_crm.py` | Service behavior and persistence tests | Modify |
| `tests/test_crm_funnel_page.py` | CRM page interaction tests | Create |

## Ordered Tasks

### Task 1: Pipeline status service

- Requirements: REQ-401, REQ-402, REQ-403, NFR-401, NFR-402
- Dependencies: Existing CRM JSON persistence
- Files:
  - Modify `rental_platform/services/crm_service.py`
  - Modify `tests/test_crm.py`
- Steps:
  - Add failing tests for status constants, unknown normalization, grouping,
    valid status updates, invalid status rejection, persistence, and field
    preservation.
  - Run focused tests and confirm the new tests fail for missing behavior.
  - Add `DEAL_STATUSES`, `normalize_deal_status`, `group_deals_by_status`,
    `update_deal_status`, and `save_deal_profile`.
  - Run focused tests and verify pass.

### Task 2: CRM pipeline UI

- Requirements: REQ-402, REQ-403
- Dependencies: Task 1
- Files:
  - Modify `rental_platform/pages/crm_funnel.py`
  - Create `tests/test_crm_funnel_page.py`
- Steps:
  - Add failing page tests for status counts and status-transition controls.
  - Run focused tests and confirm the new tests fail.
  - Replace the saved-deals list with an overview and four status groups.
  - Provide load and status-change actions for each saved deal.
  - Preserve the current-deal save workflow.
  - Run focused page tests and verify pass.

### Task 3: Release verification

- Requirements: All Phase 4 requirements
- Dependencies: Tasks 1 and 2
- Files:
  - No additional production files
- Steps:
  - Run `python -m pytest tests/test_crm.py tests/test_crm_funnel_page.py`.
  - Run `python -m pytest tests/`.
  - Run `cd backend && python -m pytest tests/`.
  - Verify status changes remain after a save/load cycle.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-401 | 1 | Status update tests and JSON restart round trip |
| REQ-402 | 1, 2 | Counts, grouping, and CRM page controls |
| REQ-403 | 1, 2 | Closed holding remains saved and loadable |
| NFR-401 | 1 | Existing local JSON save/load, no network call |
| NFR-402 | 1 | Stable ID and preserved fields |

## Release Verification

- Exact commands:
  - `.venv313/bin/python -m pytest tests/test_crm.py tests/test_crm_funnel_page.py`
  - `.venv313/bin/python -m pytest tests/`
  - `cd backend && ../.venv313/bin/python -m pytest tests/`
- Expected results:
  - All focused and frontend tests pass.
  - Backend tests pass or known baseline failures are reported separately.
  - Status changes persist through save/load cycles.
