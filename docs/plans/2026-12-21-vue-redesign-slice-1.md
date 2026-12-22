# Vue Redesign Slice 1 Implementation Plan

**Status:** Approved v2 — approved by the user on 2026-12-21; Q-A yes, Q-B
squash, Q-C yes. Implementation may proceed.

## Goal

Make Vue the only UI: refactor `rental_platform/` into a framework-free
calculation package, expose it through FastAPI, remove Streamlit, and deliver a
Vue shell, guided home, and persistent evaluation through Financial Analysis.

## Source Specification

- `docs/specs/2026-12-21-vue-redesign-slice-1-spec.md` (REQ-VUE-01 to 12,
  NFR-VUE-01 to 04, ADR-1 to 5)
- `docs/requirements/rental-investment-platform.md`

## Execution order and gates

Phase A (safety net) → Phase B (calculation package and API) → Phase C
(Streamlit and legacy removal) → Phase D (Vue). Phase C starts only when the
Phase A and B exit checks pass. Each task ends with its tests green.

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `rental_platform/models/serialization.py` | `deal_from_record` moved out of `crm_service` | Create |
| `rental_platform/services/__init__.py` | Stop importing `api_client`; export calc modules only | Modify |
| `rental_platform/services/profit_first_service.py` | Receives cents-allocation math from the page | Modify |
| `rental_platform/services/{api_client,portfolio_sources,settings_service,data_integration_service}.py` | Streamlit-era glue | Delete |
| `rental_platform/services/crm_service.py` | JSON persistence removed; status helpers kept only if used by the API | Modify or delete |
| `rental_platform/services/comparison_service.py` | Keep `rank_comparisons`; remove file loading | Modify |
| `rental_platform/services/analysis_history.py` | Repoint to `models/serialization.py` | Modify |
| `rental_platform/pages/`, `rental_platform/session/`, `app.py`, `.streamlit/` | Streamlit UI | Delete |
| `tests/` AppTest and page files, `wizard_runner.py`, `market_wizard_runner.py` | Streamlit tests | Delete after port |
| `tests/conftest.py` | Remove Streamlit stub fixture | Modify |
| `tests/test_local_service_scripts.py`, `scripts/` launchers | Rewrite for uvicorn + Vite | Modify |
| `requirements.txt`, `backend/requirements.txt` | Drop streamlit/pandas/altair; add numpy, numpy-financial to backend | Modify |
| `backend/app/routers/v1/calc.py` | Calculation endpoint(s) | Create |
| `backend/app/config.py`, `auth/dependencies.py` | `local_auth_disabled` flag and hosted-mode refusal | Modify |
| `backend/app/routers/v1/deals.py`, `local_deal_source.py`, legacy models | Remove import path | Modify / Delete |
| `backend/alembic/versions/*_drop_legacy_import.py` | Drop `legacy_*` tables | Create |
| `.gitignore` | Ignore `backend/*.db` | Modify (after Q-A) |
| `frontend/` | Vue 3 + TS + Vite app, tests | Create |
| `AGENTS.md`, `README.md`, `PRODUCT.md`, `DEVELOPMENT_PLAN.md` | Remove Streamlit descriptions | Modify |
| `docs/specs/README.md`, `docs/plans/README.md`, superseded spec/plan status lines | Index and status | Modify |

## Ordered Tasks

### Phase A: Safety net

#### Task 1: Baseline and coverage matrices (no code changes)

- Requirements: REQ-VUE-04 to 08, NFR-VUE-02; assumptions A-2 to A-4
- Dependencies: none
- Steps:
  1. Run `pytest tests/` and `cd backend && pytest tests/`; record pass/fail
     per file so later breakage is attributable.
  2. Build the field matrix: requirements-doc fields versus `DealProfile`
     fields (home or "no home"). Record in the spec.
  3. Build the metric matrix: each REQ-VUE-08 metric versus the service function
     that produces it, or "not produced".
  4. Read `PUT /deals/{id}` and `POST /deals` behavior: revision, idempotency,
     validation, what `deal_data` accepts.
  5. Check whether `numpy`, `numpy-financial` import in the backend
     environment.
