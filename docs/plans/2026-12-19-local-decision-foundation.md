# Local Decision Foundation Implementation Plan

> **For agentic workers:** Use `executing-plans` or
> `subagent-driven-development` to execute this plan in reviewed increments.

**Goal:** Enable an individual investor to assess a US residential rental,
record a decision, and revisit its original inputs locally.

**Architecture:** Extend the existing Streamlit wizard and shared financial
services. Persist versioned assessments and immutable decision snapshots
through a loopback-only FastAPI backend. Local mode uses a per-installation
credential; hosted mode must not accept it.

**Tech stack:** Python, Streamlit, FastAPI, SQLModel, SQLite, Alembic, pytest.

**Source:** [Approved product specification](../specs/product-north-star-spec.md)
and [North Star](../product/north-star.md). This plan does not authorize implementation
until the user chooses to proceed.

## Design contracts

### Assessment

- Each assessment has an opaque ID, name, revision, archive state, and a
  versioned payload. Store an explicit unknown as `null`; do not infer missing
  values from zero or existing model defaults.
- Property-level data includes location, description, unit count, purchase
  price, monthly rent, monthly other income, and vacancy percentage. Blank
  other income is a visible zero assumption.
- Expense input is either an annual or monthly total, or itemized taxes,
  insurance, management, maintenance, HOA, utilities, and other expenses.
  Every itemized category must be entered, including explicit zeros, for
  pursue/pass. Never sum the aggregate and its components.
- Purchase mode is explicitly `cash` or `financed`. Financing uses principal
  derived from down payment or entered loan amount, annual rate, and term.
  Closing costs and rent-ready repairs are separately nullable amounts.
- Criteria default to $300 monthly cash flow and 1.20 DSCR, both editable.
  DSCR is not applicable for cash purchases.
- Price must be positive; entered rent, expenses, costs, and interest must be
  nonnegative. Vacancy must be between 0 and 100 inclusive. Unit count and loan
  term must be positive integers. A financed loan must have positive principal
  no greater than purchase price. Explicit zero rent and zero expenses warn.

### Evaluation and decision

- Reuse existing financial formulas. Convert all periods explicitly; retain the
  existing treatment of vacancy on gross rent plus other income.
- Return each result as available with value/unit, unavailable with missing
  reasons, or not applicable. A cash purchase has zero debt service and
  non-applicable DSCR. Unknown closing costs or repairs make initial cash and
  cash-on-cash return unavailable. Do not silently replace unknowns with zero.
- `pursue` and `pass` require the specification's core inputs. The decision
  action warns about explicit zero rent or expenses. `investigate_further`
  remains available with a displayed list of gaps.
- Save decision type, UTC timestamp, assessment revision, inputs, assumptions,
  criteria, results, warnings, and missing fields atomically as a snapshot.
  Snapshots are append-only. A later relevant edit marks the latest decision
  outdated; recording a new decision clears that state for the new revision.
- The frontend calculation service supplies results to persistence. The API
  validates the snapshot shape and decision-completeness rules independently.
  Stored outputs are estimates from the client, not authoritative lender
  determinations.

### Local access, persistence, and measurement

- Local and hosted modes are explicit, mutually exclusive settings. Fail closed
  when the mode, credential, or storage permissions are invalid. Local mode must
  never be enabled as a hosted authentication fallback.
- A launcher creates or opens a per-installation credential in a user-only
  directory and file; frontend and backend read it server-side. Never expose
  it to browser JavaScript, URLs, logs, or repository files. Protect every
  assessment, decision, import, and metrics endpoint; reject missing and
  incorrect credentials and untrusted browser-origin requests. Restrict local
  server binds to loopback. Document that a malicious process running as the
  same OS user is outside the protection of file permissions.
- Reuse a stable local owner identity for new deal records and keep the
  existing hosted ownership checks intact. Define the local identity without
  claiming it represents a globally unique investor.
- Revisions prevent a stale browser session from silently overwriting a newer
  assessment. The API returns a conflict and leaves the existing data unchanged.
- Archive rather than delete. Historical snapshots and metric counts remain.
  No first-release snapshot correction or permanent-deletion workflow is
  specified.
- Derive the local metric from decision snapshots, not separate telemetry.
  Group by UTC calendar month. Count the local profile once in a month with at
  least one qualifying snapshot; also report counts by decision type. No data
  leaves the device for analytics.
- Import legacy CRM JSON only upon explicit user action. Read without modifying
  the file; preserve original IDs, reject malformed records without replacing
  them with defaults, and report imported, duplicate, and failed records.
  Duplicate IDs must not overwrite assessments. Retrying an import must not
  create duplicates. Preserve unrecognized legacy fields for review.

## Prerequisites and baseline

- Work in the existing checkout without reverting unrelated changes.
- Confirm Python environments and run the existing frontend and backend suites
  before implementation. Record failures separately from regressions.
- The previous backend investigation observed a Python 3.15 import failure,
  a Passlib/bcrypt incompatibility with freshly resolved dependencies, and a
  timing-sensitive token assertion on Python 3.13. Reproduce current failures
  before attributing failures to this work; do not silently change auth behavior.
