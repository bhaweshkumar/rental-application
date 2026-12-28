# Frontend

Vue 3 + TypeScript + Vite single-page app (plan Task 10 of
`docs/plans/2026-12-21-vue-redesign-slice-1.md`). Stack: Vue Router (history
mode), Pinia, PrimeVue (styled mode, custom light deep-teal preset in
`src/theme.ts`, dark mode disabled), Vitest + @vue/test-utils (jsdom),
Playwright (Chromium), ESLint + oxlint.

The frontend contains no financial formulas; the backend computes all results.

## Install

```bash
cd frontend
NODE_USE_SYSTEM_CA=1 npm install
NODE_USE_SYSTEM_CA=1 npx playwright install chromium   # once, for e2e
```

Behind a TLS-inspecting proxy npm fails with `UNABLE_TO_GET_ISSUER_CERT_LOCALLY`.
Set `NODE_USE_SYSTEM_CA=1` on every `npm`, `npx` and `node` command so Node
trusts the system certificate store. This keeps TLS verification on; never use
`strict-ssl=false` or `NODE_TLS_REJECT_UNAUTHORIZED=0`.

## Scripts

| Script | Purpose |
| --- | --- |
| `npm run dev` | Vite dev server on `127.0.0.1:5173`; `/api` proxied to `http://127.0.0.1:8000` |
| `npm run build` | Type-check, then production build to `dist/` |
| `npm run preview` | Serve the production build |
| `npm run type-check` | `vue-tsc --build` |
| `npm run lint` | oxlint, then ESLint (no auto-fix); `npm run fix` applies fixes |
| `npm run test:unit` | Vitest, single run |
| `npm run test:e2e` | Playwright, all projects (see "End-to-end tests"); starts its own servers |
| `npm run gen:api` | Regenerate `src/api/schema.d.ts` |

## End-to-end tests

```bash
cd frontend
NODE_USE_SYSTEM_CA=1 npm run test:unit                  # Vitest
NODE_USE_SYSTEM_CA=1 npm run test:e2e                   # all Playwright projects, 1 worker
NODE_USE_SYSTEM_CA=1 npx playwright test --project=chromium   # dev server only
NODE_USE_SYSTEM_CA=1 npx playwright test --project=preview    # production build (dbpath + timings)
NODE_USE_SYSTEM_CA=1 npx playwright test --project=restart    # backend restart spec
NODE_USE_SYSTEM_CA=1 npx playwright test timings        # prints one `TIMINGS {...}` line per metric
```

`playwright.config.ts` starts four servers and reuses any that already listen
(outside CI). Free these ports first, or the specs hit your own processes:

| Project | App server | Backend | Database |
| --- | --- | --- | --- |
| `chromium` (all specs except restart) | Vite dev `5173` | uvicorn `8000` | `/tmp/rental-e2e.db`, deleted at start |
| `preview` (`dbpath`, `timings`) | `vite build --outDir dist-e2e` + `vite preview` `4173` | uvicorn `8000` (shared) | same file |
| `restart` (`restart.spec.ts`) | second Vite dev `5174` (`VITE_PORT`, `API_PROXY_TARGET`, `--bypass-lock`) | uvicorn `8100`, started and restarted by the spec | `/tmp/rental-e2e-restart.db`, deleted at the spec start |

No e2e path touches `backend/rental_platform.db`. The backend creates and
migrates an empty database itself on startup, so no separate `alembic` step is
needed. The restart spec kills and respawns its uvicorn process and checks that
Analysis shows identical values after resuming from Home. Specs run one at a
time (`workers: 1`) so timings are stable. Accessibility specs (`a11y.spec.ts`)
use `@axe-core/playwright` with tags wcag2a, wcag2aa, wcag21a, wcag21aa,
wcag22aa on every route, with no rules disabled. Measured timings and budgets
are in Appendix B of `docs/specs/2026-12-21-vue-redesign-slice-1-spec.md`.

## Phase 2 screens

