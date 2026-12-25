# Phase 4 Portfolio and Lead Management Specification

## Status

Approved

## Problem and Goals

Saved deals need to survive restart and move through an investor-managed pipeline.
Phase 4 adds local portfolio and lead management without external automation.

## Scope

### In scope

- View saved deals grouped by existing status.
- Move a saved deal to Analysis, Under Contract, Closed, or Rejected.
- Load a saved deal into the current analysis workflow.
- Persist status transitions in the existing local JSON store.
- Report saved deal counts by status.

### Out of scope

- Webhooks, Zapier, Make.com, API leads, data enrichment, and external notifications.
- Hosted portfolio synchronization.
- Automatic underwriting after a status change.
- Actual-versus-estimated accounting.

## Users and Scenarios

An investor saves prospective deals, reviews pipeline counts, transitions a deal,
loads a deal for further analysis, and restarts the application without losing
status changes.

## Assumptions and Decisions

- Existing status values remain: `Analysis`, `Under Contract`, `Closed`, `Rejected`.
- Unknown persisted statuses normalize to `Analysis`.
- Status transitions are explicit and local.
- JSON persistence remains the existing data store for this phase.
- External automation and integration remain Phase 5.

## Functional Requirements

### REQ-401: Pipeline status management

- Behavior: A saved deal can change status without changing other deal fields.
- Acceptance criteria:
  - Valid status transitions persist to disk.
  - Invalid status values are rejected.
  - Unknown persisted statuses do not appear as a separate pipeline column.
  - Status updates survive application restart.

### REQ-402: Pipeline overview

- Behavior: The CRM page shows saved deal counts and grouped saved records.
- Acceptance criteria:
  - The overview totals all saved deals.
  - Each existing status has a count.
  - A deal appears in exactly one status group.
  - The current deal can still be loaded and saved.

### REQ-403: Portfolio holding status

- Behavior: A saved deal marked Closed remains visible as a local holding record.
- Acceptance criteria:
  - Closed deals remain in saved deals after status changes.
  - Closed deals can be loaded for later review.
  - Reopening or rejecting a Closed deal removes it from the Closed group.

## Non-Functional Requirements

### NFR-401: Persistence

- Status changes use the existing JSON save/load path.
- Failed writes return an error and do not silently report success.
- No external network call occurs.

### NFR-402: Data integrity

- Updating status preserves the deal ID and all other fields.
- Duplicate IDs are not created by a status update.

## Errors, Data, and State

- Missing deals file returns no saved deals.
- Malformed JSON continues to use the existing load behavior.
- Invalid status values raise `ValueError`.
- Saving the current deal updates or adds it by stable ID.

## Financial Constraints

- Status changes do not recompute financial values.
- No actual-versus-estimated portfolio return is inferred.
- Existing financial outputs remain estimates.

## Testing and Validation

- Service tests cover valid status changes, invalid statuses, grouping, unknown
  status normalization, persistence, and field preservation.
- CRM page tests cover pipeline counts and status transition controls.
- Frontend suite verifies existing workflows remain unchanged.

## Risks and Open Questions

- Existing historical data may contain statuses outside the four supported
  values. Unknown values normalize to Analysis and are reported in tests.

## Amendment A1 (2026-12-24): Vue and API delivery

This specification predates the Vue redesign and describes the removed Streamlit
CRM page and JSON store. The backend already has `PATCH /deals/{id}/status`,
but ADR-9 makes every `/deals` write route return 409 for evaluations, and the
Vue app creates only evaluations. As a result the Vue app has no way to read or
change a pipeline status today. REQ-401 to REQ-403 keep their intent; this
amendment delivers them on evaluations. Owner decisions on 2026-12-24: pipeline
only (no actual-versus-estimated tracking); a new status route under
`/evaluations`; a decision never changes status; grouped sections with counts;
any-to-any transitions with an activity log.

### Decisions

