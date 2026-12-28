# Phase 26 Follow-Up Tasks and Inbox Specification

## Status

Approved by agent review under the owner's delegation of 2026-12-28 (the owner can overturn it); implemented, pending acceptance (e2e partly run). Follows the owner's held-item scoping answers in
`docs/plans/2026-12-25-platform-roadmap.md` ("Held-item scoping answers": migrations allowed with
guardrails). It builds on the Phase 5e lead notification model (`docs/specs/phase-5-webhook-lead-intake-spec.md`)
and the nav registry (REQ-803, `frontend/src/workspaceNav.ts`). This is a behavior change plus a database migration.

## Problem and Goals

Today the owner has no place to record "call the agent Friday" against a deal. The Inbox entry in the
nav is a placeholder (`/app/inbox`, route `module-inbox`, `ModulePlaceholderView`). The only alert is
the lead count (`GET /api/v1/evaluations/lead-notifications`, an `{unread}` number computed by
`_unread_leads`, which already skips archived deals) [Evidence: `backend/app/routers/v1/evaluations.py`].

Goals:

- Per-deal follow-up tasks: title, due date, status, snooze.
- An Inbox page listing overdue, due-today, upcoming and snoozed tasks, plus the lead notification
  summary, reachable by keyboard.
- Correct, testable time handling with no scheduler, push, email or SMS.
- Defined behavior when a deal is archived, unarchived or soft-deleted.

## Scope

### In scope

- New table `deal_tasks` and one Alembic migration.
- Task create, list, edit, complete, reopen, snooze, unsnooze and delete endpoints; an inbox read endpoint.
- Inbox page replacing the placeholder; a Tasks panel on the deal screen; nav status change from
  `planned` to `live`.
- OpenAPI regeneration (`frontend/src/api/schema.d.ts`) and client functions.

### Out of scope

- Email, SMS, browser push, OS notifications, background scheduler or cron, polling badges.
- Recurring tasks, subtasks, assignees, reminders before due, attachments, templates.
- Tasks not tied to a deal, activity-feed entries for tasks, any change to lead intake or the lead seen model.
- Organizations, sharing or roles (local-first, single user).

## Users and Scenarios

- **Owner:** adds "Request rent roll" due Friday on a deal; opens Inbox Monday and sees it overdue;
  snoozes it to Wednesday; completes it Wednesday.
- **Owner using keyboard only:** tabs through the Inbox, completes and snoozes tasks without a mouse.
- **Owner archiving a deal:** open tasks leave the Inbox; unarchiving brings them back unchanged.

## Assumptions and Decisions

| ID | Decision | Alternatives | Reason |
| --- | --- | --- | --- |
| D1 | Tasks belong to exactly one deal (`deal_id` required, FK to `deals.id`). | Free-form tasks. | Roadmap item says "tasks per deal"; keeps ownership checks simple. |
| D2 | Due date is a calendar date (`due_on`, `DATE`), not an instant. No time of day. | `due_at` UTC datetime. | Follow-ups are day-granular; avoids timezone drift of a stored instant. [Assumption: owner wants no due time.] |
| D3 | "Today" is the browser's local calendar date, sent as `today=YYYY-MM-DD` on inbox requests. The server never guesses the owner's timezone. | Server timezone; stored timezone setting. | No timezone setting exists; a client date keeps the server stateless and testable. [Assumption.] |
| D4 | Snooze is an instant stored in UTC (`snoozed_until`). The client picks a local date and converts local start of that day to UTC. A task is snoozed while `snoozed_until > now(UTC)`. | Snooze as a date. | Snooze is "hide until"; an instant compares directly with the clock. [Assumption: UTC storage matches existing timestamps.] |
| D5 | Status values: `open`, `done`. Overdue, due today, upcoming and snoozed are derived, never stored. | Stored `overdue` status. | No scheduler exists to flip it; derived state cannot go stale. |
| D6 | Archiving a deal does not touch its tasks. Inbox and counts exclude tasks of archived deals. Tasks stay readable and editable on the archived deal's own screen. | Cascade-complete or delete on archive. | Reversible: unarchive restores the Inbox view with no data loss. |
| D7 | Inbox shows lead notifications as one summary row (unread count and link to `LEADS_PATH`, `/app/deals?leads=new`), not per-lead rows. | List each lead. | Reuses the existing count; never returns contact data (REQ-541). |
| D8 | Task delete is a hard delete. | Soft delete. | Single user, no audit need; tasks are not activity events. [Assumption.] |
| D9 | Migration id is the next free id after `0002` at merge time (expected `0003`). | n/a | Single Alembic head rule. [Assumption: no other migration merges first.] Merge-order rule: held-item specs (p23 to p29) may also add migrations; migrations merge strictly one at a time in the order the orchestrator merges the branches; each later builder rebases, renumbers and re-points `down_revision` to the current head before merge. |
| D11 | Soft-deleted deals (`Deal.status == 'deleted'`, `backend/app/models/db/deal.py`) are treated as absent. Their task rows are kept untouched (no cascade), excluded from the Inbox and its counts, and every task endpoint for them returns 404 (create, list, PATCH, complete, reopen, snooze, unsnooze, delete). | Hard-delete tasks on soft delete; keep them reachable. | Soft delete is the deal's "gone" state; hiding tasks without destroying them keeps any future undelete lossless. [Evidence: `deleted` sentinel in `DealStatus`.] |
| D12 | The existing route name `module-inbox` is kept, now bound to `InboxView` (no rename). | Rename to `inbox`. | Zero change to `workspaceNav.ts` `routes` and to the router test row. |
| D13 | Task PATCH has no `expected_revision`: single user, last write wins. Other C5 conventions apply: snake_case fields, `ResponseEnvelope`. | Add `expected_revision`. | Tasks are not revisioned records; no concurrent editors. [Assumption.] |
| D14 | Instants are stored as naive UTC `DATETIME` (as other columns use `datetime.utcnow`), compared to a naive-UTC `now`, and serialized with a `Z` suffix; request instants are accepted only with a `Z` or offset and converted to naive UTC before storage. | Timezone-aware columns. | SQLite has no tz type; matches existing models. |
| D15 | No top bar task badge in this phase; the existing bell (`topbar-bell`, lead count, links to `LEADS_PATH`) is unchanged. | Badge, or replace bell with an inbox link. | Smallest change; the Inbox is reached from the nav. Badge can follow as its own requirement. |
| D10 | Title max 200 characters; no notes field. | Add notes. | Smallest useful model; notes can follow. |

