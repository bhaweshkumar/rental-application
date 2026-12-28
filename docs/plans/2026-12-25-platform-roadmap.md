# Platform Roadmap Reconciliation Plan

**Status:** draft, not approved. This plan authorizes no implementation.

## Goal

Reconcile the proposed platform package in `docs/specs/platform/` with the
current application before any module from it is built. This plan maps the
package's phases to what exists, records the conflicts found by reading, and
lists later work as placeholders that each need their own scoped spec.

## Source Specification

- `docs/specs/platform/README.md` (package index and build order)
- `docs/specs/platform/goals-and-build-spec.md` (section 8 roadmap, section 9.3 dependency graph)
- `docs/specs/product-north-star-spec.md` (current approved product scope)

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `docs/plans/2026-12-25-platform-roadmap.md` | This plan | Create |
| `docs/specs/platform/*` | Proposed package; edited only after owner answers Task 1 | Later |

## Phase mapping

Current state: Phases 1-5 of `docs/specs/product-north-star-spec.md` have main
work done (see `docs/specs/README.md` and `docs/plans/README.md` for
per-item acceptance status).

| Platform phase or track | Already in this repo | Covering specs and plans | New (not in this repo) |
| --- | --- | --- | --- |
| P0 Foundation (orgs, staff, properties/units, notifications, audit, outbox, i18n, monorepo) | Local single-user app; deal and property records; audit-like Activity view | `2026-12-21-vue-redesign-slice-1-spec.md`, `2026-12-22-vue-redesign-slice-2-spec.md` | Organizations, staff, units, outbox, idempotency, i18n, monorepo shell |
| P-D Deal Evaluation integration (M25 LTR + BRRRR, decisions, compare) | Phases 1-3: decision loop, LTR underwriting, refinance and tax, proforma and DCF, Profit First, comparison | North-star Phases 1-3 specs: `phase-2-*`, `phase-3-*`; plans `2026-12-24-phase-*` | Re-home, org ownership, cents adapter, Quick mode, convert-to-property |
| P-D2 Strategy expansion (scenarios, sensitivity, multifamily, STR, Flip, manual comps, PDF/share) | Partial: market/rehab comparison (Phase 2) | `phase-2-market-rehab-comparison-spec.md` | STR, Flip, sensitivity, unit mix, share tokens, PDF renderer |
| P-D3 Market data and wholesale | Phase 5: provider settings, enrichment and ARV, CSV import | `phase-5-provider-settings-spec.md`, `phase-5-enrichment-arv-spec.md`, `phase-5-property-csv-import-spec.md` | Wholesale/MAO, `MarketDataProvider` adapters with as-of labels, `/app/market` |
| Lead and pipeline (supports P-D, P4 estimated vs actual) | Phase 4 pipeline; Phase 5 webhook intake and notifications | `2026-12-20-phase-4-portfolio-lead-management-spec.md`, `phase-5-webhook-lead-intake-spec.md`, `phase-5-lead-notifications-spec.md` | Org-scoped pipeline, estimated-vs-actual portfolio (M20) |
| P-MCP0 Local MCP (stdio, read/analyze) | None found | None | Entire MCP server |
| P-MCP1 / P-MCP1.5 / P-MCP2 / P-MCP3 | None | None | OAuth/CIMD, scopes, writes with confirmation, widgets, ops tools, directory listings |
| P1 Marketplace | None | None | Listings, search, map, chat, renter portal, plans |
| P2 Short-term stays | None | None | Booking, ledger core, payments, reviews |
| P3 Long-term rentals | None | None | Leases, rent, deposits, ledger full, portals, e-sign |
| P4 Operations | None | None | Maintenance, vendors, SMS/push, reporting |
| P5 Sales | None | None | Offers, CMA, buyer/seller/agent portals |
| P6 Ecosystem | None | None | Public API keys, webhooks, syndication, AI assist, partners |

Dependency note [Evidence: goals-and-build-spec.md section 8 and 9.3]: P-D,
P-D2, P-D3 need only P0; P1 to P2 to P3 to P4 are sequential; P5 needs P1 and
P3 e-sign; M26 depends on M01 (OAuth, scopes).

## Ordered Tasks

### Task 1: Conflict audit

- Requirements: none assigned; this is an audit, not a behavior change.
- Dependencies: owner availability to answer the questions below.
- Files: `docs/specs/platform/*`, `AGENTS.md`, `docs/specs/product-north-star-spec.md`, slice 1 and 2 specs.
- Steps: owner answers each question; record answers as spec amendments in `docs/specs/platform/` or as new ADRs; mark this task done when every row is answered. The list below was found by reading and is probably not exhaustive.
- Tests and expected results: n/a (documentation).