- Steps are Property, Income, Expenses, Financing, Value-add (optional), Analysis,
  Decision. Value-add never gates Analysis or Decision. It takes a rehab level
  (suggests a rate; never saved until confirmed), a rate per sq ft, contingency %,
  ARV and refinance LTV %, and shows base rehab, contingency, total rehab, all-in
  cost, equity capture, refinance loan, cash out and total capital needed (a financed
  purchase uses the down payment, cash uses the purchase price, both plus closing
  costs and total rehab) as returned by the backend, plus an all-in versus ARV chart
  with a data table. Missing values show "Unavailable", never 0. Square feet must be
  confirmed on the Property step.
- The Property step has a Market phase select (Recovery, Expansion, Hyper-Supply,
  Recession) and shows the state risk label; Analysis shows a Market assumptions
  block (phase, state, risk label with as-of date and disclaimer, vacancy with
  "Default for <phase>" or "Your override"). Risk labels are assumptions, not scores;
  states other than Texas, Indiana, Alabama, New Jersey and California are Unknown.
- Compare (`/app/deals/compare`) ranks 2 to 6 saved evaluations by one metric through
  `GET /api/v1/evaluations/compare`. It is read-only, and Unknown values are shown as
  Unknown.
- No database migration: Alembic head stays `0001_initial_schema`; value-add inputs
  live in the existing evaluation JSON. Snapshots gain additive `market` and
  `value_add` keys, and older snapshots reopen unchanged. Engine version 2026.12.7.
- `e2e/phase2-journeys.spec.ts` covers value-add (light, heavy, optional), market and
  compare. It writes evaluations through the API, so run it only against a throwaway
  database with no other server on ports 8000 and 5173.

## Phase 3 projection

- The Analysis step ends with a Projection section (proforma and DCF) below the metrics. It has five
  saved-per-evaluation inputs (holding period 1 to 10 years, rent growth, expense growth, discount rate, exit
  cap rate) with default suggestions (5 years, 3%, 2%, 5%, 5%), a per-value "your saved value" or
  "default assumption" label, an annual table, and NPV, IRR, terminal sale value, loan payoff and terminal
  proceeds. Unknown values show "Unavailable", never 0; unavailable and invalid states list their reasons;
  cash purchases show "No loan". Figures are estimates with no selling costs, and never gate completeness
  or the decision. Older saved results without `projection` render without the section.
- No migration; engine version 2026.12.7. Snapshots gain an additive `projection` key.
- `e2e/phase3-projection.spec.ts` is written but not yet executed; run it like the Phase 2 journeys
  (throwaway database, no other server on ports 8000 and 5173).

## Phase 3 refinance and depreciation

- The Analysis step gains a Refinance and a Depreciation section below Projection. Refinance saves a rate
  (recorded only, it does not change results), stabilization months (0 to 120) and closing costs (unknown until
  entered, explicit 0 allowed), and shows the ARV and LTV used from the Value-add step, new loan, original loan
  payoff (exact months; none for cash purchases), cash pulled out (with a note when floored at 0) and capital
  remaining ("No capital remaining" at zero or below). Depreciation saves a land share (no default), a cost
  segregation toggle (off) and 5-year and 15-year shares (suggestions 15% and 10%, never applied until used).
  Unknown values show "Unavailable", never 0; reasons are listed. Estimates only; not tax advice.
- The Value-add cash-out figure is labeled "before payoff and closing costs" and points to Refinance. Older
  results without `refinance` or `depreciation` render without those sections.
- `e2e/phase3-refinance-tax.spec.ts` is written but not yet executed; run it like the Phase 2 journeys
  (throwaway database, no other server on ports 8000 and 5173).

## API types

`src/api/schema.d.ts` is generated from the FastAPI OpenAPI schema and is
committed. After changing backend request or response models, run:

```bash
NODE_USE_SYSTEM_CA=1 npm run gen:api
```

`scripts/dump-openapi.py` builds the app with `backend/.venv` (cwd `backend/`,
throwaway SQLite file in the OS temp dir, no server) and prints the schema;
`openapi-typescript` turns it into types. Running it twice leaves no diff.
There is no automated staleness check yet; run `gen:api` and check
`git diff --exit-code src/api/schema.d.ts` before committing backend API changes.