## Functional Requirements

### Data and API

- **REQ-2701** Table `deal_tasks` exists after migration with the columns in "Errors, Data, and State".
  *Accept:* a test on a throwaway SQLite database upgrades to head, inspects columns, constraints and
  indexes, then downgrades to `0002` leaving no `deal_tasks` table.
- **REQ-2702** `POST /api/v1/deals/{deal_id}/tasks` creates a task from `title` and optional `due_on`.
  *Accept:* 201 with the standard envelope; empty or whitespace title is 422; title over 200
  characters is 422; omitted `due_on` is allowed (undated task); unknown deal or another owner's
  deal is 404.
- **REQ-2703** `GET /api/v1/deals/{deal_id}/tasks` lists the deal's tasks: open first, by `due_on`
  ascending with undated last, then `created_at`.
  *Accept:* order test with dated, undated and done tasks; works for an archived deal.
- **REQ-2704** `PATCH /api/v1/tasks/{task_id}` edits `title` and `due_on`; `due_on: null` clears the
  date, an omitted field is unchanged.
  *Accept:* tests for set, clear and omit; unknown or foreign task is 404.
- **REQ-2705** `POST /api/v1/tasks/{task_id}/complete` sets `status=done`, `completed_at=now(UTC)` and
  clears `snoozed_until`; `POST /api/v1/tasks/{task_id}/reopen` sets `status=open` and
  `completed_at=null`. Both are idempotent.
  *Accept:* repeating either call returns 200; a repeated complete does not change `completed_at`.
- **REQ-2706** `POST /api/v1/tasks/{task_id}/snooze` with `{until: <UTC instant>}` sets
  `snoozed_until`; `until` not in the future is 422; snoozing a done task is 409.
  `DELETE /api/v1/tasks/{task_id}/snooze` clears it.
  *Accept:* tests for future, past, equal-to-now, done task and clear.
- **REQ-2707** `DELETE /api/v1/tasks/{task_id}` removes the task.
  *Accept:* 200, then 404 on a second call.
- **REQ-2708** `GET /api/v1/inbox?today=YYYY-MM-DD` returns groups `overdue` (`due_on < today`),
  `due_today` (`due_on == today`), `upcoming` (`due_on > today`, up to `today + 14` days),
  `snoozed` (open, `snoozed_until > now`), plus `leads: {unread}`. Each task row carries `id`,
  `title`, `due_on`, `deal_id`, `deal_label`, `snoozed_until`. Only open tasks of deals with status neither
  `archived` nor `deleted`, owned by the caller, appear. A snoozed task appears only in `snoozed`. Undated open tasks appear in
  no group. Missing or malformed `today` is 422.
  *Accept:* boundary tests at `today-1`, `today`, `today+1`, `today+14`, `today+15`; a snooze
  expiring exactly at now returns the task to its date group; archived-deal, deleted-deal and done tasks excluded.