- Tests and expected results: matrices appended to the spec; baseline recorded.
  Stop and report if baseline fails in files unrelated to this work.

#### Task 2: Port Streamlit-only behavior into service and API tests

- Requirements: REQ-VUE-11, NFR-VUE-02
- Dependencies: Task 1
- Files: new tests under `tests/` for services
- Steps:
  1. From `test_phase2_workflow`, `test_phase3_workflow`,
     `test_phase3_profit_first_workflow`, `test_phase3_refinance_workflow`,
     `test_missing_purchase_pages`, and the render-free parts of
     `test_verdict_workflow`, extract boundary and unavailable-state
     assertions (unknown loan makes NPV/IRR unavailable, zero exit cap
     rejected, discount rate above 100% rejected, and similar) as tests that
     call services directly.
  2. Add tests for `market_service.set_vacancy_override` and for
     zero/negative denominators in underwriting and financing.
- Tests and expected results: new tests pass against current code with no
  production change.

#### Task 3: Move page-embedded money logic into services

- Requirements: REQ-VUE-11, ADR-5
- Dependencies: Task 2
- Files: `profit_first_service.py`, page math in `profit_first_allocator.py`,
  `tax_optimizer.py`, `proforma_generator.py`
- Steps:
  1. Move `_allocate_cents` and `_rounded_cents` into `profit_first_service`
     unchanged; page calls the service.
  2. Identify any other calculation in pages; move it to its service.
- Tests and expected results: Profit First outputs identical before and after
  for fixed inputs; new unit tests cover cent rounding sums.

### Phase B: Calculation package and API

#### Task 4: Make `rental_platform` framework-free and importable by backend

- Requirements: REQ-VUE-11
- Dependencies: Task 3
- Steps:
  1. Move `_deal_from_record` and `_market_assumptions` to
     `models/serialization.py`; repoint `analysis_history` and callers.
  2. Trim `services/__init__.py`.
  3. Make the package importable from `backend/` (repo root on the Python path
     via the launcher and pytest config, or an editable install; choose the
     smaller change after reading how the launcher scripts start the backend).
  4. Add `numpy`, `numpy-financial` to `backend/requirements.txt`.
  5. Grep proves no `streamlit` and no `backend.app` import in
     `services/models/utils/constants`, except files slated for deletion.
- Tests and expected results: backend test imports `verdict_service` and calls
  `refresh_deal_calculations` on a fixture; all Phase A tests still pass.

#### Task 5: Evaluations API (inputs, validation, results)

- Requirements: REQ-VUE-02, 03, 08, 09, NFR-VUE-01, 02, 04; ADR-6
- Dependencies: Tasks 1, 4
- Files: `backend/app/routers/v1/evaluations.py`,
  `backend/app/models/schemas/evaluations.py`,
  `backend/app/services/evaluation_service.py`, router registration
- Contract (all under `/api/v1/evaluations`, existing response envelope):
  - `POST` `{name, address}` creates a `deals` row whose `deal_data` is
    `asdict(DealProfile())` with the address set and
    `other_details["evaluation"] = {name, current_step: "property"}`.
  - `GET` returns summaries `{id, name, address, current_step, complete,
    updated_at, revision}` newest first, plus `counts {total, incomplete}`.
    `complete` is true when the missing-field rules report nothing missing.
  - `GET /{id}` returns `{id, name, current_step, revision, inputs, results}`.
  - `PUT /{id}` takes `{expected_revision, current_step?, inputs}` where
    `inputs` is a Pydantic-validated partial of the editable fields (property,
    purchase price, financing mode and terms, income, expenses). It applies the
    inputs to the stored `DealProfile`, runs `refresh_deal_calculations`, saves
    with the existing revision compare-and-swap (409 on conflict), and returns
    the same shape as `GET /{id}`.
  - `POST /{id}/duplicate` creates a new deal with copied inputs and a new id.
  - `results` contains the `verdict_outputs` values, the financing outputs
    (loan amount, down payment, closing costs, monthly payment, annual debt
    service), missing fields per step, verdict status and reasons, and
    `engine_version`. Values are returned as the services produce them
    (ADR-5); unavailable values are `null`, never zero.
