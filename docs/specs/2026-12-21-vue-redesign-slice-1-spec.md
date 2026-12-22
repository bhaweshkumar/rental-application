# Vue Redesign Slice 1 Specification

## Status

Approved v2 — approved by the user on 2026-12-21, with Q-A yes, Q-B squash,
Q-C yes. Supersedes [UI/UX redesign](2026-12-20-ui-ux-redesign-spec.md), whose
Streamlit-only scope and its "replacing Streamlit is out of scope" rule no
longer hold.

## Problem and Goals

Investors need a workflow-oriented way to evaluate a rental property, save the
work, and resume it. The Streamlit app exposes calculation tools as separate
screens and keeps its state in Streamlit session state and local JSON files.

Goals of slice 1:

1. Replace Streamlit with a Vue 3 + TypeScript UI. Vue is the only UI.
2. Turn `rental_platform/` into a framework-free calculation package.
3. Expose the existing calculations through FastAPI.
4. Deliver a shell, guided home, and a persistent property evaluation through
   Financial Analysis.

Source: [Product redesign requirements](../requirements/rental-investment-platform.md).

## Scope

### In scope

- Vue 3, TypeScript, Vite, Vue Router, Pinia, PrimeVue in a top-level
  `frontend/` directory.
- Navigation: Home, Evaluate Property, My Properties. Other sections are
  visible but disabled, with no routes.
- Evaluation workspace steps: Property Details, Rental Income, Operating
  Expenses, Financing, Financial Analysis.
- Autosave with visible status, resume, duplicate.
- New FastAPI calculation endpoint over existing services.
- Local mode with no login.
- Removal of Streamlit: pages, session state, `app.py`, Streamlit tests,
  dependencies, launcher scripts.
- Trimming `rental_platform/` to the calculation package.
- Removal of the legacy JSON import path (greenfield, no legacy data).

### Out of scope

- Advanced tools in Vue (rehab/BRRRR, proforma/DCF, tax, refinance, Profit
  First, comparison, reports). Streamlit pages for these are deleted in slice 1
  and rebuilt in later slices; their calculations and tests remain. See the
  disposition table.
- Investment Decision step, new decision statuses, saved analysis history
  screens (backend support already exists).
- Property as a separate entity (see ADR-3).
- Hosted mode, PostgreSQL, multi-user authorization.
- New financial formulas, benchmarks, or recommendations.
- Decimal-safe arithmetic (see ADR-5).
- ECharts, until a slice needs a chart.

## Users and Scenarios

- **New investor:** starts an evaluation, enters inputs step by step, sees
  results with explanations.
- **Returning investor:** resumes an incomplete evaluation from Home or My
  Properties; data persists across restarts.
- **Comparing options:** duplicates an evaluation to test other financing.

## Decisions (ADR-style)

### ADR-1: Remove Streamlit; Vue is the only UI

- Decision: Delete all Streamlit code in slice 1, after the calculation API and
  ported tests are green. Not a strangler.
- Alternatives: strangler (run both); big-bang after full Vue parity.
- Rationale: greenfield, no customers [Evidence: user statement]. Dual UIs
  double maintenance for no user benefit.
- Trade-offs: advanced tools are unavailable in the UI until later slices;
  recoverable from git history; calculations and unit tests are retained.
- Risks: port gaps lose behavior. Mitigation: AppTest boundary assertions are
  ported to service tests first (Task 2).
- Reversibility: Easy (git). Blast radius: UI only. Status: proposed.

### ADR-2: Repository layout

| Option | Pros | Cons | Cost | Complexity | Reversibility |
| --- | --- | --- | --- | --- | --- |
| A. Keep `rental_platform` as calc package; delete pages/session/app.py; Vue in `frontend/` | Smallest diff; calc files and tests untouched | Backend must import a sibling package (path/packaging) | Low | Low | Easy |
| B. Move services/models into `backend/app/domain`; delete `rental_platform` | One package, one requirements file | Large import churn while "calcs unchanged" is the key constraint | Medium–High | Medium | Moderate |
| C. Monorepo `apps/` + `packages/` | Clean long-term | Breaks paths in alembic, CI, scripts, docs | High | High | Hard |

- Decision: A. Vue needs `package.json`/Vite, so a new top-level `frontend/`
  directory is required; embedding it in the Python package would mix toolchains.
  Revisit B only if packaging proves painful.
