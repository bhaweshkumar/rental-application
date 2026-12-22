# UI/UX Redesign Implementation Plan

> **For agentic workers:** Execute these workstreams in reviewed increments
> using `executing-plans`. Write and run failing tests before implementation.

**Status:** Superseded on 2026-12-21 by the Vue redesign slice 1 plan. Originally approved 2026-12-20.

Superseded: Streamlit was removed (user decision 2026-12-21).
Do not start new Streamlit work from this plan. See the
[Vue redesign slice 1 plan](2026-12-21-vue-redesign-slice-1.md).

## Goal

Redesign the existing Streamlit application around a guided home, understandable
tools, durable analysis and decision history, and local activity.

## Source Specification

- [Approved UI/UX redesign specification](../specs/2026-12-20-ui-ux-redesign-spec.md)
- [Product direction](../specs/product-north-star-spec.md)
- [Local decision foundation](2026-12-19-local-decision-foundation.md)

## Architecture

Keep Streamlit rendering in `rental_platform/pages/`, reusable presentation
data and calculations in services, and durable backend state behind the
existing FastAPI/SQLModel repository boundary. Preserve JSON deal compatibility
until the user explicitly imports each record. Use an Alembic migration for new
backend records, with no change to existing financial formulas.

**Technology:** Python 3.13, Streamlit, FastAPI, SQLModel, Alembic, SQLite,
pytest, and Streamlit AppTest. No new dependency is required by this plan.

## Design execution

Use the project-local Impeccable skill alongside the approved specification.
Treat the dashboard and tools as task-oriented product interfaces: favor
familiar controls, restrained color, readable financial data, consistent
interaction states, and helpful empty and error states. Preserve the approved
light theme and guided-home layout. Inspect the rendered interface at the
specified viewport sizes and document accessibility limitations; do not
substitute automated checks for the required keyboard, screen-reader, and
usability reviews. Keep project data and reports local.

## Existing Constraints

- `app.py` registers a dashboard and twelve other pages. The dashboard is
  currently a placeholder.
- CRM and comparison currently read local `deals.json`; the backend separately
  stores deals and decision verdicts. The current wizard uses Streamlit session
  state and does not call `AssessmentApiClient`.
- The existing API client supports deal creation, updates, archive, and
  decisions; extend it rather than opening the database from Streamlit.
- `load_deals()` currently maps malformed JSON to an empty list. New dashboard,
  import, and status-write paths must use a strict read path so a damaged file
  is never overwritten or presented as a truly empty portfolio.
- `create_all()` runs at backend startup. An existing database may contain
  tables without an Alembic revision. Never stamp or modify such a database
  without schema verification, a backup, and explicit recovery guidance.
- Existing backend updates and decision methods commit internally. New
  multi-record operations must not use a helper that commits before the
  associated activity row is written.

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `app.py` | Navigation and shared shell | Modify |
| `rental_platform/pages/dashboard.py` | Guided home and activity preview | Modify |
| `rental_platform/pages/components/` | Shared page context and guidance | Extend |
| `rental_platform/pages/deal_verdict_wizard.py` | Guided workflow and save/decision actions | Modify |
| `rental_platform/pages/crm_funnel.py` | Pipeline, import, and source-aware status actions | Modify |
| `rental_platform/pages/property_comparison.py` | Source-aware saved deal comparison | Modify |
| Other existing files in `rental_platform/pages/` | Consistent page titles, guidance, and actions | Modify |
| `rental_platform/session/state_manager.py` | Current deal, draft, and explicit restore safeguards | Modify |
| `rental_platform/services/crm_service.py` | Strict JSON access and atomic local status activity | Modify |
| `rental_platform/services/api_client.py` | Typed local API calls and errors | Modify |
| `rental_platform/services/` | Source-aware summary and history adapters | Add focused modules |
| `backend/app/models/db/` | Analysis snapshot and activity records | Add models |
| `backend/app/repositories/deal_repo.py` | Owner-scoped, revision-checked transactions | Modify |
| `backend/app/routers/v1/deals.py` | Analysis, history, activity, import, and status endpoints | Modify |
| `backend/alembic/versions/` | Versioned non-destructive schema migration | Add migration |
| `tests/`, `backend/tests/` | Focused service, UI, API, and migration tests | Extend |
| `README.md` | Accurate local setup and user-facing navigation guidance | Modify |

