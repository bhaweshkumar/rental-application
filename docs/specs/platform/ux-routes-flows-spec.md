# Rental Property Platform — UX, Routes & Flows Specification

> **Status: proposed, not yet reconciled.** This package describes a larger platform than the current app. It conflicts in places with AGENTS.md (for example the proposed re-home under packages/rental_platform) and with the local-first scope of docs/specs/product-north-star-spec.md. Do not build a module from it until the conflict audit in docs/plans/2026-12-25-platform-roadmap.md is complete.

> **Companion to** [goals-and-build-spec.md](./goals-and-build-spec.md) (modules M01–M29) and [mcp-connectors-spec.md](./mcp-connectors-spec.md) (AI connectors).
>
> This document defines **what the user sees, where, and when** for the web application. It covers:
> - information architecture and navigation;
> - the full route map, tagged by delivery phase;
> - step-by-step flows modeled on best-in-class platforms;
> - page-level "what shows when" state tables;
> - design-system rules;
> - UX acceptance criteria.
>
> To build a module, give the coding agent four things:
> - the module section from the goals document;
> - §3 of this document (design system);
> - the routes from §4 that are tagged with that module;
> - the matching flow from §5 or §6.

---

## Table of Contents

1. [UX Principles](#1-ux-principles)
2. [Benchmark Platforms — What We Borrow](#2-benchmark-platforms--what-we-borrow)
3. [Information Architecture & Design System](#3-information-architecture--design-system)
4. [Route Map (all surfaces, by phase)](#4-route-map)
5. [Deal Evaluation (M25) — Routes, Flows, What Shows When](#5-deal-evaluation-m25)
6. [Core Platform Flows](#6-core-platform-flows)
7. [Cross-Cutting UI Patterns](#7-cross-cutting-ui-patterns)
8. [Responsive, Mobile & Accessibility](#8-responsive-mobile--accessibility)
9. [Content, Microcopy & Legal Text](#9-content-microcopy--legal-text)
10. [UX Analytics Events & Acceptance Criteria](#10-ux-analytics-events--acceptance-criteria)
11. [Web App Delivery Phases (UI view)](#11-web-app-delivery-phases)

---

## 1. UX Principles

These principles come from the deal evaluator's `PRODUCT.md` and `docs/product/north-star.md` and are extended to the whole platform. Every screen must satisfy them.

| # | Principle | What it means on screen |
|---|---|---|
| P1 | **One obvious next action** | Every page has exactly one primary button. Secondary actions go in a toolbar or overflow menu. Advanced users are never blocked; they can jump to any step. |
| P2 | **Unknown ≠ zero** | Missing values render as `Unknown` or `—` with a reason. They never render as `$0`. An explicitly entered 0 is a real 0. |
| P3 | **Suggest, then confirm** | Defaults appear as ghost or suggested values with an *Use suggestion* affordance. A suggested value does not count as entered until the user accepts or types it. |
| P4 | **Never lose work** | Autosave with a visible `Saving… / Saved / Failed — Retry` status. If the user navigates away while a save is failing, show a blocking dialog. |
| P5 | **Show the math** | Every computed number has an *ⓘ How is this calculated?* popover with the formula and the inputs actually used. |
| P6 | **Estimates, not promises** | Financial outputs carry the disclaimer *Estimate for decision support — not financial, tax, or legal advice*. |
| P7 | **Progressive disclosure** | Start with a 60-second **Quick** mode and expand to **Full** mode. Hide strategy-specific inputs until that strategy is chosen. |
| P8 | **Same object, many surfaces** | A property is one record whether it shows up as a deal, a listing, a rental, or a holding. Each page for that property links to the others with tabs and breadcrumbs. |
| P9 | **Role-shaped, not role-locked** | Navigation adapts to the user's roles in the current org. The org/role switcher is always reachable. |
| P10 | **Fair by design** | No UI anywhere lets a user filter, rank, or target people by protected class. Listing copy is linted before publish (see goals §6). |
| P11 | **Accessible by default** | WCAG 2.2 AA. All flows are keyboard-complete. Charts always have a table alternative. |
| P12 | **Reversible over confirm-heavy** | Prefer *Undo* toasts for low-risk actions. Use confirm dialogs only for money movement, legal commitments, deletion, and sending to third parties. |

---

## 2. Benchmark Platforms — What We Borrow

Each row names a platform, the specific pattern to copy, and the routes that use it. Copy the *interaction pattern*, never the branding or the text.

| Platform | Pattern to borrow | Used in |
|---|---|---|
| **DealCheck** | Strategy picker (Rental / BRRRR / Flip / Multifamily); purchase → financing → rehab → income → expenses sections; one-page results dashboard with KPI tiles; side-by-side scenarios; shareable branded report | `/app/deals/*` |
| **BiggerPockets Calculators** | Guided wizard with an education tooltip on every input; result "report" page with charts; 30-year projection table | `/app/deals/:id/*` |
| **Mashvisor / AirDNA / Rabbu** | Short-term rental (STR) revenue estimate: ADR × occupancy with seasonality chart; LTR vs STR comparison; market heat map | `/app/deals/:id/income` (STR), `/app/market` |
| **Stessa** | Portfolio dashboard: net cash flow, equity, and estimated vs actual per property; clean money tiles; auto-categorized transactions | `/app/portfolio`, owner portal |
| **Zillow / Redfin** | Split-pane search (list ⇄ map); filter pills; *draw on map*; save search with alert frequency; listing detail with photo hero, sticky contact or tour card, and price/tax history | `/search`, `/listings/:slug` |
| **Airbnb** | Date-range picker with blocked nights; price breakdown before checkout; trip timeline; host multi-calendar; listing creation wizard with progress and *Save & exit*; two-sided review gating | `/stays/*`, `/app/host/*` |
| **Zillow Rental Manager / Apartments.com / TurboTenant** | One reusable renter application; screening consent; landlord applicant comparison table; lease builder with state clauses | `/apply/*`, `/app/leasing/*` |
| **Avail / Bilt / RentRedi** | Tenant home with a *Rent due* card; one-tap pay; autopay toggle; maintenance request with photos; payment history | `/portal/tenant/*` |
| **Buildium / AppFolio / DoorLoop** | Staff workspace: left nav by domain (Leasing, Accounting, Maintenance); rent roll; delinquency board; work-order kanban; owner statements | `/app/*` |
| **Redfin / Opendoor / Homebot** | Make-offer wizard with offer-strength meter; seller offer comparison table; net-proceeds estimate | `/app/sales/*`, `/portal/buyer`, `/portal/seller` |
| **Qualia / Dotloop / SkySlope** | Transaction timeline with milestones and deadlines; document checklist with status chips; party roster | `/app/sales/transactions/:id` |
| **DocuSign / Dropbox Sign** | Signing ceremony: *Start* → guided fields → *Finish*; signer status | `/sign/:token` |
| **Stripe Dashboard** | Org/account switcher; test-mode banner; event timeline on every object; tidy money tables; API key and webhook pages | App shell, `/app/settings/developers` |
| **Linear** | ⌘K command palette; keyboard shortcuts; fast optimistic UI; inbox triage | App shell, notifications |
| **Notion / Zapier / Slack** | *Connections* page with one-click install cards for AI tools, showing authorized scopes and a revoke button | `/app/settings/connections` (MCP) |
| **Intercom / Front** | Unified inbox with thread side panel, assignee, and templates | `/app/inbox` |
| **TurboTax / Wealthfront** | Plain-language explanations of financial concepts; *why this number* drill-downs | Deal results, statements |

---

## 3. Information Architecture & Design System

### 3.1 Surfaces

| Surface | Base path | Rendering | Audience |
|---|---|---|---|
| **Public marketplace** | `/` | SSR (SEO), cached | Visitors, renters, buyers, guests |
| **Auth & onboarding** | `/login`, `/signup`, `/onboarding/*` | SPA | Everyone |
| **App workspace** | `/app/*` | SPA (client-rendered, behind auth) | Investors, owners, hosts, PM staff, agents |
| **External portals** | `/portal/:kind/*` | SPA | Tenant, owner, vendor, applicant, buyer, seller |
| **Token pages** | `/apply/:token`, `/sign/:token`, `/pay/:token`, `/share/:token` | SSR, minimal chrome | Invitees without an account |
| **Admin** | `/admin/*` (separate app or route group) | SPA | Platform staff |
| **MCP App widgets** | `ui://…` (served by the MCP server) | Sandboxed iframe in the AI host | AI tool users (see the MCP spec) |

**Implementation default:** Nuxt (Vue 3) with `routeRules`. Public pages are SSR and the `/app/**` and `/portal/**` route groups are client-rendered (`ssr: false`). The existing Vue 3 + PrimeVue + Pinia deal evaluator views move into `/app/deals/**` without rewriting their logic.

### 3.2 App shell (workspace)

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ [Org ▾ Acme Rentals]   ⌘K Search or jump…            [+ New ▾] [🔔 3] [Avatar▾]│
├───────────────┬──────────────────────────────────────────────────────────────┤
│ Home          │  Breadcrumbs: Deals › 123 Main St › Analysis                 │
│ Deals       ● │  ┌────────────────────────────────────────────────────────┐  │
│ Portfolio     │  │ Page header: title · status chip · primary action      │  │
│ Listings      │  │ Tabs (object-level)                                    │  │
│ Leasing       │  ├────────────────────────────────────────────────────────┤  │
│ Stays (Host)  │  │ Content                                                │  │
│ Rent & Ledger │  │                                                        │  │
│ Maintenance   │  │                                                        │  │
│ Sales         │  └────────────────────────────────────────────────────────┘  │
│ Inbox         │                                                              │
│ Reports       │  Right rail (optional): activity / help / AI assistant       │
│ ───────────   │                                                              │
│ Settings      │                                                              │
└───────────────┴──────────────────────────────────────────────────────────────┘
```

**Navigation visibility by role.** Nav items appear only for capabilities the user holds (goals §2.2). The defaults are:

| Persona (org role) | Visible nav |
|---|---|
| Individual investor (solo org) | Home, **Deals**, Portfolio, Listings, Leasing, Rent & Ledger, Maintenance, Inbox, Reports |
| Host | Home, Deals, Listings, **Stays**, Inbox, Reports |
| Property manager staff | Home, Portfolio, Listings, Leasing, Rent & Ledger, Maintenance, Inbox, Reports (Deals collapsed under *More*) |
| Agent / broker | Home, Deals, Listings, **Sales**, Inbox, Reports |
| Accountant | Home, Rent & Ledger, Reports |

**The *+ New* menu** (context-aware): Deal analysis, Property, Listing, Lease, Work order, Charge/Payment, Offer.

**⌘K command palette.** It offers jump-to-object (properties, deals, tenants, leases), the *New …* actions, *Analyze address…*, and settings pages. Recent items appear first.

### 3.3 Object model in the UI (one property, many lenses)

```
Property 123 Main St
 ├─ Deals tab        → evaluations (M25), scenarios, decisions
 ├─ Overview         → units, photos, specs (M02)
 ├─ Listings         → active/past listings (M03)
 ├─ Leasing          → applications, leases (M06/M07)
 ├─ Bookings         → calendar (M08) [STR only]
 ├─ Money            → charges, ledger, estimated vs actual (M11/M12/M25)
 ├─ Maintenance      → work orders, inspections (M14)
 ├─ Sales            → offers, transaction (M15)
 └─ Documents        → (M24)
```

Tabs appear only when there is relevant data or the user has the capability. A deal that is not yet a property has only Deals and Documents tabs.

### 3.4 Design system

| Area | Rule |
|---|---|
| **Component library** | PrimeVue 4 (already used by the deal evaluator) with a custom `@primeuix/themes` preset. Tables: PrimeVue DataTable (virtual scroll for more than 200 rows). Charts: Apache ECharts via `vue-echarts`. Maps: MapLibre GL with clustering. |
| **Tokens** | Color roles: `primary`, `success` (pass/positive cash flow), `warning` (investigate/near threshold), `danger` (fail/negative), `info`, and `neutral-0…900`. Spacing scale 4 px. Radius 8 px for cards and 6 px for inputs. Type scale 12/14/16/20/24/32. Numerals use `font-variant-numeric: tabular-nums`. |
| **Status chips** | One component; the color comes from status semantics, never ad hoc. Map every enum from the goals document (goals enums). Defaults: `neutral` = draft, closed, cancelled, expired · `info` = submitted, scheduled, in progress · `warning` = pending, awaiting, on hold, `near` · `success` = published, confirmed, active, paid, completed, `meets_criteria` · `danger` = failed, overdue, denied, disputed, `misses_criteria`. |
| **Money** | Locale currency format. Negative values show as `−$1,234` in `danger` text, with sign and color together (never color alone). Values ≥ $1M are abbreviated in tiles (`$1.25M`) and shown in full in tables and tooltips. |
| **Percentages** | One decimal place for rates (`7.5%`) and two for cap rate and CoC in detail views (`6.42%`). DSCR uses two decimals and a suffix (`1.24×`). |
| **Unknown values** | Render `Unknown` in muted text with a ⓘ that lists the missing inputs and a link to the step where they are entered. |
| **Forms** | Labels above fields. Units appear as input affixes (`$`, `%`, `/mo`, `sq ft`). Helper text sits below the field. Validation shows inline on blur and again in a summary on submit. Number inputs accept `250k` and `1.2m` shorthand. |
| **Wizards** | Left stepper on desktop and a top progress bar on mobile. Each step shows `complete`, `incomplete (n missing)`, or `optional`. *Save & exit* is always visible. Users can move freely between steps (no hard gating) unless the business rule requires gating (payments, e-sign). |
| **Empty states** | Illustration (optional), one sentence explaining the value, one primary CTA, and one secondary link to "Learn how". |
| **Loading** | Skeletons matching the final layout. Never use a full-page spinner after first paint. Optimistic updates are allowed only for idempotent, low-risk actions. |
| **Errors** | Inline for field errors. A banner for page-level errors, with *Retry* and an error code. Toast only for background failures. Never show stack traces. |
| **Feedback** | Toast (4 s) with *Undo* where reversible. The save-status pill sits in the page header. |
| **Dark mode** | Supported via tokens. Charts use theme-aware palettes. |

---

## 4. Route Map

**Legend**
- **Phase** is the roadmap phase from goals §8. `P-D` is the Deal Evaluation integration phase.
- **Module** is the goals module ID.
- **Auth** values: `public`, `user` (any signed-in user), `org:<capability>` (goals §2.3), `portal:<kind>`, and `token` (signed link).
- **`P-MCP`** in this document means P-MCP1 unless a number is given.
- Where a table has no Auth column, use this map:

| Route prefix | Read | Primary actions |
|---|---|---|
| `/app/listings` | `listing.read` | `listing.write` |
| `/app/leasing/inquiries`, `/showings` | `inquiry.manage` | `inquiry.manage` |
| `/app/leasing/applications` | `application.read` | `application.decide` |
| `/app/leasing/leases` | `lease.read` | `lease.write` |
| `/app/host/*` | `booking.read` | `booking.write`; pricing needs `pricing.write` |
| `/app/money/rent-roll`, `/delinquency`, `/payments`, `/deposits` | `money.read` | `charge.write`, `payment.refund`, `deposit.settle` |
| `/app/money/ledger`, `/bank`, `/bills`, `/owner-statements` | `money.read` | `ledger.post`, `banking.manage`, `bill.write`, `payout.manage` |
| `/app/maintenance`, `/app/vendors`, `/app/utilities` | `workorder.read` | `workorder.create`, `workorder.manage`, `vendor.write`, `meter.write` |
| `/app/sales` | `sale.read` | `sale.write` |
| `/app/inbox` | `message.send` | `message.send`; announcements need `announcement.send` |
| `/app/tasks` | any membership | `task.write` |
| `/app/reports` | `report.read` | `report.read` |
| `/app/settings/*` | own profile: `user` | `org.manage`, `member.manage`, `integration.manage`, `billing.manage` |

### 4.1 Public marketplace (SSR)

| Route | Page | Auth | Module | Phase | Primary action |
|---|---|---|---|---|---|
| `/` | Home: hero search (Buy / Rent / Stays tabs), featured areas, *Analyze a deal* CTA for investors | public | M03/M04/M25 | P1 | Search |
| `/search` | Results with list ⇄ map split, filter pills, sort, *Save search* | public | M04 | P1 | Open listing |
| `/search?mode=sale\|rent\|stay` | The same page with mode-specific filters | public | M04 | P1 (sale, rent), P2 (stay) | — |
| `/listings/:slug` | Listing detail (layout varies by mode, see §6.2) | public | M03 | P1 | Contact / Tour / Book / Apply / Make offer |
| `/listings/:slug/photos` | Full-screen gallery | public | M03 | P1 | — |
| `/stays/:slug/book` | Booking checkout (dates, guests, price breakdown, pay) | user | M08/M10 | P2 | Confirm and pay |
| `/u/:handle` | Public profile (host or landlord). Reviews and trust score appear from P2 | public | M01/M16 | P1 | Message |
| `/collections/:slug` | Shared or curated collection of listings | public | M04 | P1 | Open listing |
| `/wanted`, `/wanted/new` | Wanted requests from renters and buyers; owners reply with a listing | public / user | M04 | P1 | Post a request |
| `/areas/:city` | Area guide: stats, listings, rent trends (SEO) | public | M04/M20 | P1 | Search here |
| `/tools/rental-calculator` | Free public deal calculator (lead magnet, saves to an account on signup) | public | M25 | P-D | Analyze |
| `/pricing` | Plans and limits | public | M29 | P1 | Start |
| `/about`, `/legal/*`, `/fair-housing` | Static pages | public | — | P0 | — |

### 4.2 Auth, onboarding, token pages

| Route | Page | Auth | Module | Phase |
|---|---|---|---|---|
| `/login`, `/signup` | Email + OTP or password, Google sign-in | public | M01 | P0 |
| `/onboarding/goal` | "What brings you here?" (Evaluate deals · Manage rentals · Host stays · Find a place · Buy/Sell · Agent). Sets the default nav and home | user | M01 | P0 |
| `/onboarding/org` | Create or join an org (solo investors get a personal org automatically) | user | M01 | P0 |
| `/onboarding/checklist` | Stripe-style setup checklist (add property, connect payouts, invite team, connect AI tool) | user | M01 | P0 |
| `/app/approvals/mcp/:id` | Review one action an AI tool wants to take: plain-language preview, tool, client name, expiry countdown | user | M26 | P-MCP1.5 |
| `/oauth/consent` | OAuth consent for MCP or API clients: org picker, scopes, *Allow* | user | M26 | P-MCP1 |
| `/apply/:token` | Applicant flow without an account (an account is created at the end) | token | M06 | P3 |
| `/sign/:token` | E-sign ceremony | token | M24 | P3 |
| `/pay/:token` | Pay a charge or invoice | token | M10 | P2 |
| `/share/:token` | Read-only shared deal report or listing packet | token | M25 | P-D2 |

### 4.3 App workspace — Deals (M25)

| Route | Page | Auth | Phase | Primary action |
|---|---|---|---|---|
| `/app/deals` | Deal pipeline: board or table view, filters by strategy, status, and decision | `org:deal.read` | P-D | New analysis |
| `/app/deals/new` | Start an analysis: address or listing URL, strategy picker, Quick/Full | `org:deal.write` | P-D | Start |
| `/app/deals/:id` | Redirects: `mode = QUICK` → `/quick`; otherwise the first incomplete step, or `/results` once complete | — | P-D | — |
| `/app/deals/:id/quick` | Quick mode: inputs left, live results right (§5.3) | `org:deal.write` | P-D | Go deeper |
| `/app/deals/:id/:step` | Wizard step (`property`, `income`, `expenses`, `financing`, `value_add`, `strategy`, `analysis`, `decision`). Today's evaluator route `/evaluations/:id/:step` maps here 1:1 | `org:deal.write` | P-D | Continue |
| `/app/deals/:id/results` | One-page results dashboard (KPIs, charts, criteria, risks) | `org:deal.read` | P-D | Record decision |
| `/app/deals/:id/scenarios` | Scenario manager: duplicate, tweak, and compare financing or strategy side by side | `org:deal.write` | P-D2 | Add scenario |
| `/app/deals/:id/sensitivity` | One-way tornado chart and two-way grid (e.g. rent × rate) | `org:deal.read` | P-D2 | — |
| `/app/deals/:id/projections` | Proforma and DCF (NPV/IRR), refinance, tax/depreciation, Profit First | `org:deal.read` | P-D | — |
| `/app/deals/:id/comps` | Sales comps and ARV; rent comps (manual entry first, provider later) | `org:deal.write` | P-D2 | Add comp |
| `/app/deals/:id/history` | Snapshots and decisions over time (existing `HistoryView`) | `org:deal.read` | P-D | Open snapshot |
| `/app/deals/:id/history/:kind/:recordId` | Read-only snapshot or decision (existing `SnapshotView`) | `org:deal.read` | P-D | Restore as new scenario |
| `/app/deals/:id/activity` | Event timeline (existing `ActivityView`) | `org:deal.read` | P-D | — |
| `/app/deals/:id/report` | Printable or PDF report builder, with a share-link toggle | `org:deal.read` | P-D2 | Download PDF / Share |
| `/app/deals/compare?ids=…&metric=…` | Compare 2–6 deals (existing `CompareView`) | `org:deal.read` | P-D | — |
| `/app/deals/import` | CRM JSON or CSV import (existing `CrmImport`) | `org:deal.write` | P-D | Import |
| `/app/deals/settings` | Default criteria (DSCR, cash flow, CoC, cap rate), default assumptions, buy box | `org:deal.admin` | P-D | Save |
| `/app/market` | Market research: state risk labels, market phase, rent and price trends, STR heat map (later) | `org:deal.read` | P-D3 | — |

### 4.4 App workspace — Portfolio & property

| Route | Page | Auth | Module | Phase |
|---|---|---|---|---|
| `/app` | Role-shaped home dashboard (§6.12) | user | M20 | P0 |
| `/app/portfolio` | Portfolio overview: value, equity, cash flow, estimated vs actual (Stessa-style) | `org:property.read` | M02/M12/M25 | P3 |
| `/app/properties` | Properties table: units, occupancy, rent, balance | `org:property.read` | M02 | P0 |
| `/app/properties/new` | Add property (address autocomplete → type → units) | `org:property.write` | M02 | P0 |
| `/app/properties/:id/{overview\|deals\|listings\|leasing\|bookings\|money\|maintenance\|sales\|documents}` | Property tabs (§3.3) | per tab | many | P0+ |
| `/app/properties/:id/units/:unitId` | Unit detail: readiness, occupancy, meters | `org:property.read` | M02 | P0 |
| `/app/tasks` | My tasks and team tasks: list and calendar, with saved views | any membership | M27 | P3 |

### 4.5 App workspace — Listings, leasing, stays

| Route | Page | Module | Phase |
|---|---|---|---|
| `/app/listings` | Listings table with status filters (Draft, Pending review, Published, Paused, Closed) | M03 | P1 |
| `/app/listings/new?propertyId=&mode=` | Listing wizard (Airbnb-style steps, §6.1) | M03 | P1 |
| `/app/listings/:id/edit/:step` | Listing wizard step | M03 | P1 |
| `/app/listings/:id/performance` | Views, saves, inquiries, conversion funnel | M20 | P1 |
| `/app/leasing/inquiries` | Inquiry pipeline (kanban: New → Contacted → Tour scheduled → Applied → Closed) | M05 | P1 |
| `/app/leasing/showings` | Showing calendar and self-tour slots | M05 | P1 |
| `/app/leasing/applications` | Application list, plus comparison table per listing | M06 | P3 |
| `/app/leasing/applications/:id` | Application review (screening, income, documents, decision) | M06 | P3 |
| `/app/leasing/leases` | Leases table (Active, Expiring ≤ 60 d, Month-to-month, Ended) | M07 | P3 |
| `/app/leasing/leases/new?applicationId=` | Lease builder | M07/M24 | P3 |
| `/app/leasing/leases/:id` | Lease detail: terms, charges, documents, renewal, move-out | M07 | P3 |
| `/app/host/calendar` | Multi-property calendar with drag-select to block or set prices | M08/M09 | P2 |
| `/app/host/bookings` | Requests (manual approval), upcoming, in-stay, past | M08 | P2 |
| `/app/host/bookings/:id` | Booking detail: guest, price snapshot, payments, messages, review | M08 | P2 |
| `/app/host/promotions` | Promo codes and stay extras | M29/M08 | P2 |
| `/app/host/pricing` | Base, weekend, seasonal, length-of-stay, and fee rules, with a preview | M09 | P2 |

### 4.6 App workspace — Money, maintenance, sales, inbox, reports, settings

> **Amendment (2026-12-27, Phase 7 workspace shell):** provider keys, the lead webhook and the shortcut toggle of the local app live at `/app/settings/integrations`. This package had no section for them. See `docs/specs/phase-7-workspace-shell-spec.md`.

| Route | Page | Module | Phase |
|---|---|---|---|
| `/app/money/rent-roll` | Rent roll | M11 | P3 |
| `/app/money/delinquency` | Aging board (0–30 / 31–60 / 61–90 / 90+) with bulk reminders | M11 | P3 |
| `/app/money/charges/new` | One-off charge or credit | M11 | P3 |
| `/app/money/payments` | Payments received, payouts, refunds | M10 | P2 |
| `/app/money/ledger` | Journal and GL explorer (accountant) | M12 | P3 |
| `/app/money/owner-statements` | Generate, review, and send owner statements | M12 | P3 |
| `/app/money/deposits` | Deposit register and move-out settlements | M13 | P3 |
| `/app/maintenance` | Work-order kanban (New → Triaged → Awaiting approval → Scheduled → In progress → Completed) | M14 | P3 (basic), P4 (full) |
| `/app/maintenance/:id` | Work order: photos, AI triage suggestion, vendor, estimate, approval, invoice | M14 | P3 (basic), P4 (full) |
| `/app/money/bank` | Bank import, matching, reconciliation | M12 | P3 |
| `/app/money/bills` | Vendor bills: approve and pay | M12 | P3 |
| `/app/utilities` | Meters, readings, utility bill split | M28 | P4 |
| `/app/maintenance/schedules`, `/app/maintenance/incidents` | Preventive schedules; building-wide incidents | M14 | P4 |
| `/app/announcements` | Compose, preview recipients, schedule | M18 | P4 |
| `/app/maintenance/inspections/:id` | Inspection checklist (mobile-first, photo per item) | M14 | P3 |
| `/app/vendors` | Vendor directory with compliance badges | M14 | P4 |
| `/app/sales/listings` | Sale listings with offer counts | M15 | P5 |
| `/app/sales/offers/new?listingId=&dealId=` | Make-offer wizard (§6.9). Buyers without a workspace use `/portal/buyer/offers/new` | M15 | P5 |
| `/app/sales/offers/:id` | Offer detail and counter builder | M15 | P5 |
| `/app/sales/listings/:id/offers` | Seller offer-comparison table | M15 | P5 |
| `/app/sales/transactions/:id` | Transaction timeline, milestones, parties, documents | M15 | P5 |
| `/app/inbox` | Unified inbox (inquiries, tenants, guests, vendors) | M05/M18 | P1 |
| `/app/reports` | Report gallery, then report view with filters and export | M20 | P3/P4 |
| `/app/settings/{profile\|org\|team\|roles\|billing\|payouts\|rent-rules\|notifications\|templates\|compliance}` | Settings sections | M01/M10/M11/M18 | P0+ |
| `/app/settings/connections` | **AI tools and MCP connections** (§6.13) | M26 | P-MCP1 |
| `/app/settings/automation` | Daily run results, *Run now*, assignment rules | M27/M14 | P3 |
| `/app/settings/developers` | API keys, webhooks, logs (Stripe-style) | M22 | P6 |

### 4.7 External portals

| Route | Portal | Module | Phase |
|---|---|---|---|
| `/portal/renter` (`/saved`, `/searches`, `/wanted`, `/applications`, `/applications/new`, `/trips`, `/trips/:id`, `/messages`) | Renter / guest | M19 | P1/P2 |
| `/portal/tenant` (`/home`, `/pay`, `/payments`, `/maintenance`, `/maintenance/new`, `/maintenance/:id`, `/lease`, `/insurance`, `/meters`, `/documents`, `/messages`, `/move-out`, `/deposit`) | Tenant | M19 | P3 |
| `/portal/owner` (`/dashboard`, `/statements`, `/approvals`, `/properties/:id`, `/documents`, `/deals`) | Owner (the deals view is read-only for PM-managed owners) | M19/M25 | P3 |
| `/portal/vendor` (`/jobs`, `/jobs/:id`, `/invoices`, `/compliance`) | Vendor | M19 | P4 |
| `/portal/buyer` (`/offers`, `/offers/new`, `/offers/:id`, `/transactions/:id`) | Buyer | M19/M15 | P5 |
| `/portal/seller` (`/listing`, `/offers`, `/net-sheet`, `/transactions/:id`) | Seller | M19/M15 | P5 |

### 4.8 Admin

`/admin` (metrics) · `/admin/users` · `/admin/orgs` · `/admin/moderation/{listings|reviews|reports}` · `/admin/disputes/:id` · `/admin/jurisdictions` · `/admin/fees` · `/admin/flags` · `/admin/audit` · `/admin/mcp` (client registry, tool usage, abuse) — modules M17, M21, and M26.

---

## 5. Deal Evaluation (M25)

The deal evaluator is the **front door** for investors. Its core is already built: LTR, BRRRR, projections, decisions, history, and compare (goals M25.1 Table A). This section defines how its existing seven-step flow is kept intact while it gains strategies, scenarios, sharing, and hand-offs to the rest of the platform.

### 5.1 Entry points (where a deal analysis can start)

| Entry | What happens | Pre-filled |
|---|---|---|
| `/app/deals/new` | Blank start | — |
| *Analyze this deal* button on `/listings/:slug` (sale listings) | Creates a deal linked to the listing | Address, price, beds/baths, sq ft, year built, taxes, HOA, photos |
| *Analyze as rental* on a rent listing the user owns | Creates a hold-analysis deal for the user's own property | Rent and property facts |
| ⌘K → *Analyze 123 Main St* | Quick mode | Address (geocoded) |
| `/tools/rental-calculator` (public) | Anonymous Quick mode; *Save* prompts signup and then migrates the analysis | Whatever was typed |
| CRM import | One deal per record (existing behavior) | Mapped fields |
| MCP tool `deals_create_evaluation` | Deal created from an AI chat (see the MCP spec) | Whatever the model supplied, flagged `source: mcp` |
| Property → *Re-evaluate* (owned property) | A hold/refi/sell analysis using actuals from the ledger | Actual rent, expenses, and loan balance |

### 5.2 Start screen — `/app/deals/new`

Layout: a single centered card (DealCheck/Typeform-like), three questions, then **Start**.

1. **Address or listing URL.** Autocomplete from MapsProvider. A pasted URL from our own marketplace is resolved; an external URL is stored as a reference only, with no scraping.
2. **Strategy.** Cards with icon, one-line description, and "Best for" text:
   - Long-term rental (buy & hold)
   - Short-term rental
   - BRRRR
   - Fix & flip
   - Multifamily (5+ units) / commercial
   - Wholesale
3. **Mode.** *Quick (≈1 min, about 6 inputs)* or *Full (detailed wizard)*. The default is Quick for first-time users and Full afterwards. The choice is remembered per user.

**Start** creates the evaluation immediately (`POST /api/v1/evaluations`) so it is never lost, then routes to the first step (Full) or to the Quick sheet.

### 5.3 Quick mode — `/app/deals/:id/quick`

A single screen with a two-column layout: inputs on the left, live results on the right. On mobile the layout stacks, and a sticky KPI bar sits at the bottom.

**Pre-filled values.** Quick mode pre-fills and *accepts* vacancy, closing costs 3 %, rate 7.5 %, term 30 years, and rent-ready repairs $0 (goals M25.4). They sit in a collapsed *Assumptions (5)* row under the inputs, each tagged *Suggested* and editable. This is the only screen where suggestions count without a click (exception to P3). Without them, the engine could never return a verdict from six inputs.

| Strategy | Inputs the user must give |
|---|---|
| LTR | Price, rent/mo, cash or financed (down %), expenses (total/mo; a % of rent helper converts to dollars) |
| STR | Price, ADR, occupancy %, average stay nights, cleaning cost per turn, platform fee %, opex/mo, cash or financed (down %) |
| BRRRR | Price, rehab, ARV, rent/mo, expenses (total/mo), cash or financed (down %), refi LTV % |
| Flip | Price, rehab, ARV, hold months, holding costs/mo, selling cost %, cash or financed (down %, rate, points) |
| Multifamily | Price, units, avg rent/unit, expenses (total/mo; an expense-ratio helper converts to dollars), cash or financed (down %) |
| Wholesale | ARV, repair estimate, contract price, buyer's target % (70% rule), assignment fee |

**What shows when (Quick results panel)**

| Condition | Panel shows |
|---|---|
| Fewer than the minimum inputs | Ghost KPI tiles reading `Unknown`, plus the list "Add price and rent to see cash flow" |
| Minimum inputs present | KPI tiles (strategy-specific, §5.6), a verdict chip (goals M25.4 table) with a *Quick estimate* tag, and up to three reasons |
| A value relies on a suggestion | A dotted underline and a *Suggested* tag; one click confirms or edits it |
| Any input changes | The server is called 400 ms after the last keystroke and results update when it answers (target ≤ 300 ms). The old values stay visible, dimmed, until then. No client-side math |
| User clicks **Go deeper** | Typed inputs carry into the Full wizard (no re-entry). Suggested values go back to unconfirmed. The wizard opens at the first incomplete step |

### 5.4 Full wizard — `/app/deals/:id/:step`

This keeps the evaluator's existing steps and adds one **Strategy** step that groups strategy-specific inputs. LTR and BRRRR exist today. STR, Flip, Multifamily unit mix, and Wholesale are new engine services (goals M25.1 Table B, phases P-D2/P-D3). Until a strategy ships, its card in the strategy picker shows **Coming soon** and can't be selected.

Legend: ✅ means the field is on today's evaluator screen. 🆕 means it is new in the platform. A 🆕 field backed by a Table B service is hidden until that service ships.

```
property → income → expenses → financing → [value_add] → [strategy] → analysis → decision
                                             optional      shown for STR/Flip/MF/Wholesale/BRRRR
```

| Step | Fields (existing ✅ / new 🆕) | Rules shown in the UI |
|---|---|---|
| **Property** | ✅ address, asset type, state, sq ft, year built, market phase (these three must be confirmed), unit count, purchase price, rent-ready repairs · 🆕 beds/baths, lot, photos, link to listing | Square feet uses the 1,000 sq ft engine default only as a suggestion. The market phase changes the suggested vacancy. The state shows a landlord-flexibility risk label with its as-of date and source. |
| **Income** | ✅ monthly rent, other income, vacancy % (default from market phase, override keeps its *Your override* source) · 🆕 per-unit rent roll for MF; STR revenue block lives on the Strategy step | Vacancy source label: "Default for Expansion" or "Your override". *Reset to default* link. |
| **Expenses** | ✅ itemized (taxes, insurance, HOA, management, maintenance reserve, owner-paid utilities, other) **or** a single total (monthly/annual) · 🆕 CapEx reserve, % of rent helpers | Switching method preserves both sets of values. Converted values are offered only as suggestions. Show the expense ratio live. |
| **Financing** | ✅ purchase mode (cash/financed, required), loan type (DSCR, Conventional, FHA, creative), down payment / LTV, rate, term, closing costs (required in both modes; suggestions 7.5%, 30 y, 3%) · 🆕 points, interest-only months, seller financing, hard money, second loan | Cash mode hides loan fields, and DSCR shows "Not applicable". Show the loan summary inline: loan amount, P&I/mo, annual debt service, and cash to close. |
| **Value-add** (optional) | ✅ rehab level preset (None/Light/Medium/Heavy → $0/$20/$37.50/$65 per sq ft suggestions), rate, contingency %, ARV, refi LTV % | Never blocks Analysis. Equity capture may be negative ("No equity captured"). |
| **Strategy** 🆕 | STR: ADR, occupancy by month (12 sliders or a flat value), cleaning fee, turnovers, platform fee %, furnishing cost, STR-specific opex (utilities, supplies, software) · Flip: hold months, holding costs/mo, selling costs %, hard-money terms, draws · BRRRR: stabilization months, refi rate/LTV, seasoning · MF: unit mix table, other income (laundry, parking), expense ratio · Wholesale: contract price, assignment fee, end-buyer MAO % | Visible only for the chosen strategy. A *Switch strategy* link keeps all inputs. |
| **Analysis** | ✅ results blocks (KPIs, market, value-add, projection, refinance, depreciation, Profit First) · 🆕 sensitivity preview, strategy KPIs | See §5.6. |
| **Decision** | ✅ Pursue / Pass / Investigate further, plus a note. Readiness check (`GET /decision-readiness`): Pursue/Pass need complete inputs, and Investigate allows missing inputs but lists them | If there are warnings (goals M25.4), show each as a checkbox that must be ticked before Pursue or Pass. After a decision, show the next-step hand-offs (§5.9). If inputs, criteria, or the chosen scenario change later, the decision shows as **Outdated** (existing rule). |

**Step navigation UI**
- The left stepper shows each step as ✓ complete, ● current, `n missing` in warning color, or `Optional`.
- Footer: `← Back` · `Save status` · `Continue →` (primary). On the last input step, *Continue* becomes **See results**.
- Every step is reachable directly; a missing-input banner on Analysis links back to each gap.
- Archived evaluations are read-only: show a banner *Archived — read only* with an *Unarchive* button. Saves return 409 and the UI must never attempt them.

### 5.5 Results dashboard — `/app/deals/:id/results` (and the Analysis step)

```
┌ Header: 123 Main St · LTR · [Meets criteria ✓] · Saved 2 min ago · [Scenario: Base ▾] [Share] [PDF] [Record decision]
├ Disclaimer line (muted)
├ KPI row (6 tiles, strategy-specific) — each tile: value, target, delta vs target, ⓘ formula
├ Two columns
│   Left (2/3):  Monthly cash-flow waterfall (Rent → Vacancy → Opex → Debt service → Cash flow)
│                Criteria checklist (DSCR ≥ 1.20 ✓, Cash flow ≥ $300 ✗ −$42 short …) with "Edit criteria"
│                Projection chart (1–10 y today, up to 30 y from P-D2: cash flow, equity, loan balance) + table toggle
│   Right (1/3): Cash needed to close (down, closing, rehab, reserves)
│                Risks & assumptions (state risk label, market phase, vacancy source, suggestions in use)
│                Missing inputs (if any) with jump links
├ Tabs: Sensitivity · Projections & DCF · Refinance · Tax · Profit First · Comps
└ Footer: History (n snapshots) · Activity
```

**What shows when**

| State | Header verdict | KPI tiles | Decision button |
|---|---|---|---|
| Inputs incomplete | `Incomplete — 3 inputs missing` (neutral) | Computable ones show values; the others show `Unknown` with ⓘ | *Record decision* opens with only *Investigate further* enabled, plus an explanation |
| Complete, `meets_criteria` | `Meets your criteria` (success) | All values | All three options are enabled. Pursue is pre-highlighted but not preselected. |
| Complete, `near` | `Near — below 1 of 2 targets` (warning) | Missed tiles carry a delta | All enabled |
| Complete, `misses_criteria` | `Misses your criteria — negative cash flow` (danger) | Missed tiles carry a red delta | All enabled |
| Decision recorded and still current | Chip: `Decision: Pursue · Dec 20` | — | Becomes *Change decision* |
| Inputs changed after the decision | Chip: `Decision outdated` (warning) with a *Review* link | — | *Record new decision* |
| Scenario other than Base selected | A banner names the scenario; a *Compare with Base* link appears | Deltas compared with Base | The decision applies to the evaluation and records the scenario ID |
| Engine version changed since the last snapshot | Info banner: "Calculations updated (2026.12.7 → 2027.01.0). Re-run to refresh." | — | — |

### 5.6 KPI tiles per strategy

| Strategy | Tiles (in order) |
|---|---|
| LTR | Monthly cash flow · Cash-on-cash · Cap rate · DSCR · Total cash needed · 5-yr IRR |
| STR | Monthly cash flow (avg) · Annual revenue · Occupancy break-even % · CoC · Cap rate · DSCR |
| BRRRR | Cash left in deal · Cash out at refi · Equity capture · Post-refi cash flow · Post-refi CoC (∞ if $0 left in) · DSCR at refi |
| Flip | Net profit · ROI · Annualized ROI · Max allowable offer (70% rule) · Total cash needed · Hold months |
| Multifamily | NOI · Cap rate · Price/unit · GRM · Break-even occupancy · DSCR |
| Wholesale | Assignment fee · End-buyer MAO · Spread vs contract · End-buyer profit estimate |

### 5.7 Scenarios, sensitivity, comps

- **Scenarios** (`/scenarios`): a table with one column per scenario (Base, 20% down DSCR, 25% down Conventional, Cash, STR version …) and rows of key inputs and KPIs. Best values are bolded per row. Actions: *Duplicate*, *Rename*, *Set as primary*, *Delete* (Base cannot be deleted). Limit: Base + 5. Pattern: DealCheck "Offers & financing" comparison.
- **Sensitivity** (`/sensitivity`):
  - *One-way tornado:* each driver (rent, vacancy, rate, price, opex, ARV) moves ±10% (configurable), and the chart shows the cash-flow or IRR swing. Drivers are sorted by impact.
  - *Two-way grid:* the user picks the X and Y drivers and the output metric. Cells are colored against the target and the current-case cell is outlined.
  - A table alternative is always available.
- **Comps & ARV** (`/comps`): add comps manually (address, price, sq ft, sold date, distance, condition), with the adjusted $/sq ft computed. The ARV suggestion is the median adjusted value with a 25th–75th percentile range (goals M25.4). It is never auto-applied (P3). A rent-comps tab works the same way. A provider-backed import comes later and is labeled with source and date.

### 5.8 Report & share — `/app/deals/:id/report`

- Builder: toggle sections (summary, photos, KPIs, cash flow, projections, comps, assumptions, disclaimer). Branding comes from the org logo and colors.
- Output: a PDF (rendered server-side from the same Vue components with a print stylesheet), and/or a **share link** `/share/:token` with expiry (7, 30 (default), 90 days, or never), optional password, view count, and revoke.
- Shared views show values from a snapshot as of a date. They never show live edits.

### 5.9 Hand-offs after a decision (the "golden thread")

| Decision / status | Next-step card shown on the Decision step and results header |
|---|---|
| **Pursue** + linked sale listing | **Make an offer** → `/app/sales/offers/new?listingId=&dealId=` (price pre-filled from the scenario's purchase price) |
| **Pursue**, no listing | *Track in pipeline* (status → `under_contract` when ready), *Share with partner/lender*, *Download report* |
| **Investigate further** | Checklist of missing inputs with a *Remind me* date |
| **Pass** | *Archive* (one click, undoable) and *Similar deals* (saved-search suggestion) |
| Pipeline status → **Closed** | **Convert to property** → `/app/properties/new?fromDeal=:id` (pre-fills property, units, purchase price, loan). The deal stays linked, and Portfolio then shows **Estimated (deal) vs Actual (ledger)**. |
| Owned property, re-evaluated | *Refinance analysis*, *Sell vs hold* (net proceeds vs projected IRR), *List for rent* / *List as stay* |

### 5.10 Deal pipeline — `/app/deals`

- **Views:** *Board* (columns = `analysis`, `under_contract`, `closed`, `rejected`, the existing statuses, shown with friendly labels) and *Table* (sortable KPIs). The view choice is remembered.
- **Card:** photo thumbnail, address, strategy chip, primary KPI (by strategy), decision chip, and an *outdated* dot.
- **Filters:** strategy, decision, status, criteria met, archived toggle, tags.
- **Bulk actions:** compare (2–6), archive, tag, export CSV.
- **Local metric panel** (existing): decisions recorded per month, split complete vs incomplete. It appears on Home for investor personas.

---

## 6. Core Platform Flows

Each flow lists its steps and states as **screen → what shows → primary action → system effect**.

### 6.1 Create & publish a listing (Owner/Host/Agent) — pattern: Airbnb listing wizard + Zillow Rental Manager

| # | Screen (`/app/listings/:id/edit/:step`) | What shows | Primary | Effect |
|---|---|---|---|---|
| 1 | `mode` | Cards: For rent (long-term) · Short-term stay · For sale. Pick property/unit or *Add new*. | Continue | Draft listing created |
| 2 | `basics` | Beds, baths, sq ft, type, amenities checklist (enums from goals M02/M03) | Continue | Autosave |
| 3 | `photos` | Drag-drop uploader, reorder, cover selection, AI room tags (optional) | Continue | At least `listing.minPhotos` (5) to submit. Below that, the step shows a warning; step 8 blocks |
| 4 | `description` | Title and description. *Write with AI* button. **Fair-housing linter** runs live, flags phrases inline, and suggests alternatives. | Continue | Lint must pass before publish |
| 5 | `pricing` | Rent: rent, deposit, fees, lease terms. Stay: base nightly, weekend, cleaning, min nights, cancellation policy. Sale: list price, *Run CMA* link. | Continue | — |
| 6 | `availability` | Rent: available date, showing slots. Stay: calendar import (iCal), booking mode AUTO/MANUAL. Sale: open houses. | Continue | — |
| 7 | `screening` (rent) / `disclosures` (sale) | Published uniform screening criteria; required disclosures upload | Continue | Sale cannot publish without disclosures |
| 8 | `review` | Preview exactly as the public sees it, plus a checklist of blockers | **Publish** (calls `submit`) | Status → `PENDING_REVIEW` (approval on, or safety scan flagged) or `PUBLISHED` |

*Save & exit* is always available. The listings table shows drafts with a progress percentage.

### 6.2 Search → listing detail → contact (Renter/Buyer/Guest) — pattern: Zillow/Redfin/Airbnb

**`/search`**
- Desktop: a 55/45 split with the list on the left and the map on the right. *Search as I move the map* is on by default. *Draw area* is available. Pins show price; hover highlights the list card and vice versa.
- Mobile: list first, with a floating *Map* toggle.
- Filters: mode tabs (Buy/Rent/Stays) and pills (Price, Beds, Home type, More). Stays adds a date-range and guests picker. *More* opens a drawer. Active filters show as removable chips.
- Empty results: "No matches in this area." Offer to *Zoom out*, *Remove the X filter*, or *Save this search*.
- **Save search**: a modal with name and alert frequency (Instant/Daily/Weekly). Requires sign-in; the search is preserved through signup.

**`/listings/:slug`** (layout by mode)

| Block | Sale | Long-term rent | Stay |
|---|---|---|---|
| Hero | Photo grid (1 large + 4) and *Show all photos* | same | same |
| Sticky right card | Price, est. payment, **Request tour** (primary), *Analyze this deal*, *Make offer* (P5; becomes primary) | Rent, deposit, available date, *Request tour*, **Apply now** | Nightly price, date picker, guests, price breakdown, **Reserve** |
| Q&A | Public questions and answers | same | same |
| Body | Facts, description, price/tax history, HOA, schools (no "school quality" ranking used for steering), map | Facts, amenities, pet policy, fees table (all-in monthly cost), screening criteria | Amenities, house rules, cancellation policy, reviews, host card |
| Footer | Similar homes, disclaimer | Similar rentals, fair-housing notice | Similar stays |

**Contact flow:** an inline form (prefilled for signed-in users) sends an inquiry, opens a thread in `/portal/renter/messages`, and shows the expected response time from the owner's stats.

### 6.3 Book a stay — pattern: Airbnb

1. On the listing, the date picker greys out unavailable nights (from availability). The price breakdown updates live: nights × rate, cleaning, service fee, taxes, total.
2. **Reserve** → `/stays/:slug/book` shows trip summary, guest count, message to host (required for MANUAL), payment (Stripe Elements), cancellation policy text (snapshot), and house rules checkbox.
3. **Confirm and pay**:
   - **AUTO** → `CONFIRMED`, then a confirmation page with the trip timeline.
   - **MANUAL** → `PENDING_APPROVAL` with a card authorization (not a charge). A banner reads "Your card is not charged unless the host accepts. The host has 24 h to respond." Host declines → `DECLINED`; no answer → `EXPIRED`. Either way the authorization is released and the user is notified.
   - **MANUAL, approved but the capture fails** → back to `PAYMENT_PENDING`: "Update your card within 24 h to keep this stay."
4. Errors:
   - Dates taken mid-checkout (overlap constraint) → "Those dates were just booked", with suggestions for nearby dates. Never charge.
   - Payment fails → stay on the page and show the inline error. The idempotency key prevents double charges.
5. **Trip page** `/portal/renter/trips/:id`: a timeline (Booked → Check-in instructions at T−48 h → Stay → Review window 14 d), messages, *Change dates or guests* (shows the price difference; the host must accept), *Cancel* (shows the refund, line by line, from `cancellation-preview` before confirming). Access codes appear here 48 h before check-in.
6. **Price changed** between quote and submit (`PRICE_CHANGED`) → show the old and new totals and ask the user to confirm again.

### 6.4 Apply for a rental — pattern: Zillow Rental Manager / TurboTenant

1. *Apply now* → `/apply/:token` (or signed in → `/portal/renter/applications/new?listingId=`).
2. Steps: About you → Residence history → Income & employment (upload pay stubs or connect payroll later) → Co-applicants (invite by email; each completes their own part) → Pets & vehicles → Consent & fee (screening consent text, fee payment) → Review & submit.
3. **What shows when:**
   - Fee unpaid → submit is disabled with the reason.
   - Co-applicant pending → status `Waiting on Alex`.
   - Submitted → progress tracker (Submitted → Screening → Decision). `CONDITIONALLY_APPROVED` shows the conditions with *Accept* / *Decline*.
4. **Reusable application:** a second application within 30 days pre-fills everything except the consent.
5. **Owner side** `/app/leasing/applications?listingId=`: a comparison table with income-to-rent ratio, each check's result, document completeness, and submission time.
   - The table never shows protected attributes. Sort is by submission time by default.
   - Decision buttons: *Approve* / *Conditionally approve* (e.g. extra deposit) / *Decline* (requires a reason from the published criteria). Decline produces an adverse-action notice.

### 6.5 Lease → sign → move-in — pattern: DocuSign + Avail

1. From an approved application, *Create lease* → `/app/leasing/leases/new` builder: terms (start, end, rent, due day, deposit, fees, proration preview), clauses (jurisdiction template), addenda, required disclosures (lead paint pre-1978 enforced).
2. **Preview PDF** → **Send for signature**, which creates a signature request (signing order: tenants, then landlord).
3. The tenant gets an email linking to `/sign/:token`: *Start* → fields highlighted in sequence → *Finish*, plus a download.
4. On completion, the lease becomes `SIGNED` (chip: *Upcoming*) and turns `ACTIVE` on its start date. The first charges post (prorated), a tenant portal invite is sent, and a move-in inspection is scheduled.
5. Tenant first login `/portal/tenant/home` shows an onboarding checklist: set up autopay, renters insurance, move-in inspection, utilities.

### 6.6 Pay rent — pattern: Avail / Bilt

**`/portal/tenant/home`** — *Rent due* card states

| State | Card shows | Primary |
|---|---|---|
| Not yet due (> 5 d) | "Next rent $1,850 due Jan 1" and the autopay status | Set up autopay (if off) |
| Due within 5 d | Amount, due date, breakdown (rent, utilities, fees) | **Pay now** |
| Due today / in grace | Amount, "A late fee of $75 applies after Jan 6" (due Jan 1 + 5 grace days) | **Pay now** |
| Late | Amount including the late fee, in red, plus a link to the ledger | **Pay now** |
| Partial payments allowed | Amount input defaulting to the full balance | Pay |
| Paid | "Paid Dec 28 · Receipt" | — |
| Autopay scheduled | "Autopay will charge $1,850 on Jan 1 from Chase ••1234" | Manage |

Payment screen: saved methods (ACH first, with the fee difference shown), amount, date, **Pay**. The receipt page has a PDF.

### 6.7 Maintenance request → resolution — pattern: AppFolio / Latchel

1. If an incident is active for the property, its message shows first ("Water is off until 4 pm"), with *My issue is different*.
   Tenant: `/portal/tenant/maintenance/new` collects category (AI suggests one from text/photo), description, photos/video, permission to enter, availability windows, and an emergency toggle. Emergency shows a call-now banner with the emergency number.
2. Staff: a card appears on the kanban in **New**. The AI triage chip suggests priority and trade, and staff accept or override it.
3. Assign a vendor → the vendor portal job, with estimate submission.
4. If the estimate exceeds the owner threshold, the card moves to **Awaiting approval**. The owner portal `/portal/owner/approvals` shows photos, estimate, and *Approve* / *Decline* / *Ask question*.
5. Scheduled → In progress → Completed (completion photos and the vendor invoice). The bill posts to the ledger, the tenant gets a satisfaction rating prompt, and the owner statement line follows automatically.

### 6.8 Owner statements & portfolio — pattern: Stessa / Buildium

- `/portal/owner/dashboard`:
  - Tiles: this month's income, expenses, net, distributions, and occupancy.
  - Properties list with estimated (from the deal) vs actual cash flow and variance color.
  - Pending approvals.
- `/portal/owner/statements`: monthly list. Each statement is a PDF plus web view with drill-down to transactions.

### 6.9 Offer → close (buy/sell) — pattern: Redfin / Opendoor + Qualia

**Buyer `/app/sales/offers/new?listingId=&dealId=`** steps:
1. Price, with an *offer strength* meter and benchmarks (list price, the deal analysis max price, CMA).
2. Earnest money.
3. Financing (pre-approval upload).
4. Contingencies (inspection/financing/appraisal days, appraisal gap).
5. Closing date.
6. Escalation clause (optional).
7. Review (disclaimer: not legal advice).
8. **Submit** sends the offer for buyer e-sign, then to the seller.

The *offer strength* meter is a rule-based label (Strong / Fair / Weak) from price vs. list, down payment, number of contingencies, and pre-approval attached. It never predicts acceptance.

**Seller `/app/sales/listings/:id/offers`:** a comparison table with columns per offer. Rows:
- price and net proceeds;
- financing type, down payment, and earnest money;
- contingencies;
- close date;
- escalation.

Actions are *Accept*, *Counter*, and *Decline*. *Counter* opens the builder pre-filled.

**Transaction `/app/sales/transactions/:id`:**
- A vertical timeline of milestones with due dates (earnest money, inspection end, appraisal, financing commitment, final walkthrough, closing).
- Countdown chips turn amber at ≤ 3 days and red when overdue.
- A party roster and a document checklist.
- The **Wire-fraud warning** is a mandatory banner at contract, T−7, and T−3 days. The buyer must acknowledge the first one, and the acknowledgment is logged.

### 6.10 Move-out & deposit — pattern: Avail

1. The tenant gives notice in the portal, picking a date validated against the lease notice period.
2. Staff schedule the move-out inspection and compare it side by side with move-in photos.
3. The deposit settlement builder has itemized deductions with photos, a jurisdiction deadline countdown, and a preview of the letter.
4. *Send* delivers the letter and pays the undisputed refund now. The deducted part shows as *Pending tenant response* until the tenant accepts, 14 days pass, or a dispute is decided (goals M13).

### 6.11 Host calendar — pattern: Airbnb multi-calendar + PriceLabs

- Rows are listings and columns are days (a horizontal scroll of 90 days). Cells show price and booking bars.
- Drag-select opens a side panel to set the price, min nights, and block or unblock.
- Booking bars open a booking drawer.
- Color legend: booked, blocked, iCal-imported, request pending.

### 6.12 Role-shaped home — `/app`

| Persona | Home widgets (in order) |
|---|---|
| Investor | *Analyze a deal* input · Deals needing a decision · Outdated decisions · Pipeline counts · Portfolio snapshot (if any) · Monthly decision metric |
| Owner/PM staff | Today: tasks due · Rent collected vs expected (month) · Delinquency · Open work orders by priority · Leases expiring 60 d · Vacancies |
| Host | Today's check-ins/outs · Pending requests (with countdown) · Occupancy next 30 d · Payouts |
| Agent | Active listings · New inquiries · Offers awaiting response · Deadlines this week |

The first visit shows the onboarding checklist (dismissible, and restorable from Help).

### 6.13 Connect an AI tool (MCP) — `/app/settings/connections` — pattern: Notion/Slack integrations

- **Cards** for Claude, ChatGPT, VS Code / GitHub Copilot, Cursor, Gemini, and *Other MCP client*. Each card has the logo, a one-line description of what the user can do, a **Connect** button, and a *Docs* link.
- **Connect behavior per client:**
  - *Claude / ChatGPT:* a modal with the server URL (copy button) and three-step instructions (see the MCP spec §8).
  - *VS Code / Cursor:* a one-click install deep link and a JSON snippet.
  - *Gemini CLI:* a command and a `settings.json` snippet.
- **Connected clients table:** client name (from CIMD/DCR metadata), connected by, org, scopes (chips), toolsets enabled, last used, calls in the last 30 days, and a **Revoke** action.
- **Toolset toggles** per org (Deals, Listings & search, Leasing, Stays, Money (read), Maintenance, Sales, Reports), and a *read-only mode* switch.
- **Activity log:** every MCP tool call (tool, actor, client, time, result status), linked to the audit log.
- **Personal access token** (for clients without OAuth): create, name, scopes, expiry, shown once.

---

## 7. Cross-Cutting UI Patterns

| Pattern | Spec |
|---|---|
| **Activity timeline** | Every object (deal, listing, lease, booking, work order, offer) has an *Activity* tab listing events with actor, time, and before/after for edits. Sourced from the audit log and domain events. |
| **Comments & mentions** | `@user` mentions on deals, work orders, and transactions notify the mentioned user. |
| **Inbox** | Three panes: folders (All, Unassigned, Mine, Inquiries, Tenants, Guests, Vendors) · threads · conversation with a context side panel (property, lease, balance). Templates and AI draft (M23). |
| **Notifications** | A bell drawer with tabs (All / Mentions / Approvals). Items deep-link. Per-category channel preferences live in settings. |
| **Approvals** | A unified *Approvals* list (spend, bookings, applications, offers) with countdowns. |
| **Bulk actions** | Selecting table rows reveals a sticky action bar. Destructive bulk actions require typing a count. |
| **Exports** | *Export* starts an async task, a toast reports progress, and a download link arrives in notifications (ExportTask from M20). |
| **Undo** | Archive, status changes, and tag edits use an undo toast (8 s). |
| **Money movement confirm** | Every pay, refund, payout, or deposit release shows a confirm dialog that restates amount, recipient, and method. Typing is not required, but the button label restates the amount ("Refund $250"). |
| **Read-only states** | Archived, closed, or signed records show a banner explaining why, and the controls are hidden rather than disabled where possible. |
| **Data provenance** | Any value from a provider or AI shows a source tag (`MLS · Dec 12`, `AI suggestion`, `Your entry`). |
| **Org switch** | Switching org resets context, keeps the route if valid, and otherwise goes to `/app`. |
| **Impersonation** | Admin impersonation shows a persistent red banner and is read-only. |

---

## 8. Responsive, Mobile & Accessibility

| Topic | Rule |
|---|---|
| Breakpoints | `sm` 640, `md` 768, `lg` 1024, `xl` 1280. The workspace sidebar collapses to icons at `lg` and becomes a drawer below `md`. |
| Mobile-first surfaces | Tenant portal, vendor portal, inspections, renter search, booking checkout, and deal Quick mode. |
| Tables on mobile | Rows become cards. The primary column is the title, and the first three key fields stay visible. |
| Touch targets | ≥ 44×44 px. Sticky bottom action bars for primary actions on mobile. |
| Keyboard | All flows are keyboard-complete. ⌘K, `g d` (go to deals), `n` (new), `?` (shortcut help). Focus moves to the new page's main heading on route change. |
| Screen readers | A live region announces save status and recalculated KPIs (polite). Charts carry `aria-describedby` with summaries and a *View as table* toggle. |
| Color | Never the only signal: use icon + text + color (✓ Meets, ✗ Misses). Contrast ≥ 4.5:1. |
| Motion | Respect `prefers-reduced-motion`. |
| Testing | axe-core in Playwright for every route (the evaluator already has `a11y.spec.ts` and `keyboard.spec.ts`, so extend those patterns). |
| i18n | All strings via keys; numbers and dates via `Intl`. RTL-safe layout. |

---

## 9. Content, Microcopy & Legal Text

| Context | Required text |
|---|---|
| All deal outputs | "Estimates for decision support. Not financial, tax, or legal advice. Verify assumptions with qualified professionals." |
| State risk label | "Project assumption as of {date}, source {source}. Not a legal determination." |
| Listing publish | Fair-housing notice and linter results. "Equal Housing Opportunity" badge on public rent/sale listings. |
| Screening | Consent text, the published criteria link, and the adverse-action notice template. |
| Sales | "Not legal advice; consult a licensed attorney." Wire-fraud warning (goals §6) at contract, T−7 d, and T−3 d. |
| AI features | "AI-generated — review before use." AI never auto-sends or auto-publishes. |
| MCP consent | "{Client} will be able to {scopes in plain language} in {Org}. You can revoke access anytime in Settings → Connections." |

**Tone:** plain language, second person, no jargon without a tooltip. Glossary popovers come from goals §10 (NOI, DSCR, CoC, ARV, BRRRR, …).

---

## 10. UX Analytics Events & Acceptance Criteria

### 10.1 Events (name · when · properties)

| Event | When | Key props |
|---|---|---|
| `deal_started` | Evaluation created | strategy, mode, entry_point (`new`, `listing`, `palette`, `public_calc`, `import`, `mcp`) |
| `deal_step_completed` | A step becomes complete | step, missing_count |
| `deal_results_viewed` | Results opened | verdict_state, scenario_count |
| `deal_decision_recorded` | Decision saved | decision, complete (bool), missing_count, source (`web`, `mcp`) — **North Star** |
| `deal_handoff_clicked` | A hand-off card is clicked | target (`offer`, `convert_property`, `list_rent`, …) |
| `search_performed` | Search results load | mode, filters_count, map_bounds_used |
| `listing_contact_submitted` / `application_submitted` / `booking_confirmed` / `offer_submitted` | Funnel steps | listing_id, mode |
| `rent_paid` | Payment succeeded | method, autopay (bool), days_relative_to_due |
| `mcp_connected` / `mcp_tool_called` | MCP | client, toolset, tool, status |
| `plan_limit_reached` | An entitlement check fails | key, plan, surface |

Local-first installs keep analytics on the device (an existing principle). Hosted installs require consent.

### 10.2 UX acceptance criteria (apply to every route)

1. The route renders skeleton → content with no layout shift > 0.1 CLS. Interactive content appears in < 2.5 s on mid-tier mobile over 4G (LCP).
2. Every page has one primary action, a page title (`<h1>` and document title), and breadcrumbs (workspace).
3. Empty, loading, error, read-only, and permission-denied states are implemented and covered by component tests.
4. Unknown values never render as `$0` or `0%` (test with fixtures that have missing inputs).
5. Autosave forms show save status, and a failed save blocks navigation with a dialog.
6. Playwright E2E exists for each flow in §5–§6 and includes an axe scan with zero serious or critical violations.
7. Keyboard-only completion is tested for the deal wizard, booking checkout, rent payment, and the application flow.
8. Every money-movement action shows a confirm dialog with the amount in the button label.
9. Deep links work after a refresh and after login, and return the user to the intended route.
10. The existing deal evaluator E2E suites (`phase1-journeys`, `decision-loop`, `compare`, `phase3-*`) pass unchanged against the new `/app/deals/**` routes. Legacy routes `/evaluations/**` redirect to `/app/deals/**`.

---

## 11. Web App Delivery Phases

These phases are the UI view of goals §8. Each phase ships routes that are complete across all their states, not partial screens.

| Phase | Routes shipped | Demo |
|---|---|---|
| **P0 Foundation** | Auth, onboarding, `/app` shell, ⌘K, settings (profile/org/team), `/app/properties` (basic) | Sign up → create org → invite teammate → add property |
| **P-D Deal Evaluation integration** | All `/app/deals/**` routes marked P-D, `/tools/rental-calculator`, legacy redirects (LTR + BRRRR only) | Analyze address in Quick → Go deeper → record decision → compare 3 deals |
| **P-D2 Strategy expansion** | STR, Flip, and Multifamily strategy steps and KPIs; financing scenarios; sensitivity; manual comps; PDF report | Same address analyzed as LTR vs STR vs BRRRR side by side |
| **P-D3 Market data & wholesale** | Wholesale step; provider-backed comps/rent/STR data with source labels; `/app/market` | Provider comps produce a sourced ARV range |
| **P-MCP1 AI connectors (read)** | `/app/settings/connections`, `/oauth/consent`, `/admin/mcp` | Connect Claude → "analyze 123 Main St as a BRRRR" → scorecard renders → *Open in app* |
| **P-MCP1.5 Deal writes** | Connection activity log | Decision recorded from ChatGPT appears in the app |
| **P1 Marketplace** | `/`, `/search`, `/listings/:slug`, listing wizard, inquiries, inbox, renter portal (saved/searches/wanted/messages), `/pricing`, *Analyze this deal* on sale listings | Owner publishes → renter finds on map → inquires |
| **P2 Stays** | Booking checkout, trips, host calendar, bookings, pricing, promotions, payments, `/pay/:token`, reviews, `/admin/disputes` | Guest books 3 nights → host paid |
| **P3 Long-term rentals** | Applications, leases, e-sign, tenant portal, owner portal, rent roll, delinquency, ledger, bank, bills, owner statements, deposits, tasks, automation, basic maintenance requests, move-in and move-out inspections, `/app/portfolio` (actuals) | Apply → sign → autopay → owner statement |
| **P4 Operations** | Full maintenance (vendors, estimates, owner approvals, SLAs), schedules, incidents, vendor directory, vendor portal, utilities, announcements, reports, estimated vs actual on portfolio and property | Leak → triage → approval → invoice → statement |
| **P5 Sales** | Offers, offer comparison, transactions, buyer/seller portals; *Make offer* hand-off from deals | Deal → Pursue → offer → accepted → closed → convert to property |
| **P-MCP2 AI connectors (operations)** | Write toolsets and the remaining widgets (§7 of the MCP spec) | From ChatGPT: "list my unit for $1,850 starting Feb 1" → confirm → draft listing created |
| **P6 Ecosystem** | `/app/settings/developers`, syndication, mini-apps | Partner API booking |