- Evidence: discovery found only `rental_platform/session/state_manager.py`
  imports Streamlit; services, models, utils, and constants are framework-free.
- Status: proposed.

### ADR-3: Evaluation persistence reuses existing `deals`

| Option | Pros | Cons | Cost | Complexity | Reversibility |
| --- | --- | --- | --- | --- | --- |
| A. Evaluation = existing `deals` row (`deal_data` JSON = `DealProfile`, `revision`) | No new tables or migration; reuses revision-based concurrency and tests | No separate Property entity; one deal is one property | Low | Low | Easy |
| B. New `property` + `evaluation` + `evaluation_input` tables | Matches requirements doc section 8 | Adds a fourth source of truth beside `deals`, `analysis_snapshots`, `deal_verdicts`; must replicate concurrency; needs migration | Medium–High | High | Moderate |

- Decision: A for slice 1. Multiple evaluations of one address are separate
  deals. A `Property` entity is introduced only when Compare or Portfolio needs
  it.
- Deviation: requirements doc section 8 says property and evaluation are
  separate entities. Recorded; revisit in the Compare slice.
- Evidence: `deals` already holds `deal_data`, `revision`, status, archived;
  `analysis_snapshots` are immutable (mutation listeners), so drafts cannot live
  there.
- Risk: a later Property split needs a data migration. Mitigation: no customer
  data exists.
- Status: proposed.

### ADR-4: No-login local mode

| Option | Pros | Cons | Cost | Complexity | Reversibility |
| --- | --- | --- | --- | --- | --- |
| A. `local_auth_disabled` setting makes `get_current_user` return the local principal; refuse to start if combined with hosted mode; bind loopback | One choke point; small | Non-browser local processes can call the API | Low | Low | Easy |
| B. Vite proxy injects the credential header | No backend change | Credential file handling in dev tooling; fragile | Medium | Medium | Easy |
| C. `dependency_overrides` in a local entrypoint | No production code change | Hidden override; easy to leave on | Low | Medium | Easy |

- Decision: A. Existing local mode requires a 0600 credential file plus an
  `X-Rental-Local-Credential` header that a browser cannot supply
  [Evidence: `backend/app/auth/dependencies.py` per discovery].
- Security: keep the localhost Origin check; bind 127.0.0.1; startup fails if
  `local_auth_disabled` is set while `deployment_mode` is `hosted`.
- Status: proposed.

### ADR-5: Floats stay; Vue never computes money

- Decision: Calculation services keep float arithmetic unchanged
  [user decision]. The API returns service values as-is; Vue formats for
  display only and never recomputes. Cents-based allocation (Profit First)
  moves into its service in a later slice, not into TypeScript.
- Deviation: requirements doc section 11 asks for decimal-safe arithmetic.
  Accepted deviation, recorded here.
- Risk: float rounding differences at display boundaries. Mitigation: one
  formatting helper; boundary tests in the services.
- Status: accepted by user.

### ADR-6: Stored shape stays `DealProfile`; evaluations API validates and calculates

- Decision: `deals.deal_data` keeps the existing `DealProfile` shape. A thin
  `/api/v1/evaluations` router validates editable inputs with Pydantic, applies
  them to the profile, runs `refresh_deal_calculations`, saves with the existing
  revision compare-and-swap, and returns inputs plus results on every call. Vue
  never reads or writes raw `deal_data`.
- Alternatives: (a) a new assessment-shaped document (`VersionedAssessment`
  fields) with a later converter to `DealProfile`; (b) raw `deal_data` access
  from Vue with a separate calc endpoint.
- Rationale: `DealProfile` is what snapshots, decisions, and the future advanced
  tools consume [Evidence: `analysis_history.make_snapshot`, `domain.py`]. The
  wizard path (`refresh_deal_calculations`) already supports 0% LTV; the
  `evaluate_assessment` path reports a zero loan as missing, so it is used for
  history snapshots later, not for live results [Evidence: `verdict_service`,
  `make_snapshot`].
- Trade-offs: financing is LTV (1–100%) or down payment only; all-cash is
  deferred because `get_missing_fields_for_step("financing")` flags a zero loan
  as missing [Evidence: Task 5 agent report]. Two evaluation functions remain
  until a later slice reconciles them. Each autosave marks existing decision
  records outdated (existing repository behavior; revisit in the History slice).
- Risk: `calculate_dscr` returns 0.0 when debt service is 0; the UI shows
  "no debt" for that case (presentation only). Reversibility: Easy.
  Blast radius: evaluations API only. Status: proposed.