## Data and API Contracts

These contracts define implementation boundaries, not a change to financial
calculations. Existing API routes and response envelopes remain compatible.

### Backend records

- `AnalysisSnapshot`: immutable `id`, `deal_id`, `assessment_revision`,
  `created_at` in UTC, and versioned JSON containing inputs, assumptions,
  results, result availability, warnings, and missing fields. Store unknown
  values as `null`; do not synthesize missing financial values from defaults.
- `ActivityEvent`: immutable `id`, owner-scoped `deal_id`, UTC `created_at`,
  `event_type` (`analysis_saved`, `decision_recorded`, or `status_changed`),
  source-record ID where applicable, and old/new status for status changes.
  Store only metadata needed for the timeline.
- Add a nullable analysis-snapshot reference to `DealVerdict`; old verdicts
  retain their values and are displayed without an invented link.
- Scope queries by the authenticated owner. Use stable IDs and uniqueness
  constraints to make client retries and imported events idempotent.
- For revision changes, use a conditional database update or equivalent
  transactional compare-and-swap, not a read followed by an unguarded write.
  Return `409` and preserve existing data for a stale revision.

### JSON compatibility and import

- Keep the existing top-level JSON list. Store newly recorded local
  status-change events in a reserved, versioned key inside each deal's
  `other_details`; give every event a stable UUID and UTC timestamp.
- Write the updated status and event in the same temporary-file-and-rename
  operation. If validation or writing fails, retain the prior file and surface
  an error. Read failures other than a missing file are errors, not empty lists.
- Import only after explicit user action. Map a legacy deal ID to one backend
  deal using owner plus legacy ID; enforce uniqueness. Preserve the original
  JSON bytes and unknown fields. Import existing event IDs once, with their
  original recorded timestamps.
- A duplicate or conflicting ID never overwrites a backend deal. Report
  imported, duplicate, and failed counts with record-level reasons. A repeated
  import does not add a deal or event. Never infer events from current status.
- Dashboard data identifies its source. When a deal has been imported, its
  backend record is the active record in the combined listing; the untouched
  JSON copy is not counted twice. Unimported JSON deals stay accessible.
  If the backend is unavailable and import status cannot be established, show
  the ambiguity and do not silently write a potentially stale JSON copy.

### API operations

All routes below are under `/api/v1`, use the existing authentication
dependency and response envelope, and reject other owners.

| Operation | Contract |
| --- | --- |
| `POST /deals/{id}/analyses` | Accept expected revision, client operation ID, and versioned snapshot payload; atomically save snapshot and activity. |
| `GET /deals/{id}/analyses` | Return saved snapshots newest first; paginate rather than silently truncating. |
| `GET /deals/{id}/analyses/{snapshot_id}` | Return one owner-scoped immutable snapshot or 404. |
| `POST /deals/{id}/decisions` | Accept a same-deal snapshot ID and expected revision; atomically write decision and event. Keep existing clients compatible. |
| `PATCH /deals/{id}/status` | Accept status, expected revision, and operation ID; atomically update status and write an event. |
| `GET /activity` | Return owner-scoped activity newest first, with stable tie-breaking and explicit pagination. |
| `POST /deals/import` | Accept explicitly selected, validated legacy records and their recorded events; return per-record outcomes and counts. |

Do not treat an omitted snapshot ID in a legacy decision as a newly linked
snapshot. The new UI must save the current analysis first, then record a
decision against that specific persisted snapshot.

## Ordered Tasks

### Task 1: Baseline and UI constraints

- **Requirements:** REQ-UI-01, REQ-UI-04, NFR-UI-01
- **Dependencies:** Approved specification.
- **Files:** `app.py`, `rental_platform/pages/`, `tests/`; read only.
- [ ] Run `python -m pytest tests/` from the repository root and
  `cd backend && python -m pytest tests/`; record failures before editing.
- [ ] Check the actual Streamlit version, navigation behavior, keyboard focus,
  and narrow-screen layout in a local browser. Record any platform limitation.
- [ ] Inventory every current page and its navigation target. Compare with
  REQ-UI-03 so no existing workflow is lost.
- [ ] Confirm the current database revision and take a backup before using a
  representative copy for migration tests. Never use a user's live database
  as a migration fixture.

### Task 2: Navigation, page context, and draft safety

