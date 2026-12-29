# Phase 31 Listings Module Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

## Goal

Add Property, Unit and Listing records (record only, single user, no public surface) with convert-from-deal, listing history and Phase 30 styled screens.

## Source Specification

- `docs/specs/phase-31-listings-module-spec.md` (approved 2026-12-28)

Architecture: three SQLModel tables, one repository and one service per concern (the service owns unit-status transitions), one FastAPI router, one Alembic migration `0008`. Frontend adds an API client block, a Properties area under the Listings nav entry, and a Convert action on closed deals. Follows the existing patterns in `deal_task.py`, `scenario_repo.py`, `tasks.py` and `InboxView.vue`.

Tech stack: FastAPI, SQLModel, Alembic, Vue 3, PrimeVue, Vitest, Playwright.

## Global Constraints

- Money is `Money` (float dollars, `ge=0`), never cents (spec D6).
- Instants are naive UTC. Calendar dates (`available_on`, `started_on`, `ended_on`) are `date` (same convention as `DealTask`).
- Owner scoping: every query filters by `user_id`; one repository access point per table (NFR-3102).
- Responses use `_envelope` from `app/routers/v1/deals.py`; the owner id comes from `_deal_owner_id`.
- Migration is additive; agents never run Alembic against the real database, only against a throwaway DB in tests.
- UI uses Phase 30 components (`PageHeader`, `DataToolbar`, `EmptyState`, `PageSection`, PrimeVue controls, tokens). Native selects use `ui-select`. No literal colors, px font sizes, radii or off-scale spacing (token scan must stay at zero).
- US English. Outputs are estimates; asking rent is owner-entered, not advice.
- Run: `cd backend && pytest tests/`; from `frontend/`: `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`, `build`, `test:e2e`; root `pytest tests/` (use `backend/.venv/bin/python -m pytest tests/`).

## Review Focus

1. Convert a closed multifamily deal whose unit mix expands past the cap (25 rows of up to 500 each, so up to 12,500 units): expect a clear 422, not a hang. Pinned in Task 5.
2. Two simultaneous "create listing" calls for one unit: exactly one succeeds, the other gets 409 (partial unique index). Pinned in Tasks 1 and 4.
3. Ending an already ended listing: 409, no state change. Task 4.
4. Archiving a property with an active listing: 409 listing the unit ids (D10). Task 3.
5. Converting a deal twice, and converting a non-closed or soft-deleted deal. Task 5.

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `backend/app/models/db/property.py` | `Property` table | Create |
| `backend/app/models/db/unit.py` | `Unit` table | Create |
| `backend/app/models/db/listing.py` | `Listing` and `ListingRentChange` tables | Create |
| `backend/alembic/versions/0008_properties_units_listings.py` | Additive migration | Create |
| `backend/app/repositories/property_repo.py` | Owner-scoped data access for all tables | Create |
| `backend/app/services/property_service.py` | Status transitions, listing lifecycle, days on market, conversion | Create |
| `backend/app/routers/v1/properties.py` | Routes; registered in `app/routers/router.py` | Create, Modify |
| `backend/tests/test_properties_*.py` | Migration, service, API tests | Create |
| `frontend/src/api/client.ts` | Property, Unit, Listing types and calls | Modify |
| `frontend/src/workspaceNav.ts`, `router/index.ts` | Listings entry live with Properties routes | Modify |
| `frontend/src/views/PropertiesView.vue`, `PropertyDetailView.vue`, `UnitDetailView.vue` | Screens | Create |
| `frontend/src/components/properties/` | `PropertyForm.vue`, `UnitForm.vue`, `ListingForm.vue`, `EndListingDialog.vue` | Create |
| Closed-deal view (`DealsView.vue` or the step view header) | Convert to property action | Modify |
| `frontend/e2e/properties.spec.ts`, `a11y.spec.ts` | Journey and 320/1280 axe | Create, Modify |
| `docs/specs/README.md`, `docs/plans/README.md` | Status lines | Modify |

## Ordered Tasks

### Task 1: Tables and migration