## Assumptions

- A-1 [Evidence]: Calculation modules (financing, underwriting, brrrr, rehab,
  refinance, profit_first, proforma, dcf, tax, market, verdict) are
  Streamlit-free (grep).
- A-2 [Assumption]: `verdict_service.refresh_deal_calculations` produces the
  slice-1 metrics. Some metrics in REQ-VUE-08 (for example break-even
  occupancy, effective gross income) may not exist in services. Task 1 produces
  a coverage matrix; any metric without an existing service is excluded, not
  invented in the frontend.
- A-3 [Assumption]: `DealProfile` lacks some fields in the requirements doc
  (listing URL, condition, description, credit loss, estimated market value).
  Task 1 produces a field matrix. Fields without a home are deferred and need a
  spec amendment to add.
- A-4 [Assumption]: `PUT /deals/{id}` with `expected_revision` supports
  autosave. Task 1 confirms semantics and idempotency.
- A-5 [Evidence]: `backend/rental_platform.db` shows as modified in git status,
  so a database file is tracked in git. See Risks.

## Functional Requirements

### REQ-VUE-01: Application shell and navigation

- Behavior: Persistent shell with navigation, breadcrumbs, and an evaluation
  header when one is open.
- Acceptance criteria:
  - Home, Evaluate Property, and My Properties are routable and show the active
    section visually and in text.
  - Compare, Portfolio, Market Research, Reports, Settings are visible,
    labeled "not yet available", and have no routes.
  - Navigation does not reload the page.
  - The open evaluation's name and current step appear in the header.

### REQ-VUE-02: Home

- Behavior: Next-action-first overview from real saved data.
- Acceptance criteria:
  - "Evaluate a property" is always visible.
  - "Resume evaluation" appears only if an incomplete evaluation exists and
    opens the most recently updated one.
  - Counts: total and incomplete evaluations, from the backend.
  - Up to 5 recent evaluations link to their workspace.
  - Empty state explains the feature and offers the start action.
  - Backend failure shows "Could not load your evaluations" with retry, never
    an empty state.

### REQ-VUE-03: Create, resume, duplicate evaluations

- Behavior: Each evaluation is a `deals` record (ADR-3).
- Acceptance criteria:
  - Creating requires an evaluation name and a property address.
  - An evaluation has ID, name, status, created and updated timestamps,
    current step, and revision.
  - "Incomplete" is derived from existing missing-field rules, not stored.
  - Resuming opens the last step.
  - Duplicating creates a new record with copied inputs; the original is
    unchanged.
  - Multiple evaluations for one address are allowed.
  - No delete action.

### REQ-VUE-04: Property Details step

- Behavior: Capture property facts supported by `DealProfile`.
- Acceptance criteria:
  - Fields come from the Task 1 field matrix (address, asset type, state,
    square feet, units, purchase price, year built, and others only if the
    domain model has them).
  - Backend validates; the frontend shows returned field errors and applies the
    same bounds for immediate feedback.

### REQ-VUE-05: Rental Income step

- Behavior: Capture income inputs supported by the domain model.
- Acceptance criteria:
  - Monthly rent and vacancy percentage with labeled units and periods;
    per-unit rents only if the model supports them (matrix).
  - Vacancy shows whether it is a market default or a user override.

### REQ-VUE-06: Operating Expenses step

- Behavior: Capture recurring expenses separately from capital expenditures.
- Acceptance criteria:
  - Expense lines follow the asset-type rules in `verdict_service`.
  - Capital expenditure reserves, if modeled, are grouped and labeled as not
    operating expenses.
  - Overflow and invalid values surface the service's existing messages.

### REQ-VUE-07: Financing step

- Behavior: Capture financing for a conventional mortgage. All-cash purchases
  are deferred: the existing missing-field rules treat a zero loan as
  incomplete, so the API rejects 0% LTV (ADR-6).
- Acceptance criteria:
  - Mode: LTV percentage or down payment amount (existing wizard behavior),
    interest rate, term years, closing costs percentage.
  - When annual debt service is 0, DSCR is shown as "no debt", not 0.
  - Bounds appear in help text.
  - Text states that financing availability depends on property and borrower.
  - DSCR, FHA, seller, and custom financing are not offered.

### REQ-VUE-08: Financial Analysis step

