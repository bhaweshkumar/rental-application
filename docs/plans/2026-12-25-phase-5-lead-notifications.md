# Phase 5 Lead Notifications Implementation Plan

**Goal:** Unread-lead badge, New filter and mark-seen actions.

**Spec:** `docs/specs/phase-5-lead-notifications-spec.md` (REQ-541 to REQ-548).

## Global constraints

- No migration, no new dependency, no calculation change, no `ENGINE_VERSION`
  change. Alembic head stays `0001_initial_schema`; `git diff` of
  `backend/alembic` and `backend/app/models/db` must be empty.
- Reuse the lost-update retry pattern of `set_status_with_activity` in
  `backend/app/repositories/deal_repo.py` and the list helpers in
  `backend/app/routers/v1/evaluations.py`.
- Static routes (`lead-notifications`) must be declared before `/{evaluation_id}`.
- Never touch `backend/rental_platform.db` or `~/.rental-platform`, never stop
  servers on :8000 and :5173, never run Playwright or `test:e2e`.
- Logs, errors and responses carry no contact data.

## Tasks

1. **Backend (REQ-541 to REQ-544, REQ-548).** Add the three routes and the
   repository method for setting `seen_at` without touching `revision`; add
   `lead_unread` and `counts.unread_leads` to the list. Tests in
   `backend/tests/test_lead_notifications.py` per the spec Testing section.
2. **Vue (REQ-545 to REQ-547).** Add a small store (for example
   `frontend/src/stores/leadNotifications.ts`) with the poll timer and visibility
   handling, the badge and live region in `AppShell.vue`, open-to-clear in the
   evaluation load path, and the New filter, Mark all seen button and New marker
   in `PropertiesView.vue`. Client functions in `frontend/src/api/client.ts`.
   Vitest with fake timers per the spec.
3. **Docs and e2e.** Write (do not run) `frontend/e2e/phase5-lead-notifications.spec.ts`;
   update `frontend/README.md`, `docs/plans/README.md`, `docs/specs/README.md`.