- Requirements: REQ-3101, REQ-3102, REQ-3104, NFR-3101.
- Dependencies: none.
- Files: the three model files, migration `0008`, `backend/app/models/db/__init__.py` exports, `backend/tests/test_properties_migration.py`.
- Interfaces produced:
  - `Property(id, user_id, deal_id: Optional[str], name, address, property_type: Optional[str], notes: Optional[str], archived: bool, created_at, updated_at)`; unique partial index on `deal_id` where not null (one property per deal, D3).
  - `Unit(id, property_id, user_id, label, beds: Optional[int], baths: Optional[float], sq_ft: Optional[int], status, target_rent: Optional[float], notes, archived, created_at, updated_at)`; unique `(property_id, lower(label))`; check `status IN ('vacant','listed','leased','offline')`.
  - `Listing(id, unit_id, user_id, asking_rent: float, available_on: date, channels: JSON list[str], description: Optional[str], status, started_on: date, ended_on: Optional[date], end_reason: Optional[str], created_at, updated_at)`; checks `status IN ('active','ended')`, `(status='ended') = (ended_on IS NOT NULL)`, `end_reason` in rented/withdrawn/expired or null; unique partial index on `unit_id` where `status='active'`.
  - `ListingRentChange(id, listing_id, asking_rent, changed_on: date)` for the REQ-3105 rent history.
- [ ] Step 1: write the failing migration test (pattern of `test_deal_tasks_migration.py`): upgrade to head on a temp DB creates the four tables and indexes, downgrade removes them, and inserting two active listings for one unit raises `IntegrityError`. Run `cd backend && pytest tests/test_properties_migration.py -v`; Expected: FAIL (tables missing).
- [ ] Step 2: create models and migration `0008` (`down_revision = '0007'`). Expected: PASS, and `pytest tests/` still green.
- [ ] Step 3: commit.

### Task 2: Repository and service core (status rules, days on market)

- Requirements: REQ-3102, REQ-3104, REQ-3105.
- Dependencies: Task 1.
- Interfaces produced (`property_service.py`):
  - `days_on_market(started_on: date, ended_on: Optional[date], today: date) -> int` (whole days, never negative).
  - `create_listing(db, *, user_id, unit_id, asking_rent, available_on, channels, description, today) -> Listing` sets the unit `listed`; raises `ListingConflict` when one is active, `InvalidState` when the unit is `leased` or `offline`.
  - `end_listing(db, *, user_id, listing_id, reason, today) -> Listing` applies D5 and D11: `rented` sets the unit `leased`, `withdrawn` and `expired` set `vacant`; raises `ListingNotActive` when already ended.
  - `set_unit_status(db, *, user_id, unit_id, status)` allows only `vacant<->offline` and `leased->vacant`; `listed` and `leased` come through listings only (D11 manual leased happens at end-listing).
  - `change_asking_rent(db, *, user_id, listing_id, asking_rent, today)` writes a `ListingRentChange` row.
- Repository (`property_repo.py`): owner-scoped `get`, `list`, `create`, `update`, `archive` per table; a duplicate label raises `UnitLabelTaken`. Header comment names the one place an owner filter is added later (NFR-3102).
- [ ] Step 1: write failing service tests: `test_days_on_market_same_day_is_zero`, `test_days_on_market_never_negative`, `test_create_listing_sets_unit_listed`, `test_second_active_listing_conflicts`, `test_end_listing_rented_sets_leased`, `test_end_listing_withdrawn_sets_vacant`, `test_end_already_ended_raises`, `test_asking_rent_must_be_positive`, `test_unit_label_unique_per_property_case_insensitive`, `test_rent_change_recorded_not_overwritten`. Run; Expected: FAIL (module missing).
- [ ] Step 2: implement repository and service. Expected: PASS.
- [ ] Step 3: commit.

### Task 3: Property and unit API

