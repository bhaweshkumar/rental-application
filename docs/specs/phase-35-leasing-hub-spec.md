# Phase 35 Leasing Hub Specification

## Status

Approved (2026-12-29). Module M1 of Track M (record-keeping only).

## Problem and Goals

Phase 32 records one lease per unit, but only on the unit detail screen. The Leasing item in the sidebar still opens a placeholder. The owner cannot see all leases at once, cannot tell which are about to expire, and cannot find a tenant without opening each unit. Phase 35 turns `/app/leasing` into a read-only hub over the existing lease records.

Goals: one screen listing every lease across all properties; see what expires soon; see rent and deposit totals; jump to the unit to act.

## Scope

### In scope

- `GET /leases` list (filter by status, expiry window, search) and `GET /leases/summary` counts and totals.
- The `/app/leasing` screen: summary cards, filters, lease table, links to the unit detail screen.
- Leasing nav entry becomes live; the placeholder route is replaced.

### Out of scope

- Any new write path: creating, editing, and ending leases stay on the unit detail screen (Phase 32).
- New tables, columns, or migrations.
- Rent collection, ledger, reminders, notifications, exports, documents, tenant accounts, calendar sync, public pages (later modules or never, per the record-keeping scope).

## Users and Scenarios

Single owner (local mode, owner via `owner_of`). Scenarios: see all active leases; see leases ending in the next 30, 60, or 90 days; find a tenant by name; review ended leases; open a lease's unit to edit, change rent, or end it.

## Assumptions and Decisions

- D1: The hub is read-only. It reuses the Phase 32 lease JSON and `days_remaining`; no schema change, so no migration and no `needs-human` unit.
- D2: `GET /leases` returns the Phase 32 lease JSON plus `unit` (`id`, `name`) and `property` (`id`, `name`, `address`, `archived`) so each row can link to `unit-detail` without extra requests.
- D3: Filters: `status` is `active` (default), `ended`, or `all`; `expiring_within` is 30, 60, or 90 days and applies to active fixed-term leases only (month-to-month never expires); `q` is a case-insensitive substring match on tenant name or property name, at most 100 chars after trim.
- D4: Order: active leases by `end_on` ascending with month-to-month last, ties by tenant name; ended leases by `ended_on` descending.
- D5: Pagination: `limit` 1 to 100 (default 50) and `offset` 0 or more; the response carries `total`.
- D6: Summary counts are over all of the owner's leases regardless of the table filter: `active`, `month_to_month`, `expiring_30`, `expiring_60`, `expiring_90` (cumulative windows over active fixed-term leases, `end_on` between today and today + N days, inclusive), `expired_active` (active, `end_on` before today; expiry never ends a lease, per Phase 32 D6), `vacant_units` (unarchived units of unarchived properties with status `vacant`), `monthly_rent_total` (sum of `monthly_rent` over active leases), `deposits_held_total` (sum of `security_deposit` over active leases).
- D7: Ended leases of archived properties stay listed; the row shows an Archived tag. Active leases never belong to archived properties (Phase 32 D8).
- D8: "Today" comes from the existing `_today()` helper, as in Phase 32.

## API Contract (binding for parallel units)

Envelope and error shape as in Phase 32 (`_envelope`, `HTTPException(detail={"code": ...})`).

| Route | Purpose | Errors |
|---|---|---|
| `GET /leases?status=&expiring_within=&q=&limit=&offset=` | filtered, ordered lease list | 422 on a bad value |
| `GET /leases/summary` | counts and totals per D6 | none |

List response: `{items: [lease JSON + unit + property], total, limit, offset}`. Summary response: the fields in D6 (counts as integers, totals as USD floats rounded to cents).

`/leases/summary` must be declared before any `/leases/{lease_id}` route so it is not captured as an id.

## Functional Requirements

### REQ-3501: Lease list endpoint

- Behavior: per D2 to D5, owner-scoped.
- Acceptance criteria: another owner's leases never appear; default returns only active leases; `status=all` returns both; `expiring_within=30` excludes month-to-month and ended leases and includes a lease ending exactly 30 days out; `q` matches tenant or property name case-insensitively; order and pagination follow D4 and D5; `limit=0`, `limit=101`, `expiring_within=45`, and a 101-char `q` return 422; list and rent-change history load in a constant number of queries, not one per row.