- Tests and expected results: regression of `results` vs direct service calls
  for 3+ fixtures (financed, 0% LTV, zero vacancy) and zero-denominator cases;
  422 for invalid inputs with field-level errors; 409 on stale revision;
  duplicate independence; ownership scoping; list counts; under 500 ms; no
  traceback in errors.

#### Task 6: No-login local mode

- Requirements: REQ-VUE-10, NFR-VUE-04, ADR-4
- Dependencies: none (can run in parallel with Task 5)
- Steps:
  1. Add `local_auth_disabled` to settings; `get_current_user` returns the
     existing local principal when set; keep Origin check.
  2. Startup validation raises if the flag is set with hosted mode.
  3. Default bind 127.0.0.1 in the launcher.
- Tests and expected results: with flag on, unauthenticated request succeeds;
  with flag off, fails 401; flag plus hosted fails at startup.

**Phase B exit check:** both pytest suites green; calc endpoint regression green.

### Phase C: Removal

#### Task 7: Remove Streamlit

- Requirements: REQ-VUE-11, ADR-1
- Dependencies: Phase B exit check; Q-C answered
- Steps:
  1. Delete the files in the File Map marked Delete (pages, session, `app.py`,
     `.streamlit/`, AppTest tests and runners, Streamlit-era services and their
     tests).
  2. Remove the Streamlit stub fixture from `tests/conftest.py`.
  3. Remove `streamlit`, `pandas`, `altair` from requirements.
  4. Rewrite launcher scripts and `test_local_service_scripts.py` for uvicorn
     and Vite.
  5. Update `AGENTS.md`, `README.md`, `PRODUCT.md`, `DEVELOPMENT_PLAN.md`.
- Tests and expected results: `pytest tests/` and `cd backend && pytest tests/`
  pass; grep for `streamlit` returns only history and docs about the removal.

#### Task 8: Remove legacy import path

- Requirements: REQ-VUE-12
- Dependencies: Task 7; Q-B answered
- Steps:
  1. Remove the `/import`, `/legacy-mappings`, `/local-source` endpoints,
     `local_deal_source.py`, legacy models and repo code.
  2. Squash the five Alembic revisions into one initial revision generated from
     the remaining models (no `legacy_*` tables); delete the old revisions.
  3. Delete `backend/rental_platform.db` (Task 9 untracks it) and recreate with
     `alembic upgrade head`.
  4. Update or delete related backend tests (including
     `test_legacy_import_migration`, `test_owner_scoped_import`,
     `test_task7_mapping_api`, `test_local_source_coordination`).
- Tests and expected results: `alembic upgrade head` on an empty path, then
  `alembic downgrade base`, then `upgrade head`; backend suite passes.

#### Task 9: Database file hygiene (Q-A approved)

- Requirements: NFR-VUE-04
- Steps: `git rm --cached backend/rental_platform.db`; add ignore rule; confirm
  `alembic upgrade head` creates a working database from empty.
- Tests and expected results: `git status` clean of the db; app starts on a
  fresh database.

### Phase D: Vue

#### Task 10: Scaffold and shell

- Requirements: REQ-VUE-01, NFR-VUE-03
- Dependencies: Task 6 (for live data later)
- Steps: Vite + Vue 3 + TS, Router, Pinia, PrimeVue, Vitest, Playwright,
  ESLint in `frontend/`; Vite proxies `/api` to FastAPI; routes `/`,
  `/evaluate/new`, `/properties`, `/evaluations/:id/:step`; shell with
  disabled nav items, breadcrumbs, evaluation header; README section for
  starting the app. API types generated from the FastAPI OpenAPI schema.
