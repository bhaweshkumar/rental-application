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

### Task 2: P0 Foundation (placeholder)

- Needs its own scoped spec before any code. Gated on Task 1 answers C1, C3, C14.

### Task 3: P-D Deal Evaluation integration (placeholder)

- Needs its own scoped spec before any code. Gated on C1, C4, C5, C9.

### Task 4: P-D2 Strategy expansion (placeholder)

- Needs its own scoped spec before any code. Gated on C10.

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