- **Requirements:** REQ-UI-01, REQ-UI-03, REQ-UI-04, NFR-UI-01
- **Dependencies:** Task 1.
- **Files:** `app.py`, `rental_platform/session/state_manager.py`,
  `rental_platform/pages/components/`, `tests/test_app_bootstrap.py`,
  `tests/test_wizard_integration.py`, and new `tests/test_navigation.py`.
- [ ] Add failing AppTest cases proving that all current pages are reachable,
  Analyze opens the wizard, Advanced tools exposes each named tool directly,
  and navigation does not overwrite an unsaved draft.
- [ ] Add a failing case that starts a different deal with unsaved edits and
  verifies an explicit keep/discard decision precedes replacement.
- [ ] Replace the navigation groups with Home, Deals, Analyze, Advanced tools,
  Reports, and Settings. Share page context and tool-purpose text rather than
  duplicating business calculations.
- [ ] Run `python -m pytest tests/test_navigation.py tests/test_app_bootstrap.py
  tests/test_wizard_integration.py`; expect all tests to pass.

### Task 3: Backend migration and transaction boundaries

- **Requirements:** REQ-UI-05, REQ-UI-06, REQ-UI-07, NFR-UI-02
- **Dependencies:** Task 1.
- **Files:** `backend/app/models/db/`,
  `backend/app/repositories/deal_repo.py`, `backend/alembic/versions/`,
  `backend/tests/test_database.py`, `backend/tests/test_repositories.py`.
- [ ] Add failing repository tests for two immutable snapshots with `None` and
  `0`, decision-to-snapshot linkage, owner isolation, revision conflict,
  idempotent retries, UTC timestamps, and deterministic activity ordering.
- [ ] Inject a failure after inserting a snapshot, decision, or status change
  but before its event; assert neither record is committed. Exercise two
  sessions attempting the same revision and assert only one succeeds.
- [ ] Add the models, indexes, nullable historical decision link, and an
  Alembic revision whose `down_revision` is `9c1735d2a8f1`. Ensure the model
  registry imports the new tables before test database creation.
- [ ] Upgrade a migrated representative SQLite database containing deals and
  verdicts; assert original rows and values survive. Test a representative
  unversioned `create_all()` database on a copy: stop with recovery guidance
  rather than stamping or altering an unverified schema.
- [ ] Run `cd backend && python -m pytest tests/test_database.py
  tests/test_repositories.py`; expect all tests to pass.

### Task 4: Local JSON status activity and strict reads

- **Requirements:** REQ-UI-06, REQ-UI-07, NFR-UI-02
- **Dependencies:** Task 1.
- **Files:** `rental_platform/services/crm_service.py`,
  `rental_platform/pages/crm_funnel.py`, `tests/test_crm.py`,
  `tests/test_crm_funnel_page.py`.
- [ ] Add failing tests that update an unimported JSON deal's status and assert
  the status and one UUID/UTC event survive a reload while other fields and the
  top-level list shape remain intact.
- [ ] Simulate serialization, rename, and malformed-input failures. Assert the
  original bytes survive and the UI shows an error rather than success.
- [ ] Implement a strict read for the status and dashboard paths. Append the
  event under the reserved `other_details` key and write it atomically with
  the status; keep existing readers able to load the record.
- [ ] Run `python -m pytest tests/test_crm.py tests/test_crm_funnel_page.py`;
  expect all tests to pass.

### Task 5: Protected history, status, and import API

- **Requirements:** REQ-UI-05, REQ-UI-06, REQ-UI-07, NFR-UI-02
- **Dependencies:** Tasks 3 and 4.
- **Files:** `backend/app/routers/v1/deals.py`,
  `backend/app/routers/router.py`, `backend/app/models/schemas/`,
  `backend/tests/`, `rental_platform/services/api_client.py`,
  `tests/test_api_client.py`.
- [ ] Add failing API tests for each operation in the contract table, including
  missing credentials, wrong owner, malformed payload, invalid status,
  timeout, stale revision, duplicate operation ID, and mixed import results.
- [ ] Add tests proving that a decision cannot link to another deal's snapshot,
  a legacy decision with no link remains readable, and activity pagination
  returns all records without duplicates.
- [ ] Implement the routes and typed client methods using the existing
  envelope, authentication, error handlers, and repository transactions.
  Keep the existing decision request shape usable for existing clients.