| # | Conflict (source) | Current-repo position (source) | Question for the owner |
| --- | --- | --- | --- |
| C1 | goals-and-build-spec.md section 4.2 proposes `apps/` + `packages/` monorepo and moving the engine to `packages/rental_platform` | AGENTS.md "Application map" fixes `rental_platform/`, `backend/`, `frontend/` at root; slice 1 ADR-2 chose option A and rejected the monorepo (option C) as "breaks paths in alembic, CI, scripts, docs" | Is the monorepo re-home wanted, and if so when, and who updates AGENTS.md, CI, alembic paths? Or does the platform adapt to the current layout? |
| C2 | Package README "Status" says the deal app "gets updated to match these specs once the requirements are signed off" | AGENTS.md "Spec-Driven Development": behavior changes need an approved spec in `docs/specs/` plus a plan tracing requirement IDs | Does the package become approved specs as a whole, or is each module split into its own scoped spec with REQ IDs? |
| C3 | goals-and-build-spec.md section 4.1 sets hosted PostgreSQL + PostGIS, Redis, S3, Stripe, OIDC server | North-star spec sections 2 and 8 (Phase 5): local, single user, no login; hosting is a separate deployment gate (consent, ownership, migration, security) | Is the hosted platform now in scope? If yes, which gates from north-star Phase 5 apply first, and does the local-first mode remain a supported product? |
| C4 | goals-and-build-spec.md section 4.3 I1: money as integer cents; section 4.2 cents adapter at the boundary | Slice 1 ADR-5: floats stay in calculation services; Vue never computes money; Decimal arithmetic deferred (slice 2 disposition table) | Accept the cents adapter at the persistence boundary only, or revisit ADR-5? AGENTS.md says not to change formulas silently. |
| C5 | goals-and-build-spec.md section 4.3 I7 and 4.4: `If-Match` versioning, camelCase JSON, `{data}` envelopes, `X-Org-Id` | Existing API: snake_case, `ResponseEnvelope`, `expected_revision` body field (slice 1 spec, API section). The package itself says evaluator routes keep their shapes (section 4.4) | Confirm dual conventions (legacy evaluator routes vs new routes) is acceptable long term, or define a migration. |
| C6 | goals-and-build-spec.md section 4.4: Auth via OAuth 2.1/OIDC JWT, org from `X-Org-Id` | Slice 1 ADR-4: no-login local mode via a loopback-bound credential file and `X-Rental-Local-Credential` | How do local mode and the hosted identity layer coexist? Does the local principal map to an organization? |
| C7 | goals-and-build-spec.md section 4.1 adds Nuxt, MapLibre, ECharts, arq/Celery, Capacitor, official MCP SDK | AGENTS.md: "do not ... add dependencies without need"; frontend is Vue 3 + Vite + PrimeVue 4.5.5 (slice 1, PrimeVue 5 license finding) | Which new dependencies are approved, and each needs a justification and alternatives (per project guidance). |
| C8 | goals-and-build-spec.md section 4.1: Python 3.12+ | README.md prerequisites: Python 3.13 backend, 3.9+ for the calculation package | Which minimum Python version governs `rental_platform` if it is re-homed? |
| C9 | UX spec section 4 route map (`/app/deals`, `/app/**`, `/portal/**`, public SSR) | Current frontend routes defined by slice 1 and 2 specs | Do existing routes stay, redirect, or move under `/app/deals`? |
| C10 | UX spec and goals M25: Quick mode, scenarios, STR, Flip, Wholesale | North-star spec section 8 scope: manual, property-level, US residential rental decisions; Phases 2-5 detailed criteria "still require review" | Are these in scope for the current product, or only for the platform? Which north-star outcome metric do they serve? |
| C11 | MCP spec: remote OAuth server, writes with confirmation | North-star Phase 5 and ADR-4: loopback-only local service; unauthorized browser-origin requests must be addressed | Is any remote exposure of deal data acceptable before the hosting gates in C3 are met? |
| C12 | Package README claims requirements "audited against the code" of ten reference repositories | Those repositories are not in this repo; claims are untagged [Evidence] vs [Assumption] | Where do the reference repositories live, and should the claims be re-verified before approval? |
| C13 | goals-and-build-spec.md section 4.1 / M25: Table A vs Table B outputs, "Table A outputs are unchanged" | Phase 1-5 acceptance e2e runs are still pending (docs/specs/README.md, docs/plans/README.md) | Should the platform work wait until current acceptance runs complete, so "unchanged" has a baseline? |
| C14 | Package assumes multi-tenant `organization_id` on every row (I4) | Current schema has user ownership of deals (slice 1 ADR-3, ADR-4), no organization | Is organization ownership a prerequisite migration, and who owns the Alembic plan? |

