# Phase 2 Polish Implementation Plan

**Goal:** Scoped zero defaults and the deferred Phase 2 minor fixes.

**Spec:** `docs/specs/phase-2-market-rehab-comparison-spec.md`, Amendment A2
(REQ-011 to REQ-015).

**Tech stack:** FastAPI, SQLModel, `rental_platform/` package, pytest. Frontend
is untouched unless a test proves the form needs a change.

## Global constraints

- No migration, no formula change, `ENGINE_VERSION` stays `2026.12.4`.
- Never touch `backend/rental_platform.db`; never run Playwright or stop the
  owner's servers on :8000 and :5173.
- Legacy evaluations and snapshots keep completeness and revisions.

## Tasks

1. **Scoped zero (REQ-011).** In `apply_inputs`
   (`backend/app/services/evaluation_service.py`): after applying a group,
   fill still-unset fields with 0.0 (expenses itemized fields when the expenses
   group is sent and the effective mode is itemized; `rent_ready_repairs` when
   the property group is sent; `monthly_other_income` stays 0). Never fill the
   excluded fields. Tests in `backend/tests/` for each group, no overwrite of
   explicit values, and the excluded fields staying unknown.
2. **New-evaluation property defaults (REQ-012).** `build_new_profile` sets a
   marker in `other_details`; `get_missing_fields_for_step("property")` reports
   `sq_ft`, `year_built`, `market_phase` missing for marked evaluations until
   explicitly saved (explicit markers like `sq_ft_explicit`). Unmarked legacy
   evaluations behave exactly as before. Tests for both.
3. **Compare and read safety (REQ-013, REQ-014).** Rename
   `_METRIC_DIRECTIONS` to public `METRIC_DIRECTIONS` and update importers; a
   malformed saved evaluation yields an Unknown row; `_deal_owner_id` must not
   create a user on read-only routes. Tests for both.
4. **Docs and root test (REQ-015).** Make
   `test_failed_start_reports_log_and_removes_pid` independent of :5173.
   Index lines in `docs/plans/README.md` are already fixed.

## Review focus

Zero-fill must not turn a never-opened group into known data; excluded fields
stay unknown; legacy evaluation completeness is byte-for-byte unchanged.