The evaluations endpoints return plain dicts without `response_model`, so the
schema has request types only. Response types in `src/api/client.ts` are written
by hand; adding `response_model` in the backend would let them be generated.

## Version notes

- TypeScript is `~6.0` (what the scaffolder pins), not 7. `openapi-typescript`
  7.13 declares a `typescript@^5` peer; `package.json` `overrides` points its
  peer at the project's TypeScript. Generation works.
- PrimeVue is pinned to 4.5.5 with `@primeuix/themes` 2.0.3, both exact versions
  (no caret). Every PrimeVue 4 package is MIT and needs no license key. PrimeVue 5
  and `@primeuix/themes` 3.x need a PrimeUI license key (even the free Community
  License), log a console warning, and show an "Invalid PrimeUI License" banner
  without one. Do not upgrade to 5 without choosing a license first.

## Local credential in dev

The backend requires `X-Rental-Local-Credential` by default. `vite.config.ts` reads
the credential file (`vite.credential.ts`: `LOCAL_CREDENTIAL_PATH`, else
`${XDG_CONFIG_HOME:-~/.config}/rental-application/local-credential`) once at start and
adds the header to proxied `/api` requests; the browser never sees it. If the file is
missing the dev server still starts but `/api` calls return 401. `scripts/start_frontend.sh`
creates the file first; a raw `npm run dev` does not, so start the backend launcher
once or restart `npm run dev` after the file exists. Rotation and recovery are in the
root `README.md`. The e2e backends use `LOCAL_AUTH_DISABLED=true` and need no file.

## Phase 3 Profit First

- The Analysis step gains a Profit First section below Depreciation. It has four saved-per-evaluation TAP
  inputs (whole percentages 0 to 100; default suggestions 5, 15, 10, 70 labeled "default" until saved), a live
  total with "Total must equal 100%, currently N%" when off, the annual allocations, the OpEx limit comparison
  ("Operationally Bloated" when true OpEx exceeds the limit), and a fixed 10th and 25th sweep schedule (any extra
  cent goes to the 25th). A total other than 100 is stored as typed and shown as invalid with no allocations;
  nothing is auto-corrected. Unknown values show "Unavailable", never 0. Figures are planning estimates, not
  investment, tax or banking advice, and never gate completeness or the decision. Older saved results without
  `profit_first` render without the section.
- No migration; engine version 2026.12.7. Snapshots gain an additive `profit_first` key (schema_version stays 2).
- `e2e/phase3-profit-first.spec.ts` is written but not yet executed; run it like the Phase 2 journeys
  (throwaway database, no other server on ports 8000 and 5173).

## Phase 4 pipeline

- Deals (`/app/deals`, formerly My Properties) groups the active set into four sections in a fixed order (Analysis, Under Contract, Closed,
  Rejected), each heading showing its count, with empty sections saying so. Each row has a labeled status selector
  and a polite live-region announcement ("moved from X to Y"); a failed change shows an error and restores the
  selector. The archived view shows status as read-only text. Any status may change to any other.
- Changing status calls `PATCH /api/v1/evaluations/{id}/status` with a fresh `operation_id`. It never changes
  revision, inputs, results, snapshots or decisions, and a decision never changes status. Activity shows
  "Status changed: Old to New". Labels describe a pipeline stage only; no actual returns are stored.
- No migration, no calculation change.
- `e2e/phase4-pipeline.spec.ts` is written but not yet executed; run it like the Phase 2 journeys
  (throwaway database, no other server on ports 8000 and 5173).

## Phase 5 property CSV import

- The CRM import (`/app/deals/import`, linked from Deals) has a format choice: "CRM deals (JSON)" or "Property list (CSV)". The choice
  changes the accepted file types, help text (with the recognized headers) and endpoint
  (`POST /api/v1/imports/property-csv`). The CSV report adds the ignored columns.