- **REQ-2709** (withdrawn, see D15) No inbox summary endpoint and no top bar badge are added.
  *Accept:* diff review: `TopBar.vue` and `lead-notifications` are unchanged.

### Archive behavior

- **REQ-2710** Archiving or unarchiving a deal changes no row in `deal_tasks`.
  *Accept:* archive then unarchive leaves every task field identical; Inbox excludes the tasks while
  archived and includes them after unarchive.
- **REQ-2711** Creating a task on an archived deal is allowed.
  *Accept:* 201; the task is absent from the Inbox until unarchive. [Assumption: owner may note a
  follow-up while closing out a deal.]

- **REQ-2717** Soft-deleted deals (D11): tasks of a `status='deleted'` deal are excluded from the
  Inbox and its counts, and every task endpoint addressed through that deal or its tasks returns 404.
  Soft-deleting or restoring a deal changes no `deal_tasks` row.
  *Accept:* tests: soft-delete a deal with open tasks, Inbox omits them; create, list, PATCH,
  complete, reopen, snooze, unsnooze and delete each return 404; task rows byte-identical after.
- **REQ-2718** Instant handling (D14). `snoozed_until` and `completed_at` are stored as naive UTC,
  compared to a naive-UTC clock, and serialized with `Z`; `until` without `Z` or offset is 422.
  *Accept:* a test snoozes with `2026-12-28T10:00:00-05:00`, asserts the DB value is naive
  `2026-12-28 15:00:00` and the API returns `2026-12-28T15:00:00Z`; expiry at exactly now returns
  the task to its date group.
- **REQ-2719** Task PATCH takes no `expected_revision` (D13); responses use `ResponseEnvelope`.
  *Accept:* PATCH with only `title` succeeds; an unknown `expected_revision` field is ignored or 422
  consistently with other schemas (builder follows existing request-model config).

### UI

- **REQ-2712** Nav entry `inbox` becomes `status: 'live'` with `routes: ['module-inbox']` unchanged (D12), and `/app/inbox`
  renders `InboxView` via that route name. REQ-809 still gives every remaining planned entry a placeholder.
  *Accept:* the router test row `['/app/inbox', 'module-inbox']` is unchanged and passes; the REQ-809
  placeholder test excludes `inbox` now that it is live (builder adjusts the planned-entry filter,
  which already keys on `status: 'planned'`); nav test asserts `inbox` is `live`; no other entry changes.
- **REQ-2713** `InboxView` shows one `h2` section per non-empty group in the order overdue, due
  today, snoozed, upcoming, then the lead summary row. An empty inbox shows "Nothing to follow up."
  Each row shows the title, the deal label (a link to the deal) and the local-format due date.
  *Accept:* component tests for each group, the empty state and the order.
- **REQ-2714** Every Inbox and Tasks-panel action (complete, snooze, reopen, edit, delete) is a native
  `button` reachable by Tab, with a visible focus ring and an accessible name that includes the task
  title. Snooze offers Tomorrow, Next week and a date input, all keyboard-operable. Completing a task
  moves focus to the next row, or to the section heading when none remains.
  *Accept:* component test of Tab order, names and focus move; e2e axe check on the Inbox has no
  serious or critical violations; targets are at least 24 by 24 CSS pixels (WCAG 2.5.8).
- **REQ-2715** `EvaluationStepView.vue` (route `deal-step`, `/app/deals/:id/:step`, the screen every
  deal opens in) hosts a Tasks panel below the step content on every step. An archived deal opens in
  the same view and shows the panel with full add, edit, complete and delete (D6). A soft-deleted
  deal is not reachable (404). [Assumption: no separate deal route is added.]
  *Accept:* component test that the panel renders on a step and for an archived deal, plus add (Enter submits), an empty-title message, and list refresh.
- **REQ-2716** The frontend sends `today` from the local calendar date and computes no money (ADR-6).
  A `due_on` string is parsed as a local calendar date, never with `new Date('YYYY-MM-DD')` (which is
  UTC), and shown with `Intl.DateTimeFormat`.
  *Accept:* a unit test with the process timezone set to a negative-offset zone shows stored
  `2026-12-28` as December 28, not December 27.

## Non-Functional Requirements

- **NFR-2701** The Inbox endpoint uses the indexes below and issue a fixed number of queries
  regardless of task count. *Accept:* a test seeds 1,000 tasks and asserts the query count does not
  grow with task count. [Assumption: one-owner scale.]