- Behavior: Show service results with an explanation for each metric.
- Acceptance criteria:
  - Shows the metrics in the Task 1 coverage matrix, drawn from existing
    services (candidates: NOI, cap rate, monthly payment, DSCR, cash-on-cash,
    cash invested, cash flow).
  - Each result shows value, unit, period, a one-sentence explanation, and its
    inputs.
  - Missing inputs list what is needed; unavailable results say "unavailable",
    never zero.
  - Results are labeled as estimates for decision support.
  - Stale results are never shown as current; a calculating state is shown.
  - Calculation errors show the API message and keep inputs.

### REQ-VUE-09: Autosave and save status

- Behavior: No save button.
- Acceptance criteria:
  - Saves after an 800 ms debounce, on field blur, and on step change.
  - Status always visible: "Saving…", "Saved at HH:MM", "Not saved — retry".
  - Failed save keeps the draft and never shows "Saved".
  - A revision conflict (HTTP 409) prompts reload or overwrite.
  - Navigating between steps and reloading the browser keeps data; restarting
    the backend keeps data.

### REQ-VUE-10: Local mode without login

- Behavior: Runs locally with no sign-in (ADR-4).
- Acceptance criteria:
  - With `local_auth_disabled`, all routes work without credentials.
  - The server refuses to start with `local_auth_disabled` and
    `deployment_mode=hosted`.
  - The server binds 127.0.0.1 by default.
  - Calculation and domain services never read the flag.

### REQ-VUE-11: Streamlit removed; calculation package

- Behavior: No Streamlit code or dependency remains.
- Acceptance criteria:
  - `rental_platform/pages/`, `rental_platform/session/`, and `app.py` are
    deleted; `streamlit`, `pandas`, `altair` are removed from requirements
    unless another use is documented.
  - `rental_platform/{services,models,constants,utils}` import without
    Streamlit and without `backend.app` (grep proves it).
  - Services that depend on JSON-file persistence, HTTP clients, or settings
    files (`crm_service` persistence, `api_client`, `portfolio_sources`,
    `settings_service`, `data_integration_service`, file I/O in
    `comparison_service`) are removed or isolated.
  - Existing formula tests pass unchanged; AppTest and page tests are deleted
    only after their boundary assertions exist as service or API tests.
  - Docs that describe Streamlit (`AGENTS.md` application map, `README.md`,
    `PRODUCT.md`, `DEVELOPMENT_PLAN.md`) are updated.

### REQ-VUE-12: Legacy import removed

- Behavior: No legacy JSON import path.
- Acceptance criteria:
  - `/deals/import`, `/deals/legacy-mappings`, `/deals/local-source`,
    `local_deal_source.py`, and the `legacy_*` tables are removed. The five
    existing Alembic revisions are squashed into one initial revision without
    the legacy tables, and the database is recreated by `alembic upgrade head`
    (Q-B decision). The initial revision downgrades to base cleanly.
  - Related backend tests are removed or updated and the suite passes.

## Non-Functional Requirements

### NFR-VUE-01: Performance

- Acceptance criteria: initial load under 2 s on the developer machine
  (recorded); input interaction under 200 ms; calculation endpoint under
  500 ms for one evaluation.

### NFR-VUE-02: Financial correctness

- Acceptance criteria: API results equal direct service results for fixed
  fixtures including zero and negative denominators and percentage bounds; no
  financial formula in `frontend/`.

### NFR-VUE-03: Accessibility

- Acceptance criteria: visible labels; errors tied to fields; save status in a
  live region; keyboard-only completion; color is never the only status cue;
  axe finds no serious or critical violations.

### NFR-VUE-04: Security baseline

- Acceptance criteria: Pydantic validation on all bodies; no stack traces or
  file paths in errors; no route serves the database file; the database file is
  not tracked in git.

## Disposition of Streamlit Pages

| Page | Disposition | Slice |
| --- | --- | --- |
| Home dashboard | Port (backend data only) | 1 |
| Deal verdict wizard | Port as evaluation workspace | 1 |
| Market and regulatory intake | Merge into Property step + advanced assumptions | 1 (vacancy override) / later |
| Capital markets simulator | Merge into Financing step | 1 |
| Underwriting engine | Merge into Rental Income, Expenses, and Analysis | 1 |
| Deal summary report | Merge into Analysis / deal detail | 2 |
| Acquisition and rehab (BRRRR) | Port as advanced tool | 2 |
| Proforma and DCF | Port as advanced tool | 2 |
| Tax and refinance | Port as advanced tool (two tabs) | 2 |
| CRM funnel (status pipeline) | Port, backend-only | 2 |
| Analysis history and decisions | Port as History tab | 2 |
| Property comparison | Port | 3 |
| Profit First allocator | Defer; move cents math into service first | 3 |
| Settings (defaults not applied to any calc) | Drop | — |
| Local JSON deals, import | Drop | — |