### Owner decisions (append-only; newest last)

| Date | Item | Decision | Effect |
| --- | --- | --- | --- |
| 2026-12-25 | C3 | Local-first stays. The hosted platform is later, after the north-star hosting gate. | Tracks that need hosting (P1 Marketplace, P2 to P3 payments and portals, hosted OIDC, remote MCP) are parked. C11 is answered for now: no remote exposure of deal data. C6 is answered for now: local credential only. C14 and the hosting parts of C7 are deferred, not dropped. |
| 2026-12-25 | C1 | No monorepo re-home. The platform adapts to the current layout (`rental_platform/`, `backend/`, `frontend/` at the root). | AGENTS.md, CI and alembic paths stay. New platform modules live inside the existing folders. Slice 1 ADR-2 stands. |
| 2026-12-25 | C10 | All four strategy expansions are in scope for the local product: sensitivity and scenarios, Quick mode, Flip and Wholesale, short-term rental. | Flip, Wholesale and short-term rental go beyond the north star's "US residential long-term rental" scope. `docs/specs/product-north-star-spec.md` needs an amendment (scope and outcome metrics) before any of these gets a spec. Tasks 4 and 5 are unblocked on C10 but gated on that amendment. |
| 2026-12-25 | C4 | Floats stay in the calculation services. Cents are used only at storage for new tables, converted at the persistence boundary. | Slice 1 ADR-5 stands for the engine. Existing outputs and tests do not change. New tables need an explicit float-to-cents rounding rule in their own spec. |
| 2026-12-25 | C13 | Run the Phase 1 to 5 acceptance (e2e) suite first, before new platform work starts. | The owner runs it with servers stopped and a temp database. No platform implementation starts until it passes. Specs may be written meanwhile only if the owner says so. |
| 2026-12-25 | C5 | New routes follow the current API: snake_case, `ResponseEnvelope`, `expected_revision`. | camelCase, `If-Match` and `X-Org-Id` are dropped for the local product. They return only if hosting is approved. |
| 2026-12-25 | C7 | No dependency is pre-approved. Each scoped spec names what it needs, with alternatives. | Nuxt, MapLibre, Capacitor and the job queue belong to parked tracks. Charting and the MCP SDK are decided in their own specs. |
| 2026-12-25 | C14 | No organization concept now. User ownership stays. | No migration. Alembic head stays `0001_initial_schema`. Revisit at the hosting gate. |
| 2026-12-25 | C2 | The package is not approved as a whole. It stays a proposed reference. Each module gets its own scoped spec with REQ IDs, then a plan. | SDD gate stays meaningful. The "proposed, not yet reconciled" banner stays until a module's spec supersedes its section. |
| 2026-12-25 | C9 | Current routes stay. New screens get routes beside them in the existing scheme. | No redirects. `/portal/**` and public routes are parked with hosting. |
| 2026-12-25 | C8 | The calculation package keeps Python 3.9+. The backend stays on 3.13. | New code in `rental_platform/` avoids newer-only syntax. |
| 2026-12-25 | C12 | The reference-repository claims are `[Assumption]` until each scoped spec re-verifies the ones it relies on. | No separate audit task. |
| 2026-12-25 | C6, C11 | Answered through C3: local credential only, no remote exposure of deal data. | A local stdio MCP server stays possible; a remote OAuth server is parked. |
| 2026-12-26 | C13 | The owner reported that the Phase 1 to 5 acceptance (e2e) run passed. | Reported by the owner; not independently verified by the agent. The gate on new work is lifted. The Phase 6 UX foundations were built and merged on that basis (`c00092e`). Their new e2e specs (a11y, keyboard) have not been run yet. |
| 2026-12-27 | C28 (supersedes the first C9 row and answers the open question in C15) | The workspace of `ux-routes-flows-spec.md` section 3.2 is required. Every current screen moves under `/app/*` as a sub-route (Deals and so on), and old URLs redirect. | Specified in `phase-7-workspace-shell-spec.md` (approved 2026-12-27). It merges before the Flip spec. Marketplace-side nav entries stay hidden until their modules exist. Status: implemented, pending acceptance (e2e not run). |

