# Phase 5 Lead Notifications Specification

## Status

Proposed on 2026-12-25 after owner scoping answers (see Decisions). This is
subproject 5e, the last in Phase 5. It builds on the lead marker from 5d
(`other_details["lead"]`, REQ-537 of the webhook intake spec).

## Problem and Goals

A lead can now arrive while the owner is working elsewhere in the app. Feature 8
wants a visible "new lead" signal. This subproject adds an unread count in the
navigation, a New filter in My Properties, and a way to mark leads seen. It adds
no transport, no dependency and no migration.

## Scope

### In scope

- An unread-lead count and a mark-seen action per lead and for all leads.
- A badge on the My Properties nav link, polling while the tab is visible, and a
  New filter in My Properties.

### Out of scope

- Push channels, server-sent events, browser desktop notifications, a service
  worker, a notification history list or panel, other notification kinds, email
  or chat delivery, per-user seen state in hosted mode (the webhook intake is
  local-only, so leads exist only in local mode).

## Decisions (owner, 2026-12-25)

| ID | Decision | Alternatives rejected |
| --- | --- | --- |
| D-1 | The app polls: on load, on tab focus, and every 60 seconds while the tab is visible. | Load and navigation only; desktop notifications |
| D-2 | Opening a lead marks it seen. A Mark all seen button clears the rest. | Button only; open only |
| D-3 | Seen state is `other_details["lead"]["seen_at"]` next to `received_at`. No migration. | New table; browser local storage |
| D-4 | A badge on the nav link plus a New filter in My Properties. | Badge only; notification panel |

Rulings I made, open to correction:

- **Unread means** an active (not archived) evaluation with a lead marker and no
  `seen_at`. Archived leads are not counted.
- **Marking seen never bumps `revision`** and is not an activity event, so saved
  decisions do not become outdated.
- **Polling pauses** while the tab is hidden, refreshes when it becomes visible,
  and stops after a 401 or 403.
- **Feature 8's text "New AI Lead Received"** is not used: leads are not
  necessarily from an AI agent. The badge reads "new leads".

## Requirements

- REQ-541 (count): `GET /api/v1/evaluations/lead-notifications` returns
  `{unread: <int>}` for the owner's active evaluations. It requires the normal
  local credential and origin check. It is registered before the
  `/{evaluation_id}` routes. It returns 0 when there are no leads and never
  returns contact data.
- REQ-542 (seen, one): `POST /api/v1/evaluations/{id}/lead/seen` sets
  `lead.seen_at` (UTC) once and returns 200 `{seen_at}`. Repeating it keeps the
  original time. An evaluation without a lead returns 404 `NOT_A_LEAD`. An
  archived evaluation returns 409 `EVALUATION_ARCHIVED`. Another owner's id
  returns the usual 404. It does not change `revision`, status, snapshots or
  decisions. It uses the lost-update retry pattern of the status route
  (up to 3 attempts), so a concurrent edit is never overwritten. After 3 lost
  races it returns 409 `SEEN_CONFLICT` (the lead stays unread). The edit write also
  preserves an existing `seen_at`, so a stale edit never drops it.
- REQ-543 (seen, all): `POST /api/v1/evaluations/lead-notifications/seen-all`
  sets `seen_at` on every unread active lead, returns `{marked: <int>, failed: <int>}`
  (`failed` counts leads that could not be marked and stay unread; the UI reports them), and is
  idempotent. A failure on one evaluation does not stop the others.
- REQ-544 (list): each list item gains `lead_unread: bool` (false when there is
  no lead). `counts` gains `unread_leads`. The list order is unchanged by
  marking seen; if the repository layer forces an `updated_at` change, the
  implementer reports it and the list sort must not depend on it for this action.
- REQ-545 (badge): the My Properties nav link shows a badge with the unread
  count when it is above 0 (99+ above 99). The link's accessible name includes
  the count ("My Properties, 3 new leads"). A polite live region announces an
  increase ("1 new lead"). The count loads on app start and after login, polls
  every 60 seconds while the tab is visible, refreshes when the tab becomes
  visible, and does not poll in hosted mode or after a 401 or 403. A failed poll
  keeps the last count and shows nothing.
- REQ-546 (open to clear): loading the evaluation detail for an unread active
  lead calls the seen route once, then refreshes the count. A failure leaves the
  lead unread and does not block the page.
- REQ-547 (My Properties): a "New" filter (toggle with an accessible pressed
  state) shows only unread leads and shows the unread count. A "Mark all seen"
  button is enabled when the count is above 0, shows a busy state, announces the
  result, and keeps focus. Unread rows show a "New" marker beside the Lead tag.
- REQ-548 (privacy and non-regression): no new field exposes contact data. The
  5d intake, snapshots, decisions and `editable_view` behave as before.
  `ENGINE_VERSION`, `schema_version` and Alembic head are unchanged.

## Failure modes

| Failure | Behavior |
| --- | --- |
| Poll request fails | Keep last count; retry on the next tick |
| Seen call fails on open | Lead stays unread; page works |
| Seen race with an edit | Retry; edit wins on conflict, seen is re-applied |
| Credential expired | Polling stops after 401 or 403 |
| Many tabs open | Each polls independently; counts converge on the next tick |

## Testing and validation

Backend: count with no leads, mixed seen and unseen, archived excluded, other
owner excluded, lead absent returns 404, archived returns 409, idempotent
`seen_at`, revision and snapshots unchanged, seen-all idempotent and partial
failure, list item and counts fields, local credential and origin required,
route order (`lead-notifications` not read as an id). Vitest: badge hidden at 0,
99+ cap, accessible name, live-region announcement, polling start and stop with
fake timers and visibility changes, stop on 401, open-to-clear call and failure,
New filter, Mark all seen busy and focus. E2E spec written, not run.

## Risks and open questions

- The count scans up to 10,000 evaluations each poll (the same cap as the list).
  Acceptable for one owner; add an index or a counter if lists grow.
- Seen state is per installation, which is single-owner in local mode.
- [Assumption] A 60 second delay is acceptable for a lead signal.

**Confidence:** High on rules; Medium on polling cost beyond a few thousand
evaluations.