## Errors, Data, and State

- Pinia holds the open evaluation and the unsaved draft. The backend is the
  source of truth after a successful save.
- Existing `deals.revision` and `expected_revision` provide concurrency; slice 1
  adds no tables and no migration, except the REQ-VUE-12 cleanup revision.
- Existing response envelope (`success`/`data`/`error`) is the API contract.
- Calculation responses include a calculation engine version string.

## Financial Constraints

- Formulas: only those in `rental_platform/services/`. None added or changed.
- Units and periods: as labeled per field; monthly rent and payments; annual
  NOI and debt service.
- Defaults and benchmarks: none added; market defaults from
  `market_service` are shown as defaults.
- Estimates: results state they are estimates for decision support, not
  guaranteed returns or legal, tax, or investment advice.

## Testing and Validation

- Service tests: existing formula tests unchanged; new tests for ported
  AppTest boundary cases, `set_vacancy_override`, and zero-denominator cases in
  underwriting and financing.
- Backend: calculation endpoint regression against direct service calls; local
  auth flag on/off and hosted refusal; migration up/down; remaining suite.
- Frontend: Vitest for validation helpers and the autosave state machine;
  Playwright for create → fill → restart backend → resume → results, plus empty
  and backend-down states; axe checks.
- Baseline: run both pytest suites before any change; record results.

## Risks and Open Questions

- R-1: `backend/rental_platform.db` is tracked in git (git status shows it
  modified). It may contain private data and is rewritten on every run.
  Mitigation: untrack, ignore, and recreate by migration (needs user approval,
  Q-A).
- R-2: Backend does not import `rental_platform` today; packaging or path
  change and missing `numpy`/`numpy-financial` in `backend/requirements.txt`.