All 14 conflicts are answered as of 2026-12-25. New questions raised: the north-star amendment for Flip, Wholesale and short-term rental (from C10); the acceptance run (from C13).
| 2026-12-25 | C9 (supersedes the C9 row above), C15 | The platform features are additive. Nothing that exists today is removed or replaced. UI changes may add or change routes and sub-navigation. | New screens may use new routes and sub-navs, and existing routes may be reorganized. Open sub-question: whether old URLs redirect. Existing behavior, outputs and tests stay the baseline (see C13). |
| 2026-12-25 | C16 | PDF export uses a print-optimized report view and the browser's Save as PDF. No server renderer. | No new dependency. A server renderer can be added later without changing the report view. |
| 2026-12-25 | C17 | No scheduler. Refresh and reminder checks run when the app opens or on a button click. | Nothing runs while the app is closed. No new dependency. Features that assumed nightly jobs become on-demand. |
| 2026-12-25 | C18 | Share links are parked. Sharing is by PDF (C16) or file export. | Returns with the hosting gate. |
| 2026-12-25 | C19 | Multifamily is in scope, as its own later spec after Flip, Wholesale and short-term. | Same north-star amendment as C10 must cover it. |
| 2026-12-25 | C20 | Quick mode prefills suggested defaults visibly, tagged Suggested and editable, and marks the verdict as based on assumptions. | Each default value needs its own requirement ID in the Quick mode spec. Defaults must not silently change existing outputs. |
| 2026-12-25 | C21, C22, C23, C24 | Existing engine conventions win. Half-up rounding applies only where new cents storage converts. `sq_ft` stays. Verdicts stay `pass`, `investigate`, `fail`, and the package's new states are mapped onto them in each spec. New enum values are lower-case. | The scoped specs document each mapping. The verdict-state mapping must be checked against `verdict_service.py` before any spec relies on it. |
| 2026-12-25 | C25, C26 | Estimated vs actual uses manually entered monthly actuals (unknown shown as Unknown, not zero). Decisions stay tied to the base case until the scenarios spec amends them. | A manual-actuals table needs its own spec and Alembic migration. |
| 2026-12-25 | C27 | Verified by reading `frontend/package.json` and the backend. Installed: PrimeVue 4.5.5, `@primeuix/themes` 2.0.3, Pinia. Not installed: ECharts or any chart library, Nuxt, MapLibre. Snapshots carry `engine_version` (`evaluation_service.py`). | The package's claim that ECharts is already used is wrong for this repo. A chart library is a new dependency, decided in the sensitivity spec per C7. The engine-version banner is feasible. |

### Additional features from the platform package (additive)

Source: reviewer reports on `goals-and-build-spec.md` and `ux-routes-flows-spec.md`, not yet spot-checked against the specs. Each item needs its own scoped spec.

- Financing options: PMI, points, interest-only, seller finance, hard money, HELOC.
- `InvestmentCriteria` per strategy (cash-flow target, DSCR, minimum CoC and cap rate, flip profit and ROI).
- Comps and ARV rules: median and percentile range, confidence, radius defaults, accept-ARV step.
- Engine extras: CapEx reserve, 30-year horizon, "recalculate with latest engine".
- Saved work: `CompareSet`, saved views, follow-up tasks on deals.
- Import dry-run with row-level error reporting.
- In-app notification inbox with snooze and de-duplication.
- Estimated vs actual with manually entered actuals and an expense-group mapping.
- `GET /evaluations/capabilities` driving "Coming soon" strategy cards.
- UX: Start screen, Quick mode, KPI tiles per strategy, results dashboard, scenarios and sensitivity screens, pipeline board and table views, report and PDF, command palette and shortcuts, 8-second undo toast.
- UX rules: unknown is not zero, suggest then confirm, show the math, autosave status, money and percent formats, WCAG 2.2 AA, responsive rules.

### Conflicts raised by the package read (C15 to C27)

All answered on 2026-12-25 (see the decisions table). Remaining open items before any spec: the north-star amendment for Flip, Wholesale, short-term and multifamily; the old-URL redirect question from C9; the e2e acceptance run (C13).

### Task 2: P0 Foundation (placeholder)

- Needs its own scoped spec before any code. Gated on Task 1 answers C1, C3, C14.

### Task 3: P-D Deal Evaluation integration (placeholder)