- Blank cells stay unknown; nothing is zero-filled. Rows matching an existing address (archived included) or an
  earlier row are skipped. No migration, no calculation change.
- `e2e/phase5-property-csv.spec.ts` is written but not yet executed; run it like the Phase 2 journeys
  (throwaway database, no other server on ports 8000 and 5173).

## Phase 5e lead notifications

- The Deals nav link and the top bar bell show the unread lead count (99+ above 99; accessible names "Deals,
  3 new leads" and "Notifications, 3 new leads"; the bell opens `/app/deals?leads=new`; a polite live region announces increases). The count loads on start, refreshes when the tab becomes
  visible and polls every 60 seconds while it is visible; it stops after a 401 or 403 and keeps the last count on a
  failed poll.
- Opening an unread active lead marks it seen. Deals has a "New" filter, a "New" marker on unread rows and a
  "Mark all seen" button. Seen state is `other_details.lead.seen_at`; it never changes revision, `updated_at` or list order.
- `e2e/phase5-lead-notifications.spec.ts` is written but not yet executed; run it like the Phase 2 journeys
  (throwaway database, no other server on ports 8000 and 5173).

## Phase 5d webhook lead intake

- Settings has a Webhook section: generate or rotate a secret (shown once, with a copy button), delete it, and the
  endpoint path (`POST /api/v1/webhooks/leads`, header `X-Webhook-Secret`, optional `X-Delivery-Id`). The app does not
  expose itself publicly; a sender such as Zapier needs a tunnel you open yourself.
- Leads arrive unenriched. Deals tags them "Lead"; the Property step shows a read-only "Lead details" block.
- `e2e/phase5-webhook-lead.spec.ts` is written but not yet executed; run it like the Phase 2 journeys
  (throwaway database, no other server on ports 8000 and 5173).

## Phase 5a provider settings

- Settings (`/app/settings/integrations`, in the main navigation) holds the RentCast API key (password field, never shown again, only
  the last 4 characters), a consent switch (off by default), test connection (one request) and a lookup preview
  (up to 3 requests, saves nothing). Local mode only; hosted mode shows an explanatory message.
- The key and consent live in files under `~/.rental-platform/` (override with `PROVIDER_CONFIG_DIR`), mode 0600 in a
  0700 directory. No migration, no calculation change.
- `e2e/phase5-provider-settings.spec.ts` mocks the provider API and is written but not yet executed; run it like the
  Phase 2 journeys (throwaway database, no other server on ports 8000 and 5173).

## How it is started

`scripts/start_frontend.sh` runs `scripts/local_service.py start frontend`,
which runs `npm run dev -- --host 127.0.0.1 --port 5173` from this directory and
treats `GET /` returning 200 as healthy. It does not run `npm install`.
`scripts/stop_frontend.sh` stops it.

## Phase 5b enrichment and external ARV

- With a key and consent saved (Settings), the Property step shows "Look up property data" for an evaluation that has a
  saved address and is not archived. The lookup runs only on that click; nothing is called on load, save or create.
- Each suggestion is applied one at a time ("Use this", or "Replace" when a saved value exists) through the normal
  autosave path. Rent applies only for single-unit assets, property tax only in itemized mode, and the value estimate
  only through "Use as ARV (as-is value, not after repair)".
- Applied values show "Source: RentCast, <date>" beside the field (Property, Income, Expenses, Value-add) until the
  value is edited. The record is stored as `inputs.provider_sources` and kept in saved snapshots.
- `e2e/phase5-enrichment.spec.ts` mocks the provider API and is written but not yet executed; run it like the
  Phase 5a spec, after stopping the servers on :8000 and :5173.

## Phase 7 workspace shell

- All screens live under `/app` (`docs/specs/phase-7-workspace-shell-spec.md`): `/app` (Home), `/app/deals`,
  `/app/deals/new`, `/app/deals/compare`, `/app/deals/import`, `/app/deals/:id/:step`, `/app/deals/:id/history`,
  `/app/deals/:id/activity` and `/app/settings/integrations`. Old paths (`/evaluate/new`, `/properties`, `/compare`,
  `/evaluations/...`, `/settings`) redirect with `replace`, keeping params, query and hash
  (`src/router/legacyRedirects.ts`). API paths (`/api/v1/evaluations/...`) are unchanged.
- `src/workspaceNav.ts` is the navigation registry (live, planned or hidden entries, and the "+ New" menu).
  `TopBar.vue` holds the search button, "+ New", the lead bell and the account menu; `PageHeader.vue` shows the deal
  name and strategy chip on deal routes.
- `e2e/` specs use the new paths and include one redirect journey; they have not been run (see the spec).

## Phase 8 Flip strategy

- Flip is the second enabled strategy (`docs/specs/phase-8-flip-strategy-spec.md`, REQ-901 to REQ-912). Its steps are
  Property, Purchase and loan, Rehab and ARV, Flip plan, Analysis and Decision on the existing
  `/app/deals/:id/:step` route; `src/steps.ts` holds the per-strategy step lists and labels (`stepsFor`, `stepLabel`).
  A deep link to a step the deal's strategy lacks redirects with `replace` to its first step.
- `FlipPlanStep.vue` (hold, holding and selling costs, hard-money loan, criteria with labeled defaults),
  `FlipAnalysisStep.vue` (six tiles, verdict, cost breakdown, warnings) and `ChangeStrategy.vue` (page header action,
  `PUT` with `expected_revision`) are new. Every Flip figure is computed by the backend (`flip_service.py`); the
  frontend only formats it (ADR-6).
- Deals rows show the strategy. Compare lists Flip rows disabled with "Compare supports long-term rentals only."
  and honors `?ids=` links. Saved Flip snapshots render the Flip figures they recorded.
- No migration; engine version 2026.12.8. `src/api/schema.d.ts` was regenerated with `npm run gen:api`.
- `e2e/phase8-flip.spec.ts` and the Flip additions to `e2e/a11y.spec.ts` are written but not run. Run them after
  stopping the servers on :8000 and :5173, as for the earlier specs.

## Phase 9 Wholesale strategy

- Wholesale is the third enabled strategy (`docs/specs/phase-9-wholesale-strategy-spec.md`, REQ-1001 to REQ-1011). Its
  steps are Property, Wholesale plan, Analysis and Decision on the existing `/app/deals/:id/:step` route
  (`stepsFor('wholesale')` in `src/steps.ts`). Deep links to steps the strategy lacks, and `/wholesale` on an LTR or
  Flip deal, redirect with `replace` to the first step. Change strategy lists it with no code change.
- `WholesalePlanStep.vue` (ARV, repair estimate, assignment fee, marketing and closing costs, criteria with labeled
  defaults) and `WholesaleAnalysisStep.vue` (five `MetricCard` tiles in `KpiGrid`, verdict, criteria, cost and price
  breakdown, warnings) use the Phase 10 primitives. ARV writes to the shared `value_add.arv`, so it round-trips with
  Flip. Every figure is computed by the backend (`wholesale_service.py`); the frontend only formats it (ADR-6).
- Saved Wholesale snapshots render the Wholesale figures they recorded. Compare still excludes non-LTR rows.
- No migration; engine version 2026.12.9. `src/api/schema.d.ts` was regenerated with `npm run gen:api`.
- `e2e/phase9-wholesale.spec.ts` and the Wholesale additions to `e2e/a11y.spec.ts` are written but not run. Run them
  after stopping the servers on :8000 and :5173, as for the earlier specs.

## Phase 11 Short-term rental strategy

- Short-term rental is the fourth enabled strategy (`docs/specs/phase-11-str-strategy-spec.md`, REQ-1201 to REQ-1211).
  Its steps are Property, Financing, STR plan, Analysis and Decision on the existing `/app/deals/:id/:step` route
  (`stepsFor('str')` in `src/steps.ts`). Deep links to steps the strategy lacks, and `/str` on another strategy,
  redirect with `replace` to the first step. Change strategy and the New analysis card need no code change.
- `StrPlanStep.vue` (revenue with an optional, collapsed 12-month table of real `<table>` cells that show the flat
  value as placeholder text, per-stay and per-revenue costs, monthly costs, furnishing, criteria with labeled defaults)
  and `StrAnalysisStep.vue` (six `MetricCard` tiles in `KpiGrid`, verdict, criteria, breakdown, warnings) use the
  Phase 10 primitives. On an STR deal the Property step hides Rent-ready repairs. Every figure is computed by the backend
  (`str_service.py`); the frontend only formats it (ADR-6). DSCR reads "Not applicable" for a cash purchase.
- Saved STR snapshots render the STR figures they recorded. Compare still excludes non-LTR rows.
- No migration; engine version 2026.12.10. `src/api/schema.d.ts` was regenerated with `npm run gen:api`.
- `e2e/phase11-str.spec.ts` and the STR additions to `e2e/a11y.spec.ts` are written but not run. Run them after
  stopping the servers on :8000 and :5173, as for the earlier specs.

## Phase 10 UI polish: tokens and primitives

- `src/assets/tokens.css` holds the design tokens: spacing `--space-1` to `--space-6` (4, 8, 12, 16, 24, 32 px), type
  `--text-xs` to `--text-2xl` (ratio 1.2), `--radius`, `--border`, `--shadow-overlay`, status pairs
  `--status-{success,warning,danger,info}-{text,surface}`, motion `--motion-*`, the focus ring and layout sizes.
  `src/assets/base.css` sets the system font stack, the focus rule, `.num` (tabular numerals), `.chip` and
  `.chip-*`, `.callout-warning`, `.dense-list` (36px rows) and `.form-grid` (columns fit the container).
  `src/theme.ts` maps the PrimeVue preset (radius, focus ring, compact field size) to the tokens.
- Use tokens in component styles: no hex colors, font sizes from the scale, spacing from the scale. All transitions
  go inside the `prefers-reduced-motion: no-preference` query in `base.css`. System fonts only.
- `src/components/ui/`: `PageSection` (h2 block), `FieldRow` (label, control slot, hint and error with
  `aria-describedby`), `CardGrid`, `KpiGrid` (overflow-safe auto-fit grids) and `KpiTile`. `MetricCard` keeps its math
  popover and is styled like `KpiTile`; Analysis views lay it out in `KpiGrid`.
- `src/__tests__/tokenUse.spec.ts` checks the styles of every file edited in the phase; add new files to its list.
- Visual review and the 320px and 1280px axe pass in `e2e/a11y.spec.ts` are written but not run.

## Phase 12 tables

- Deals (one table per pipeline section), Compare results, History and Activity use PrimeVue `DataTable` and `Column`,
  imported per component. `src/theme.ts` maps the Phase 10 tokens into the preset's `datatable` tokens. Sort and
  filter are client-side. `src/tableUtils.ts` holds the text match and the Unknown-last sort used by Compare.
- Bundle size (sum of gzip sizes of `dist/assets/*.js` from `npm run build`): 155,103 bytes before, 239,773 bytes
  after, +84,670 bytes (+54.6%). The owner decides whether that cost is acceptable (spec D7).
- The Phase 12 e2e cases (`e2e/phase12-tables.spec.ts`, history and activity in `e2e/a11y.spec.ts`) are written but not run.

## Attachments and inspection (Phase 29)

- Each deal has an Attachments tab (JPEG, PNG and PDF files, captions, alt text, before and after compare) and an Inspection tab
  (a 25-item checklist with pass, fail and unknown, notes and photo links). Files live on local disk only, under
  `~/.rental-platform/attachments` (override with `ATTACHMENTS_DIR`), mode 0700, and are served only through the API.
- JPEG and PNG lose location and camera metadata on upload; PDF metadata is kept. Needs migration `0003` (the owner applies it;
  never run Alembic against the real database from a build or test).
- `e2e/phase29-attachments.spec.ts` covers the journey and axe at 320 and 1280 px. Run it only through an isolated config
  (own ports, a throwaway database, `ATTACHMENTS_DIR` under `/tmp`).
