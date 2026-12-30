# Unit M1A: Leasing hub backend endpoints

- Goal: add GET /leases and GET /leases/summary per docs/specs/phase-35-leasing-hub-spec.md (REQ-3501, REQ-3502, NFR-3501, decisions D1-D8, API Contract). Plan Task A: docs/plans/2026-12-29-phase-35-leasing-hub.md.
- Scope files (only these may change): backend/app/repositories/lease_repo.py, backend/app/routers/v1/leases.py, backend/tests/test_leases_hub_api.py (new)
- Acceptance criteria:
  - Everything in plan Task A step 1 has a test that failed first (windows 0/29/30/31/90/91, month-to-month, ended, q, order, pagination, 422 cases, cross-owner, /leases/summary route order, summary fields incl. expired_active and vacant_units, empty db zeros, bounded query count).
  - Hub row = existing lease_out JSON plus unit {id,name} and property {id,name,address,archived}; response {items,total,limit,offset}.
  - No Alembic file, no schema change, no new dependency. Declare /leases/summary before any /leases/{lease_id} route.
  - Every read owner-scoped (use _owned / owner_of as existing code does).
- Test command: cd backend && /Users/bhawesh.kumar/LocalProjects/Personal/rental-application/backend/.venv/bin/python -m pytest tests/ -q
- Depends on: -
- needs-human: no
- Definition of done: criteria met, test command green (full backend suite), reviewer APPROVE.