- A representative feature test run produced 49 passes and two setup errors:
  the `mocker` fixture was unavailable. Resolve the missing test fixture,
  either with existing pytest facilities or an approved test dependency, and
  rerun those tests before treating them as validated.
- Confirm the migration state of an existing local database before selecting
  any migration path. `create_all()` exists at app startup, so a database can
  contain tables without an Alembic revision. Never stamp or overwrite a
  user's database without verifying its schema and preserving a backup.

## Task 1: Versioned assessment and evaluation contracts

**Files:** `rental_platform/models/domain.py`,
`rental_platform/services/verdict_service.py`,
`rental_platform/services/underwriting_service.py`,
`rental_platform/services/financing_service.py`,
`tests/test_verdict_workflow.py`, `tests/test_underwriting.py`.

1. Write failing tests that distinguish `None` from `0` for rent, total and
   itemized expenses, closing costs, and repairs. Cover incomplete itemized
   categories, monthly/annual normalization, and no double counting when the
   input mode changes.
2. Introduce a versioned assessment representation with nullable inputs
   without changing the existing `DealProfile` defaults or breaking other
   pages. Add explicit adapters between the new representation and the existing
   domain where values are known; never use a model default as evidence that
   an investor supplied a value.
3. Write failing evaluation tests for cash, financed, zero-interest,
   negative-cash-flow, zero-denominator, missing acquisition-cost, and
   explicit-zero cases. Include boundary tests for vacancy and edited criteria.
4. Add a shared evaluation service that composes existing calculation helpers
   and returns explicit result states. Preserve existing legacy verdict
   functions and their callers unless a separately tested change is necessary.
5. Test the $300 and 1.20 thresholds at and immediately below their boundaries.
   Confirm cash assessments skip the DSCR criterion. Verify warnings and
   missing fields do not become fabricated numeric results.

**Check:** `python -m pytest tests/test_verdict_workflow.py tests/test_underwriting.py tests/test_financing.py`

## Task 2: Local credential and ownership boundary

**Files:** `backend/app/config.py`, `backend/app/main.py`,
`backend/app/auth/dependencies.py`, `backend/tests/conftest.py`,
`backend/tests/test_auth.py`, `README.md`; add narrowly scoped local access
and launcher modules and corresponding tests as needed.

1. Write failing tests for missing, incorrect, and valid local credentials;
   reject untrusted browser origins; reject local credentials in hosted mode.
   Verify existing password/JWT behavior remains unchanged in hosted mode.
2. Implement the approved user-only file provisioning and server-side
   credential transport. Create the file exclusively with restrictive
   permissions, validate pre-existing file ownership and permissions, handle
   concurrent creation, and fail visibly on invalid configuration. Do not
   print or commit credential contents.
3. Add a local principal mapped to a stable persisted owner. Ensure all new
   assessment and snapshot queries use that principal and all hosted queries
   retain existing user ownership checks.
4. Provide a launcher that binds local frontend and backend to loopback and
   shares only the credential file path between them. Reject unsafe local-mode
   configuration and document startup, permissions, and troubleshooting.
5. Test that local API protections apply to reads as well as writes, and that
   credentials and sensitive payloads are absent from error messages and logs.

**Check:** `cd backend && python -m pytest tests/test_auth.py`

## Task 3: Persistence, snapshots, and migration

**Files:** `backend/app/models/db/deal.py`,
`backend/app/models/db/deal_verdict.py`,
`backend/app/models/db/__init__.py`,
`backend/app/repositories/deal_repo.py`, `backend/alembic/versions/`,
`backend/tests/test_database.py`, `backend/tests/test_repositories.py`.

1. Add failing repository tests for save/reload of null and explicit zero,
   archive, stable snapshot contents, revision conflict, and owner isolation.
   Include a rollback test for a failure while recording a decision.
2. Add versioned assessment payload and immutable snapshot persistence. Use a
   single transaction for the decision snapshot and relevant revision check;
   never treat a failed transaction as success. Include timestamps in UTC.
3. Add an Alembic migration and tests against both a migrated database and a
   representative existing SQLite schema with data. Verify all existing rows
   and historical verdicts survive. Handle the `create_all()`/unversioned
   baseline explicitly; fail with recovery guidance rather than guessing.
4. Keep old verdict records readable. Do not reinterpret their zero-valued
   fields as known inputs or migrate them into invented decisions.

**Check:** `cd backend && python -m pytest tests/test_database.py tests/test_repositories.py`

## Task 4: Assessment API and local client

**Files:** `backend/app/routers/router.py`, `backend/app/models/schemas/`,
`backend/app/repositories/deal_repo.py`, `backend/tests/`,
`rental_platform/services/`, `tests/`.

1. Write failing API tests for create, list, read, revision-checked update,
   archive, record decision, and list decision history. Test invalid payloads,
   missing inputs, unauthorized requests, wrong owner, and stale revisions.
2. Add versioned request/response schemas and assessment routes under
   `/api/v1`. Use the existing response-envelope and error-handler patterns.
   Document routes and the revision-conflict response in generated OpenAPI.