- R-3: Deleting Streamlit removes advanced tools from the UI until slice 2.
- R-4: Dropping legacy tables needs a clean migration on an existing DB.
- R-5: `DealProfile` may not cover every requirements-doc field (A-3).
- Q-A [Resolved, yes]: untrack `backend/rental_platform.db` from git.
- Q-B [Resolved]: squash to one initial migration and recreate the database.
  The existing database contents are discarded (greenfield; confirmed by the
  user's statement that no customers exist).
- Q-C [Resolved, yes]: delete the advanced Streamlit tools in slice 1 (R-3).

## Appendix A: Task 1 Results (2026-12-21) [Evidence]

**Baseline (before any code change):** `.venv/bin/python -m pytest tests/`:
803 passed, 4 skipped. `cd backend && .venv/bin/python -m pytest tests/`:
126 passed.

**Persistence semantics:** `POST /api/v1/deals` takes `{address, asset_type,
deal_data}`. `PUT /api/v1/deals/{id}` takes `{expected_revision, address?,
asset_type?, deal_data?}` and does a database compare-and-swap that bumps
`revision`; a mismatch returns 409 `REVISION_CONFLICT` with current revision.
`deal_data` is an unvalidated `dict`, so slice 1 must add Pydantic validation of
the evaluation payload (NFR-VUE-04). Updating also marks existing decision
records outdated.

**Calculation entry point (revised by ADR-6):** slice 1 results come from
`verdict_service.refresh_deal_calculations(DealProfile)`, which fills
`verdict_outputs` (EGI, NOI, monthly cash flow, DSCR, cap rate, cash-on-cash,
total cash required, verdict status and reasons) and the financing outputs
(loan, down payment, closing costs, monthly payment, annual debt service).
`evaluate_assessment` (`VersionedAssessment` → `VersionedEvaluation`) is used for
history snapshots in a later slice. The metric matrix below therefore needs no
new service field: annual debt service and monthly payment are already on
`capital_markets_details` after refresh.

**Metric matrix**

| Metric | Source | Status |
| --- | --- | --- |
| Effective gross income | `evaluate_assessment` | Available |
| NOI | `evaluate_assessment` | Available |
| Monthly cash flow | `evaluate_assessment` | Available |
| DSCR | `evaluate_assessment` | Available |
| Cap rate | `evaluate_assessment` | Available |
| Cash-on-cash | `evaluate_assessment` | Available |
| Total cash required | `evaluate_assessment` | Available |
| Monthly mortgage payment | `financing_service.calculate_monthly_payment` | Available; endpoint calls it with the same inputs |
| Annual debt service | `capital_markets_details.annual_debt_service` after `refresh_deal_calculations` | Available |
| Verdict status and reasons | `evaluate_assessment` / `classify_verdict` | Available |
| Annual cash flow | none | Not produced; excluded (not computed in Vue) |
| Break-even occupancy | none | Not produced; excluded, needs a spec amendment |

**Field matrix** (requirements doc → `VersionedAssessment` / `PropertyDetails`)

| Step | Available | No home in the model (deferred) |
| --- | --- | --- |
| Property | address, asset type, state, sq ft, year built, purchase price, purchase mode (cash or financed), rent-ready repairs | units, listing URL, estimated market value, condition, description |
| Income | monthly rent, other monthly income, vacancy (market default or override) | credit loss, rent growth (proforma only), per-unit rents |
| Expenses | modes: monthly total, annual total, itemized (taxes, insurance, HOA, management, maintenance reserve, utilities, other) | percentage-of-income mode, landscaping (use "other"), separate capex reserve |
| Financing | cash or financed; down payment or loan amount; rate; term; closing costs | loan fees, reserves, interest-only, balloon, DSCR/FHA/seller/custom types |

**Packaging:** `numpy` and `numpy-financial` import in the root `.venv` but not
in `backend/.venv`; `backend/requirements.txt` lacks them. `backend/rental_platform.db`
is tracked in git (`git ls-files` lists it).

**Effect on requirements:** REQ-VUE-04 to 07 use the "Available" columns only.
REQ-VUE-06 drops the fixed-versus-percentage selector; expense input uses the
three existing modes. REQ-VUE-08 shows the "Available" metrics plus annual debt
service; annual cash flow and break-even occupancy are excluded. Adding any
deferred field or metric needs a spec amendment and, for metrics, a service
function with tests.

**Confidence:** Medium-High. Coupling, baseline, persistence semantics, and the
matrices were read directly from code; calculation correctness of the existing
formulas was not independently audited.

## Appendix B: Task 15 results (2026-12-21) [Evidence]

Covers REQ-VUE-09, NFR-VUE-01, NFR-VUE-03, NFR-VUE-04. Commands are in
`frontend/README.md` ("End-to-end tests").

### Defect fixed

`StepNav.go()` navigated away when a blur-save was already in flight and then
failed, because `store.setStep` returned immediately while a save was running.
`save()` now returns the running save chain, so `flush()` and `setStep()` wait
for it and report its outcome; a step change made during a save is sent by a
follow-up save. Unit tests: "setStep during a blur-save waits for it and reports
its failure" and "setStep during an in-flight save persists the new step
afterwards" (both failed before the fix). The e2e "failed save" test was
updated: the user now stays on the step with Retry visible and no "Saved" text.

### Results

| Check | Result |
| --- | --- |
| Restart E2E (`restart.spec.ts`, own backend on 8100, `/tmp/rental-e2e-restart.db`) | Analysis values identical after uvicorn restart and resume from Home |
| DB path not served (`dbpath.spec.ts`, dev and `vite preview`) | `/rental_platform.db` and `/backend/rental_platform.db` return the SPA shell (HTML 200) or 404, never a SQLite file; `/api/...` paths return 404 |
| axe (`a11y.spec.ts`; wcag2a, wcag2aa, wcag21a, wcag21aa, wcag22aa) | 0 violations on `/`, `/evaluate/new` (also with validation errors), `/properties`, 404, and evaluation steps property, income, expenses, financing (also with a field error), analysis (also with missing inputs and a failed-save state). A canary test proves axe flags an injected `img` without alt and an empty button. No rule disabled, no selector excluded |
| Keyboard-only walkthrough (`keyboard.spec.ts`) | Create, fill all steps, reach Analysis with Tab, Shift+Tab, Enter, Space, typing; every focus stop has a non-none outline or box-shadow; skip link works |

axe notes: axe skips the color-contrast rule for `aria-disabled` elements, so
the "Not yet available" nav text was checked by calculation instead. It uses
`surface-600` (`zinc-600`, #52525b) on white, about 7.7:1, above the 4.5:1 AA
minimum. The "Invalid PrimeUI License" banner (see below) lives in a closed
shadow root that axe cannot scan.

Keyboard note: Back and Next precede the fields in DOM order, so after the last
field a keyboard user reaches Next with Shift+Tab (or the progress buttons).
Completion is possible, but placing Back and Next after the fields would be
better; not changed here.

### Timings (budgets: load < 2000 ms, interaction < 200 ms, calc < 500 ms)

Machine: Apple M3 Pro, 36 GiB, macOS 27.2.1, Node v24.21.0, Chromium
(Playwright), backend uvicorn with SQLite on `127.0.0.1`. 5 samples per metric
(median shown; PUT has 6 because the fixture seed adds one request). Dev
server timings are not production; `preview` is the production build.

| Project | Metric | Median ms | Max ms | Budget ms |
| --- | --- | --- | --- | --- |
| dev | Home interactive, first request of run | 76.8 | 76.8 | 2000 |
| dev | Home interactive, empty HTTP cache | 78.1 | 80.2 | 2000 |
| dev | Home interactive, reload | 68.3 | 70.0 | 2000 |
| dev | Keystroke to "Unsaved changes" status | 1.0 | 1.7 | 200 |
| dev | Blur to "Saved at" (includes the PUT) | 13.2 | 16.3 | 200 |
| dev | PUT round trip (server, includes calculation) | 5.0 | 5.5 | 500 |
| dev | Pointer down to new result shown (PUT, navigate, render) | 17.1 | 39.4 | 500 |
| preview | Home interactive, first request of run | 67.7 | 67.7 | 2000 |
| preview | Home interactive, empty HTTP cache | 63.4 | 89.1 | 2000 |
| preview | Home interactive, reload | 35.1 | 35.5 | 2000 |
| preview | Keystroke to "Unsaved changes" status | 1.3 | 2.2 | 200 |
| preview | Blur to "Saved at" (includes the PUT) | 7.1 | 11.6 | 200 |
| preview | PUT round trip (server, includes calculation) | 6.7 | 174.8 | 500 |
| preview | Pointer down to new result shown | 18.0 | 178.1 | 500 |

"Home interactive" is `performance.now()` after the Home counts (loaded from
the API) are visible. The keystroke metric includes Playwright's gap between
Ctrl+A and the first digit, so it is an upper bound. The preview max values come
from one slow sample in the second run (cold request); the first run's preview
max was 5.8 ms (PUT) and 39.8 ms (results). Budgets met; no deviations. Local
machine numbers say nothing about hosted deployments or slower hardware.

### PrimeUI license warning

Console: `[PrimeUI] PrimeUI license is not configured.` PrimeVue 5
(`node_modules/primevue/LICENSE.md`) requires a license key even for the free
Community License (organizations under 1,000,000 USD revenue, fewer than 5
developers, and so on, or individuals and non-commercial open source), renewed
yearly; the Commercial License is paid. Verification is offline. When no valid
key is registered, `@primevue/core` logs the warning and injects a fixed
"Invalid PrimeUI License" banner (`#p-license-host`, closed shadow root, bottom
right, `pointer-events: none`), so end users see it too. The documented option is
`app.use(PrimeVue, { license: '<key>' })` (`@primevue/core/config/index.d.ts`).
Not configured and not silenced: the key is owner-specific and is a secret that
must live in environment configuration. Open decision for the owner: pick a
license, obtain a key, and wire it through an environment variable.

**Resolved 2026-12-21 (owner decision):** downgrade to PrimeVue 4.5.5 with
`@primeuix/themes` 2.0.3, pinned exactly. [Evidence] The npm registry lists
`primevue`, `@primevue/core`, `@primevue/icons`, `@primeuix/styled` 0.7.4,
`@primeuix/utils` 0.6.2, `@primeuix/styles` 2.0.3 and `@primeuix/themes` 2.0.3
as MIT. After the downgrade the full frontend suite passes (84 unit, 47 e2e,
axe clean), and the build contains no license-banner code. Alternatives
considered: Community key on v5 (key and yearly renewal), Vuetify, Naive UI,
Element Plus, Ant Design Vue, Quasar, Reka UI (all MIT, full UI rewrite).
Trade-off: v4 gets maintenance releases only. Reversibility: easy, because the
app uses only `Button`, `InputText` and `Message`.