- [ ] Import a batch containing a valid record, duplicate ID, conflicting ID,
  invalid record, unknown fields, explicit zero, and locally recorded event.
  Retry it; assert no overwrites or duplicate events and unchanged source bytes.
- [ ] Run `cd backend && python -m pytest tests/` and
  `python -m pytest tests/test_api_client.py tests/test_crm.py`; expect all
  tests to pass.

### Task 6: Snapshot, decision, and restore workflows

- **Requirements:** REQ-UI-01, REQ-UI-05, REQ-UI-06, NFR-UI-02
- **Dependencies:** Tasks 2 and 5.
- **Files:** `rental_platform/pages/deal_verdict_wizard.py`,
  `rental_platform/session/state_manager.py`,
  `rental_platform/services/api_client.py`,
  `tests/test_deal_verdict_wizard.py`, `tests/test_wizard_integration.py`,
  and new `tests/test_analysis_history.py`.
- [ ] Add failing AppTest and service cases for explicit save, two historical
  snapshots, separate decision linked to the chosen snapshot, stale decision
  display, read-only historical view, and explicit restore to an editable draft.
- [ ] Simulate a backend outage and a revision conflict. Assert the user's
  current draft remains visible and no success is reported.
- [ ] Wire save and decision actions through the API client. Saving an analysis
  persists the complete versioned evaluation; recording a decision uses its
  saved snapshot ID and applies existing completeness rules.
- [ ] Restart against a temporary backend database and verify the original
  snapshot values remain unchanged after editing and restoring the current deal.
- [ ] Run `python -m pytest tests/test_deal_verdict_wizard.py
  tests/test_wizard_integration.py tests/test_analysis_history.py`; expect pass.

### Task 7: Guided home, history, and source-aware deals

- **Requirements:** REQ-UI-02, REQ-UI-05, REQ-UI-06, REQ-UI-07
- **Dependencies:** Tasks 2, 4, 5, and 6.
- **Files:** `rental_platform/pages/dashboard.py`,
  `rental_platform/pages/crm_funnel.py`,
  `rental_platform/pages/property_comparison.py`,
  `rental_platform/services/`, new `tests/test_dashboard.py`,
  `tests/test_crm_funnel_page.py`, `tests/test_comparison_service.py`.
- [ ] Add failing tests for empty, populated, malformed JSON, backend
  unavailable, and partially available dashboard states. Verify counts name
  their source and imported JSON deals are not double-counted.
- [ ] Add failing tests for chronological activity, missing historical
  timestamps, opening a saved analysis and decision, explicit import, retry,
  and direct navigation from the dashboard to a tool.
- [ ] Implement the guided home and combined deal list. Keep unimported JSON
  records visible, identify them as local JSON, and show unavailable backend
  history as unavailable rather than empty.
- [x] Complete REQ-UI-06/07 concurrency protection: configure a canonical
  `LOCAL_DEALS_PATH`, serialize local writes and local-mode imports with a
  crash-released cross-process lock, and reject stale import selections.
  Verify both race orderings, source-path mismatches, and failure cleanup
  against temporary files/databases. Preserve hosted import behavior.
- [ ] Run `python -m pytest tests/test_dashboard.py tests/test_crm_funnel_page.py
  tests/test_comparison_service.py tests/test_analysis_history.py`; expect pass.

### Task 8: Redesign all remaining pages and tool guidance

- **Requirements:** REQ-UI-03, REQ-UI-04, NFR-UI-01
- **Dependencies:** Task 2; history links depend on Tasks 5 and 6.
- **Files:** All existing `rental_platform/pages/*.py` and directly related
  components and page tests.
- [ ] Add tests for each tool's purpose, required inputs, output description,
  current deal context, and direct entry. Include missing-input and unavailable
  result states.
- [ ] Apply consistent headings, grouped inputs/results, and next actions to
  Market, Acquisition and Rehab, Capital Markets, Underwriting, Proforma and
  DCF, Tax and Refinance, Profit Allocation, Comparison, Report, and Settings.
- [ ] Preserve every current field, input unit, calculation, warning, and
  session-state synchronization. Place optional detail behind disclosure
  controls only when it remains keyboard accessible.
- [ ] Run the directly affected page tests and
  `python -m pytest tests/test_workflow_consistency.py`; record any skips.