3. Validate decision completeness server-side, including explicit zeros and
   itemized fields. Incomplete pursue/pass returns a validation error with
   field-level gaps; investigate further stores the gaps.
4. Add a small frontend API client using an existing dependency or the Python
   standard library. Read the local credential server-side, use timeouts, and
   distinguish unavailable backend, validation, and revision-conflict errors.
   Never write assessment data directly to the database from the frontend.
5. Add client tests for success, timeout, malformed response, and conflict.
   Keep error messages actionable and free of credentials.

**Checks:** `cd backend && python -m pytest tests/` and
`python -m pytest tests/test_verdict_workflow.py` from the repository root.

## Task 5: Wizard and decision workflow

**Files:** `rental_platform/pages/deal_verdict_wizard.py`,
`rental_platform/pages/components/verdict_summary.py`,
`rental_platform/session/state_manager.py`, `app.py`,
`tests/test_deal_verdict_wizard.py`, `tests/test_wizard_integration.py`,
`tests/test_workflow_consistency.py`.

1. Add failing interaction tests for starting and resuming an assessment,
   selecting cash or financed mode, entering explicit zero, showing unknown
   fields, switching expense mode, and editing benchmarks.
2. Add save/resume and revision handling using the API client. Preserve
   wizard draft reseeding and shared session-state conventions. A failed save
   must leave the user's current draft visible and report the failure.
3. Render result states, explanations, assumptions, and warnings. Label
   unavailable values and DSCR for cash purchases correctly. Present manual
   decisions separately from computed criteria.
   When the existing FHA loan type is offered, show a reviewed occupancy and
   property-condition disclosure; do not present it as lender approval.
4. Test that incomplete pursue/pass is blocked, investigate further is saved
   with gaps, and editing after a saved decision marks it outdated. Test a
   restart/resume path against a test backend and temporary database.
5. Re-run existing cross-page tests to detect unintended changes to shared
   calculations, workflow state, and other pages. Cover the FHA disclosure
   when that loan type is selected.

**Check:** `python -m pytest tests/test_deal_verdict_wizard.py tests/test_wizard_integration.py tests/test_workflow_consistency.py`

## Task 6: Import and local measurement

**Files:** `rental_platform/services/crm_service.py`,
`rental_platform/pages/crm_funnel.py`, `backend/app/routers/`,
`backend/app/repositories/`, `tests/test_crm.py`, `backend/tests/`.

1. Write failing import tests with a valid legacy record, duplicate ID, unknown
   fields, malformed JSON, and a mixed valid/invalid batch. Verify the source
   file remains byte-for-byte unchanged and repeat import adds no duplicates.
2. Implement explicit import using a validating parser; do not reuse the
   existing `load_deals` silent error fallback for import. Report imported,
   skipped, and failed entries without exposing financial data in logs.
   Unrepresented historical values remain unknown rather than being inferred.
3. Write metric tests for multiple decisions in one UTC month, month boundary,
   multiple types, investigate-further with gaps, and archived assessments.
4. Derive local counts from snapshots. Return one active local profile at most
   per month and separate decision-type counts; never label this a cross-device
   or global investor total. Do not add analytics network calls.

**Checks:** `python -m pytest tests/test_crm.py` and the focused new backend
import and metric tests.

## Task 7: Release verification

1. Run `python -m pytest tests/` from the repository root.
2. Run `cd backend && python -m pytest tests/`.
3. In an isolated test database, exercise cash, financed, incomplete, resumed,
   edited-after-decision, import retry, archived, and month-boundary journeys.
   Confirm startup and `/health` use loopback and restart preserves snapshots.
4. Verify migration from an existing representative database and ensure the
   original backup remains intact. Verify credential and financial data do not
   appear in logs, documentation, or version control.
5. Document exact commands, results, known baseline failures, data migration,
   startup, and limitations in the relevant existing documentation. Do not
   claim the phase is complete if an acceptance gate fails.

## Requirement mapping

| Requirement | Tasks |
| --- | --- |
| FR-01 property and income | 1, 4, 5 |
| FR-02 expenses and assumptions | 1, 4, 5 |
| FR-03 cash and financing | 1, 4, 5 |
| FR-04 results and criteria | 1, 5 |
| FR-05 decisions and history | 1, 3, 4, 5 |
| FR-06 local persistence and control | 2, 3, 4, 6 |
| North Star measurement | 3, 4, 6 |
| Existing workflow and data preservation | 1, 3, 5, 6, 7 |

## Existing feature handoff

The [product specification's feature completion map](../specs/product-north-star-spec.md#feature-completion-map)
tracks all nine earlier features. Phase 1 addresses Feature 3's core cash and
financed workflow and Feature 4's underwriting and decision flow; it does not
rebuild existing capabilities or promise completion of later-phase features.

Phase 2 completes the manual market and rehab workflows (Features 1 and 2).
Phase 3 completes advanced financing and Features 5–7. Phase 4 expands the
manual lead pipeline (Feature 8). Phase 5 adds optional webhook automation and
data integrations (Features 8 and 9), including local-first operation where
practical. Each later phase needs reviewed requirements and its own plan.