- Needs its own scoped spec before any code. Gated on C1, C4, C5, C9.

### Task 4: P-D2 Strategy expansion (scoped 2026-12-26)

- Gate C10 is resolved (north-star Amendment A1). Scoping answers from the owner on 2026-12-26:
  - **Spec split:** four specs, in this order, each with its own plan: (1) strategy foundation, (2) Flip, (3) Wholesale, (4) short-term rental (STR). Multifamily unit mix, scenarios, sensitivity and Quick mode stay separate later specs.
  - **Foundation (spec 1):** a `strategy` value on evaluations and on snapshots (a snapshot records its strategy); an Alembic migration adds the column with default `ltr`, so existing rows and snapshots read as long-term rental and their results do not change; a strategy picker; per-strategy completeness (A1 principle 2). An evaluation may switch strategy after creation: inputs for the other strategy stay stored, results are recomputed, and existing snapshots keep their recorded strategy.
  - **Criteria:** each strategy has its own editable criteria. Defaults are labeled assumptions with requirement IDs, never silent defaults (A1 principle 5).
  - **Flip financing (spec 2):** cash, or one hard-money loan (loan amount or LTV, rate, points, interest-only during the hold). No conventional amortizing loan in the first version.
  - **Why this order:** Flip reuses `rehab_service` and the 70% rule maximum allowable offer; Wholesale reuses Flip's maximum allowable offer; STR is the largest (12-month occupancy) and goes last.
  - Platform spec P-D2 lists the proposed inputs and formulas (goals-and-build-spec.md M25). They stay `[Assumption]` until each strategy spec re-verifies them (C12).
- Wholesale scoping answers from the owner on 2026-12-27 (spec 3):
  - **Repairs:** a single repair estimate in dollars. No rehab level, rate per square foot or contingency, and square feet are not required.
  - **Assignment fee:** an input. The user enters the contract price and the target assignment fee. Results show the end-buyer maximum allowable offer (ARV x target % - repairs - fee), the spread versus the contract price, and whether the fee is achievable.
  - **Wholesaler costs:** net wholesale profit = assignment fee - marketing cost - closing costs. Earnest money is not a cost.
  - **Criteria defaults (labeled assumptions, editable per evaluation):** investor target 70% of ARV, minimum net wholesale profit $10,000, and the spread must cover the fee.
  - Wholesale reuses the 70% rule from the Flip spec and the strategy registry, the `/app/deals/:id/:step` route and the Change strategy control. It adds no top-level route.
- STR scoping answers from the owner on 2026-12-27 (spec 4):
  - **Occupancy:** a flat occupancy percent and average daily rate (ADR) by default, with an optional 12-month table to override each month. When monthly values exist, results use them. Seasonality is optional, so a quick check stays fast.
  - **Financing:** reuse the LTR Financing step and inputs (cash or one mortgage: LTV or down payment, rate, term, closing costs), with DSCR on net operating income. A strategy switch keeps them.
  - **Operating expenses:** STR cost lines on a new STR step: platform fee percent, cleaning cost per turn, supplies, utilities, management percent, STR tax percent, and fixed monthly costs (insurance, taxes, HOA, software). The LTR Expenses step is not used.
  - **Furnishing and setup cost:** a one-time input added to total cash invested, so cash-on-cash return is honest. It does not reduce net operating income.
  - STR reuses the strategy registry, the `/app/deals/:id/:step` route, the Financing step and Change strategy, and the Phase 10 design system. It adds no top-level route.
- Phase 12 scoping answers from the owner on 2026-12-27 (PrimeVue component adoption). Context: PrimeVue 4.5.5 is MIT-licensed and its core components are free; the app imports only Button, Message, InputText and Menu, and hand-writes its tables, selects and dialogs. No earlier decision ruled `DataTable` out.
  - **Scope:** tables and lists only. `DataTable` replaces the hand-written lists and tables on Compare, Deals, History and Activity. Native selects, checkboxes, textareas and the three hand-built dialogs (CommandPalette, ChangeStrategy, ShortcutHelp) stay as they are for now.
  - **Table features:** client-side column sorting and text and status filters. No pagination yet.
  - **Styling:** PrimeVue styled mode. The Phase 10 tokens are mapped into the Aura preset in `frontend/src/theme.ts`, so there is one theme and little new CSS.
  - **Tests:** existing unit tests that pin hand-written markup are rewritten to assert behavior (visible text, roles, sort order), not tags or class names.
  - No new dependency (the `primevue` package is already installed), no new route.