- Requirements: REQ-3101, REQ-3102, D10.
- Dependencies: Task 2.
- Routes (router prefix none, tag `properties`, pydantic bodies with `extra="forbid"`): `POST /properties`, `GET /properties?archived=&cursor=&limit=`, `GET /properties/{id}` (with units), `PATCH /properties/{id}`, `POST /properties/{id}/archive`, `POST /properties/{id}/restore`, `POST /properties/{id}/units`, `PATCH /units/{id}`, `POST /units/{id}/archive`, `POST /units/{id}/status`.
- [ ] Step 1: write failing API tests (fixture pattern of `test_deal_tasks_api.py`): `test_create_property_rejects_empty_name_or_address`, `test_list_excludes_archived_by_default`, `test_unit_beds_zero_allowed_negative_rejected`, `test_unit_sqft_zero_rejected`, `test_duplicate_unit_label_409`, `test_archive_blocked_with_active_listing_returns_409_with_unit_ids`, `test_other_users_property_404`, `test_list_is_paginated_and_uses_index`. Run; Expected: FAIL (404 route).
- [ ] Step 2: implement `properties.py` and register it in `router.py`. Expected: PASS.
- [ ] Step 3: commit.

### Task 4: Listing API

- Requirements: REQ-3104, REQ-3105.
- Dependencies: Task 3.
- Routes: `POST /units/{id}/listings`, `PATCH /listings/{id}` (asking rent, channels, description, available date), `POST /listings/{id}/end` body `{reason}`, `GET /units/{id}/listings` (newest first, each with `days_on_market` and `rent_changes`).
- [ ] Step 1: write failing tests: `test_create_listing_sets_unit_listed`, `test_second_create_409_and_index_blocks_direct_insert`, `test_end_listing_twice_409_no_change`, `test_end_rented_manual_leased`, `test_asking_rent_zero_rejected`, `test_past_available_date_allowed`, `test_history_newest_first_with_days_on_market`, `test_patch_rent_adds_history_row`, `test_listing_on_leased_or_offline_unit_409`. Expected: FAIL.
- [ ] Step 2: implement routes. Expected: PASS.
- [ ] Step 3: commit.

### Task 5: Convert deal to property

- Requirements: REQ-3103, D3, D4, D12, D13.
- Dependencies: Task 3.
- Route: `POST /evaluations/{deal_id}/convert-to-property` returns the property with units. Service `convert_deal(db, *, user_id, deal_id) -> Property`. More than 500 resulting units returns 422 (`TOO_MANY_UNITS`).
- Behavior: the deal must be owned, not soft-deleted and `closed`. Strategy `multifamily` expands `deal_data["multifamily"]["units"]` (label, count, monthly_rent) into units labeled `"<label> <n>"` (empty label falls back to "Unit"), with `target_rent` from `monthly_rent`. Every other strategy creates one unit "Unit 1" with `sq_ft` from the deal's property details. The property name comes from the deal address.
- [ ] Step 1: write failing tests: `test_convert_single_family_creates_one_unit`, `test_convert_multifamily_expands_counts_and_copies_rent`, `test_convert_unlabeled_row_uses_unit_fallback`, `test_convert_twice_409_with_existing_property_id`, `test_convert_non_closed_deal_409`, `test_convert_deleted_or_foreign_deal_404`, `test_convert_over_500_units_422`, `test_convert_leaves_deal_unchanged` (revision and deal_data equal before and after). Expected: FAIL.
- [ ] Step 2: implement. Expected: PASS; full `cd backend && pytest tests/` green.
- [ ] Step 3: commit.

### Task 6: Frontend client, navigation, routes

- Requirements: REQ-3106.
- Dependencies: Tasks 3 to 5 (API contract).
- Produces in `client.ts`: types `Property`, `Unit`, `Listing`, `ListingRentChange` and functions `listProperties`, `getProperty`, `createProperty`, `updateProperty`, `archiveProperty`, `restoreProperty`, `createUnit`, `updateUnit`, `archiveUnit`, `setUnitStatus`, `listUnitListings`, `createListing`, `updateListing`, `endListing`, `convertDealToProperty`.
- Nav and routes: `workspaceNav.ts` `listings` entry becomes `live`; routes `/app/listings` (name `module-listings`, kept), `/app/listings/:propertyId` (`property-detail`), `/app/listings/:propertyId/units/:unitId` (`unit-detail`). The placeholder route for `listings` is no longer generated.
- [ ] Step 1: update `router.spec.ts` and the nav tests first (failing): `/app/listings` resolves to `PropertiesView`, Listings is live in the nav, the two detail routes resolve. Run `npm run test:unit`; Expected: FAIL.
- [ ] Step 2: implement client, nav and routes with lazy views stubbed to a `PageHeader`. Expected: PASS, type-check and lint clean.
- [ ] Step 3: commit.