- **NFR-2702** No scheduler, thread, push or network call and no new dependency is added; all state
  is computed on request. *Accept:* diff review.
- **NFR-2703** The migration follows the guardrails: only the tables, columns, constraints, indexes
  and downgrade named here; one Alembic head; tested only against a throwaway database.
  *Accept:* a test reads the real `backend/alembic/versions/` directory with Alembic `ScriptDirectory` and asserts exactly one head (currently `0002`, becoming `0003_deal_tasks`), and that `0003_deal_tasks.down_revision == '0002'`.

## Errors, Data, and State

Table `deal_tasks` (migration `0003_deal_tasks`, `down_revision = '0002'`, see D9):

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | `VARCHAR(36)` | primary key, UUID string (as other tables) |
| `deal_id` | `VARCHAR(36)` | not null, FK `deals.id` |
| `user_id` | `VARCHAR(36)` | not null, FK `users.id`; copied from the deal owner, used for owner scoping |
| `title` | `VARCHAR(200)` | not null |
| `due_on` | `DATE` | null allowed |
| `status` | `VARCHAR(16)` | not null, default `'open'`, check `status IN ('open','done')` (`ck_deal_tasks_status`) |
| `snoozed_until` | `DATETIME` (UTC) | null allowed |
| `completed_at` | `DATETIME` (UTC) | null allowed; check `(status = 'done') = (completed_at IS NOT NULL)` (`ck_deal_tasks_completed`) |
| `created_at` | `DATETIME` (UTC) | not null |
| `updated_at` | `DATETIME` (UTC) | null allowed |

Indexes: `ix_deal_tasks_deal_id` on `(deal_id)`; `ix_deal_tasks_user_status_due` on
`(user_id, status, due_on)`. Foreign keys do not cascade. Deals are only soft-deleted (`status='deleted'`); no hard delete exists
[Assumption], so FK violations on deal removal are not handled. Soft delete is covered by D11.

Migration mechanics: create the table with `op.create_table`, with both check constraints declared in the `create_table` call (SQLite cannot add them later); any later alteration uses `op.batch_alter_table`. No `ALTER ... ADD CONSTRAINT`. Downgrade order: `op.drop_index('ix_deal_tasks_user_status_due')`, `op.drop_index('ix_deal_tasks_deal_id')`, then `op.drop_table('deal_tasks')`. No other table is altered.

Errors use the existing envelope: 404 unknown or foreign resource (never reveals existence), 409
snooze on a done task, 422 validation. All instants are UTC in storage and ISO 8601 with `Z` in the
API; `due_on` is `YYYY-MM-DD`. "Due today" is `due_on == today` where `today` is the client's local
date (D3). An unknown due date (`null`) stays distinct from any date; there is no default due date.
Service helpers take the clock as a parameter so tests pass a fixed instant.

## Financial Constraints

None. Tasks hold no financial values and change no calculation, benchmark or default.

## Security and Privacy

- Local-first, single user. Every query filters on `user_id` using the deal owner pattern of
  `_deal_owner_id` [Evidence: `evaluations.py`]. A foreign id, or a deal with status `deleted`, returns 404.
- Task titles are free text and may hold sensitive notes. They are never logged, never placed in URLs
  or query strings, and never sent to a third party. The Inbox leads row returns the count only
  (REQ-541).
- Titles render as text, never as HTML. OWASP relevance: A01 (access control), A03 (injection; use
  SQLModel parameterized queries).
- No new credentials, secrets or dependencies.

## Testing and Validation

- Backend, `cd backend && pytest tests/`: migration up and down on a throwaway SQLite database;
  endpoint tests for REQ-2702 to REQ-2711 and REQ-2717 to REQ-2719; single-head test on the real versions directory; date-boundary and snooze-expiry tests with a fixed clock;
  owner-isolation tests.
- Frontend, from `frontend/`: `npm run type-check`, `lint`, `test:unit`, `build`; component tests for
  REQ-2712 to REQ-2716; an e2e flow (add task, see it in the Inbox, snooze, complete) with axe.
- Builders never run Alembic against `~/.rental-platform`. Migrations merge one at a time. The owner
  applies the migration to the real database from their own shell after merge.

## Risks and Open Questions

| Risk or question | Mitigation |
| --- | --- |
| Client clock or timezone is wrong, so "today" is off by a day. | The server trusts the client date only for grouping; no task is lost. UI help text says dates are local. |
| Another phase adds a migration and the head forks. | D9 merge-order rule; the real-directory single-head test fails the second merge until renumbered. |
| Open: is a due time ever needed? | Deferred; adding it later is a new nullable column. |
| Open: should tasks appear on the Activity feed? | Out of scope; decide with the owner. |
