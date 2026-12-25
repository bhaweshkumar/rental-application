# Phase 4 Pipeline (Vue and API) Implementation Plan

**Goal:** Let an investor see and change the pipeline status of each evaluation.

**Spec:** `docs/specs/2026-12-20-phase-4-portfolio-lead-management-spec.md`,
Amendment A1 (REQ-404 to REQ-410).

## Global constraints

- No migration, no calculation change, no `ENGINE_VERSION` change.
- A status change must not bump `revision` (D-A1-2).
- Never touch `backend/rental_platform.db`; never run Playwright or stop servers
  on :8000 and :5173.

## Tasks

1. **Backend (REQ-404 to REQ-406, REQ-408, REQ-410).** Add
   `DealRepository.set_status_with_activity(db, *, deal_id, user_id, new_status,
   operation_id)` in `backend/app/repositories/deal_repo.py`: one nested
   transaction, no-op when unchanged, event id equals `operation_id`, replay
   returns the existing result, mismatched replay raises
   `IdempotencyConflictError`; does not touch `revision`. Add
   `EvaluationStatusUpdate` schema (`status` Literal of the four values,
   `operation_id` 1 to 36 chars) and the route `PATCH /{evaluation_id}/status`
   in `backend/app/routers/v1/evaluations.py` (404 for non-evaluations, 409
   `EVALUATION_ARCHIVED` when archived). Add `status` to list items and
   `counts.by_status`; duplicates start as `analysis`. Add `status` to the
   detail response. Tests in `backend/tests/test_evaluation_status.py`: every
   transition, no-op writes no event, replay, replay conflict, 422 for
   `deleted` and unknown, 404 for other owner and for a non-evaluation deal,
   archived 409, revision and decisions unchanged (decision not outdated),
   counts sum to total, legacy status normalizes, survives a new session,
   duplicate starts `analysis`, imported deal absent from list and counts.
2. **Vue (REQ-407, REQ-409).** Add `setEvaluationStatus` to
   `frontend/src/api/client.ts` and regenerate types in `schema.d.ts` by hand to
   match. Add `setStatus(id, status)` to `stores/evaluations.ts` (generates an
   `operation_id`, reloads on success). In `PropertiesView.vue` group the active
   set into four sections with counts and a labeled selector per row; archived
   view shows read-only text. Show "Status changed" with old and new labels in
   `ActivityView.vue` and the evaluation activity list. Vitest: grouping and
   counts, empty sections, change success announcement, failure restores the
   selector and shows an error, archived is read-only, activity label.
3. **Docs and e2e.** Write (do not run) `frontend/e2e/phase4-pipeline.spec.ts`;
   update `frontend/README.md`, `docs/plans/README.md`, `docs/specs/README.md`.

## Review focus

Revision unchanged after a status change; decisions never become outdated from a
status change; counts sum to total; archived stays read-only; a replayed
`operation_id` never writes a second event.