### Task 9: Release validation and documentation

- **Requirements:** All REQ-UI and NFR-UI requirements.
- **Dependencies:** Tasks 2 through 8.
- **Files:** `README.md`, relevant tests and approved specification.
- [x] Run `python -m pytest tests/` from the repository root and
  `cd backend && python -m pytest tests/`; report exact counts and skips.
- [x] Exercise an isolated restart journey: create deal, save two analyses,
  record a decision, edit, detect outdated decision, change status, restart,
  view history, restore a snapshot, import legacy JSON twice, and compare deals.
- [ ] Validate keyboard focus, labels, contrast, reduced motion, and the
  375/768/1024/1440 CSS-pixel layouts. Test a screen reader and record exact
  browser, assistive technology, outcomes, and any untested limitations.
- [ ] Observe one beginner and one experienced investor locating the guided
  start, identifying an advanced tool, and reopening an analysis and decision.
  Record failures and design changes; do not claim user testing if unavailable.
- [x] Update `README.md` with actual navigation, local startup, data sources,
  history, explicit import, and recovery guidance. Include the SDD declaration
  in any pull request with this spec and plan path.

## Requirement Mapping

| Requirement | Tasks | Acceptance evidence |
| --- | --- | --- |
| REQ-UI-01 | 1, 2, 6 | Page reachability and draft-preservation tests |
| REQ-UI-02 | 1, 7 | Empty, populated, and unavailable dashboard tests |
| REQ-UI-03 | 2, 8 | Tool guide and direct-entry tests |
| REQ-UI-04 | 2, 8 | Page interaction and cross-workflow tests |
| REQ-UI-05 | 3, 5, 6, 7 | Snapshot, decision, conflict, and restart tests |
| REQ-UI-06 | 3, 4, 5, 7 | Atomic activity, ordering, and local status tests |
| REQ-UI-07 | 3, 4, 5, 7 | Import retry, collision, source preservation tests |
| NFR-UI-01 | 1, 2, 8, 9 | Rendered responsive and accessibility checks |
| NFR-UI-02 | 3, 4, 5, 6, 7 | Ownership, transaction, error, and privacy tests |

## Release Verification

- Commands: `python -m pytest tests/` and
  `cd backend && python -m pytest tests/`.
- Expected: all tests pass, or pre-existing failures and skips are identified
  with exact evidence. No claim of complete acceptance while a required test or
  user validation remains unperformed.
- Data checks: retain the original legacy JSON bytes and representative
  database backup; verify no historical snapshots or events were invented.

### Latest implementation evidence

- `.venv/bin/python -m pytest tests/ -q --tb=short`: **795 passed,
  4 skipped**, 134 warnings.
- `cd backend && .venv/bin/python -m pytest tests/ -q --tb=short`:
  **126 passed**, 832 warnings.
- `git diff --check`: passed. Existing dependency deprecation warnings remain.
- The isolated API/AppTest restart journey covers two saved analyses, a
  decision becoming outdated after editing, status changes, history and
  restore after frontend restart, duplicate-safe import, and comparison.
- Concurrency regressions cover a local write preceding import and an import
  commit preceding a waiting local write, stale selections, mismatched source
  paths, failed commits, process termination, and writes through symlinks.
  Original JSON bytes remain unchanged on rejected writes/import retries.
- VS Code integrated browser (Electron 43.8.13, Chrome 150.0.7871.250,
  macOS): all 13 navigation destinations rendered without Streamlit exception
  elements or document-level horizontal overflow at 375, 768, 1024, and 1440
  CSS pixels. This check used an isolated, empty JSON source and unavailable
  backend; populated workflows are covered by automated integration tests.
- Home's primary action opens the guided wizard. The tool-guide disclosure
  opens with Enter, shows Streamlit's focus shadow, and tabs into its tool
  link. Reduced-motion emulation was exercised; the primary button uses white
  text on `#12635d`. These spot checks are not a full accessibility audit.
- Browser smoke checks also logged resource 404s and a `react-json-view`
  console error; a clean-console release gate is not claimed.
- Screen-reader testing and beginner/experienced-investor usability sessions
  have **not** been performed. Their checklist items remain open.
- No live database migration or modification was performed. Deployment still
  requires matching absolute `LOCAL_DEALS_PATH` values in both processes,
  backend credentials, and the documented backup/migration procedure.
