# Phase 32 Leasing Module Specification

## Status

Approved (2026-12-28)

Related: the portfolio-wide Leasing hub is specified in [Phase 35 Leasing hub](phase-35-leasing-hub-spec.md).

## Problem and Goals

Phase 31 records properties, units, and listings. A unit that is rented has no record of who rents it, for how long, or at what rent. Phase 32 adds a lease record on a unit, as the first step toward rent and maintenance modules. Estimates and records support decisions; this is not legal advice or a legal lease document.

## Scope

### In scope

- A lease on a unit: tenant name and contact, term (fixed dates or month-to-month), monthly rent with change history, security deposit, notes.
- Create a lease directly on a vacant unit, or from an active listing (which ends as rented in the same step).
- End a lease (completed or terminated), which frees the unit.
- A lease section on the unit detail screen, and a Create lease from this listing action on an active listing.

### Out of scope

- Tenant accounts, applications, screening, payments, rent schedules, late fees, documents, auto-renewal, auto-expiry, notifications, public pages.

## Users and Scenarios

Single owner (local mode, owner id via `_deal_owner_id`). Scenarios: rent out a never-listed unit; rent a listed unit; raise rent mid-term; end a lease early; view lease history for a unit.

## Assumptions and Decisions

- D1: Lease lives on a unit; tenant is embedded fields (name, email, phone), not a table.
- D2: One active lease per unit, enforced by a partial unique index (`status = 'active'`).
- D3: Creating a lease requires an unarchived unit of an unarchived property and unit status `vacant` or `listed`. If the unit has an active listing, the listing ends as `rented` in the same transaction. The unit becomes `leased`.
- D4: Ending a lease sets the unit `vacant` in the same transaction.
- D5: Money is float dollars (`Money`), dates are `date`, instants naive UTC, as in Phase 31.
- D6: Term: `month_to_month` true means `end_on` is null; otherwise `end_on` is required and after `start_on`. Expiry is displayed (`days_remaining`) and never ends a lease automatically.
- D7: Rent changes mirror listing rent history: a change appends a row (old, new, changed_on); edits are last-write-wins.
- D8: Archiving a property or unit is blocked while it has an active lease (409).
- D10 (ruling, 2026-12-28): found by L4 review: a post-end prompt would always return 409, so the entry point is the active listing, not the ended one. Cost if wrong: a unit ended as rented by hand has no lease record until the owner marks it vacant and creates one.
- D9: Manual unit status change to `leased` stays blocked; `leased` is set only by creating a lease (or ending a listing as rented, as in Phase 31).

## API Contract (binding for parallel units)

All responses use the existing `_envelope`; errors use `HTTPException(detail={"code": ...})`.

| Route | Purpose | Errors |
|---|---|---|
| `POST /units/{unit_id}/leases` | create lease | 404 `NOT_FOUND`; 409 `UNIT_NOT_AVAILABLE`, `LEASE_ACTIVE`, `PROPERTY_ARCHIVED`; 422 validation |
| `GET /units/{unit_id}/leases` | lease history, newest first | 404 |
| `PATCH /leases/{lease_id}` | edit tenant, notes, deposit, term, monthly_rent | 404; 409 `LEASE_NOT_ACTIVE`; 422 |
| `POST /leases/{lease_id}/end` body `{reason: completed or terminated}` | end lease | 404; 409 `LEASE_NOT_ACTIVE` |

Lease JSON: `id, unit_id, tenant_name, tenant_email|null, tenant_phone|null, start_on, end_on|null, month_to_month, monthly_rent, security_deposit, status (active|ended), ended_on|null, end_reason|null, notes|null, days_remaining|null, rent_changes[{old_rent,new_rent,changed_on}], created_at`.

Limits: tenant_name 1 to 200 chars (trimmed); email at most 254; phone at most 40; notes at most 2000; monthly_rent greater than 0 and at most 1e12; deposit 0 to 1e12.

## Functional Requirements

### REQ-3201: Create a lease

- Behavior: per D3 and the contract.
- Acceptance criteria: valid create returns 201 and unit becomes `leased`; from an active listing the listing ends `rented`; archived property/unit, occupied unit, or existing active lease returns 409 with the codes above; invalid term or limits return 422; two simultaneous creates yield one success.

### REQ-3202: Edit a lease and change rent

- Behavior: PATCH per D6 and D7.
- Acceptance criteria: a rent change appends one history row and no row when the rent is unchanged; editing an ended lease returns 409.

### REQ-3203: End a lease

- Behavior: per D4.
- Acceptance criteria: unit becomes `vacant`; a second end returns 409; two simultaneous ends yield one success.

### REQ-3204: Lease history and archive guards

- Behavior: GET history; D8.
- Acceptance criteria: history lists active then ended; property/unit archive with an active lease returns 409 `ACTIVE_LEASE`.

### REQ-3205: Lease screens

- Behavior: lease card on unit detail (tenant, term, rent, deposit, days remaining, history), New lease and Edit forms, End lease dialog with confirmation, Change rent; a "Create lease from this listing" button on the active-listing card (the backend ends the listing as rented in the same step). Ending a listing manually as rented (Phase 31) shows no lease prompt, because the unit is then `leased` and D3 blocks creation.
- Acceptance criteria: Phase 30 design system only (tokens, shared components); form limits match the API; failed reload after a successful write is not reported as a failed write; double clicks send one request; h1 present in every state; axe clean at 320 and 1280 px.

### REQ-3206: Journey and docs

- Behavior: end-to-end journey list, lease, change rent, end; docs index and status lines updated.
- Acceptance criteria: new e2e spec passes with the full e2e suite.

## Non-Functional Requirements

### NFR-3201: Data and migrations

- Behavior: new migration 0009 after 0008, with partial unique index on active lease per unit; agents never run Alembic against the real database.
- Acceptance criteria: migration tests on a temp database cover upgrade and downgrade.

### NFR-3202: Bundle size

- Behavior: no new dependency.
- Acceptance criteria: gzip index size grows by less than 2 percent.

## Errors, Data, and State

Lease states: active then ended. Unit transitions per D3, D4, D9. Failure: conditional writes (`WHERE status = 'active'`) guard concurrent end; the unique index guards concurrent create.

## Financial Constraints

- Formulas: none beyond `days_remaining = end_on - today` (null for month-to-month, never negative; shown as 0 after expiry).
- Units and periods: USD per month; deposit one-time USD.
- Defaults and benchmarks: deposit defaults to 0.
- Estimate and disclaimer requirements: UI states that records are for tracking and are not a legal lease.

## Testing and Validation

Per-unit test-first, backend `cd backend && .venv/bin/python -m pytest tests/`, root `backend/.venv/bin/python -m pytest tests/`, frontend vitest, type-check, lint, build, e2e (with `NODE_USE_SYSTEM_CA=1` where needed).

## Risks and Open Questions

- Parallel units share the API contract above; drift is caught by the reviewer and the e2e unit.
- Owner confirm: lease end reason set (completed, terminated) and no renewal flow in v1.
