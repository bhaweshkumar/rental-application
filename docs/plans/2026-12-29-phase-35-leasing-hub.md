# Phase 35: Leasing Hub Implementation Plan

## Goal

Ship REQ-3501 to REQ-3505, NFR-3501, NFR-3502: a read-only `/app/leasing` hub over existing leases, backed by `GET /leases` and `GET /leases/summary`. No migration, no new dependency.

## Source Specification

- `docs/specs/phase-35-leasing-hub-spec.md`

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `backend/app/repositories/lease_repo.py` | `list_hub` (filters, order, pagination, joined unit and property, total) and `summary` aggregates, both owner-scoped | Modify |
| `backend/app/routers/v1/leases.py` | `GET /leases` and `GET /leases/summary` (declared before any `/leases/{lease_id}` route), query validation, hub row shape | Modify |
| `backend/tests/test_leases_hub_api.py` | Boundary, ordering, owner isolation, 422, query-count tests | Create |
| `frontend/src/api/client.ts` | Types `LeaseHubItem`, `LeaseHubPage`, `LeaseSummary`; `listLeases(params)`, `getLeaseSummary()` | Modify |
| `frontend/src/views/LeasingView.vue` | Summary cards, filters, search, table, states | Create |
| `frontend/src/router/index.ts` | `module-leasing` points at `LeasingView.vue`, title and `section` | Modify |
| `frontend/src/workspaceNav.ts` | Leasing entry `status: 'live'` (and section if the registry requires one) | Modify |
| `frontend/src/views/__tests__/LeasingView.spec.ts` | View unit tests | Create |
| `frontend/src/components/__tests__/AppShell.spec.ts`, `frontend/src/__tests__/` nav specs | Update any assertion that treats Leasing as a placeholder | Modify |
| `frontend/e2e/phase35-leasing-hub.spec.ts` | Journey (REQ-3505) | Create |
| `frontend/e2e/phase34-nav.spec.ts` | Add `/app/leasing` to the scanned pages | Modify |
| `docs/README.md`, `docs/specs/phase-32-leasing-module-spec.md` | Index entry and cross-link | Modify |

## Ordered Tasks

Tasks A and B run in parallel (disjoint files; the API contract in the spec is binding). Task C waits for both.

### Task A: Backend hub endpoints

- Requirements: REQ-3501, REQ-3502, NFR-3501
- Dependencies: none (AIDLC unit M1A)
- Files: `lease_repo.py`, `leases.py`, `test_leases_hub_api.py`
- Steps:
  1. Write failing API tests: default active-only; `status=all`/`ended`; `expiring_within` at 0, 29, 30, 31, 90, 91 days; month-to-month excluded; ended excluded; `q` on tenant and property name, case-insensitive; order per D4; `limit`/`offset`/`total`; 422 for `limit=0`, `limit=101`, `expiring_within=45`, `q` of 101 chars, bad `status`; cross-owner isolation; `/leases/summary` not captured as an id; summary fields per D6 including `expired_active`, `vacant_units` (archived and deleted excluded), totals over active only, all zeros when empty; query count does not grow between 5 and 50 leases.
  2. Add repository methods with one joined query for the page (lease, unit, property), one count, one batched `rent_changes_for`; summary with aggregate queries.
  3. Add both routes; reuse `lease_out` and add `unit` and `property` objects per D2; use `_today()`.
- Tests and expected results: `cd backend && .venv/bin/python -m pytest tests/test_leases_hub_api.py -q` passes; `cd backend && .venv/bin/python -m pytest tests/ -q` passes; no Alembic file added (`git diff --stat` shows none under `backend/alembic/`).

### Task B: Hub screen and nav

- Requirements: REQ-3503, REQ-3504, NFR-3502
- Dependencies: none for coding (uses the spec contract; mock the API in unit tests)
- Files: `client.ts`, `LeasingView.vue`, `router/index.ts`, `workspaceNav.ts`, `LeasingView.spec.ts`, nav and shell specs
- Steps:
  1. Write failing view tests: renders summary and rows; each filter and debounced search sends one request; stale response is ignored; failed summary keeps the table and failed list keeps the summary, each with retry; empty state links to Listings; rows link to `unit-detail`; 30-day flag has text; "Expired, still active" label; scroll region has `tabindex="0"`, `role="region"`, `aria-label`; h1 is "Leasing"; disclaimer text present.
  2. Add client types and functions; build `LeasingView.vue` with Phase 30 components and tokens, `.table-wrap` pattern from `ReportsView.vue`; wire route and nav `live`.
  3. Update shell and nav specs that treated Leasing as a placeholder.
- Tests and expected results: from `frontend/` with `NODE_USE_SYSTEM_CA=1`: `npm run test:unit` passes, `npm run type-check` clean, `npm run lint` 0 errors, `npm run build` ok, gzip index growth under 2 percent.

### Task C: Journey, scan, docs

- Requirements: REQ-3504, REQ-3505
- Dependencies: Tasks A and B merged
- Files: `phase35-leasing-hub.spec.ts`, `phase34-nav.spec.ts`, `docs/README.md`, Phase 32 spec
- Steps:
  1. Write the journey: two leases (one fixed-term ending in under 30 days, one month-to-month), hub shows summary and flag, filter to expiring, search a tenant, open a row, end the lease, hub lists it under Ended. Clean up created records so the shared DB stays usable by later specs.
  2. Add `/app/leasing` to the phase34 axe and overflow page list.
  3. Update docs index and add the Phase 32 cross-link.
- Tests and expected results: new spec passes alone; then one serial full `npx playwright test --workers=1` with 0 failed.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-3501 | A | `test_leases_hub_api.py` list, filter, order, 422, isolation tests |
| REQ-3502 | A | `test_leases_hub_api.py` summary tests |
| REQ-3503 | B | `LeasingView.spec.ts`; phase34 scan (Task C) |
| REQ-3504 | B, C | nav specs; docs diff |
| REQ-3505 | C | `phase35-leasing-hub.spec.ts` |
| NFR-3501 | A | bounded query-count test |
| NFR-3502 | B | build size comparison |

## Release Verification

- Exact commands: `cd backend && .venv/bin/python -m pytest tests/ -q`; `backend/.venv/bin/python -m pytest tests/ -q`; from `frontend/` with `NODE_USE_SYSTEM_CA=1`: `npm run type-check`, `npm run lint`, `npm run test:unit`, `npm run build`, `npx playwright test --workers=1` (run alone, ports 4173 and 8000 free).
- Expected results: all green; 0 lint errors; e2e 0 failed.
- Data or migration checks: none. No migration is added; `git diff --stat main...HEAD -- backend/alembic` is empty.