- Tests and expected results: Vitest shell render; Playwright nav, disabled
  items without links, no full-page reload.

#### Task 11: Autosave state machine

- Requirements: REQ-VUE-09
- Dependencies: Task 10
- Steps: states idle, dirty, saving, saved, failed; 800 ms debounce; flush on
  blur and step change; 409 prompts reload or overwrite; live-region status.
- Tests and expected results: Vitest per transition; failed save never says
  "Saved" and keeps the draft; fake timers verify the debounce.

#### Task 12: Home and My Properties

- Requirements: REQ-VUE-02, REQ-VUE-03
- Dependencies: Tasks 10, 11
- Steps: Home actions, counts, recent list, empty and error states; list,
  resume, duplicate (copy through the existing create endpoint); incomplete
  derived from missing-field results.
- Tests and expected results: Playwright for empty, backend-down, resume
  visibility, duplicate independence.

#### Task 13: Workspace steps 1–4

- Requirements: REQ-VUE-04 to 07
- Dependencies: Tasks 1, 11, 12
- Steps: forms per the field matrix; field errors from the API; step progress;
  navigation keeps data.
- Tests and expected results: Vitest bounds mirror backend; Playwright fill,
  leave, return, data persists.

#### Task 14: Financial Analysis step

- Requirements: REQ-VUE-08, NFR-VUE-01
- Dependencies: Tasks 5, 13
- Steps: call the calc endpoint after save; metric cards with explanation and
  inputs; unavailable and missing-input states; estimate disclaimer.
- Tests and expected results: displayed values equal Task 5 fixtures; error
  path keeps inputs.

#### Task 15: Restart, accessibility, performance

- Requirements: REQ-VUE-09, NFR-VUE-01, NFR-VUE-03, NFR-VUE-04
- Dependencies: Task 14
- Steps: E2E create, fill, restart backend, resume, compare results; DB path
  returns 404; axe on every route; keyboard-only walkthrough; record load and
  interaction timings.
- Tests and expected results: all pass; budgets met or deviations recorded.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-VUE-01 | 10 | Playwright nav, no reload |
| REQ-VUE-02 | 12 | Playwright home states |
| REQ-VUE-03 | 12 | Duplicate and resume E2E |
| REQ-VUE-04 to 07 | 1, 13 | Field matrix; step E2E; bounds tests |
| REQ-VUE-08 | 1, 5, 14 | Metric matrix; regression; E2E |
| REQ-VUE-09 | 11, 15 | State machine tests; restart E2E |
| REQ-VUE-10 | 6 | Flag on/off/hosted tests |
| REQ-VUE-11 | 2, 3, 4, 7 | Ported tests; grep; suites green |
| REQ-VUE-12 | 8 | Migration round trip; suite green |
| NFR-VUE-01 | 5, 15 | Latency and timing records |
| NFR-VUE-02 | 2, 5 | Regression tests; grep for formulas in `frontend/` |
| NFR-VUE-03 | 10, 15 | axe; keyboard pass |
| NFR-VUE-04 | 5, 9, 15 | Error-body test; DB 404; git status |

## Release Verification

- Exact commands:
  - `pytest tests/`
  - `cd backend && pytest tests/`
  - `cd backend && alembic upgrade head && alembic downgrade -1 && alembic upgrade head`
  - `cd frontend && npm run test:unit && npm run lint && npm run build`
  - `cd frontend && npx playwright test`
  - `grep -ri streamlit --include=*.py --include=*.txt --include=*.toml .`
    returns nothing outside docs and git history
- Expected results: all pass; backend and Vite start with the documented
  commands; no database file tracked in git.
- Data or migration checks: migration round trip on a copy of the database;
  none of the removed legacy tables referenced.