### REQ-3502: Summary endpoint

- Behavior: per D6.
- Acceptance criteria: with no leases every field is 0; month-to-month leases count in `active` and `month_to_month` but in no expiring bucket; a lease ending today counts in `expiring_30`; an active lease with `end_on` yesterday counts in `expired_active` and in no expiring bucket; ended leases count in no field; archived or deleted units are excluded from `vacant_units`; totals are sums over active leases only.

### REQ-3503: Hub screen

- Behavior: `/app/leasing` (route name `module-leasing` kept) shows summary cards (active, expiring in 30 days, monthly rent total, deposits held, vacant units), status and expiry filters, a search box, and the lease table (tenant, property and unit, term, monthly rent, days remaining, status). A row links to the unit detail screen. Expiring in 30 days or fewer is flagged with text, not color alone; an active lease past `end_on` shows "Expired, still active".
- Acceptance criteria: loading, empty (with a link to Listings), and error states with retry; a failed summary does not hide the table and a failed list does not hide the summary; filter and search changes send one request each (search debounced) and ignore stale responses; the table sits in a labeled, focusable scroll region (`tabindex="0"`, `role="region"`, `aria-label`) with no page-level overflow at 320 px; the h1 is "Leasing"; Phase 30 design system and Phase 34 nav only; no new dependency.

### REQ-3504: Nav and docs

- Behavior: the Leasing nav item is `live`; `ModulePlaceholderView` no longer serves `/app/leasing`; docs index and status lines are updated; the "Leasing" Phase 32 spec cross-links here.
- Acceptance criteria: nav unit tests and the Phase 34 e2e axe and overflow scan pass with the Leasing route in the list of scanned pages.

### REQ-3505: Journey

- Behavior: end-to-end: create two leases (one fixed-term ending in under 30 days, one month-to-month), open the hub, see summary and flags, filter to expiring, search a tenant, open a row to the unit, end the lease, return and see it under Ended.
- Acceptance criteria: new e2e spec passes with the full e2e suite run serially.

## Non-Functional Requirements

### NFR-3501: Performance

- Behavior: list and summary use aggregate or single queries.
- Acceptance criteria: a test with 200 leases asserts a bounded query count (not growing with lease count).

### NFR-3502: Bundle size

- Behavior: no new dependency.
- Acceptance criteria: gzip index size grows by less than 2 percent.

## Errors, Data, and State

No state changes. Failure modes: a failed list or summary request shows its own error with retry; a deleted or archived unit's lease row still links to a screen that handles it (the unit detail screen already shows not-found). Stale responses (rapid filter changes) are discarded by request token.

## Financial Constraints

- Formulas: `monthly_rent_total = sum(monthly_rent)` and `deposits_held_total = sum(security_deposit)` over active leases; `days_remaining` as in Phase 32.
- Units and periods: USD per month for rent; USD one-time for deposits; dates are calendar days.
- Defaults and benchmarks: none.
- Estimate and disclaimer requirements: the screen states that figures are owner-entered records for tracking, not accounting, legal, or tax records.

## Testing and Validation

Per-unit test-first. Backend `cd backend && .venv/bin/python -m pytest tests/`, root `backend/.venv/bin/python -m pytest tests/`, frontend `type-check`, `lint`, `test:unit`, `build`, then one serial full `test:e2e` on the integration branch (parallel e2e runs collide on ports and the shared DB). Backend boundary tests: windows at 0, 29, 30, 31, 90, 91 days; month-to-month; ended; cross-owner; empty database.

## Risks and Open Questions

- OQ1 (default proposed): the vacant-units card links to Listings rather than showing a vacant-units list. A list endpoint would add scope; confirm.
- OQ2 (default proposed): expiring windows are fixed at 30, 60, and 90 days, not user-defined.
- OQ3 (default proposed): `q` searches tenant and property name only, not email, phone, or notes.
- Risk: route order (`/leases/summary` vs `/leases/{lease_id}`) can silently misroute; covered by a summary test.
- Risk: units in the parallel plan share the API contract above; drift is caught by the reviewer and the e2e unit.