| ID | Decision | Alternatives rejected |
| --- | --- | --- |
| D-A1-1 | New route `PATCH /api/v1/evaluations/{id}/status` with body `{status, operation_id}`. ADR-9 stays intact for `/deals`. | Relaxing ADR-9 for status |
| D-A1-2 | A status change does not bump `revision`. Revision marks a change to user-editable inputs (ADR-3); bumping it would mark every saved decision and snapshot "outdated" when only the pipeline stage changed. The change appends one `status_changed` activity event (event id is the `operation_id`, `expected_revision` null). | Reusing `change_status_with_activity`, which bumps revision |
| D-A1-3 | Statuses are `analysis`, `under_contract`, `closed`, `rejected`, shown as Analysis, Under Contract, Closed, Rejected. Any status may change to any other. A change to the current status is a no-op: no event, no error. The `deleted` value is never accepted. | Forward-only rules |
| D-A1-4 | Recording a decision never changes status, and a status change never recomputes or alters inputs, results, snapshots or decisions. | Auto-status from Pursue or Pass |
| D-A1-5 | The evaluation list returns `status` for each item and `counts.by_status` for the returned set. The My Properties page groups the active set into one section per status, each heading showing its count, and gives every row a status selector. Archived evaluations stay read-only: the archived view shows the status as text and the route returns 409 `EVALUATION_ARCHIVED`. | Kanban; filter tabs |
| D-A1-6 | Closed evaluations are the local holdings; Analysis and Under Contract are prospective; Rejected is neither. This is a label only. No actual-versus-estimated figures are stored or inferred. | Actuals entry (deferred) |

### Requirements

- REQ-404 (status route): the route validates the status, owner and evaluation,
  returns the evaluation detail, and is idempotent per `operation_id`. A replay
  with the same `operation_id` and status returns success without a second
  event. The same `operation_id` with a different status returns 409
  `IDEMPOTENCY_CONFLICT`. An unknown or `deleted` status returns 422. An
  unknown evaluation, another owner's evaluation, or a non-evaluation deal
  returns 404.
- REQ-405 (revision stability): after a status change, `revision`,
  `current_step`, inputs, results, snapshots and decisions are unchanged, and
  existing decisions are not reported as outdated.
- REQ-406 (list and counts): each list item carries `status`; `counts.by_status`
  has all four keys with integer counts (zero when empty) and sums to
  `counts.total`. A new evaluation starts as `analysis`. Duplicating an
  evaluation starts the copy as `analysis`. A legacy status outside the four
  normalizes to `analysis` in the list.
- REQ-407 (pipeline UI): My Properties shows the four sections in a fixed order
  with counts, each row with a labeled status selector, and a polite live-region
  announcement on success. A failed change shows an error and restores the
  previous status. Empty sections say so. Section headings are real headings.
- REQ-408 (persistence and isolation): a status survives reload and server
  restart. Changing one evaluation's status never changes another's. Moving an
  evaluation to Closed or Rejected does not remove it from comparison or history,
  and archiving does not change its status.
- REQ-409 (activity): status changes appear in the evaluation Activity view as
  "Status changed" with the old and new status labels.
- REQ-410 (import and isolation): imported CRM deals are incomplete evaluations
  (`/imports/crm-deals`), so they appear in the pipeline as Analysis, whatever
  status the source file carried. An import never changes the status of an
  existing evaluation (duplicates are skipped). Plain `/deals` records that are
  not evaluations never appear in the pipeline sections or counts.

### Amendment A1 constraints

- No migration; Alembic head stays `0001_initial_schema`; no new dependency.
- No change to calculations, `ENGINE_VERSION`, verdict, completeness or the
  decision gate.
- Status copy never states or implies actual returns or ownership records.

**Correction (2026-12-24):** REQ-410 originally said imported deals were not
evaluations; review of `crm_import_service.py` showed they are, so it was
corrected before merge.

**Risk:** the old `PATCH /deals/{id}/status` route stays for non-evaluation
deals and still bumps revision; that difference is intentional.
**Confidence:** High. **Open questions:** none.