- Phase 13 scoping answers from the owner on 2026-12-27 (narrow-screen and target-size fixes). Context: the isolated e2e run after the Phase 12 merge left 12 tests failing for UI reasons. The top bar overflows to 509px at a 320px viewport, and axe reports `target-size` on the strategy picker buttons and on the Deals "Resume" links.
  - **Top bar at 768px and below:** shorten and hide. The brand is hidden, the search button reads "Search", and New, Notifications and Account use short labels. Everything stays visible in one row. No new UI.
  - **Minimum target size:** 24 by 24 CSS pixels (WCAG 2.5.8, level AA), as a `--target-min` token in `frontend/src/assets/tokens.css`. The 44px level (2.5.5) is not adopted.
  - **Reach:** only the failing spots. The strategy picker becomes styled cards with gaps, and the Deals "Resume" links get the 24px minimum. No global rule for all links and buttons.
  - **Done means:** the three strategy-picker axe tests and the nine 320px tests pass in the isolated e2e run with no new failures, plus unit tests for the picker.
  - No new dependency, no new route, no backend change.
- Held-item scoping answers from the owner on 2026-12-27. Context: Phases 13 to 22 are merged to local and remote `main`. The orchestrated discovery dropped seven items because each needs a dependency, a migration or a scope decision.
  - **Items to specify (all seven):** local MCP server (read and analyze, stdio), estimated vs actual monthly actuals, Deals settings (default criteria), tasks and inbox, market page with `MarketDataProvider` adapters, scenarios and financing extras, and attachments with an inspection checklist.
  - **Migrations (overrides the "no migrations" rule used for Phases 13 to 22):** allowed on worker branches with guardrails. Workers test a migration only against a throwaway SQLite database. Migrations merge one at a time so Alembic keeps a single head. Agents never run Alembic against the owner's real database; the owner applies each migration.
  - **MCP SDK (decision on C7, no pre-approved dependencies):** use the official `mcp` Python SDK (MIT). This is the first new backend dependency since C7; the spec records the version pin, the license check and the install cost. Hand-written JSON-RPC was the alternative.
  - **Approval and git:** unchanged from the earlier delegation. A reviewer agent approves each spec and its build; items merge into local `main` one at a time after the full checks; the owner decides when to push.
  - Items stay local-first and single-user. Each spec labels its own `[Assumption]` defaults (for example market provider limits and attachment size limits) for the owner to overturn.
- Status: foundation (spec 1, Phase 6), Flip (spec 2, Phase 8), Wholesale (spec 3, Phase 9), the workspace shell (Phase 7), the UI polish (Phase 10), STR (spec 4, Phase 11), the PrimeVue tables (Phase 12), the narrow-screen fixes (Phase 13) and Phases 14 to 22 are merged and pushed, pending owner acceptance. The seven held items (Phases 23 to 29: local MCP server, estimated vs actual, Deals settings defaults, tasks and inbox, market data adapters, scenarios and financing extras, attachments and inspection) are specified, built and merged to `main` (2026-12-28), pending owner acceptance of their `[Assumption]` items. Migrations run through `0007`.

### Task 5: P-D3 Market data and wholesale (placeholder)

- Needs its own scoped spec before any code. Builds on Phase 5 provider settings; gated on C10.

### Task 6: P-MCP0 to P-MCP3 (placeholder)

- Needs its own scoped spec before any code. Gated on C6, C7, C11.

### Task 7: P1 Marketplace (placeholder)

- Needs its own scoped spec before any code. Gated on C3.

### Task 8: P2 Short-term stays (placeholder)

- Needs its own scoped spec before any code.

### Task 9: P3 Long-term rentals (placeholder)

- Needs its own scoped spec before any code.

### Task 10: P4 Operations (placeholder)

- Needs its own scoped spec before any code.

### Task 11: P5 Sales (placeholder)

- Needs its own scoped spec before any code.

### Task 12: P6 Ecosystem (placeholder)

- Needs its own scoped spec before any code.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| None assigned. No requirement IDs exist for the platform package yet. | Task 1 | Owner answers recorded for C1-C14 |

## Release Verification

- Exact commands: none; documentation only. Link check over `docs/**/*.md`.
- Expected results: no broken relative links.
- Data or migration checks: none.

**Confidence:** Medium. Conflicts come from reading section headers and
selected sections, not the full 4,000 lines of the package. [Assumption] Further
conflicts exist in modules M01-M29 that were not read in full.
