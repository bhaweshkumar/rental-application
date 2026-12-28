# Phase 26 Follow-Up Tasks and Inbox Specification

## Status

Draft, awaiting review. Follows the owner's held-item scoping answers in
`docs/plans/2026-12-25-platform-roadmap.md` ("Held-item scoping answers": migrations allowed with
guardrails). It builds on the Phase 5e lead notification model (`docs/specs/phase-5-webhook-lead-intake-spec.md`)
and the nav registry (REQ-803, `frontend/src/workspaceNav.ts`). No code starts until the owner
approves this spec and its plan. This is a behavior change plus a database migration.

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
- Defined behavior when a deal is archived or unarchived.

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
| D9 | Migration id is the next free id after `0002` at merge time (expected `0003`). | n/a | Single Alembic head rule. [Assumption: no other migration merges first; builder rebases and renumbers if so.] |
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
  `title`, `due_on`, `deal_id`, `deal_label`, `snoozed_until`. Only open tasks of non-archived deals
  owned by the caller appear. A snoozed task appears only in `snoozed`. Undated open tasks appear in
  no group. Missing or malformed `today` is 422.
  *Accept:* boundary tests at `today-1`, `today`, `today+1`, `today+14`, `today+15`; a snooze
  expiring exactly at now returns the task to its date group; archived-deal and done tasks excluded.
- **REQ-2709** `GET /api/v1/inbox/summary?today=...` returns `{overdue, due_today, leads_unread}`
  counts for a top bar badge, computed on request only (this phase adds no polling).
  *Accept:* counts equal the REQ-2708 group sizes for the same data.

### Archive behavior

- **REQ-2710** Archiving or unarchiving a deal changes no row in `deal_tasks`.
  *Accept:* archive then unarchive leaves every task field identical; Inbox excludes the tasks while
  archived and includes them after unarchive.
- **REQ-2711** Creating a task on an archived deal is allowed.
  *Accept:* 201; the task is absent from the Inbox until unarchive. [Assumption: owner may note a
  follow-up while closing out a deal.]

### UI

- **REQ-2712** Nav entry `inbox` becomes `status: 'live'` with `routes: ['inbox']`, and `/app/inbox`
  renders `InboxView`. REQ-809 still gives every remaining planned entry a placeholder.
  *Accept:* nav unit test and route test; no other entry changes.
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
- **REQ-2715** The deal screen has a Tasks panel to add, edit, complete and delete that deal's tasks.
  *Accept:* component test of add (Enter submits), an empty-title message, and list refresh.
- **REQ-2716** The frontend sends `today` from the local calendar date and computes no money (ADR-6).
  A `due_on` string is parsed as a local calendar date, never with `new Date('YYYY-MM-DD')` (which is
  UTC), and shown with `Intl.DateTimeFormat`.
  *Accept:* a unit test with the process timezone set to a negative-offset zone shows stored
  `2026-12-28` as December 28, not December 27.

## Non-Functional Requirements

- **NFR-2701** Inbox and summary use the indexes below and issue a fixed number of queries
  regardless of task count. *Accept:* a test seeds 1,000 tasks and asserts the query count does not
  grow with task count. [Assumption: one-owner scale.]
- **NFR-2702** No scheduler, thread, push or network call and no new dependency is added; all state
  is computed on request. *Accept:* diff review.
- **NFR-2703** The migration follows the guardrails: only the tables, columns, constraints, indexes
  and downgrade named here; one Alembic head; tested only against a throwaway database.
  *Accept:* `alembic heads` on a throwaway database shows one head.

## Errors, Data, and State

Table `deal_tasks` (migration `0003_deal_tasks`, `down_revision = '0002'`, see D9):

| Column | Type | Constraints |
| --- | --- | --- |
| `id` | `VARCHAR(36)` | primary key, UUID string (as other tables) |
| `deal_id` | `VARCHAR(36)` | not null, FK `deals.id` |
| `user_id` | `VARCHAR(36)` | not null, FK `users.id`; copied from the deal owner, used for owner scoping |
| `title` | `VARCHAR(200)` | not null |
| `due_on` | `DATE` | null allowed |
| `status` | `VARCHAR` | not null, default `'open'`, check `status IN ('open','done')` (`ck_deal_tasks_status`) |
| `snoozed_until` | `DATETIME` (UTC) | null allowed |
| `completed_at` | `DATETIME` (UTC) | null allowed; check `(status = 'done') = (completed_at IS NOT NULL)` (`ck_deal_tasks_completed`) |
| `created_at` | `DATETIME` (UTC) | not null |
| `updated_at` | `DATETIME` (UTC) | null allowed |

Indexes: `ix_deal_tasks_deal_id` on `(deal_id)`; `ix_deal_tasks_user_status_due` on
`(user_id, status, due_on)`. Foreign keys do not cascade. No deal hard delete exists today
[Assumption], so none is handled.

Downgrade: drop both indexes, then drop table `deal_tasks`. No other table is altered.

Errors use the existing envelope: 404 unknown or foreign resource (never reveals existence), 409
snooze on a done task, 422 validation. All instants are UTC in storage and ISO 8601 with `Z` in the
API; `due_on` is `YYYY-MM-DD`. "Due today" is `due_on == today` where `today` is the client's local
date (D3). An unknown due date (`null`) stays distinct from any date; there is no default due date.
Service helpers take the clock as a parameter so tests pass a fixed instant.

## Financial Constraints

None. Tasks hold no financial values and change no calculation, benchmark or default.

## Security and Privacy

- Local-first, single user. Every query filters on `user_id` using the deal owner pattern of
  `_deal_owner_id` [Evidence: `evaluations.py`]. A foreign id returns 404.
- Task titles are free text and may hold sensitive notes. They are never logged, never placed in URLs
  or query strings, and never sent to a third party. The Inbox leads row returns the count only
  (REQ-541).
- Titles render as text, never as HTML. OWASP relevance: A01 (access control), A03 (injection; use
  SQLModel parameterized queries).
- No new credentials, secrets or dependencies.

## Testing and Validation

- Backend, `cd backend && pytest tests/`: migration up and down on a throwaway SQLite database;
  endpoint tests for REQ-2702 to REQ-2711; date-boundary and snooze-expiry tests with a fixed clock;
  owner-isolation tests.
- Frontend, from `frontend/`: `npm run type-check`, `lint`, `test:unit`, `build`; component tests for
  REQ-2712 to REQ-2716; an e2e flow (add task, see it in the Inbox, snooze, complete) with axe.
- Builders never run Alembic against `~/.rental-platform`. Migrations merge one at a time. The owner
  applies the migration to the real database from their own shell after merge.

## Risks and Open Questions

| Risk or question | Mitigation |
| --- | --- |
| Client clock or timezone is wrong, so "today" is off by a day. | The server trusts the client date only for grouping; no task is lost. UI help text says dates are local. |
| Another phase adds a migration and the head forks. | D9: rebase and renumber; test asserts one head. |
| Without polling the top bar badge goes stale. | Refresh on route change and window focus only; no timer. [Assumption] |
| Open: is a due time ever needed? | Deferred; adding it later is a new nullable column. |
| Open: should tasks appear on the Activity feed? | Out of scope; decide with the owner. |
