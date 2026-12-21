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