### Task 7: Property list and detail screens

- Requirements: REQ-3101, REQ-3102, REQ-3106.
- Dependencies: Task 6.
- Files: `PropertiesView.vue` (page header with lede, `DataToolbar` with search and archived filter, table, New property button, `EmptyState`, loading and error states), `PropertyDetailView.vue` (property header, units table with status tag, add unit, archive showing the D10 conflict), `PropertyForm.vue`, `UnitForm.vue`.
- [ ] Step 1: write failing mount tests (PrimeVue plugin installed): empty state renders with the `empty-state` class; list renders rows and the archived filter; create-property validation messages; archive 409 shows the unit ids and an "end the listing first" message; error state shows retry. Expected: FAIL.
- [ ] Step 2: implement views and forms with Phase 30 parts only. Expected: PASS; token scan at zero violations.
- [ ] Step 3: commit.

### Task 8: Unit detail and listing screens

- Requirements: REQ-3104, REQ-3105, REQ-3106.
- Dependencies: Task 7.
- Files: `UnitDetailView.vue` (status, listing history table with days on market and rent changes, active listing card), `ListingForm.vue`, `EndListingDialog.vue` (reason select; choosing `rented` shows the "unit will be marked leased" note per D11).
- [ ] Step 1: write failing tests: history newest first with days on market; New listing disabled while one is active; creating a listing updates the status tag; ending as `rented` shows the unit as leased; duplicate-create 409 shows an inline message; asking rent zero is blocked client-side. Expected: FAIL.
- [ ] Step 2: implement. Expected: PASS.
- [ ] Step 3: commit.

### Task 9: Convert action, e2e, docs

- Requirements: REQ-3103, REQ-3106, NFR-3101.
- Dependencies: Tasks 5 to 8.
- Files: Convert to property button on closed deals (disabled with a reason when not closed; links to the property when already converted), `e2e/properties.spec.ts`, `e2e/a11y.spec.ts` loop additions for `/app/listings`, a property detail and a unit detail, README status lines.
- [ ] Step 1: write a failing component test for the three Convert button states and the e2e journey: create and close a deal, convert, create a listing, end it as rented, check history and unit status. Expected: FAIL.
- [ ] Step 2: implement the button and finish e2e fixtures. Expected: PASS.
- [ ] Step 3: run the full gate and commit.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-3101 | 1, 3, 7 | Task 3 API tests, Task 7 mount tests |
| REQ-3102 | 1, 2, 3, 7 | label and numeric validation tests |
| REQ-3103 | 5, 9 | Task 5 conversion tests, e2e journey |
| REQ-3104 | 1, 2, 4, 8 | one-active index test, lifecycle tests |
| REQ-3105 | 2, 4, 8 | days-on-market and history tests |
| REQ-3106 | 6, 7, 8, 9 | empty, loading and error tests, axe loop |
| NFR-3101 | 1, 5, 9 | migration up and down test, deal unchanged test, full suites |
| NFR-3102 | 2 | single repository module with the owner-filter note |
| NFR-3103 | 3 | pagination and index tests; bundle size check in the gate |

## Release Verification

- `cd backend && pytest tests/`; root `backend/.venv/bin/python -m pytest tests/`.
- From `frontend/`: `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`, `build` (gzip index within 5 percent of the 104.33 kB baseline), `test:e2e`.
- Browser walkthrough of Properties, Property detail, Unit detail and the Convert action against a throwaway database, then delete it.
- Fresh `ecc:vue-reviewer` and `ecc:fastapi-reviewer` pass on the branch before merge; fix findings test-first; ask the user before merge and push.

**Confidence:** High on backend tasks (patterns exist and are cited), Medium on screen detail (settled while building against Phase 30 parts).
