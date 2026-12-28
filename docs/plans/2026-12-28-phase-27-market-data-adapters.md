# Phase 27 Market Page and MarketDataProvider Adapters Implementation Plan

## Goal

Add a read-only `MarketDataProvider` interface with a RentCast adapter, a gated `POST /api/v1/market/lookup` with an in-memory TTL cache, and a live `/app/market` page. No migration, no dependency, no deal writes.

## Source Specification

- `docs/specs/phase-27-market-data-adapters-spec.md`

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `backend/app/services/providers/market.py` | `MarketFigure`, `MarketSnapshot`, Protocol, `RentCastMarketAdapter` | Create |
| `backend/app/services/providers/market_cache.py` | Locked TTL cache, hourly counter, per-address locks | Create |
| `backend/app/routers/v1/market.py` | Lookup route and gates | Create |
| `backend/app/routers/router.py` | Register market router | Edit |
| `backend/app/routers/v1/providers.py` | `market_cache.clear()` hook after key put/delete, consent off | Edit |
| `backend/tests/test_market_*.py` | Backend tests | Create |
| `frontend/src/api/client.ts` | `lookupMarket` and types | Edit |
| `frontend/src/views/MarketView.vue` | Market page | Create |
| `frontend/src/workspaceNav.ts`, `frontend/src/router/index.ts` | Nav `live`, real route | Edit |
| `frontend/src/views/__tests__/MarketView.spec.ts`, router and shell specs | Unit tests | Create/Edit |
| `frontend/e2e/phase27-market.spec.ts` | Journey and axe | Create |

## Ordered Tasks

### Task 1: Interface, figures, adapter

- Requirements: REQ-2801, REQ-2803
- Dependencies: none
- Files: `market.py`, `tests/test_market_adapter.py`
- Steps: tests first for mapping, nulls, per-section `as_of`, minimum top-level `as_of`, stop codes; then implement.
- Tests and expected results: all adapter tests pass; no RentCast import outside the adapter module.

### Task 2: Cache, counter, concurrency

- Requirements: REQ-2804, REQ-2808
- Dependencies: Task 1
- Files: `market_cache.py`, `tests/test_market_cache.py`
- Steps: injected clock; TTL 24 h, 50 entries, normalized key, hourly limit 20, per-address locks.
- Tests and expected results: TTL, eviction, normalization, concurrency tests pass.

### Task 3: Endpoint, gating, stale serving, hooks

- Requirements: REQ-2802, REQ-2805, REQ-2807, NFR-2801, NFR-2802
- Dependencies: Tasks 1, 2
- Files: `routers/v1/market.py`, `router.py`, `providers.py`, `tests/test_market_api.py`
- Steps: gate order, limit, partial and stale serving, deal-unchanged, log capture, no-writer static test, clear hooks.
- Tests and expected results: new tests and existing `test_provider_settings.py` pass unchanged.

### Task 4: Client and Market page

- Requirements: REQ-2806, NFR-2803
- Dependencies: Task 3
- Files: `client.ts`, `MarketView.vue`, `MarketView.spec.ts`
- Steps: tests for every state and label; implement; formatting only, no math.
- Tests and expected results: Vitest passes.

### Task 5: Nav and route

- Requirements: REQ-2806
- Dependencies: Task 4
- Files: `workspaceNav.ts`, `router/index.ts`, router and shell specs
- Steps: status `live`, route `module-deals-market` keeps its name.
- Tests and expected results: router and AppShell specs pass.

### Task 6: E2E authoring

- Requirements: REQ-2806, NFR-2803
- Dependencies: Task 5
- Files: `phase27-market.spec.ts`
- Steps: journey with mocked API plus axe; run only through a temporary isolated config on ports 5327/8327.
- Tests and expected results: spec passes in the isolated run.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-2801, REQ-2803 | 1 | `test_market_adapter.py` |
| REQ-2804, REQ-2808 | 2 | `test_market_cache.py` |
| REQ-2802, REQ-2805, REQ-2807, NFR-2801, NFR-2802 | 3 | `test_market_api.py` |
| REQ-2806, NFR-2803 | 4, 5, 6 | `MarketView.spec.ts`, router spec, e2e |

## Release Verification

- Exact commands: `cd backend && .venv/bin/python -m pytest tests/`; root `pytest tests -q`; frontend `type-check`, `lint`, `test:unit`, `build`.
- Expected results: all pass; `package*.json` and backend requirements unchanged.
- Data or migration checks: none; Alembic head unchanged (spec: no migration).
