# Rental Property Platform — Goal & Build Specification

> **Status: proposed, not yet reconciled.** This package describes a larger platform than the current app. It conflicts in places with AGENTS.md (for example the proposed re-home under packages/rental_platform) and with the local-first scope of docs/specs/product-north-star-spec.md. Do not build a module from it until the conflict audit in docs/plans/2026-12-25-platform-roadmap.md is complete.

> **Purpose of this document.** This is the single source of truth for building a unified platform that supports **buying, selling, renting (long-term leases and short-term stays), and managing rental properties**. It consolidates the best features found in the ten reference repositories in this folder, and expresses each one at two levels:
>
> - **High level** — the goal, the users it serves, and the outcome it must produce.
> - **Low level** — entities, fields, enums, state machines, business rules, APIs, background jobs, and acceptance criteria — precise enough to hand to an LLM coding agent module by module.
>
> Read §1–§4 once for context. Then build one module from §5 at a time, using the prompt template in §9.
>
> **If two statements conflict**, this order wins: the module's *Business rules* and *State machine* here → §4 of this document → the UX document → the MCP document. Two exceptions: the UX document alone defines routes, and the MCP document alone defines tool schemas and MCP rate limits. Report any conflict as a `SPEC-GAP`.
>
> **Companion documents**
>
> - [ux-routes-flows-spec.md](./ux-routes-flows-spec.md) is the web application spec: routes for every surface, page-by-page "what shows when", step-by-step flows benchmarked on leading platforms, the design system, and UI delivery phases.
> - [mcp-connectors-spec.md](./mcp-connectors-spec.md) is the MCP server spec. It lets users connect the platform to Claude, ChatGPT, GitHub Copilot/VS Code, Cursor, Gemini and other AI tools as a connector or plugin. It covers the tool catalog and schemas, OAuth, safety rules, MCP Apps widgets, and registration steps for each client.
> - The **Deal Evaluation** module (M25) is partly built as a standalone app at `Personal/rental-application` (Vue 3 + FastAPI + the `rental_platform` Python engine). LTR, BRRRR, projections, decisions and compare exist today. STR, Flip, Wholesale, Multifamily unit mix, comps, sensitivity, financing scenarios and PDF/share are still to build (§M25.1). This document describes how the app joins the platform and what gets added.

---

## Table of Contents

1. [Vision & Scope](#1-vision--scope)
2. [Personas & Roles](#2-personas--roles)
3. [Source Repository Feature Map](#3-source-repository-feature-map)
4. [Architecture & Cross-Cutting Invariants](#4-architecture--cross-cutting-invariants)
5. [Feature Modules (High + Low Level)](#5-feature-modules)
   - M01 Identity, Organizations & Access Control
   - M02 Property & Unit Registry
   - M03 Listings Marketplace (Sale / Long-Term Rent / Short-Term Stay)
   - M04 Search, Map & Discovery
   - M05 Inquiries, Showings & Messaging
   - M06 Rental Applications & Screening
   - M07 Lease Management (Long-Term)
   - M08 Short-Term Bookings & Availability
   - M09 Pricing Engine
   - M10 Payments, Payouts & Refunds
   - M11 Rent Collection, Recurring Charges & Late Fees
   - M12 Accounting Ledger, Trust Accounting & Owner Statements
   - M13 Security Deposits & Move-Out Settlement
   - M14 Maintenance, Work Orders, Vendors & Inspections
   - M15 Sales Transactions (Buy / Sell)
   - M16 Reviews, Reputation & Trust Score
   - M17 Moderation, Reports & Disputes
   - M18 Notifications & Communications
   - M19 Portals (Tenant, Owner, Vendor, Applicant, Buyer/Seller, Agent)
   - M20 Reporting & Analytics
   - M21 Admin Back-Office
   - M22 Integrations, Public API, Webhooks & Extensions
   - M23 AI-Assisted Features
   - M24 Documents & E-Signature
   - **M25 Deal Evaluation & Investment Analysis** (existing app — integrate & extend)
   - **M26 MCP Server & AI Tool Connectors**
   - M27 Tasks, Automation & Saved Views
   - M28 Utilities & Meters
   - M29 Plans, Billing & Growth
6. [Compliance, Security & Legal Guardrails](#6-compliance-security--legal-guardrails)
7. [Non-Functional Requirements](#7-non-functional-requirements)
8. [Delivery Roadmap](#8-delivery-roadmap)
9. [How to Feed This Document to an LLM](#9-how-to-feed-this-document-to-an-llm)
10. [Glossary](#10-glossary)
11. [Repository Coverage & Exclusions](#11-repository-coverage--exclusions)

---

## 1. Vision & Scope

### 1.1 Vision

One platform where a property can move through its full life cycle without leaving the system:

```
Evaluate deal (M25) ─► Decide (Pursue) ─► Offer ─► Close ─► Register as rental ─► List for rent ─► Application ─► Lease
      ▲      ▲                                                                                                    │
      │      └──────── Re-evaluate: refinance / sell vs hold (actuals from ledger) ◄──────────────┐              ▼
      │                                                                                            │
  Re-list ◄── Move-out & deposit settlement ◄── Maintenance ◄── Rent collection & owner accounting ─┘
                                      │
                                      └─► (or) Short-term stays via booking calendar

Every step is reachable from the web app and, where safe, from AI tools via MCP (M26).
```

The deal analysis created at the start (estimated cash flow) stays linked to the property after closing. The portfolio can then show **estimated vs actual** performance for the life of the asset.

### 1.2 In Scope

| Area | Included |
|---|---|
| Investment analysis | Deal evaluation for LTR, STR, BRRRR, flip, multifamily, and wholesale; financing scenarios; sensitivity; projections, DCF, and tax; comps/ARV; decisions; shareable reports (M25) |
| AI access | MCP server so users can operate the platform from Claude, ChatGPT, Copilot, Cursor, Gemini (M26) |
| Marketplace | Listings for sale, long-term rent, and short-term stay; residential, commercial, industrial, land |
| Discovery | Faceted search, geo/radius search, map, saved searches, alerts, wishlist |
| Rentals (long-term) | Inquiries, showings, applications, screening, leases, renewals, move-out |
| Rentals (short-term) | Availability calendar, bookings with auto/manual approval, cancellation policies |
| Sales | Offers, counteroffers, transaction timeline, contingencies, closing checklist |
| Money | Online payments, payouts to owners, rent collection, late fees, deposits, double-entry ledger, owner statements |
| Operations | Maintenance tickets, vendors, inspections, preventive maintenance |
| Trust | Verified reviews, reputation score, reporting, moderation, disputes |
| Communications | In-app, email, SMS, push, real-time chat, announcements |
| Portals | Tenant, owner, vendor, applicant, buyer/seller, agent, staff, admin |

### 1.3 Out of Scope (v1)

- Mortgage origination and lending decisions (integrate a lender partner instead).
- Acting as a title or escrow company (integrate a partner; store milestones only).
- Legal advice or automated contract interpretation.
- Credit bureau integration built in-house (use a screening provider via adapter).

### 1.4 Success Metrics

| Metric | Target |
|---|---|
| Listing → first inquiry median time | < 48 h |
| Application → decision median time | < 24 h |
| Online rent collection rate | ≥ 90 % of charges paid on or before grace period end |
| Booking double-booking incidents | 0 |
| Ledger imbalance incidents (debits ≠ credits) | 0 |
| Missed contract deadlines (leases, sales contingencies) | 0 |
| p95 search latency | < 400 ms |
| **North Star (M25)**: investors per month who complete an assessment and record a decision (Pursue / Pass / Investigate further) | Growing month over month; counted from web and MCP |
| MCP-connected active users / month (M26) | Tracked from P-MCP1 |

---

## 2. Personas & Roles

### 2.1 Personas

| Persona | Goals |
|---|---|
| **Guest / Visitor** | Browse and search listings without an account |
| **Renter (Tenant / Guest)** | Find a home or stay, apply or book, pay rent, request repairs, sign documents |
| **Buyer** | Find a property, make offers, track transaction to closing |
| **Seller** | List a property, receive and compare offers, track closing |
| **Owner / Landlord** | List units, screen applicants, collect rent, approve spend, receive statements and payouts |
| **Host** | Short-term landlord; manages calendar, pricing, bookings |
| **Agent / Broker** | Represents buyers or sellers; manages listings, offers, client pipeline |
| **Property Manager (Staff)** | Operates a portfolio on behalf of owners: leasing, accounting, maintenance |
| **Vendor** | Receives work orders, submits estimates and invoices |
| **Platform Admin** | Moderates content, manages users, configures platform |
| **Investor** | Evaluates deals quickly (cash flow, CoC, DSCR, BRRRR/flip returns), compares, decides, then buys and operates through the platform |
| **AI-tool user** | Any persona above acting through Claude/ChatGPT/Copilot/Cursor/Gemini via our MCP connector, with the same permissions as in the web app |

### 2.2 Role Model

Roles are assigned **per organization** (multi-tenant). A user may hold different roles in different organizations.

```
PlatformRole: SUPER_ADMIN | SUPPORT | MODERATOR | USER
OrgRole:      ORG_OWNER | ORG_ADMIN | PROPERTY_MANAGER | LEASING_AGENT | ACCOUNTANT
              | MAINTENANCE_COORDINATOR | AGENT | BROKER | VIEWER
ExternalRole: TENANT | APPLICANT | OWNER | VENDOR | GUEST | BUYER | SELLER
```

**How personas map to roles**
- An **individual investor, landlord, or host** is the `ORG_OWNER` of a personal organization that is created at signup. "Host" is not a role. An org becomes a host when it publishes a `SHORT_TERM_STAY` listing.
- `OWNER` (external) is a property owner whose property is managed by *someone else's* org. They only use the owner portal.
- `GUEST`, `BUYER`, and `APPLICANT` are created automatically when a user books, offers, or applies.

### 2.3 Capability Matrix (seed data for `RolePermission`)

Permissions are **capability-based**. Capability strings are `<resource>.<action>`. They are checked server-side on every request; the UI uses the same table only to hide controls. The UX document writes them as `org:<capability>`. `ORG_OWNER` and `ORG_ADMIN` hold **all** capabilities, except that only `ORG_OWNER` can delete the org or transfer ownership.

| Capability | PROPERTY_MANAGER | LEASING_AGENT | ACCOUNTANT | MAINT._COORD. | AGENT | BROKER | VIEWER |
|---|---|---|---|---|---|---|---|
| `deal.read` | ✓ | – | ✓ | – | ✓ | ✓ | ✓ |
| `deal.write` | ✓ | – | – | – | ✓ | ✓ | – |
| `deal.admin` (criteria, defaults) | ✓ | – | – | – | – | ✓ | – |
| `property.read` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `property.write` | ✓ | – | – | – | – | – | – |
| `listing.read` | ✓ | ✓ | – | – | ✓ | ✓ | ✓ |
| `listing.write` (create, edit, submit, publish, pause) | ✓ | ✓ | – | – | ✓ | ✓ | – |
| `inquiry.manage` (inquiries, showings) | ✓ | ✓ | – | – | ✓ | ✓ | – |
| `application.read` / `application.decide` | ✓ / ✓ | ✓ / ✓ | – | – | – | – | – |
| `application.readPii` (IDs, screening report) | ✓ | ✓ | – | – | – | – | – |
| `lease.read` | ✓ | ✓ | ✓ | – | – | – | ✓ |
| `lease.write` (draft, send, renew, notice, terminate) | ✓ | ✓ | – | – | – | – | – |
| `booking.read` / `booking.write` | ✓ / ✓ | ✓ / ✓ | ✓ / – | – | – | – | ✓ / – |
| `pricing.write` | ✓ | – | – | – | – | – | – |
| `money.read` | ✓ | ✓ | ✓ | – | – | ✓ | – |
| `charge.write` (charges, credits, manual payments) | ✓ | – | ✓ | – | – | – | – |
| `payment.refund` | – | – | ✓ | – | – | – | – |
| `ledger.post`, `banking.manage`, `payout.manage` | – | – | ✓ | – | – | – | – |
| `bill.write` | ✓ | – | ✓ | – | – | – | – |
| `deposit.settle` | ✓ | – | ✓ | – | – | – | – |
| `workorder.read` / `workorder.create` | ✓ / ✓ | ✓ / ✓ | ✓ / – | ✓ / ✓ | – | – | ✓ / – |
| `workorder.manage` (triage, assign, close, inspections, schedules) | ✓ | – | – | ✓ | – | – | – |
| `vendor.write` | ✓ | – | ✓ | ✓ | – | – | – |
| `meter.write` | ✓ | – | ✓ | ✓ | – | – | – |
| `sale.read` / `sale.write` | – | – | – | – | ✓ / ✓ | ✓ / ✓ | – |
| `report.read` | ✓ | – | ✓ | – | – | ✓ | ✓ |
| `message.send` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | – |
| `announcement.send` | ✓ | – | – | – | – | – | – |
| `document.read` / `document.write` | ✓ / ✓ | ✓ / ✓ | ✓ / ✓ | ✓ / ✓ | ✓ / ✓ | ✓ / ✓ | ✓ / – |
| `task.write` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | – |
| `org.manage`, `member.manage`, `integration.manage`, `billing.manage` | – | – | – | – | – | – | – |

**Property scope.** A membership can be limited to a set of properties (`Membership.propertyScope`, M01). The effective check is always *capability ∧ org ∧ property scope*. (Sources: the role matrix in `property-management/packages/shared/roles.ts`; `condo` `PropertyScope`.)

External roles have no org capabilities. They get portal access to rows linked to their own `ExternalIdentity` (M19). Platform roles: `MODERATOR` can use the moderation and dispute queues, `SUPPORT` has read-only access and impersonation, and `SUPER_ADMIN` has everything.

---

## 3. Source Repository Feature Map

The table shows which reference repository is the **primary inspiration** for each module. Use these paths when you want the LLM to study an existing implementation.

| Module | Primary source(s) | What to take from it |
|---|---|---|
| M01 Identity | `Escape-Rentals` (OTP, JWT, `disabledUntil`), `real-estate-management` (Google sign-in, refresh sessions), `condo` (roles, property scopes), `property-management` (capability matrix, portal identities) | As noted per repo |
| M02 Registry | `property-management`, `condo`, `NextDoor-API` | Property → Unit hierarchy, building types, utility/security enums |
| M03 Listings | `real-estate-management`, `borrowhood`, `property-management`, `Smart-Rent-System` | `transactionType` sale/rent, property types, listing statuses, slugs, admin approval, multi-offer listings |
| M04 Search | `real-estate-management`, `Smart-Rent-System`, `Escape-Rentals`, `borrowhood` | Geo index and cursor pagination (`real-estate-management`), filters and wishlist (`Smart-Rent-System`, `Escape-Rentals`), saved-search matcher and location blur (`borrowhood`), wanted requests and collections (`bookorrent`) |
| M05 Inquiries | `real-estate-management`, `Smart-Rent-System`, `property-management` | Enquiry topics and read state, chat with attachments, inquiry pipeline statuses (`property-management`). Contact reveal modes are new |
| M06 Applications | `property-management` | Application draft → submit → screening → decision, co-applicants, income check, fee |
| M07 Leases | `property-management` | Lease activation, proration, renewals, notices, move-out |
| M08 Bookings | `Escape-Rentals`, `Smart-Rent-System`, `Louez`, `borrowhood` | AUTO/MANUAL approval, payment deadline/expiry, overlap guard, tiered refund policy, timezone handling, idempotency |
| M09 Pricing | `Louez`, `borrowhood` | Pure pricing function, tiers, seasonal pricing, tax lines, promo codes (`Louez`), minimum charge (`borrowhood`) |
| M10 Payments | `borrowhood`, `Louez`, `Escape-Rentals`, `bookorrent` | Stripe Connect and transfers, manual payment proof (`borrowhood`); refunds, receipts, disputes, deposit holds (`Louez`); confirm/reject offline payment (`Escape-Rentals`); currency conversion history and withdrawals (`bookorrent`) |
| M11 Rent | `property-management` | Org rent settings, recurring charges, late fee types, partial payments, reminders |
| M12 Ledger | `property-management` | Double-entry posting engine, property-tagged journal lines, owner statements, bank reconciliation |
| M13 Deposits | `borrowhood`, `property-management` | `HELD / RELEASED / PARTIAL_RELEASE / FORFEITED`, itemized settlement |
| M14 Maintenance | `property-management`, `condo` | Work orders, owner approval, inspections, preventive schedules, vendor compliance (`property-management`); status transitions, incidents, auto-assignment, property hints (`condo`) |
| M15 Sales | `real-estate-management` (sale listings), domain best practice | Offers, counteroffers, contingencies, transaction timeline (net-new; see notes) |
| M16 Reviews | `borrowhood`, `Smart-Rent-System`, `Stayhub` | Verified reviews, sub-ratings, owner response, helpful votes, weighted trust score |
| M17 Moderation | `Escape-Rentals`, `borrowhood` | Listing + user reports, dispute reasons and outcomes |
| M18 Notifications | `real-estate-management`, `Escape-Rentals`, `property-management`, `condo` | In-app + websocket (`real-estate-management`), types (`Escape-Rentals`), triggered templates and scheduled announcements (`property-management`), scoped and emergency news (`condo`) |
| M19 Portals | `property-management`, `condo` | Separate portals scoped by verified identity |
| M20 Reporting | `property-management`, `condo` | Rent roll, aging, GL, occupancy, exports with async task status |
| M21 Admin | `Escape-Rentals`, `Smart-Rent-System` | User/listing/category/review moderation |
| M22 Extensions | `condo`, `Louez` | Mini-app platform, API keys, partner bookings |
| M23 AI | `property-management`, `borrowhood`, `Louez` | AI listing descriptions, work-order triage with keyword fallback, translation |
| M24 Documents | `Louez`, `property-management`, `Smart-Rent-System` | Contract signing, PDF invoices, inspection PDFs |
| **M25 Deal Evaluation** | **`Personal/rental-application` (user's existing app)** | Seven-step evaluation wizard, versioned `rental_platform` calc engine (underwriting, financing, BRRRR, rehab, value-add, refinance, proforma, DCF, tax, Profit First, market), decision loop with readiness, snapshot history, compare, CRM import, unknown-vs-zero semantics |
| **M26 MCP Connectors** | **`Louez/packages/mcp`** and `Louez/packages/api/src/platform`, `Git_Public/ext-apps` (MCP Apps extension), MCP spec 2026-07-28 | Working production pattern: HTTP MCP server, OAuth clients and grants, single-use confirmation tokens bound to actor + input + state (`confirmation.ts`), human approval rules (`approval-rule.ts`), idempotency keys, `server.json`. Plus `ui://` widgets from ext-apps |
| **M27 Tasks & Automation** | `property-management` | Tasks with `systemKey`, one idempotent daily run, saved views, email templates |
| **M28 Utilities & Meters** | `condo` (`domains/meter`) | Meters, tariff readings, reporting periods, reading rules |
| **M29 Plans & Growth** | `Louez`, `bookorrent`, `condo` | Subscription plans, promo codes, partner links with commission, referrals |

**Gaps in the reference repos** (must be designed fresh, guided by real-estate domain practice): sales offer/escrow workflow (M15), true radius search (M04 — indexes exist but no `$near` queries), fair-housing guardrails (§6), wire-fraud protection (§6), commission/fee splits (M10).

---

## 4. Architecture & Cross-Cutting Invariants

### 4.1 Reference Architecture (default — aligned with the existing Deal Evaluation stack)

The platform adopts the stack of the existing deal evaluator so that M25 integrates without a rewrite: **Vue 3 + TypeScript** in front, **Python FastAPI** behind, and **pure Python domain packages** holding all business logic.

| Layer | Default choice | Rationale |
|---|---|---|
| Frontend language | TypeScript (strict) | Types generated from the API's OpenAPI (`openapi-typescript`, already used in `frontend/src/api/schema.d.ts`) |
| Web framework | **Vue 3 + Vite**, with **Nuxt 3/4** for the public marketplace (SSR/SEO) and client-only route groups for `/app/**` and `/portal/**` | Reuses the existing evaluator views, stores, and components |
| UI kit | PrimeVue 4 + `@primeuix/themes` preset, Pinia, vue-router; ECharts for charts; MapLibre GL for maps | PrimeVue/Pinia already used by the evaluator |
| Backend language | Python 3.12+ | Same as the evaluator's engine and API |
| API | **FastAPI** modular monolith, REST + OpenAPI under `/api/v1`; Pydantic v2 validation | Extends the existing `backend/app/routers/v1/*` |
| Domain logic | Framework-free Python packages (pattern: `rental_platform/` with `models/` + `services/`) | Pure, unit-tested, imported by the API, worker, and MCP server |
| DB | PostgreSQL 16 + PostGIS (hosted); **SQLite kept for local-first evaluator mode** | Relational integrity for ledger; geo queries; the local mode keeps the evaluator's privacy model |
| ORM / migrations | SQLModel/SQLAlchemy 2 + Alembic | Already used (`0001_initial_schema`) |
| Cache / queue | Redis + a Python worker (arq, RQ, or Celery) with a scheduler | Jobs, outbox fan-out, rate limits |
| Files | S3-compatible storage | Images, documents, reports |
| Payments | Stripe (Checkout, Connect Express, Billing) behind a `PaymentProvider` adapter | Razorpay/PayPal adapters later |
| Real-time | WebSocket (FastAPI/Starlette) or SSE, with Redis pub/sub | Chat, notifications, live calendar |
| Auth | OAuth 2.1 / OIDC authorization server (own, or Keycloak/Authentik/Zitadel) issuing JWTs; it also serves MCP clients (M26) | One identity layer for web, portals, API keys, and MCP |
| MCP server | Official Python MCP SDK, Streamable HTTP; same domain packages (M26) | AI-tool access without duplicating logic |
| Mobile | Responsive web / PWA first; Capacitor wrapper later | Shares the Vue codebase |
| Testing | pytest (domain + API), Vitest (components), Playwright + axe (E2E/a11y) | Already used by the evaluator |

### 4.2 Package Layout

```
apps/
  web/                # Nuxt (Vue 3): public marketplace (SSR) + /app workspace + /portal/* (client-only)
  admin/              # Vue 3 SPA (or /admin route group in web)
  api/                # FastAPI app: routers/v1/*, auth, webhooks (evolves from rental-application/backend)
  worker/             # Python worker + scheduler (outbox, rent posting, reminders, reports)
  mcp/                # MCP server (Streamable HTTP) + stdio package for local mode (M26)
  mcp-widgets/        # Vite + Vue single-file HTML bundles for MCP Apps ui:// resources
packages/
  rental_platform/    # EXISTING deal-evaluation engine (M25) — moved as-is, then extended
  domain/             # other pure Python business logic: pricing, proration, ledger, state machines
  db/                 # SQLModel models, Alembic migrations, seeds
  integrations/       # stripe, email, sms, screening, e-sign, maps, ai, market-data adapters
  ui/                 # Vue design system (PrimeVue preset, tokens, shared components)
  api-types/          # generated TS types + client from OpenAPI
```

**Rules**
- All money math, date math, and state transitions live in `packages/domain` or `packages/rental_platform` as pure, unit-tested Python functions.
- The API, worker, and MCP server import these functions and never re-implement them.
- The UI displays server-computed results. A client-side "Preview" estimate is allowed only when it is labeled as one.
- Patterns: `Louez/.../catalogue-line-pricing.ts` and `property-management/.../ledger.ts` (ported to Python); `rental-application/rental_platform/services/*.py`.

**Money in the existing engine.** The evaluator engine computes in float dollars (except Profit First, which uses cents). Invariant I1 still applies to everything that is **stored** or **moves money**:
- Persisted amounts use integer cents.
- `rental_platform` analysis functions may keep their float math internally.
- An adapter converts at the boundary (cents → `Decimal` dollars in, rounded per §4.5 to cents out).
- Analysis outputs are decision-support estimates and are never posted to the ledger.

### 4.3 Cross-Cutting Invariants (apply to every module)

| # | Invariant | Detail |
|---|---|---|
| I1 | **Money as integers** | Store amounts as `bigint` minor units (cents) + ISO-4217 `currency`. Never floats. See the naming and rounding rules in §4.5. |
| I2 | **Time** | Store instants in UTC (`timestamptz`). Store `timezone` (IANA) on Organization, Property, and Booking. Date-only fields (lease start, due day) use `date`. Convert with the property timezone. |
| I3 | **IDs** | UUID v7 primary keys. Human-readable numbers (`LEASE-2026-00042`) as a separate unique column. |
| I4 | **Multi-tenancy** | Every org-owned row has `organization_id`. All queries are scoped by it (row-level security recommended). |
| I5 | **Soft delete** | `deleted_at` on user-facing entities. Financial records are **never** deleted — only voided. |
| I6 | **Audit log** | Every mutation writes `AuditEvent { actorId, orgId, entityType, entityId, action, before, after, ip, at }`. |
| I7 | **Optimistic locking** | `version int` on every entity that shows a `version` field. Clients send `If-Match: <version>`. A stale value returns `409 VERSION_CONFLICT` with the current version. (The evaluator API keeps its existing `expected_revision` body field and `REVISION_CONFLICT` code.) |
| I8 | **Idempotency** | Payment, refund, booking, offer, application-submit, and charge-creation endpoints **require** an `Idempotency-Key` header (UUID); a missing key returns `400 IDEMPOTENCY_KEY_REQUIRED`. Store request hash + response for 24 h. Same key + same body replays the stored response. Same key + different body returns `409 IDEMPOTENCY_CONFLICT`. |
| I9 | **Snapshots** | Copy billing identity, price breakdown, policy terms, and listing title into the booking/lease/offer at creation. Later edits never rewrite history. (`Louez` billing snapshot pattern.) |
| I10 | **State machines** | Status changes only via explicit transition functions that validate `from → to` and the actor's capability. Reject illegal transitions with `422`. |
| I11 | **Events** | Each state transition emits a domain event (`booking.confirmed`, `lease.activated`…) onto an outbox table; the worker fans out notifications, webhooks, and ledger postings. |
| I12 | **i18n** | All user-facing strings via message keys. Locales `en` first; `fr`, `es`, `it` ready. Currency shown in user's locale. |
| I13 | **Validation** | Schema validation at the API edge (Pydantic v2). The OpenAPI schema generates TS types for UI forms. Client-side validation mirrors the server and never replaces it. |
| I14 | **Pagination** | Cursor-based, keyed on sort columns (`real-estate-management` pattern: `lastCreatedAt`, `lastPrice`, `last_id`). Default 20, max 100. |

### 4.4 Common API Conventions

- REST paths: `/api/v1/{resource}`; actions as sub-resources: `POST /bookings/{id}/approve`.
- Success: single object `{ data: {...} }`; list `{ data: [...], page: { nextCursor, hasMore } }`.
- Errors: `{ error: { code, message, details } }`; codes like `BOOKING_DATES_UNAVAILABLE`.
- Status codes: `400` malformed or missing header · `401` no or expired token · `403` lacks capability · `404` not found **or not visible to the caller** (never reveal that another org's row exists) · `409` version, idempotency, or availability conflict · `410` expired or revoked link · `422` business-rule or illegal-transition failure · `429` rate limited (with `Retry-After`).
- Auth: `Authorization: Bearer <jwt>`. Org context comes from the `X-Org-Id` header and must match an active membership. Portal and public routes ignore it.
- Webhooks inbound: `/api/v1/webhooks/{provider}`, signature-verified, idempotent by provider event ID.
- The existing evaluator routes (`/api/v1/evaluations/**`) keep their current request and response shapes (snake_case, `ResponseEnvelope`). New routes use the conventions above with camelCase JSON.

### 4.5 Data Conventions (remove guesswork)

| Topic | Rule |
|---|---|
| **Money fields** | Every field named `amount`, `price`, `rent…`, `deposit…`, `fee…`, `balance`, `total…`, `…Cents`, or typed as money in an ENTITY block is an **integer in minor units**, even if the name has no `Cents` suffix. Examples in prose use decimal currency for readability (`3000.00`). |
| **Currency** | One `currency` per row. An org has one ledger currency (`Organization.currency`). Amounts in different currencies are never added. **v1 rule:** listing, lease, and payment currency must equal the receiving org's ledger currency (`422 CURRENCY_MISMATCH`). The platform keeps one `PLATFORM` ledger per currency. |
| **Rounding** | Round **half-up (away from zero)** to the minor unit, once per line, at the end of that line's calculation. This one mode applies everywhere, including the evaluator cents adapter. Totals are sums of rounded lines. When one amount is split across lines, the last line takes the remainder, except promotion discounts, which use the largest-remainder method (M09). |
| **Percent fields** | `…Pct` / `…Percent` hold human percent as `numeric(7,4)`: `7.5` means 7.5 %. |
| **Areas** | Stored as `numeric(10,2)` square meters (`…Sqm`). Entered and shown in the org's `unitSystem` (`IMPERIAL` default for US orgs). 1 sq ft = 0.09290304 m². Displayed values round to whole units. |
| **Dates** | Date ranges are half-open `[start, end)` for bookings. Lease `startDate` and `endDate` are both **inclusive** occupied days. |
| **"Day" boundaries** | A job that acts "on date D" acts at 00:00 in the property timezone. If the property has no timezone, use the org timezone; if that is missing, UTC. |
| **Enums** | Stored as `UPPER_SNAKE` strings with a DB check constraint. Exception: evaluator enums keep their existing lower-case values (M25.3). |
| **Nullable** | `field?` = nullable or optional. Fields without `?` are required once the row leaves `DRAFT`. |
| **Derived fields** | Marked *(derived)*. They are written only by the event handler or job that owns them, never by an API request. |
| **Entity blocks** | Every entity also has `id`, `createdAt`, `updatedAt`, and, where org-owned, `organizationId`, even when the block omits them. |

### 4.6 Shared Entities (used by many modules)

```
AuditEvent     { id, organizationId?, actorId?, actorType: USER | SYSTEM | MCP | API_KEY, entityType, entityId, action,
                 before jsonb?, after jsonb?, ip?, source: WEB | MOBILE | MCP | API | JOB, at }
OutboxEvent    { id, organizationId?, type, aggregateType, aggregateId, payload jsonb, occurredAt, processedAt?, attempts, lastError? }
IdempotencyKey { key, scope (method + route), actorId, organizationId? , requestHash, responseStatus, responseBody jsonb, expiresAt }
                 // unique (key, scope, actorId, organizationId); requestHash covers path, query, and body; access is re-checked before a replay
Contact        { id, organizationId, userId?, kind: OWNER | TENANT | LEAD | VENDOR | OTHER, fullName, companyName?, email?, phone?, address?, notes, tags[] }
Owner          { id, organizationId, contactId, ownerType: INDIVIDUAL | COMPANY | TRUST | PARTNERSHIP, taxIdEncrypted?,
                 distributionMethod: ACH | CHECK | HOLD, payoutAccountId? (M10), portalUserId? }
JurisdictionRule { id, country, state?, city?, effectiveFrom, effectiveTo?, source, reviewedAt, rules jsonb {
                 depositCapMonths?, depositReturnDays?, depositInterestRequired?, lateFeeMaxPercent?, lateFeeMaxAmount?, minGraceDays?,
                 noticeDaysMonthToMonth?, noticeDaysNonRenewal?, applicationFeeCap?, entryNoticeHours?, rentIncreaseNoticeDays?,
                 rentControlled?: bool, requiredDisclosures[] } }
```

- `ownerId` always means `Owner.id` (a property owner); `vendorId` means `Vendor.id`; `tenantId` means `Tenant.id`. A *user* who owns a personal object is `ownerUserId`. Attachments to any entity use `contextType` + `contextId`.
- **Jurisdiction lookup:** the most specific match wins (city → state → country). A missing key means "no legal limit configured". In that case the org setting applies, and the UI shows *"No rule configured for {state}; confirm local law."* Never invent legal values. Seed data ships empty except for values an admin has reviewed (`source` and `reviewedAt` are required).
- When an org setting is less protective of the tenant than the jurisdiction rule, the **jurisdiction rule wins**, and the UI explains why.

### 4.7 Organization Settings Registry

All configurable behavior lives in `Organization.settings` under these keys. Module text refers to the keys. Code must read them through one typed accessor.

| Key | Type / values | Default | Module |
|---|---|---|---|
| `unitSystem` | IMPERIAL \| METRIC | IMPERIAL (US), else METRIC | M02 |
| `listing.requireApproval` | bool (platform admin can force `true`) | true | M03 |
| `listing.minPhotos` | int | 5 (1 for `LAND`) | M03 |
| `listing.expiryDays` | int | 90 | M03 |
| `listing.hideExactLocation` | bool | true for stays, false otherwise | M04 |
| `inquiry.contactMode` | IN_APP \| REVEAL_CONTACT \| BOTH | IN_APP | M05 |
| `showing.accessCodesEnabled` | bool | false | M05 |
| `screening.applicationExpiryDays` | int | 30 | M06 |
| `lease.renewalNoticeDays` | int | 60 | M07 |
| `lease.renewalMode` | NEW_LEASE \| EXTEND | NEW_LEASE | M07 |
| `lease.convertToMonthToMonth` | bool | true | M07 |
| `lease.noticePeriodDays` | int | 30 | M07 |
| `lease.prorateMoveOut` | bool | true | M07 |
| `lease.requireRentersInsurance` | bool | false | M07 |
| `booking.paymentHoldMinutes` | int | 30 | M08 |
| `booking.approvalDeadlineHours` | int | 24 | M08 |
| `booking.turnoverDays` | int | 0 | M08 |
| `booking.maxAdvanceDays` | int | 365 | M08 |
| `rent.*` | see `OrgRentSettings` | see M11 | M11 |
| `accounting.reportBasis` | CASH \| ACCRUAL | CASH | M12 |
| `accounting.statementDay` | 1..28 | 5 | M12 |
| `deposit.returnDays` | int; the shorter of this and the jurisdiction rule wins | **none**; must be set (here or by a jurisdiction rule) before the org can collect deposits: `422 DEPOSIT_DEADLINE_NOT_CONFIGURED` | M13 |
| `maintenance.approvalThreshold` | money; overridden by `ManagementAgreement.approvalThreshold` | 500.00 | M14 |
| `maintenance.emergencyPhone` | phone | none (required before the tenant portal goes live) | M14 |
| `portal.ownerSeesTenantNames` | bool | false | M19 |
| `comms.quietHours` | { start, end } local | 21:00–08:00 | M18 |

---

## 5. Feature Modules

Each module uses this template:

- **Goal** — high-level outcome.
- **User stories** — who needs what.
- **Entities** — tables and key fields.
- **Enums / State machine**
- **Business rules**
- **API**
- **Jobs / Events**
- **Acceptance criteria** — testable statements.

---

### M01 — Identity, Organizations & Access Control

**Goal.** Secure sign-up and sign-in for every persona; multi-organization tenancy; capability-based permissions; account moderation.

**User stories**
- As a visitor, I register with email or phone and verify via OTP.
- As a user, I sign in with password or Google.
- As a property manager, I invite staff to my organization with a role.
- As an org admin, I limit a staff member to specific properties.
- As a platform admin, I suspend a user until a date.
- As a tenant, I access only my own leases, payments, and tickets.

**Entities**

```
User {
  id, email (unique, nullable), phone (unique, nullable), passwordHash,
  fullName, avatarUrl, locale, timezone,
  emailVerifiedAt, phoneVerifiedAt, kycStatus: NONE | PENDING | VERIFIED | REJECTED,
  status: ACTIVE | SUSPENDED | DISABLED | DELETED,
  disabledUntil, platformRole, referralCode, referredById,
  contactVisibility { showPhone: bool, showEmail: bool },
  createdAt, updatedAt, deletedAt
}
Organization { id, name, slug, type: INDIVIDUAL | AGENCY | PROPERTY_MANAGER | BROKERAGE,
  timezone, currency, country, logoUrl, settings jsonb }
Membership { id, userId, organizationId, orgRole, status: INVITED | ACTIVE | REVOKED,
  propertyScope: { all: bool, propertyIds[] } }   // default { all: true }
AuthIdentity { id, userId, provider: PASSWORD | GOOGLE | APPLE, providerUserId, failedAttempts, lockedUntil? }  // a user may link several
ExternalIdentity { id, userId, organizationId, externalRole, entityId }  // e.g. TENANT → tenantId
OtpCode { id, target, channel: EMAIL | SMS, purpose: VERIFY | RESET | LOGIN, codeHash, expiresAt, attempts }
RefreshToken { id, userId, tokenHash, expiresAt, revokedAt, userAgent, ip }
RolePermission { role, capability }
```

**Business rules**
- OTP: 6 digits, 10-minute expiry, max 5 attempts, resend cooldown 60 s, hashed at rest.
- Passwords: Argon2id; min length 10; breach-list check.
- Access token 15 min; refresh token 30 days, rotated on use, revocable on logout.
- Google sign-in links to an existing account only when Google reports the same **verified** email; otherwise it creates a new user.
- 10 failed password attempts lock that identity for 15 minutes.
- Invites expire after 7 days. The last `ORG_OWNER` cannot be removed or downgraded (`422 LAST_OWNER`).
- `SUSPENDED` = temporary (`disabledUntil` set; a job restores `ACTIVE` when it passes). `DISABLED` = indefinite. Neither can sign in; all refresh tokens are revoked, and `PUBLISHED` listings of orgs they solely own move to `PAUSED`. Restoring the user does not auto-republish.
- `platformRole` changes require `SUPER_ADMIN` and a second factor.
- External portal identities link by **verified** email or phone only (`property-management` pattern).
- Contact details are hidden unless `contactVisibility` allows it or a qualifying relationship exists (inquiry, booking, lease).

**API**
```
POST /auth/register          POST /auth/login           POST /auth/oauth/google
POST /auth/otp/send          POST /auth/otp/verify      POST /auth/password/forgot
POST /auth/password/reset    POST /auth/refresh         POST /auth/logout
GET  /me                     PATCH /me
POST /orgs                   POST /orgs/{id}/invites    PATCH /orgs/{id}/members/{mid}
POST /admin/users/{id}/suspend { until, reason }
```

**Acceptance criteria**
- A user with role `TENANT` in org A receives `403` when reading any org B resource.
- A refresh token used twice revokes the whole token family.
- An OTP is rejected after 5 failed attempts even if the 6th is correct.
- A `PROPERTY_MANAGER` scoped to property A gets `404` for a lease on property B in the same org, and B is absent from every list and report.
- For every row of the §2.3 matrix, a generated test proves one allowed and one denied request.

---

### M02 — Property & Unit Registry

**Goal.** A canonical record of every physical asset, independent of whether it is currently listed, leased, or for sale.

**Entities**

```
Property {
  id, organizationId, ownerIds[] (via PropertyOwner), name,
  propertyClass: RESIDENTIAL | COMMERCIAL | INDUSTRIAL | LAND | MIXED_USE,
  propertyType: APARTMENT_BUILDING | HOUSE | VILLA | CONDO | TOWNHOUSE | CABIN | COTTAGE
               | FARMHOUSE | OFFICE | RETAIL | WAREHOUSE | PLOT | OTHER,
  address { line1, line2, city, area, state, postalCode, country },
  location geography(Point,4326), timezone,
  yearBuilt, lotSizeSqm, floors, parkingSpaces,
  utilities { water: TWENTY_FOUR_SEVEN | SCHEDULED | BOREHOLE | NONE, electricity, gas, internet },
  security: NONE | GATE | CARETAKER | CCTV | FULL,
  amenities[], photos[], documents[], status: ACTIVE | ARCHIVED, version
}
PropertyOwner { propertyId, ownerId, ownershipPercent }
Unit {
  id, propertyId, unitNumber, floor, bedrooms, bathrooms, areaSqm,
  unitType: STUDIO | BEDSITTER | ONE_BR | TWO_BR | THREE_BR | FOUR_PLUS_BR | COMMERCIAL_SPACE | WHOLE_PROPERTY,
  bathroomType: PRIVATE | SHARED, kitchenType: PRIVATE | SHARED,
  furnished: bool, maxOccupancy, marketRent, amenities[],
  occupancyStatus: VACANT | OCCUPIED | NOTICE_GIVEN (derived),
  readiness: READY | MAKE_READY | DOWN | OFF_MARKET   // set by staff
}
PropertyHint { id, propertyIds[], title, bodyMarkdown, audience: STAFF | VENDOR }   // gate codes, shut-off valves, parking
Amenity { id, code, label, icon, category }
```

**Business rules**
- A single-family house is a `Property` with one `Unit` of type `WHOLE_PROPERTY`.
- Address is geocoded on save; `location` required before a listing can be published.
- `(organizationId, normalizedAddress)` is unique for non-archived properties (`condo` pattern), and `(propertyId, unitNumber)` is unique for units. The same address may exist in different orgs.
- `occupancyStatus` is **derived**: `NOTICE_GIVEN` if the active lease has notice, else `OCCUPIED` if an `ACTIVE` lease or `CHECKED_IN` booking covers today, else `VACANT`. It is recomputed on lease and booking events and by a nightly job.
- `readiness` is independent of occupancy and is edited by staff. Move-out sets it to `MAKE_READY`. A unit that is `DOWN` or `OFF_MARKET` cannot have a `PUBLISHED` listing (publishing fails with `UNIT_NOT_READY`; an existing listing moves to `PAUSED`).
- `unitType` is derived from `bedrooms` (0 → `STUDIO`, 1 → `ONE_BR`, …) unless it is `BEDSITTER`, `COMMERCIAL_SPACE`, or `WHOLE_PROPERTY`, which the user sets.
- `PropertyHint` text shows on work orders and vendor jobs for that property. It is never shown to tenants or the public.
- `Σ ownershipPercent` per property must equal 100 when any owner is set.
- Changing a property address cascades updated address text to open tickets and listings (`condo` pattern).

**API**
```
GET/POST /properties?status=&q=&cursor=      GET/PATCH /properties/{id}     POST /properties/{id}/archive
GET/POST /properties/{id}/units              GET/PATCH /units/{id}
PUT  /properties/{id}/owners                 GET/POST /property-hints       GET /amenities
POST /imports/properties (CSV)               → { created, skipped, errors[{ row, field, code }] }; dry-run with ?dryRun=true
```

**Acceptance criteria**
- A lease starting tomorrow leaves the unit `VACANT` today; after the lease-activation job runs tomorrow it is `OCCUPIED`.
- Setting a unit to `DOWN` pauses its published listing.
- Archiving a property with active leases fails with `PROPERTY_HAS_ACTIVE_LEASES`.

---

### M03 — Listings Marketplace

**Goal.** Publish a unit or property to the public marketplace for **sale**, **long-term rent**, or **short-term stay**, with moderation and rich media.

**User stories**
- As an owner/agent, I create a draft listing from a unit, add photos, and publish.
- As an admin, I approve listings before they go live (configurable).
- As a renter, I see accurate price, deposit, availability date, and policies.

**Entities**

```
Listing {
  id, organizationId, propertyId, unitId (nullable for whole property / land),
  listingKind: SALE | LONG_TERM_RENT | SHORT_TERM_STAY,
  title, slug (unique), description, highlights[],
  price (minor units), currency,
  paymentFrequency: ONE_TIME (SALE) | MONTHLY (LONG_TERM_RENT) | NIGHTLY (SHORT_TERM_STAY),   // fixed by listingKind in v1
  deposit, applicationFee, availableOn, minLeaseMonths, maxLeaseMonths,
  minNights, maxNights, maxGuests, checkInTime, checkOutTime,
  bookingApprovalType: AUTO | MANUAL,              // short-term
  cancellationPolicyId, houseRules, petPolicy: NOT_ALLOWED | CATS | DOGS | ALL | CASE_BY_CASE,
  petDeposit, smokingAllowed, fees[] (ListingFee),
  showingInstructions, virtualTourUrl, floorPlanUrl, videoUrl,
  category (e.g. "Beach nearby", "Mountain View"), tags[],
  media[] (ListingMedia), contactAgentId,
  status: DRAFT | PENDING_REVIEW | PUBLISHED | PAUSED | UNDER_CONTRACT | RENTED | SOLD | EXPIRED | REMOVED | REJECTED,
  moderationNote, publishedAt, expiresAt,
  averageRating, reviewCount, viewCount, saveCount, inquiryCount,
  version, createdAt, updatedAt, deletedAt
}
ListingMedia { id, listingId, type: IMAGE | VIDEO | FLOOR_PLAN | TOUR_360, url, storageKey,
  width, height, caption, sortOrder, isCover }
Category { id, code, label, icon, active }
ListingFee { id, listingId, code: PET_RENT | PARKING | UTILITY | STORAGE | HOA | TRASH | ADMIN | OTHER, label, amount,
  frequency: MONTHLY | ONE_TIME, mandatory: bool, prorate: bool, refundable: bool }      // long-term rent only; stays use M09
ListingQuestion { id, listingId, askerId, question (10..500 chars), answer?, answeredById?, answeredAt?, status: PENDING | ANSWERED | HIDDEN }
ListingPriceHistory { id, listingId, oldPrice, newPrice, changedAt }
```

**State machine**

```
DRAFT ──submit──► PENDING_REVIEW ──approve──► PUBLISHED ──pause──► PAUSED ──resume──► PUBLISHED
                        │                          │
                        └──reject──► REJECTED      ├──offer accepted (sale)──► UNDER_CONTRACT ──close──► SOLD
                                                   ├──lease signed──► RENTED
                                                   ├──expiresAt passed──► EXPIRED
                                                   └──admin remove──► REMOVED
UNDER_CONTRACT ──deal falls through──► PUBLISHED
REJECTED ──edit──► DRAFT        EXPIRED ──renew──► PUBLISHED (new expiresAt)        PAUSED ──lease signed──► RENTED
```

`SOLD`, `RENTED`, and `REMOVED` are terminal; create a new listing (a *Duplicate listing* action copies content) to re-list. `RENTED` applies only to `LONG_TERM_RENT`. Editing price, photos, or text of a `PUBLISHED` listing keeps it live but re-runs the linter and safety scan; a failure moves it to `PENDING_REVIEW`.

If `listing.requireApproval = false`, `submit` goes directly to `PUBLISHED`. There is no separate publish call: `submit` is the only way to go live.

**Business rules**
- Slug = kebab(title + city); on collision append `-2`, `-3`… (`property-management` pattern).
- `submit` runs the **publish checklist** and returns every failure at once in `details[]`: photos ≥ `listing.minPhotos` (default 5; 1 for land), exactly one cover image, geocoded location, price > 0, `availableOn` (rent), unit `READY` or `MAKE_READY`, linter passed, required disclosures attached (sale). The UI recommends 10+ photos but does not block on that.
- **All-in cost:** rent listings show rent + Σ mandatory `MONTHLY` `ListingFee` as one monthly total, and list one-time fees separately. The accepted fee lines are copied to the lease (`LeaseFee`).
- Short-term listings require `cancellationPolicyId`, `maxGuests`, `checkInTime`, `checkOutTime`.
- Listing text is scanned for **fair-housing violations** (e.g. "no kids", "adults only" outside legal senior housing, references to race/religion/national origin) and blocked or flagged (§6).
- **Safety scan** (separate from the fair-housing linter): text that contains off-platform links (`t.me/`, `wa.me/`, `discord.gg/`, …) or phrases such as "contact me off platform" sends the listing to `PENDING_REVIEW` with a flag. The scan never blocks saving a draft. (`borrowhood` `safety_scan.py`.)
- **Public Q&A:** signed-in users ask questions on a listing; the owner's public answer appears to everyone. Unanswered questions are visible only to the asker and the owner. (`borrowhood` `listing_qa.py`.)
- Price changes are recorded in `ListingPriceHistory`; a "price reduced" badge shows for 14 days after a decrease.
- One unit may have at most one `PUBLISHED` listing per `listingKind`.

**API**
```
POST   /listings                    GET /listings/{idOrSlug}
PATCH  /listings/{id}               DELETE /listings/{id}
POST   /listings/{id}/submit        POST /listings/{id}/pause | resume | renew | duplicate
GET/POST /listings/{id}/questions   POST /questions/{id}/answer | hide
POST   /listings/{id}/media         PATCH /listings/{id}/media/{mid}   DELETE ...
POST   /admin/listings/{id}/approve | reject { reason }
GET    /me/listings
```

**Jobs/Events**: `listing.published` → saved-search matcher (M04); daily job expires listings past `expiresAt`.

**Acceptance criteria**
- Submitting without a cover image and with 3 photos returns one `422 LISTING_NOT_READY` whose `details` contains both `LISTING_COVER_REQUIRED` and `LISTING_MIN_PHOTOS`.
- A description containing `wa.me/123` goes to `PENDING_REVIEW` even when approval is off.
- Two concurrent edits with the same `version` → second gets `409`.
- When a lease is signed for the unit, its `LONG_TERM_RENT` listing moves to `RENTED` automatically.

---

### M04 — Search, Map & Discovery

**Goal.** Let users find the right property fast via filters, map, proximity, and alerts.

**Features**
- Full-text search over title, description, city, area, country.
- Facet filters: `listingKind`, `propertyClass`, `propertyType`, `unitType`, price min/max, deposit max, bedrooms ≥, bathrooms ≥, area range, guests ≥, amenities (all-of), pet policy, furnished, category, available-from, check-in/check-out (short-term availability), verified-owner only, rating ≥.
- **Radius search**: `lat`, `lng`, `radiusKm` using PostGIS `ST_DWithin`; sort by distance.
- **Map bounds search**: `bbox=minLng,minLat,maxLng,maxLat`; returns lightweight pins `{id, lat, lng, price, kind}`; server-side clustering at low zoom.
- Sorts: `relevance | newest | price_asc | price_desc | distance | rating`.
- Cursor pagination per I14.
- **Wishlist / saved properties.**
- **Saved searches** with alert frequency `INSTANT | DAILY | WEEKLY`; matcher runs on `listing.published` and on price drops (`borrowhood` saved-search matcher).
- Recently viewed; "similar listings" (same `listingKind` and `propertyType`, within 10 km, price ± 20 %, max 8, nearest first).
- **Collections:** users group saved listings into named lists and share one by link. Curated public collections are managed by admins. (`bookorrent` Collections.)
- **Wanted requests:** a renter or buyer posts what they need (area, budget, dates, beds); owners reply with one of their listings. (`bookorrent` Requests.)

**Entities**
```
SavedListing { userId, listingId, createdAt }
SavedSearch { id, userId, name, criteria jsonb, alertFrequency, lastNotifiedAt, active }
ListingView { listingId, userId?, sessionId, at }   // one row per session per listing per day
Collection { id, ownerUserId?, name, slug, visibility: PRIVATE | LINK | PUBLIC, listingIds[] }
WantedRequest { id, userId, listingKind: SALE | LONG_TERM_RENT | SHORT_TERM_STAY, area geography, radiusKm, budgetMin?, budgetMax,
  dateFrom?, dateTo?, bedroomsMin?, guests?, notes, status: OPEN | FULFILLED | EXPIRED | REMOVED, expiresAt (default +30 days) }
WantedReply { id, requestId, listingId, message, createdAt }
```

**Business rules**
- Search never filters or ranks by protected characteristics or proxies (§6).
- Only `PUBLISHED` listings of non-suspended owners are returned publicly.
- Short-term date filter excludes listings with any `CalendarBlock` overlapping `[checkIn, checkOut)`, and those whose min/max nights do not allow the stay.
- **Location privacy:** when `listing.hideExactLocation` is on, public responses return a blurred point (a deterministic offset of up to 500 m seeded by listing ID, so pins do not move between requests), no street line, and `locationPrecision: APPROXIMATE`. The exact address is revealed after a confirmed booking, a confirmed showing, or by the owner. Radius search still uses the exact point, but the returned distance is rounded to 0.5 km. (`borrowhood` `location_privacy.py`.)
- Text search uses Postgres full-text search with `pg_trgm` for typo tolerance. `relevance` = text rank, then newest. No external search engine in v1.
- Wanted requests and replies run through the fair-housing linter. Replies are limited to 5 per org per request.

**API**
```
GET  /search/listings?q=&kind=&minPrice=&...&lat=&lng=&radiusKm=&sort=&cursor=
GET  /search/map?bbox=&zoom=&<same filters>
GET  /search/suggest?q=          // city/area autocomplete
POST /me/saved-listings/{listingId}   DELETE ...
CRUD /me/saved-searches              CRUD /me/collections      GET /collections/{slug}
CRUD /me/wanted-requests             GET  /wanted-requests     POST /wanted-requests/{id}/replies
```

**Acceptance criteria**
- A listing 4.9 km away is returned for `radiusKm=5`; one 5.1 km away is not.
- With `hideExactLocation`, two requests for the same listing return the same blurred point, and the response body never contains the street address.
- A new listing matching a saved search with `INSTANT` triggers a notification within 1 minute.

---

### M05 — Inquiries, Showings & Messaging

**Goal.** Connect interested parties to listing owners/agents, schedule viewings, and hold conversations with history.

**Entities**
```
Inquiry {
  id, listingId, fromUserId (nullable for guests), name, email, phone,
  topic: SCHEDULE_VIEWING | PRICE | AVAILABILITY | PAYMENT | SALES | GENERAL,
  message (10..1000 chars), status: NEW | CONTACTED | SHOWING_SCHEDULED | APPLIED | CLOSED | SPAM, readAt?,
  assigneeId, conversationId, source: WEB | MOBILE | PARTNER | PHONE | EMAIL | WALK_IN | REFERRAL | MCP, createdAt
}
Showing {
  id, listingId, inquiryId?, requesterId, agentId,
  type: IN_PERSON | SELF_GUIDED | VIRTUAL,
  startAt, endAt, status: REQUESTED | CONFIRMED | RESCHEDULED | CANCELLED | COMPLETED | NO_SHOW,
  feedbackScore (1..5), feedbackText, accessCode
}
ShowingSlot { id, listingId, agentId, startAt, endAt, capacity }
Conversation { id, type: INQUIRY | BOOKING | LEASE | WORK_ORDER | OFFER | SUPPORT, contextId, participantIds[] }
Message { id, conversationId, senderId, body, attachments[] (max 5), readBy jsonb, createdAt, editedAt, deletedAt }
```

**State machine**
```
Inquiry: NEW ─first reply─► CONTACTED ─showing booked─► SHOWING_SCHEDULED ─application submitted─► APPLIED
         any open state ─► CLOSED | SPAM          CLOSED ─new message─► CONTACTED
Showing: REQUESTED ─agent─► CONFIRMED ─time passes─► COMPLETED | NO_SHOW (agent marks; default COMPLETED after 24 h)
         REQUESTED/CONFIRMED ─► RESCHEDULED (new slot; returns to CONFIRMED) | CANCELLED
```
The automatic transitions fire on domain events. Staff may also move an inquiry by hand (kanban).

**Business rules**
- Guests may inquire without an account; the message is held until they click an email verification link (valid 24 h).
- **Assignment:** a new inquiry goes to `Listing.contactAgentId`, else the property's manager, else stays unassigned.
- **Self-guided showings** (`showing.accessCodesEnabled`): `accessCode` is an 8-character code without look-alike characters (no 0/O/1/I), valid only from 10 minutes before `startAt` to `endAt`, and issued only to users with a verified ID. Smart-lock integration is an adapter (M22).
- Rate limit: 10 inquiries per user (or IP for guests) per hour.
- Owner contact (phone/WhatsApp) revealed only as `inquiry.contactMode` allows: `IN_APP` never reveals it, `REVEAL_CONTACT` shows it after an inquiry, `BOTH` does both. A user's own `contactVisibility = hidden` always wins.
- Showing booking prevents double-booking the same agent slot.
- Showing feedback is requested 1 h after `endAt` and aggregated for sellers/owners (agent persona "showing feedback tracker").
- Real-time: typing indicators, read receipts, delivery over WebSocket; fallback email digest if unread after 15 min.

**API**
```
POST /listings/{id}/inquiries         GET /me/inquiries   PATCH /inquiries/{id}
GET  /listings/{id}/showing-slots     POST /showings      POST /showings/{id}/confirm|cancel|complete|feedback
GET  /conversations                   GET /conversations/{id}/messages?cursor=
POST /conversations/{id}/messages     POST /conversations/{id}/read
WS   /ws  events: message.new, message.read, typing, notification.new
```

**Acceptance criteria**
- A 6th attachment is rejected with `422`.
- A tenant gets `404` for a conversation they are not a participant in.
- Submitting an application for a listing moves the applicant's open inquiry on that listing to `APPLIED`.

---

### M06 — Rental Applications & Screening

**Goal.** Collect complete rental applications, run screening, and make consistent, documented decisions.

**Entities**
```
Application {
  id, organizationId, listingId, unitId, primaryApplicantId,
  status: DRAFT | SUBMITTED | SCREENING | APPROVED | CONDITIONALLY_APPROVED | DENIED | WITHDRAWN | CONVERTED,
  source: WEBSITE | PORTAL | AGENT | PARTNER,
  desiredMoveIn, desiredTermMonths, occupants[], pets[], vehicles[],
  monthlyIncome, employment jsonb, rentalHistory jsonb, references jsonb,
  coApplicants[] (ApplicationParty), guarantor (ApplicationParty?),
  feeAmount, feePaymentId, feePaidAt,
  checks[] (ScreeningCheck), flags[] (derived),
  householdIncome (derived), incomeToRentRatio (derived),
  decision: { by, at, reason, conditions[] }, assigneeId, leaseId?, submittedAt
}
ApplicationParty { id, applicationId, role: PRIMARY | CO_APPLICANT | GUARANTOR, userId, invitedEmail, monthlyIncome, consentAt?, status: INVITED | IN_PROGRESS | SUBMITTED }
ScreeningCheck { id, applicationId, partyId, key: IDENTITY | INCOME | EMPLOYMENT | RENTAL_HISTORY | CREDIT | BACKGROUND | EVICTION,
  result: PENDING | PASS | CONCERN | FAIL | WAIVED, note?, providerReportId?, completedBy?, completedAt? }
ScreeningCriteria { organizationId, listingId? (override), minIncomeToRentRatio (default 3.0), minCreditScore?, allowEvictions: bool (default false),
  guarantorAllowed: bool, guarantorMinRatio (default 5.0), version }
```

**State machine**
```
DRAFT ─submit (fee paid, all parties submitted)─► SUBMITTED ─start─► SCREENING
SCREENING ─► APPROVED | CONDITIONALLY_APPROVED (e.g. extra deposit) | DENIED
CONDITIONALLY_APPROVED ─applicant accepts conditions─► APPROVED     ─declines / 7 days pass─► WITHDRAWN
APPROVED ─create lease─► CONVERTED          DRAFT/SUBMITTED/SCREENING/APPROVED ─applicant─► WITHDRAWN
DENIED and WITHDRAWN are terminal
```

**Business rules**
- `householdIncome = Σ monthlyIncome of primary + co-applicants` (guarantor separate).
- `incomeToRentRatio = householdIncome / listing.price` (monthly rent), 2 decimals; adds flag `INCOME_BELOW_CRITERIA` if below. The system **flags**; a person always decides. There is no automatic approval or denial.
- The same `ScreeningCriteria` version and the same set of checks apply to every applicant for the listing (fair-housing consistency). The criteria version is snapshotted on submit and published on the listing page. Approval requires every check to be `PASS`, `CONCERN` with a note, or `WAIVED` with a note.
- Source-of-income, assistance-animal, and accommodation answers are never used as flags.
- Applications are listed by submission time. No score or ranking is shown.
- Denial requires a reason code and generates an **adverse action notice** document when screening data contributed.
- Screening provider called through `ScreeningProvider` adapter (`requestReport`, `getReport`, webhook).
- Applicant PII (SSN/ID numbers) stored encrypted; visible only with `application.readPii`, and redacted by a job 90 days after the decision.
- `DRAFT` applications untouched for `screening.applicationExpiryDays` are deleted. The application fee is non-refundable once screening starts, and is capped by the jurisdiction rule.
- Decision triggers templated email (M18).

**API**
```
POST /listings/{id}/applications       PATCH /applications/{id}
POST /applications/{id}/invite-party   POST /applications/{id}/pay-fee
POST /applications/{id}/submit         POST /applications/{id}/screening/start
POST /applications/{id}/decide { decision, reason, conditions }
POST /applications/{id}/convert-to-lease
```

**Acceptance criteria**
- Submit fails with `APPLICATION_FEE_UNPAID` if `feeAmount > 0` and unpaid.
- Approving one application for a unit leaves others in `SCREENING` (no auto-deny), but shows a warning. Converting it to a lease then prompts staff to decide on each of the others.
- Two co-applicants earning 2,500.00 and 3,500.00 for rent 2,000.00 give a ratio of 3.00 and no income flag.

---

### M07 — Lease Management (Long-Term)

**Goal.** Create, sign, activate, renew, and end leases; drive all recurring rent charges from the lease.

**Entities**
```
Lease {
  id, organizationId, number (LEASE-YYYY-NNNNN), propertyId, unitId, applicationId?,
  leaseType: FIXED_TERM | MONTH_TO_MONTH | COMMERCIAL_GROSS | COMMERCIAL_NNN,
  status: DRAFT | PENDING_SIGNATURE | SIGNED | ACTIVE | NOTICE_GIVEN | ENDED | TERMINATED | CANCELLED,
  startDate, endDate (nullable for M2M), moveInDate, moveOutDate,
  rentAmount, currency, rentDueDay (1..28), depositAmount, petDeposit,
  lateFeeExempt: bool, prorationMethod: ACTUAL_DAYS | THIRTY_DAY_MONTH | NONE,
  renewalOf (leaseId?), renewalStatus: NONE | OFFERED | ACCEPTED | DECLINED,
  renewalOfferRent, renewalOfferExpiresAt,
  noticeGivenAt, noticeGivenBy: TENANT | LANDLORD, noticeEffectiveDate,
  terminationReason, documentId, signatureRequestId, termsSnapshot jsonb, version
}
LeaseTenant { leaseId, tenantId, role: PRIMARY | CO_TENANT | OCCUPANT | GUARANTOR, responsibleForRent: bool }
Tenant { id, organizationId, userId?, fullName, email, phone, emergencyContact jsonb, vehicles[], pets[], portalActivatedAt }
LeaseClause { id, organizationId, code, title, body, jurisdiction, required: bool }
LeaseFee { id, leaseId, code, label, amount, frequency: MONTHLY | ONE_TIME, prorate, refundable }      // snapshot of the agreed ListingFee lines
RentersInsurancePolicy { id, leaseId, tenantId, carrier, policyNumber, liabilityAmount, effectiveOn, expiresOn, documentId, status: PENDING_REVIEW | ACTIVE | EXPIRED }
```

**State machine**
```
DRAFT ─send for signature─► PENDING_SIGNATURE ─all signed─► SIGNED ─startDate reached─► ACTIVE
ACTIVE ─notice─► NOTICE_GIVEN ─noticeEffectiveDate─► ENDED
ACTIVE ─early termination─► TERMINATED          DRAFT/PENDING_SIGNATURE ─► CANCELLED
ACTIVE (fixed term, endDate passed, no renewal, no notice) ─► stays ACTIVE with leaseType MONTH_TO_MONTH if `lease.convertToMonthToMonth`, else ENDED
SIGNED ─before startDate, both parties agree─► CANCELLED
```

**Display phase** (derived, never stored; used for chips and filters): `UPCOMING` (`SIGNED`), `CURRENT`, `EXPIRING` (`ACTIVE`, fixed term, ends within 60 days), `MONTH_TO_MONTH`, `NOTICE`, `ENDED`. (`property-management` lease phases.)

**Business rules**
- **Rent periods are calendar months**, whatever the due day. `rentDueDay` only decides *when* in the month that month's rent is due.
- **Activation.** A job activates a `SIGNED` lease at 00:00 on `startDate`. If the last signature arrives after `startDate`, activation runs immediately. `moveInDate` is informational and does not trigger activation. Activation is idempotent and does this in one transaction:
  1. Post the deposit charge(s), due on `startDate` (M11 `DEPOSIT`; liability account in M12).
  2. Post the first month's rent if the lease does not start on the 1st (`PRORATED_RENT`, due on `startDate`), using the monthly formula below.
  3. Create `RecurringCharge` rows for rent (from the first calendar month that is billed in full) and for each `MONTHLY` `LeaseFee`. Post each `ONE_TIME` fee now. Fees with `prorate = true` use the same formula as rent; others are charged in full.
  4. Set the unit to `OCCUPIED` and the listing to `RENTED`.
- **Deposit on renewal.** The held deposit is **carried over**, not re-charged: its `contextId` moves to the new lease (audited), activation skips step 1, and only an agreed *difference* is charged or refunded. The old lease ending does not start a settlement when a renewal exists.
- **Calendar block.** When a lease becomes `SIGNED`, create a `CalendarBlock` of type `LEASE` for the unit from `startDate` to `endDate + 1` (open-ended for month-to-month). Signing fails with `UNIT_HAS_CONFLICT` if a confirmed booking or another lease overlaps. This lets one unit switch safely between short-term and long-term use. The block follows the lease in the same transaction: conversion to month-to-month makes it open-ended; an `EXTEND` renewal lengthens it (`UNIT_HAS_CONFLICT` if it collides); a `NEW_LEASE` renewal gets its own block that starts the day after the old one ends, so the two never overlap (a month-to-month block is first closed at that date); notice, termination, or an earlier move-out shortens it to the day after the last billable day; cancellation deletes it.
- **Monthly formula (first, last, or any partial month).** For calendar month *M*, `billableDays` = the days of *M* from `startDate` through the last billable day, inclusive. The last billable day is `moveOutDate`, else `noticeEffectiveDate`, else `endDate` (none for month-to-month). If `lease.prorateMoveOut` is off, the last month counts to month end.
  - `ACTUAL_DAYS` (default): `rent × billableDays / daysInMonth`
  - `THIRTY_DAY_MONTH`: full rent if the whole month is billable; otherwise `rent × min(billableDays, 30) / 30`
  - `NONE`: full rent for any month with at least 1 billable day
  - Due date = `rentDueDay` of *M*, but never before `startDate` and never after the last billable day. A late due day therefore moves earlier; it never drops the charge.
  - If the last billable day changes after a full month was posted, post a `Credit` for the difference automatically. Never edit the posted charge.
- **End vs move-out.** `ENDED` closes billing. If the tenant is still in the unit after `noticeEffectiveDate`, staff set a new `moveOutDate` before the job ends the lease; otherwise a *Complete move-out* task is created (M27) and the M13 settlement clock starts at `moveOutDate`.
- **Joint liability.** All tenants with `responsibleForRent` share **one** lease balance. Any of them may pay any part. There are no per-tenant sub-balances in v1.
- **Renters insurance** (if `lease.requireRentersInsurance`): the tenant uploads proof, staff review it, and reminders go out 30 and 7 days before expiry. A missing policy creates a task; it never blocks portal access or adds a fee automatically.
- **Renewal**: offer N days before `endDate` (org setting, default 60). Acceptance follows `lease.renewalMode`: `NEW_LEASE` creates a `DRAFT` lease linked by `renewalOf` that needs new signatures; `EXTEND` updates `endDate` and rent on the same lease through a signed addendum. The renewal offer expires 14 days after it is sent by default. Rent increases respect `rentIncreaseNoticeDays`.
- **Notice**: required notice period per org/jurisdiction (default 30 days); notice date validation.
- **Lease expiration alerts**: 90/60/30 days before `endDate` to staff and tenant.
- Lease document generated from template + clauses (M24); terms snapshotted at signing.

**API**
```
POST /leases                 PATCH /leases/{id}       POST /leases/{id}/send-for-signature
POST /leases/{id}/activate   POST /leases/{id}/renewal-offer   POST /leases/{id}/renewal/accept|decline
POST /leases/{id}/notice { by, effectiveDate }        POST /leases/{id}/terminate { reason, date }
GET  /leases?status=&propertyId=&expiringWithinDays=
```

**Acceptance criteria**
- Lease starting 2026-03-16 with rent 3000.00, due day 1, `ACTUAL_DAYS` → first charge 1548.39 (3000 × 16 / 31).
- `rentDueDay` > 28 is rejected.
- The same lease with due day 15: the prorated charge is still due 2026-03-16, and April rent of 3000.00 is due 2026-04-15.
- Move-out on 2026-06-10 with rent 3000.00 → June rent is 1000.00. With due day 15, it is due 2026-06-10.
- A lease from 2026-03-16 to 2026-03-20 with rent 3000.00 bills 483.87 (5 of 31 days) once.
- Renewing a lease with a 1500.00 deposit at the same deposit amount posts no new deposit charge.
- Signing a lease that overlaps a `CONFIRMED` booking returns `422 UNIT_HAS_CONFLICT`.

---

### M08 — Short-Term Bookings & Availability

**Goal.** Airbnb-style stays with a reliable calendar, instant or manual approval, payment deadlines, and clear cancellation rules.

**Entities**
```
Booking {
  id, number, listingId, unitId, guestId, hostOrgId,
  checkIn (date), checkOut (date), nights, guests { adults, children, infants, pets },
  status: PAYMENT_PENDING | PENDING_APPROVAL | CONFIRMED | CHECKED_IN | COMPLETED
          | GUEST_CANCELLED | HOST_CANCELLED | ADMIN_CANCELLED | DECLINED | EXPIRED,
  hostApprovedAt?, quoteId, expiredReason?: PAYMENT_TIMEOUT | APPROVAL_TIMEOUT, hasOpenDispute: bool (derived from M17),
  approvalType: AUTO | MANUAL (snapshot), paymentDeadline, approvalDeadline,
  priceBreakdown jsonb (snapshot from M09), totalAmount, currency,
  paymentStatus: UNPAID | AUTHORIZED | PAID | PARTIALLY_REFUNDED | REFUNDED | FAILED,
  cancellationPolicySnapshot jsonb, cancelledBy: GUEST | HOST | ADMIN | SYSTEM, cancelledAt,
  refundAmount, depositId?, specialRequests, safetyAcknowledgedAt,
  idempotencyKey, reviewSubmittedByGuest: bool, reviewSubmittedByHost: bool, version
}
CalendarBlock { id, unitId, startDate, endDate? (exclusive; null = open-ended), type: BOOKING | HOLD | LEASE | OWNER_BLOCK | MAINTENANCE | EXTERNAL,
  bookingId?, leaseId?, iCalUid?, holdExpiresAt?, note? }
BookingChangeRequest { id, bookingId, requestedBy: GUEST | HOST, newCheckIn, newCheckOut, newGuests, newPriceBreakdown jsonb,
  priceDifference, status: PENDING | ACCEPTED | DECLINED | EXPIRED | WITHDRAWN, expiresAt (default +24 h) }
StayExtra { id, listingId, name, description, priceKind: PER_STAY | PER_NIGHT | PER_GUEST, price, maxQuantity?, active }   // early check-in, crib, tour
BookingExtra { bookingId, stayExtraId, quantity, amount (snapshot) }
StayAccess { bookingId, method: LOCKBOX | SMART_LOCK | IN_PERSON | KEYPAD, code?, instructions, visibleFrom, revokedAt? }
BookingQuestion { id, listingId, label, type: TEXT | NUMBER | DATE | SELECT | CHECKBOX, options[]?, required, sortOrder }   // answers snapshot on the booking
CancellationPolicy { id, code: FLEXIBLE | MODERATE | STRICT | NON_REFUNDABLE | CUSTOM, rules jsonb }
ICalFeed { id, unitId, direction: IMPORT | EXPORT, url, lastSyncedAt }
```

**State machine**
```
create ─► PAYMENT_PENDING (calendar HOLD)
PAYMENT_PENDING ─AUTO: payment captured─► CONFIRMED
PAYMENT_PENDING ─MANUAL, hostApprovedAt empty: card authorized, NOT captured─► PENDING_APPROVAL
PAYMENT_PENDING ─MANUAL, hostApprovedAt set: payment captured─► CONFIRMED (no second approval)
PAYMENT_PENDING ─paymentDeadline passes─► EXPIRED (PAYMENT_TIMEOUT)
PENDING_APPROVAL ─host approves, capture succeeds─► CONFIRMED
PENDING_APPROVAL ─host approves, capture fails─► PAYMENT_PENDING (hostApprovedAt set; paymentDeadline and hold = now + 24 h, guest notified)
PENDING_APPROVAL ─host declines─► DECLINED (authorization released)
PENDING_APPROVAL ─approvalDeadline passes─► EXPIRED (APPROVAL_TIMEOUT; authorization released)
PAYMENT_PENDING/PENDING_APPROVAL ─guest cancels─► GUEST_CANCELLED (nothing captured, so no refund)
CONFIRMED ─checkInTime on checkIn date─► CHECKED_IN ─24 h after checkOutTime─► COMPLETED
CONFIRMED/CHECKED_IN ─guest cancels─► GUEST_CANCELLED (policy refund)
CONFIRMED ─host cancels─► HOST_CANCELLED (100 % refund + host penalty)
CONFIRMED/CHECKED_IN ─admin─► ADMIN_CANCELLED (admin sets the refund)
```

**Business rules**
- A dispute does **not** change the booking status. It sets `hasOpenDispute` (for display) and holds only the disputed amount of the payout or deposit (M17).
- **Overlap guard** uses half-open ranges `[checkIn, checkOut)`; same-day turnover is allowed unless `booking.turnoverDays > 0`, which extends the block's `endDate`. Enforce it with a **Postgres exclusion constraint** on `CalendarBlock (unitId WITH =, daterange(startDate, endDate, '[)') WITH &&)` for **all** block types. A read-then-write check like `Smart-Rent-System`'s is not enough under concurrency.
- **Holds.** `PAYMENT_PENDING` creates a `HOLD` block with `holdExpiresAt = paymentDeadline` (`booking.paymentHoldMinutes`, default 30 min). A constraint cannot look at the clock, so the create-booking transaction first deletes expired holds for the unit and then inserts. The hold becomes type `BOOKING` on confirmation, and stays a hold while waiting for host approval (`holdExpiresAt = approvalDeadline`).
- **Calendar effect of each ending** (same transaction as the status change):

  | Transition to | Block |
  |---|---|
  | `EXPIRED`, `DECLINED`, `GUEST_CANCELLED`, `ADMIN_CANCELLED` | deleted; nights are bookable again (after check-in: shortened to today) |
  | `HOST_CANCELLED` | converted to `OWNER_BLOCK` |
  | `COMPLETED` | kept as history |
- **Repeating owner blocks** are expanded into concrete rows for the next 18 months. A monthly job extends them.
- A host cannot book their own listing.
- **Date and guest changes** go through `BookingChangeRequest`: re-price with M09 at current rates, show the difference, and require the other party to accept. On acceptance the block moves in the same transaction, and the difference is charged or refunded. The original dates stay held until then. (`Louez` date-change requests.)
- **Stay access:** the code and instructions become visible to the guest 48 h before check-in (`visibleFrom`), only for `CONFIRMED` or `CHECKED_IN`, and are revoked at checkout or cancellation.
- **iCal conflicts:** an imported event that overlaps a platform booking is not inserted. The host gets a `calendar.conflict` alert with both events. Feeds that fail 5 times in a row alert the host.
- Validate `minNights ≤ nights ≤ maxNights`, guests ≤ `maxGuests`, listing `PUBLISHED`, owner not suspended.
- Dates are interpreted in the **property timezone** (`Louez` does the same per store). Check-in/out times from listing.
- **Default cancellation policies** (configurable JSON rules, evaluated against `checkIn` in property TZ):
  Let `t` = time from cancellation to `checkIn` + `checkInTime`. `N` = Σ `netAmount` of `NIGHTLY` and `MINIMUM_ADJUSTMENT` lines. "First night" = `netAmount` of the first `NIGHTLY` line.

  | Code | Refund of `N` |
  |---|---|
  | `FLEXIBLE` | `t ≥ 24 h`: 100 %. Otherwise: `N` minus the first night |
  | `MODERATE` | `t ≥ 5 d`: 100 %. Otherwise: 50 % |
  | `STRICT` (`Smart-Rent-System` rule) | `t > 7 d`: 100 %. `3 d ≤ t ≤ 7 d`: 50 %. `t < 3 d`: 0 % |
  | `NON_REFUNDABLE` | 0 % |
  - After check-in (`t ≤ 0`) every policy refunds 0 % unless the host or an admin grants more.
  - Cleaning fee and unused extras: refunded 100 % if `t > 0`.
  - Taxes: refunded in proportion to the refunded taxable amounts.
  - Guest service fee: refunded only when 100 % of `N` is refunded.
  - Security deposit: always released in full on cancellation before check-in.
  - `CUSTOM` policies are an ordered list `[{ minHoursBefore, refundPercent }]`; the first match wins.
- Host cancellation: the guest gets 100 % including fees. The host is charged a penalty (`FeeSchedule.hostCancellationPenaltyPercent`, default 10 % of `N`, deducted from the next payout), and the dates stay blocked as `OWNER_BLOCK`.
- iCal import/export every 30 min to sync with other channels.
- `Idempotency-Key` required on create.

**API**
```
GET  /listings/{id}/availability?from=&to=      POST /listings/{id}/quotes { checkIn, checkOut, guests, promoCode?, extras[] }  → PriceQuote
GET  /bookings/{id}                              GET /bookings/{id}/cancellation-preview   → { refund, lines[] }
POST /bookings/{id}/change-requests              POST /change-requests/{id}/accept | decline | withdraw
CRUD /listings/{id}/extras                       CRUD /listings/{id}/questions-config
CRUD /units/{id}/ical-feeds                      GET /ical/{token}.ics  (public export)
POST /bookings { quoteId, answers, message? }    GET /me/bookings   GET /host/bookings
POST /bookings/{id}/approve | decline | cancel | host-cancel | check-in
POST /units/{id}/calendar-blocks                 DELETE /calendar-blocks/{id}
```

**Jobs**: expire unpaid bookings (every minute); auto-decline after `approvalDeadline` (24 h default); mark completed; iCal sync; request reviews at completion.

**Acceptance criteria**
- 100 concurrent requests for the same nights produce exactly 1 booking.
- STRICT, 3 nights at 100.00, cleaning 40.00, service fee 30.00, no tax; guest cancels 5 days before → refund 190.00 (150.00 + 40.00).
- A MANUAL booking that the host declines shows no captured charge on the guest's card.
- A booking request for nights covered by a signed lease returns `409 BOOKING_DATES_UNAVAILABLE`.
- An expired hold never blocks a new booking, even if the cleanup job is stopped.

---

### M09 — Pricing Engine

**Goal.** One pure, deterministic function computes every price (quote, checkout, invoice, refund) so numbers never disagree.

**Inputs/outputs**
```ts
quote(input: {
  listing: PricingConfig, checkIn: Date, checkOut: Date, guests, timezone,
  promoCode?, now: Date, taxJurisdiction
}): PriceBreakdown {
  lines: [{ code: 'NIGHTLY'|'MINIMUM_ADJUSTMENT'|'CLEANING'|'PET'|'EXTRA_GUEST'|'EXTRA'|'SERVICE_FEE'|'TAX'|'DISCOUNT', label, date?, quantity, unitAmount, amount, netAmount }],  // DISCOUNT is negative; netAmount = amount after its share of the discount
  subtotal, fees, taxes, discounts, total, depositHold, currency
}
```

**PricingConfig**
```
basePrice (per night; the only pricing kind in v1),
weekendPrice?, weekendDays [FRI, SAT],
tiers: [{ minNights, pricePerNight | percentOff }], enforceStrictTiers: bool,
seasonalPricing: [{ name, startMonthDay, endMonthDay, price | multiplier, minNights? }],
lengthOfStayDiscounts: { weekly: %, monthly: % },
cleaningFee, extraGuestFee { afterGuests, perNight }, petFee,
minimumCharge, depositAmount, taxRules: [{ name, percent | perNightAmount, appliesTo[]: any line code except TAX and DISCOUNT }], promotions[]
nightlyOverrides: [{ date, price?, minNights? }]      // set from the host calendar
```

**Algorithm (execute in this order)**
1. **Price each night** by its local calendar date. First match wins: `nightlyOverrides` → seasonal → weekend → base. A seasonal range includes both end dates and may wrap the year end. If two seasons overlap, the one with the later start wins. A seasonal `multiplier` applies to base or weekend price.
2. **Tier discount.** Pick the tier with the highest `minNights ≤ nights`.
   - `enforceStrictTiers = true` (default): apply it to every night.
   - `false`: apply it only to nights from the threshold onward (night number ≥ `minNights`).
   - If no tier matches, apply `lengthOfStayDiscounts`: monthly (≥ 28 nights), else weekly (≥ 7). Tier and length-of-stay discounts never combine.
3. **Nightly subtotal** = Σ nights. If it is below `minimumCharge`, add a `MINIMUM_ADJUSTMENT` line to reach it.
4. **Promotion** on the nightly subtotal (including `MINIMUM_ADJUSTMENT`) only. Its amount is spread over the `NIGHTLY` and `MINIMUM_ADJUSTMENT` lines in proportion to their amounts by the **largest-remainder method** (floor each share, then give the leftover minor units to the largest fractions, earliest date first; never more than the line's amount) and stored in each line's `netAmount`: at most one code. `FIXED` is capped at the subtotal. Check window, usage limit, per-user limit, min nights, min amount, and first-booking-only. A failure returns a reason code and leaves the price unchanged.
5. **Fees:** cleaning, pet, extra guests (`max(0, adults + children − afterGuests) × perNight × nights`), and extras.
6. **Guest service fee** = `guestServiceFeePercent × (nightly after discount + fees)`.
7. **Taxes** on `netAmount` of the lines named in each rule's `appliesTo`. Default: `NIGHTLY`, `MINIMUM_ADJUSTMENT`, `CLEANING`, `EXTRA_GUEST`, `PET`. `SERVICE_FEE` and `EXTRA` are taxed only if listed. **Deposits are never taxed.**
8. **Total** = Σ all lines except `DEPOSIT`. The deposit is returned separately as `depositHold` and is **not** part of `total`.

**Rules**
- `quote` receives `now` and all configuration as input. It reads no clock and no database.
- Rounding follows §4.5. `now` is only used for promotion windows.
- The service around it stores `PriceQuote { id, listingId, userId?, inputs jsonb, breakdown jsonb, currency, expiresAt (+15 min) }`. Creating a booking needs a `quoteId`. An expired quote returns `409 QUOTE_EXPIRED`. Otherwise the server re-runs the function and compares totals; a difference returns `409 PRICE_CHANGED`. Both responses include a fresh quote for the guest to accept.
- Platform service fee (guest) and host commission are configured in `FeeSchedule` (M10).
- The breakdown is **snapshotted** into the booking/invoice.

**API:** `POST /listings/{id}/quotes` (M08) calls this function and stores the result. `GET/PUT /listings/{id}/pricing` reads and saves `PricingConfig`; `PUT /listings/{id}/nightly-overrides` sets dates in bulk.

**Acceptance criteria**
- Property-based tests: `quote` is pure (same input → same output); `total` = Σ of its lines; never negative.
- Base 100.00, weekend (Fri, Sat) 150.00, Thu→Sun stay (nights Thu, Fri, Sat) → nightly subtotal 400.00.
- Base 100.00, tier `{ minNights: 7, percentOff: 10 }`, 10 nights: strict → 900.00; non-strict → nights 1–6 at 100.00 and nights 7–10 at 90.00 = 960.00.
- A 50.00 `FIXED` promotion on a 40.00 subtotal discounts 40.00.

---

### M10 — Payments, Payouts & Refunds

**Goal.** Accept money from renters/buyers, hold or route it correctly, pay owners/hosts, and refund accurately — with full reconciliation.

**Entities**
```
PaymentAccount { id, organizationId|userId, provider: STRIPE | RAZORPAY | PAYPAL, externalAccountId,
  onboardingStatus: NOT_STARTED | PENDING | ACTIVE | RESTRICTED, payoutsEnabled, chargesEnabled }
Payment {
  id, payerId, payeeAccountId, purpose: BOOKING | RENT | DEPOSIT | APPLICATION_FEE | INVOICE | SUBSCRIPTION | OTHER,
  contextType, contextId, amount, currency, method: CARD | ACH | SEPA | UPI | WALLET | BANK_TRANSFER | CASH | CHECK | MANUAL_PROOF,
  status: REQUIRES_ACTION | AUTHORIZED | PROCESSING | SUCCEEDED | FAILED | CANCELLED | PARTIALLY_REFUNDED | REFUNDED, chargebackStatus?: OPEN | WON | LOST,
  provider, providerPaymentId, providerChargeId, proofUrl?, verifiedBy?, verifiedAt?,
  applicationFeeAmount, idempotencyKey, failureCode, receiptNumber, createdAt
}
Refund { id, paymentId, amount, allocationReversals jsonb [{ allocationId, amount }], reason, status, providerRefundId, initiatedBy }
Payout { id, accountId, amount, currency, status: PENDING | IN_TRANSIT | PAID | FAILED, arrivalDate, providerPayoutId }
FeeSchedule { id, scope: PLATFORM | ORG, guestServiceFeePercent, hostCommissionPercent, hostCancellationPenaltyPercent, fixedFee, effectiveFrom }
AutopayMandate { id, tenantId, leaseId, paymentMethodRef, status: ACTIVE | PAUSED | FAILED | CANCELLED, maxAmount?, consentAt }   // always runs on the charge due date
WebhookEvent { id, provider, eventId (unique), type, payload, processedAt, error }
```

**Business rules**
- Use **Stripe Connect Express** for owners and hosts. The charge type depends on the purpose, because a delayed host release is not possible with an instant destination transfer:

  | Purpose | Stripe pattern | When the payee gets the money |
  |---|---|---|
  | `BOOKING` | Charge on the platform, then a **separate transfer** (`borrowhood` `create_transfer` pattern) | 24 h after check-in |
  | `RENT`, `DEPOSIT` (lease), `INVOICE` | **Destination charge** to the org's connected account, with `application_fee_amount` if a platform fee applies | On the org's payout schedule |
  | `APPLICATION_FEE` | Destination charge | Same |
  | `SUBSCRIPTION` | Stripe Billing on the platform account (M29) | — |

- A payee without `chargesEnabled` cannot receive online payments; the UI offers offline methods and an onboarding link.
- **Commission** = `hostCommissionPercent` × (`N` + cleaning + extra-guest + pet + extras). `host net` = that base − commission. On a refund, the commission on the refunded part is returned too.
- **Transfer amount** = host net − refunds already due − open host receivables − penalties − amounts held by open disputes. It is released in part if only a part is disputed. A refund after release reverses the matching part of the transfer.
- **Failed ACH after success:** a late return moves the payment to `FAILED`, voids its ledger entry, re-opens the charges, and adds an `NSF_FEE` charge if the org configured one.
- Manual/offline methods (`CASH`, `CHECK`, `BANK_TRANSFER`, `MANUAL_PROOF`) create `PROCESSING` payments that staff/admin confirm or reject (`Escape-Rentals` `confirm-payment` / `reject-payment`; `borrowhood` payment proof).
- Every succeeded payment, refund, and payout posts to the ledger (M12) via domain events.
- Webhooks are verified, de-duplicated by `eventId`, and processed idempotently; a reconciliation job compares provider balance transactions to ledger daily.
- Multi-currency: the listing currency is the charge currency. The provider does any card conversion. Converted prices in the UI are display-only and labeled "approx.", using a daily rate table (`bookorrent` currency conversion history).
- PCI: never store raw card data; use provider tokens/elements.
- Receipts (PDF) generated for every succeeded payment (`Smart-Rent-System` invoice pattern).
- **Earnest money for sales is NOT held by the platform**; only recorded with escrow holder details (§6 wire fraud).

**API**
```
POST /payments/intents { purpose, contextId }     POST /payments/{id}/confirm-manual | reject-manual
POST /payments/{id}/refunds { amount, reason }    GET  /me/payments   GET /payments/{id}/receipt.pdf
POST /payment-accounts/onboarding-link            GET  /payment-accounts/me
POST /webhooks/stripe
```

**Acceptance criteria**
- Replaying the same Stripe webhook 5 times changes state once.
- Webhooks that arrive out of order (refund before charge) end in the same final state.
- A booking paid 30 days ahead has no transfer until 24 h after check-in.
- Sum of refunds can never exceed the payment amount.

---

### M11 — Rent Collection, Recurring Charges & Late Fees

**Goal.** Automatically bill tenants on time, collect online, apply late fees fairly, and remind proactively.

**Entities**
```
OrgRentSettings { organizationId, rentDueDay (default 1), gracePeriodDays (default 5), lateFeeType: NONE | FLAT | PERCENT | DAILY (default NONE),
  lateFeeAmount, lateFeePercent, lateFeeBase: UNPAID_RENT | MONTHLY_RENT (default UNPAID_RENT), lateFeeMax?, dailyLateFee,
  chargeDaysAhead (default 5), rentReminderOffsets int[] (default [-3, 0, 3]; negative = before due), nsfFee?,
  allowPartialPayments (default true), onlinePaymentsEnabled, convenienceFeeCardPercent? }
RecurringCharge { id, leaseId, chargeType: RENT | PET_RENT | PARKING | UTILITY | STORAGE | HOA | OTHER,
  accountId, amount, frequency: WEEKLY | MONTHLY | QUARTERLY | YEARLY, dayOfMonth (1..28) | dayOfWeek (WEEKLY),
  startDate, endDate?, lastPostedPeriod, active }
Charge { id, contextType: LEASE | BOOKING, contextId, tenantId? | guestUserId?, chargeType: RENT | PRORATED_RENT | PET_RENT | PARKING | UTILITY | STORAGE | HOA | DEPOSIT | PET_DEPOSIT
    | LATE_FEE | NSF_FEE | DAMAGE | LEASE_BREAK_FEE | OTHER,
  description, amount, postedOn, dueDate, periodKey, status: OPEN | PARTIALLY_PAID | PAID | VOIDED | WRITTEN_OFF,
  balance (derived from allocations), sourceRecurringChargeId?, lateFeeForChargeId?, journalEntryId }
Credit { id, leaseId, amount, reason, journalEntryId }
Allocation { id, sourceType: PAYMENT | CREDIT | DEPOSIT_APPLICATION | PREPAID, sourceId, chargeId, amount, voidedAt? }
```

**Business rules**
- **Posting.** A daily job (06:00 org time) posts each recurring charge `chargeDaysAhead` days before its due date.
- **Exactly once.** `(sourceRecurringChargeId, periodKey)` is unique. `periodKey` depends on frequency: `2026-03` monthly, `2026-Q1` quarterly, `2026` yearly, `2026-W12` (ISO week) weekly. Quarterly and yearly charges repeat from the `startDate` month.
- **Catch-up.** After an outage, the job back-fills at most the 2 most recent missed periods. Older ones create a task for staff.
- **Late fee.** Assessed by the daily job on the first day when `today > dueDate + gracePeriodDays` (due the 1st with 5 grace days → fee on the 7th).
  - Applies only to `RENT` and `PRORATED_RENT` charges with an open balance. Never on other fees or on late fees.
  - `FLAT`: `lateFeeAmount`. `PERCENT`: `lateFeePercent` × the open rent balance (or full monthly rent if `lateFeeBase = MONTHLY_RENT`). One fee per rent charge.
  - `DAILY`: one `dailyLateFee` charge per day until the rent is paid.
  - The total of late fees for one rent charge is capped at `lateFeeMax` and the jurisdiction cap. Skipped if `lease.lateFeeExempt`, or if a payment covering the balance is `PROCESSING`.
  - The job never assesses fees on charges more than 45 days old.
- **Payment allocation order:** earliest `dueDate` first. Within one due date: deposits → rent → other recurring → fees (`LATE_FEE`, `NSF_FEE`, `LEASE_BREAK_FEE`). Then by `createdAt`. A tenant can instead choose specific `chargeIds`. Any excess becomes prepaid rent and is applied automatically to the next charge.
- **One balance formula:** `Charge.balance = amount − Σ active allocations`. Payments, credits, applied deposits, and prepaid rent all go through `Allocation`, so late fees, aging, and the AR account always agree. `WRITTEN_OFF` sets the remaining balance to 0 with a matching ledger entry.
- `BOOKING` charges exist only for post-stay damage and approved extras. All other rules in this module apply to `LEASE` charges.
- **Voiding a paid charge** releases its allocations back to unapplied credit.
- Partial payments rejected if `allowPartialPayments=false`.
- Reminders at each `rentReminderOffsets` day via M18, once per charge per offset, and only while a balance is open.
- Autopay runs at 08:00 org time on the due date and pays the full open balance up to `maxAmount`. A failure retries once after 2 days, then sets the mandate to `FAILED` and notifies the tenant and staff. A failed autopay does not suppress late fees.
- Tenant ledger view shows running balance from journal lines (M12), not from a cached field.

**API**
```
GET  /leases/{id}/ledger                 POST /leases/{id}/charges   POST /charges/{id}/void
POST /charges/bulk { propertyId, chargeType, amount, dueDate }   // postBulkCharges
POST /tenant/pay { chargeIds?, amount }  CRUD /leases/{id}/recurring-charges
CRUD /me/autopay
```

**Acceptance criteria**
- Running the daily job twice on the same day posts no duplicate charges.
- Rent 2000.00 fully unpaid, `PERCENT` 5 %, max 75.00 → late fee 75.00. With 1500.00 already paid → 25.00.
- A weekly recurring charge posts 4 or 5 times in a month, once per ISO week.
- Open: rent 1000.00 due the 1st and late fee 50.00 due the 7th. A 1000.00 payment leaves only the late fee open.

---

### M12 — Accounting Ledger, Trust Accounting & Owner Statements

**Goal.** Accurate, auditable books per property and owner; trust-compliant separation of owner and tenant funds; monthly owner statements and distributions.

**Entities**
```
Account { id, organizationId, code, name, type: ASSET | LIABILITY | EQUITY | INCOME | EXPENSE,
  subtype: BANK | AR | AP | SECURITY_DEPOSIT_LIABILITY | PREPAID_RENT | RENT_INCOME | FEE_INCOME
          | MANAGEMENT_FEE_INCOME | REPAIRS | UTILITIES | OWNER_EQUITY | OWNER_DISTRIBUTION ..., isSystem }
JournalEntry { id, organizationId, date, memo, sourceType, sourceId, status: POSTED | VOIDED, voidOf?, postedBy, postedAt }
JournalLine { id, entryId, accountId, debit, credit, propertyId?, unitId?, leaseId?, ownerId?, vendorId?, tenantId? }
BankAccount { id, organizationId, accountId, name, isTrust, last4, provider }
BankTransaction { id, bankAccountId, date, amount, description, matchedEntryId?, status: UNMATCHED | MATCHED | IGNORED }
Reconciliation { id, bankAccountId, periodEnd, statementBalance, clearedBalance, status: IN_PROGRESS | COMPLETED }
Bill { id, vendorId, propertyId, workOrderId?, amount, dueDate, status: DRAFT | APPROVED | PAID | VOIDED }
OwnerStatement { id, ownerId, periodStart, periodEnd, openingBalance, income, expenses, managementFees,
  contributions, distributions, closingBalance, pdfUrl, sentAt }
ManagementAgreement { id, ownerId, propertyId? (null = all of the owner's properties), feeType: PERCENT_OF_COLLECTED | FLAT, feeValue,
  approvalThreshold, reserveAmount, leasingFee, renewalFee, startDate, endDate? }
BankRule { id, organizationId, matchText, matchAmountRange?, accountId, propertyId?, vendorId?, priority }   // auto-categorize imported lines
```

**Posting rules** (single `post()` function in `packages/domain`; `property-management/packages/shared/server/ledger.ts` pattern)

| Event | Debit | Credit |
|---|---|---|
| Rent charge posted | AR (tenant) | Rent Income |
| Deposit charge posted | AR (tenant) | Security Deposit Liability |
| Payment received (rent, lease deposit, other lease charges) | Bank (trust) | AR (tenant) |
| Application fee received | Bank (operating) | Application Fee Income (reversed if refunded before screening starts) |
| Stay deposit charged (`CHARGE_AND_REFUND`) or captured for a claim (platform books) | Provider Clearing | Stay Deposit Liability |
| Stay deposit returned / awarded to the host (platform books) | Stay Deposit Liability | Provider Clearing (guest) / Host Payable |
| Card authorization only | no entry until captured | |
| Prepayment beyond balance | Bank | Prepaid Rent (liability) |
| Vendor bill approved | Expense | AP |
| Bill paid | AP | Bank |
| Prepaid rent applied | Prepaid Rent | AR (tenant) |
| Credit / concession | Concessions (contra-income) | AR (tenant) |
| Management fee (one 4-line entry) | Management Fee Expense *(property)* + Bank (operating) | Bank (trust) + Management Fee Income *(company)* |
| Charge written off | Bad Debt Expense | AR (tenant) |
| Owner contribution | Bank | Owner Equity |
| Owner distribution | Owner Distribution | Bank |
| Deposit refunded | Security Deposit Liability | Bank |
| Deposit applied to unpaid rent or damages | Security Deposit Liability | AR (tenant), after the damage is posted as a `DAMAGE` charge |
| **Stay paid** (platform books) | Provider Clearing | Host Payable + Guest Service Fee Income + Occupancy Tax Payable |
| **Stay released to host** (platform books) | Host Payable | Provider Clearing + Host Commission Income |
| **Stay released to host** (host org books) | Bank + Platform Commission Expense | Short-Term Rental Income |

**Refund postings**

| Refund of | Debit | Credit | Allocations |
|---|---|---|---|
| Unapplied or prepaid rent | Prepaid Rent (or AR if unapplied) | Bank | none |
| A payment already applied to charges | AR (tenant) | Bank | the refund names which allocations it undoes (default: newest first); those are reduced by exactly the refunded amount, so the same amount re-opens |
| Rent the org forgives | first a `Credit` (Concessions / AR), then the refund row above | | |
| Stay, before release (platform books) | Host Payable + Guest Service Fee Income + Occupancy Tax Payable, each for its refunded lines | Provider Clearing | — |
| Stay, after release (platform books) | Host Receivable (host **net** of the refunded part) + Host Commission Income + the fee and tax lines above | Provider Clearing | then recover it: the row below |
| Recovery from the host (platform books) | Provider Clearing (transfer reversed), or Host Payable (netted from the next transfer) | Host Receivable | — |
| Stay, after release (host org books) | Short-Term Rental Income (gross) | Bank (or Platform Payable until recovered) for the net + Platform Commission Expense | — |

Example: host base 300.00, commission 3 % = 9.00, service fee 30.00, tax 20.00. A full refund of 350.00 after release debits Host Receivable 291.00, Commission Income 9.00, Service Fee Income 30.00, and Tax Payable 20.00, and credits Provider Clearing 350.00.

The platform's own fees and clearing accounts live in the ledger of one reserved `PLATFORM` organization per currency. Every other org only sees its own books.

**Invariants**
- Every `JournalEntry`: Σ debit = Σ credit, else reject.
- Posted entries are immutable. **Voiding** posts one reversing entry (`voidOf` set, unique) and marks the original `VOIDED`. **Both entries stay in every balance**, so they net to zero. The mark only affects display. A reversal posts in the current open period.
- Lines are tagged with property/unit/lease/owner so any report can slice by dimension.
- Trust accounts: owner funds and deposits never commingle with operating funds; distributions cannot drive an owner's property balance below `reserveAmount`.
- **Basis.** Accrual reports use every line. Cash-basis income is recognized when a payment is allocated to an income charge, on the payment date; cash-basis expense is recognized on the bill payment date.
- **Management fee base** = rent-type income *collected* in the period (cash basis). The rate resolves in this order: agreement for the property → agreement for the owner → org default. One posting per `(propertyId, period)`.
- **Monthly close** on `accounting.statementDay`: post management fees for the previous month, generate `OwnerStatement` drafts, and propose distributions. A person with `payout.manage` approves before anything is sent or paid.
- **Distribution available** = owner's property cash − `reserveAmount` − unpaid approved bills − prepaid rent and deposits held. With several owners, split by `ownershipPercent`.
- **Closed periods.** Completing a reconciliation or sending a statement locks the period. Later corrections post in the current period with a memo.
- **Bank sync:** import by CSV/OFX first, then a bank-feed adapter. Match by exact amount within ± 3 days; suggest categories with `BankRule`. A person confirms every match. (`condo` banking domain.)
- Seed every new org with the system chart of accounts above (`isSystem`, cannot be deleted).

**API**
```
GET/POST /accounts            GET /journal-entries?accountId=&propertyId=&from=&to=     POST /journal-entries
POST /journal-entries/{id}/void { reason }                  GET/POST /bills             POST /bills/{id}/approve | pay | void
GET/POST /bank-accounts       POST /bank-accounts/{id}/import      POST /bank-transactions/{id}/match | ignore
POST /reconciliations         POST /reconciliations/{id}/complete
GET/POST /management-agreements                             POST /accounting/close { period }
GET  /owner-statements        POST /owner-statements/{id}/send     POST /owner-distributions { ownerId, propertyId, amount }
```

**Acceptance criteria**
- An attempt to post an unbalanced entry throws `LEDGER_UNBALANCED`.
- Trial balance sums to zero at any point in time.
- Rent collected 2000.00 with an 8 % agreement → a 160.00 management fee entry; running close twice posts it once.
- A distribution that would leave less than `reserveAmount` fails with `INSUFFICIENT_OWNER_FUNDS`.
- The lease ledger balance, the rent roll, and the AR account total for the same lease are always equal.

---

### M13 — Security Deposits & Move-Out Settlement

**Goal.** Hold deposits correctly and settle them transparently with itemized deductions inside legal deadlines.

**Entities**
```
Deposit { id, contextType: LEASE | BOOKING, contextId, amount, currency,
  status: PENDING | HELD | RELEASED | PARTIAL_RELEASE | FORFEITED | FAILED | CANCELLED,
  heldVia: TRUST_ACCOUNT | CARD_AUTH | CHARGE_AND_REFUND, cardAuthExpiresAt?, releasedAmount, forfeitedAmount,
  interestAccrued, settlementDueDate?, disbursedAmount, paymentId?, refundIds[] }
DepositDeduction { id, depositId, category: CLEANING | DAMAGE | UNPAID_RENT | UNPAID_UTILITIES | KEYS | OTHER, inspectionItemId?, chargeId?,
  description, amount, evidence[] (photos, inspection item refs), workOrderId? }
DepositSettlement { id, depositId, status: DRAFT | SENT | ACCEPTED | DISPUTED | FINALIZED, letterDocumentId, forwardingAddress, sentAt, respondBy }
```

**State machine**
```
Deposit:    PENDING ─paid in full / authorized─► HELD ─► RELEASED (all returned) | PARTIAL_RELEASE (some kept) | FORFEITED (all kept)
            PENDING ─card authorization fails─► FAILED ─new card─► PENDING        PENDING ─booking or lease cancelled─► CANCELLED
Settlement: DRAFT ─send (undisputed refund is paid now)─► SENT ─tenant accepts, or respondBy passes─► ACCEPTED ─► FINALIZED (deductions applied)
            SENT ─tenant disputes─► DISPUTED (opens an M17 dispute) ─resolved─► FINALIZED
```

**Business rules**
- `settlementDueDate` = `moveOutDate` + the shorter of the jurisdiction `depositReturnDays` and `deposit.returnDays`; alerts at −7, −3, −1 days.
- Deductions must reference move-out inspection items (M14) or unpaid charges; normal wear-and-tear not deductible.
- `releasedAmount + forfeitedAmount = amount + interestAccrued` at `FINALIZED`. Post the **full** damage amount as a `DAMAGE` charge, then apply the deposit to it with an `Allocation`; what remains open is what the tenant owes. Unpaid rent is already a charge, so it is only allocated, never charged again. Example: damage 2000.00, deposit 1500.00 → charge 2000.00, balance 500.00.
- **When money moves.** On *send*, the letter goes out **and** `max(0, amount + interest − proposed deductions)` is refunded immediately (`disbursedAmount`). The deposit can never cover more than `amount + interest`; the excess stays as an open charge. This must happen by `settlementDueDate`. Only the deducted part waits: it is applied when the tenant accepts, when `respondBy` (`sentAt` + 14 days) passes, or when the dispute is decided. A dispute never delays the undisputed refund.
- **Stay deposits.** Card authorizations expire (about 7 days on most cards; confirm with the provider), so:
  - If nights + 3 ≤ 6: place a card authorization 1 day before check-in (`CARD_AUTH`).
  - Otherwise: charge the deposit with the booking and refund it (`CHARGE_AND_REFUND`).
  - If the authorization fails, ask the guest for another card. If it is still failing at check-in time, the host may cancel without penalty.
  - Release automatically 48 h after checkout unless the host files a damage claim, which opens a dispute (M17). A claim needs at least one photo.
  - **A claim on a `CARD_AUTH` deposit captures the claimed amount at once** (up to the authorized amount) and releases the rest, because an authorization would expire during the dispute. If the guest wins, the captured amount is refunded. If the authorization expires before a claim, the deposit becomes `RELEASED` and the claim continues as a `BOOKING` charge request without security.
- Itemized settlement letter generated (M24) and sent to tenant portal + email.

**Acceptance criteria**
- Finalizing with `releasedAmount + forfeitedAmount ≠ amount + interestAccrued` fails with `DEPOSIT_UNBALANCED`.
- Deposit 1500.00, deductions 400.00 → status `PARTIAL_RELEASE`, a refund of 1100.00, and matching ledger entries.
- A 10-night stay uses `CHARGE_AND_REFUND`; a 2-night stay uses `CARD_AUTH`.

**API**
```
GET  /deposits?status=&dueWithinDays=         GET /deposits/{id}
POST /deposits/{id}/settlement                PUT /settlements/{id}/deductions       POST /settlements/{id}/send | finalize
POST /tenant/settlements/{id}/accept | dispute           POST /bookings/{id}/damage-claims { amount, description, photos[] }
```

---

### M14 — Maintenance, Work Orders, Vendors & Inspections

**Goal.** Fast, transparent repair handling with owner spend controls, vendor management, and inspection-driven evidence.

**Entities**
```
WorkOrder {
  id, number, organizationId, propertyId, unitId?, leaseId?, reportedById, source: TENANT_PORTAL | STAFF | INSPECTION | PREVENTIVE | PHONE,
  category: PLUMBING | ELECTRICAL | HVAC | APPLIANCE | PEST | LOCKS | ROOF | LANDSCAPING | CLEANING | GENERAL | OTHER,
  priority: EMERGENCY | HIGH | NORMAL | LOW,
  status: NEW | TRIAGED | AWAITING_OWNER_APPROVAL | ASSIGNED | SCHEDULED | IN_PROGRESS | ON_HOLD | COMPLETED | CLOSED | CANCELLED,
  reopenCount, incidentId?, assigneeId?, coordinatorNotes,
  title, description, photos[], permissionToEnter: bool, entryNotes, pets,
  vendorId?, scheduledAt, completedAt, estimateAmount, actualAmount,
  chargeback: { toTenant: bool, amount }, ownerApproval: { required, approvedBy, at },
  slaDueAt, tenantSatisfaction (1..5), internalNotes[], conversationId
}
Vendor { id, organizationId, name, trades[], email, phone, serviceArea,
  compliance { insuranceExpiresAt, licenseNumber, w9OnFile, taxId }, portalUserId?, rating, status: ACTIVE | INACTIVE | NON_COMPLIANT }
Estimate { id, workOrderId, vendorId, amount, lineItems[], status: SUBMITTED | APPROVED | REJECTED }
Inspection { id, propertyId, unitId, leaseId?, type: MOVE_IN | MOVE_OUT | ROUTINE | ANNUAL | PRE_LISTING,
  status: SCHEDULED | IN_PROGRESS | COMPLETED | CANCELLED, items[] (InspectionItem), pdfUrl, signedByTenantAt }
InspectionItem { id, inspectionId, room, element, condition: NEW | GOOD | FAIR | POOR | DAMAGED | MISSING, notes, photos[], flagged }
PreventiveSchedule { id, propertyId, unitId?, title, category, rrule, nextRunAt, leadDays (default 7), vendorId?, templateWorkOrder jsonb, active }
Incident { id, number, organizationId, title, details, residentMessage, workType: EMERGENCY | SCHEDULED, category, propertyIds[] | allProperties,
  startAt, expectedEndAt?, resolvedAt?, status: ACTUAL | RESOLVED }        // building-wide outage: water, power, elevator
AssignmentRule { id, category, priority?, propertyIds[]?, assigneeId?, vendorId?, order }
```

**State machine (work order)**

| From | To (actor) |
|---|---|
| `NEW` | `TRIAGED` (staff) · `CANCELLED` (reporter or staff) |
| `TRIAGED` | `ASSIGNED` (staff) · `AWAITING_OWNER_APPROVAL` (system, estimate over threshold) · `ON_HOLD` · `CANCELLED` |
| `AWAITING_OWNER_APPROVAL` | `ASSIGNED` (owner approves) · `TRIAGED` (owner declines) · `CANCELLED` |
| `ASSIGNED` | `SCHEDULED` (vendor or staff) · `AWAITING_OWNER_APPROVAL` (a new estimate is over threshold) · `TRIAGED` (vendor declines) · `ON_HOLD` · `CANCELLED` |
| `SCHEDULED` | `IN_PROGRESS` (vendor or staff) · `ASSIGNED` (visit cancelled) · `ON_HOLD` · `CANCELLED` |
| `IN_PROGRESS` | `COMPLETED` (vendor or staff) · `AWAITING_OWNER_APPROVAL` · `ON_HOLD` |
| `ON_HOLD` | back to the previous status (staff) · `CANCELLED` |
| `COMPLETED` | `CLOSED` (staff, or automatically after 14 days) · `TRIAGED` (reopen by reporter or staff; `reopenCount + 1`) |
| `CLOSED`, `CANCELLED` | terminal |

```
Estimate:   SUBMITTED ─► APPROVED | REJECTED          Inspection: SCHEDULED ─► IN_PROGRESS ─► COMPLETED (locked)   SCHEDULED ─► CANCELLED
```

**Business rules**
- **Two clocks per priority** (org-configurable). *Response* = time to `ASSIGNED`; *resolution* = time to `COMPLETED`. Time spent in `ON_HOLD` or `AWAITING_OWNER_APPROVAL` does not count. Alerts fire at 80 % and at breach.

  | Priority | Response | Resolution |
  |---|---|---|
  | `EMERGENCY` | 4 h | 1 day |
  | `HIGH` | 24 h | 3 days |
  | `NORMAL` | 72 h | 7 days |
  | `LOW` | 7 days | 14 days |

- If `estimateAmount >` the approval threshold (agreement, else `maintenance.approvalThreshold`) → `AWAITING_OWNER_APPROVAL`. Equal to the threshold does not need approval. Properties the org itself owns skip owner approval. `EMERGENCY` work may start without approval; the owner is notified and approves afterward for the record.
- **Auto-assignment:** on `TRIAGED`, the first matching `AssignmentRule` (by `order`) fills the assignee and vendor. (`condo` `TicketAutoAssignment`.)
- **Incidents.** While an incident is `ACTUAL` for a property, a tenant who opens a request in the same category sees `residentMessage` first and can still submit. New work orders link to the incident. Resolving it notifies everyone linked. (`condo` `Incident`.)
- **Duplicate hint:** warn (never block) when an open work order exists for the same unit and category.
- Vendors with expired insurance cannot be assigned (`NON_COMPLIANT`).
- Completing a work order with a vendor invoice creates a `Bill` (M12); chargeback creates a tenant `Charge` (M11).
- Inspection flagged items can create work orders in one click; move-in vs move-out comparison report per item.
- Preventive schedules generate work orders on `nextRunAt` (daily job).
- Reporters may cancel their own requests while `NEW` or `TRIAGED`, and reopen within 14 days of completion (`condo` pattern).
- A completed inspection is immutable. A correction creates a new inspection that references it. Move-in inspections go to the tenant, who has 7 days to add comments and sign.
- AI triage (M23) suggests category/priority with keyword fallback.

**API**: CRUD `/work-orders`, `/work-orders/{id}/triage|assign|schedule|start|hold|resume|complete|close|approve|decline|reopen|cancel`, `/work-orders/{id}/estimates`, CRUD `/incidents`, `/incidents/{id}/resolve`, CRUD `/assignment-rules`, `/vendors`, `/inspections`, `/inspections/{id}/items`, `/inspections/{id}/compare/{otherId}`, `/preventive-schedules`.

**Acceptance criteria**
- Assigning a vendor with insurance expired yesterday fails with `VENDOR_NON_COMPLIANT`.
- A 600.00 estimate with a 500.00 threshold moves to `AWAITING_OWNER_APPROVAL` and notifies the owner; a 500.00 estimate does not.
- Moving a work order from `NEW` straight to `COMPLETED` returns `422 ILLEGAL_TRANSITION`.
- A vendor sees only work orders assigned to them, without the tenant's email or phone until `SCHEDULED`.

---

### M15 — Sales Transactions (Buy / Sell)

**Goal.** Support property sales end-to-end: offers, negotiation, accepted contract, contingency deadlines, and closing — while staying a coordination tool (not escrow, not legal advice).

> The reference repos model sale **listings** (`real-estate-management` `transactionType=sale`) but not the transaction. This module is designed from real-estate practice.

**Entities**
```
Offer {
  id, listingId, buyerId, buyerAgentId?, sellerAgentId?, parentOfferId? (counter chain),
  status: DRAFT | SUBMITTED | COUNTERED | ACCEPTED | REJECTED | WITHDRAWN | EXPIRED | SUPERSEDED,
  price, currency, earnestMoneyAmount, earnestMoneyDueDays, escrowHolder,
  financingType: CASH | CONVENTIONAL | FHA | VA | OTHER, downPaymentPercent, preApprovalDocId?,
  contingencies: [{ type: INSPECTION | FINANCING | APPRAISAL | HOME_SALE | TITLE | HOA_REVIEW, days, waived }],
  appraisalGapCoverage?, escalation? { increment, maxPrice, requiresProof },
  sellerConcessions?, includedItems[], closingDate, possession: AT_CLOSING | DAYS_AFTER, possessionDays,
  expiresAt, notes, documentIds[], version
}
SaleTransaction {
  id, listingId, acceptedOfferId, buyerId, sellerId, agents jsonb,
  status: UNDER_CONTRACT | CONTINGENCIES_CLEARED | CLEAR_TO_CLOSE | CLOSED | CANCELLED,
  contractDate, closingDate, finalPrice, vendors jsonb { inspector, lender, title, appraiser, attorney, hoa }
}
TransactionMilestone { id, transactionId, type: EARNEST_MONEY_DELIVERED | INSPECTION_DONE | INSPECTION_RESPONSE
  | APPRAISAL_ORDERED | APPRAISAL_RECEIVED | FINANCING_COMMITMENT | CONTINGENCY_RELEASED | FINAL_WALKTHROUGH
  | CLOSING_DISCLOSURE | CLOSED, dueDate, completedAt, status: PENDING | DONE | WAIVED | MISSED, notes, documentId? }
ShowingFeedbackSummary (view over M05 Showing)
CMAReport { id, propertyId, preparedBy, comps jsonb (active, pending, sold), adjustments jsonb, suggestedPrice, rangeLow, rangeHigh, pdfUrl }
CommissionPlan { id, transactionId, side: LISTING | BUYER, percent | fixedAmount, splits: [{ userId, percent }], status: ESTIMATED | EARNED | PAID }
```

**State machine**
```
Offer:       DRAFT ─buyer signs─► SUBMITTED ─seller counters─► COUNTERED (a new child Offer is SUBMITTED by the other side)
             SUBMITTED ─► ACCEPTED (all parties signed) | REJECTED | WITHDRAWN (by its author) | EXPIRED (expiresAt)
             SUBMITTED ─another offer accepted─► SUPERSEDED, or stays SUBMITTED with backup = true if the seller opts in
Transaction: UNDER_CONTRACT ─all contingency milestones DONE/WAIVED─► CONTINGENCIES_CLEARED ─closing disclosure DONE─► CLEAR_TO_CLOSE
             ─CLOSED milestone─► CLOSED          any open state ─► CANCELLED { reason, earnestMoneyTo: BUYER | SELLER | SPLIT | PENDING }
Milestone:   PENDING ─► DONE | WAIVED | MISSED     MISSED ─► DONE | WAIVED (with note)
```
A counteroffer is an `Offer` with `parentOfferId`. Only the newest `SUBMITTED` offer in a chain can be accepted.

**Business rules**
- Every offer and counter is a **written, versioned record**; acceptance requires e-signature (M24).
- **Due dates** are calendar days: `contractDate + days`, ending 23:59 in the property timezone. If a date falls on a weekend, it does **not** move automatically; the UI flags it, because contracts differ.
- **Highest and best:** the seller side can set one deadline and invite all active buyers to submit a best offer. Buyers see only that a deadline exists, never how many offers there are or their terms, unless the seller chooses to disclose the count.
- **Net proceeds** per offer = price − seller concessions − commission − payoff entered by the seller − estimated closing costs. Always labeled an estimate.
- **Escalation:** effective price = `min(maxPrice, competingNetPrice + increment)`, computed only when the seller side attaches a competing offer. The result is shown as a suggestion and becomes binding only in a signed counter.
- **Closing** converts the listing to `SOLD`. If the buyer's org has a linked deal or is on the platform, it offers *Convert to property* (M02/M25).
- **No open auctions in v1.** (`borrowhood` has timed bidding; real-estate auction licensing makes it a poor fit. See §11.)
- All offers must be shown to the seller side the same day they are received; offer details are visible only to the seller side and the submitting buyer side — **never** to competing buyers.
- When an offer is `ACCEPTED`: other open offers → `SUPERSEDED` (or kept as backups if seller opts in); listing → `UNDER_CONTRACT`; milestones generated from contingencies with due dates computed from `contractDate`.
- Deadline engine alerts at −3, −1 days and on the due date; overdue → `MISSED` and escalate to agents.
- Escalation clause evaluated only with documented competing offer when `requiresProof`.
- **Wire-fraud warning** auto-sent to the buyer at contract, 7 days before closing, and 3 days before closing (§6). The buyer must acknowledge the first one in the app; the acknowledgment is logged.
- CMA tool: pick comps from sold/pending/active listings in radius; apply adjustments; produce suggested price range.
- The platform shows disclaimers: not legal advice; consult an attorney.

**API**
```
POST /listings/{id}/offers     POST /offers/{id}/submit|counter|accept|reject|withdraw
GET  /listings/{id}/offers (seller side)   GET /me/offers
POST /listings/{id}/highest-and-best { deadline }           GET /offers/{id}/net-sheet
GET  /transactions/{id}        PATCH /transactions/{id}/milestones/{mid}      POST /transactions/{id}/cancel
POST /transactions/{id}/acknowledge-wire-warning             POST /properties/{id}/cma
```

**Acceptance criteria**
- Buyer B gets `404` for buyer A's offer, and no API response tells B how many offers exist.
- Offer 500,000.00 with a 12,000.00 concession and 5 % commission shows net 463,000.00 before payoff and closing costs.
- Accepting an offer with a 10-day inspection contingency on 2026-05-01 creates an `INSPECTION_DONE` milestone due 2026-05-11.

---

### M16 — Reviews, Reputation & Trust Score

**Goal.** Honest, verified feedback and a trust signal that rewards reliable participants.

**Entities**
```
Review {
  id, contextType: BOOKING | LEASE | WORK_ORDER | SALE, contextId,
  reviewerId, revieweeType: LISTING | USER | VENDOR, revieweeId,
  overall (1..5), subRatings { cleanliness, accuracy, communication, location, checkIn, value },
  comment, photos[], wouldRecommend: bool,
  status: PENDING_PUBLISH | PUBLISHED | HIDDEN | REMOVED, reviewerWeightSnapshot,
  ownerResponse { body, at }, helpfulCount, createdAt
}
ReviewVote { reviewId, userId, helpful: bool }
TrustProfile { userId, score (0..100), badgeTier: NEWCOMER | BRONZE | SILVER | GOLD | LEGEND,
  completedTransactions, cancellationRate, responseRateHours, verifiedId: bool, updatedAt }
```

**Business rules**
- Only parties of a **completed** context may review, within **14 days** (stays) or **90 days** (leases, work orders, sales; `borrowhood` uses 90 days).
- Double-blind for stays: both reviews publish when both submitted or window closes.
- One review per reviewer per context; owner may respond once; responses editable for 48 h.
- Listing `averageRating`/`reviewCount` updated by event, not on read.
- **Trust score** (nightly job; adapted from `borrowhood` `reputation.py`). Every component is 0–1:

  `score = round(100 × (0.40 × review + 0.25 × reliability + 0.15 × responsiveness + 0.10 × tier + 0.10 × verification), 1)`

  | Component | Definition | If no data |
  |---|---|---|
  | `review` | (weighted average rating − 1) / 4, weighted by `reviewerWeightSnapshot` | 0.5 |
  | `reliability` | 1 − (bookings, leases, or jobs they cancelled ÷ those confirmed) over 365 days | 0.5 |
  | `responsiveness` | clamp(1 − median first-response hours over 90 days ÷ 24, 0, 1) | 0.5 |
  | `tier` | NEWCOMER 0 · BRONZE 0.25 · SILVER 0.5 · GOLD 0.75 · LEGEND 1 | 0 |
  | `verification` | 0.5 if email and phone are verified, + 0.5 if `kycStatus = VERIFIED` | 0 |

- **Badge tier** comes from completed transactions only (not from the score, so there is no circular dependency): NEWCOMER 0–2, BRONZE 3–9, SILVER 10–24, GOLD 25–49, LEGEND 50+. SILVER and above also need `verifiedId`.
- **Reviewer weight** at review time: NEWCOMER 1, BRONZE 2, SILVER 5, GOLD 8, LEGEND 10.
- The score is hidden (shown as "New") until 3 completed transactions. It is **never** shown or used in rental-application review (M06).
- **Review concerns:** the reviewed party can contest a published review once (`PENDING → UNDER_REVIEW → RESOLVED | REJECTED`). The review stays visible meanwhile. (`Escape-Rentals` `ReviewConcern`.)
- Reviews with hate speech, PII, or off-topic content are auto-flagged (M17).

**Acceptance criteria**
- A user without a completed booking gets `403 REVIEW_NOT_ELIGIBLE`.
- For a stay, the guest's review is invisible to the host until the host submits theirs or 14 days pass.
- Fixture: average 4.5, no cancellations, 6 h median response, SILVER, fully verified → 0.40×0.875 + 0.25×1 + 0.15×0.75 + 0.10×0.5 + 0.10×1 = 86.3.

**API**
```
POST /reviews { contextType, contextId, … }     GET /listings/{id}/reviews    GET /users/{handle}/reviews
POST /reviews/{id}/response | vote | concern    GET /users/{handle}/trust
```

---

### M17 — Moderation, Reports & Disputes

**Goal.** Keep the marketplace safe and resolve conflicts fairly with an auditable process.

**Entities**
```
Report { id, reporterId, targetType: LISTING | USER | REVIEW | MESSAGE, targetId,
  reason: SCAM | FAKE_LISTING | WRONG_INFORMATION | WRONG_PHOTOS | WRONG_ADDRESS | MISLEADING_PRICING | DISCRIMINATION
    | HARASSMENT | INAPPROPRIATE | SPAM | SAFETY | OTHER, details, evidence[],
  status: PENDING | UNDER_REVIEW | RESOLVED | REJECTED, resolution, handledBy, handledAt }
Dispute { id, contextType: BOOKING | LEASE | DEPOSIT | WORK_ORDER | SALE, contextId, openedBy, againstId,
  reason: DAMAGED | NO_SHOW | NO_ACCESS | CLEANLINESS | NOT_AS_DESCRIBED | PAYMENT | SAFETY | DEPOSIT_DEDUCTION | OTHER,
  claimedAmount (required for money disputes; this is the amount held), evidence[], status: FILED | AWAITING_RESPONSE | UNDER_REVIEW | RESOLVED | DISMISSED | ESCALATED,
  responseDueAt, outcome: FULL_REFUND | PARTIAL_REFUND | DEPOSIT_FORFEIT | DEPOSIT_RETURN | NO_ACTION | WARNING | SUSPENSION,
  outcomeAmount, decidedBy, decidedAt, notes }
ModerationAction { id, targetType, targetId, action: HIDE | REMOVE | RESTORE | SUSPEND_USER | WARN, reason, actorId }
```

**Business rules**
- Automatic listing pause after 3 distinct-user reports of `SCAM`/`FAKE_LISTING` pending review.
- Disputes freeze only the disputed amount of related transfers and deposits until resolved.
- Respondent gets 72 h to respond; then admin decides; outcomes execute refunds/deposit movements via M10/M13 automatically.
- `DISCRIMINATION` reports are escalated to a compliance queue with priority SLA 24 h.
- User appeals: one appeal per moderation action, within 14 days, decided by a different moderator.
- A reporter may have one open report per target. Reporter identity is never shown to the target.
- Windows to open a dispute: stays, from check-in to 48 h after checkout; deposits, until `respondBy`; work orders, 14 days after completion.

**State machine**
```
Report:  PENDING ─► UNDER_REVIEW ─► RESOLVED (action taken) | REJECTED (no violation)
Dispute: FILED ─respondent notified─► AWAITING_RESPONSE ─response or 72 h─► UNDER_REVIEW ─► RESOLVED (with outcome) | DISMISSED
         UNDER_REVIEW ─► ESCALATED (needs SUPER_ADMIN) ─► RESOLVED | DISMISSED       FILED/AWAITING_RESPONSE ─filer withdraws─► DISMISSED
```

**API**
```
POST /reports      POST /disputes      GET /disputes/{id}      POST /disputes/{id}/respond | withdraw
GET /admin/reports     POST /admin/reports/{id}/resolve     POST /admin/disputes/{id}/decide { outcome, outcomeAmount?, notes }
POST /moderation-actions/{id}/appeal
```

**Acceptance criteria**
- The third distinct user reporting a listing as `SCAM` pauses it within 1 minute; three reports from one user do not.
- With a 50.00 dispute open on a booking whose host net is 291.00, the transfer job releases 241.00 and holds 50.00.
- Deciding `PARTIAL_REFUND` of 80.00 creates exactly one refund of 80.00 and the matching ledger entry.

---

### M18 — Notifications & Communications

**Goal.** Tell the right person the right thing on the right channel, on time — and let them control it.

**Entities**
```
Notification { id, userId, category: ACCOUNT | LISTING | INQUIRY | BOOKING | APPLICATION | LEASE | PAYMENT
  | MAINTENANCE | OFFER | TRANSACTION | REVIEW | SYSTEM, type (e.g. booking.confirmed), title, body,
  data jsonb, link, readAt, archivedAt, snoozedUntil, createdAt }
NotificationPreference { userId, category, channels: { inApp, email, sms, push }, quietHours }
Template { id, organizationId?, key, channel, locale, subject, body (Jinja2 for text/SMS/push, MJML compiled to HTML for email), version }
Announcement { id, organizationId, kind: COMMON | EMERGENCY, audience: ALL_TENANTS | PROPERTY | UNIT_LIST | OWNERS | VENDORS,
  targetIds[], subject, body, channels[], attachments[], scheduledAt?, sentAt?, visibleUntil?, status: DRAFT | SCHEDULED | SENT | CANCELLED, readCount }
DeliveryLog { id, notificationId, channel, provider, status: QUEUED | SENT | DELIVERED | BOUNCED | FAILED, error }
```

**Business rules**
- Event-driven: domain events (I11) map to templates via a routing table.
- Transactional notices (payment receipts, legal notices, deposit letters) ignore opt-outs for email; marketing respects opt-outs.
- Quiet hours (`comms.quietHours`, recipient's local time) delay SMS and push until they end. `EMERGENCY` maintenance and announcements ignore them.
- SMS needs a recorded opt-in and honors `STOP`. Marketing email carries an unsubscribe link.
- `COMMON` announcements send at most one push per user per hour. (`condo` news.) Audiences resolve at send time, and *Preview recipients* shows the count first.
- **De-duplication:** `(userId, type, entityId, dedupeKey)` is unique, so a retried job never notifies twice.
- Templates resolve in this order: org + locale → org + `en` → system + locale → system + `en`. A missing merge field fails the send and logs an error; it never sends a blank.
- Inbox supports read / archive / snooze (`property-management`).
- Scheduled announcements sent by job every 15 min.
- Real-time push over WebSocket event `notification.new`.

**Key event → notification matrix (minimum)**

| Event | Recipients | Channels |
|---|---|---|
| inquiry.created | listing agent/owner | in-app, email |
| booking.requested (MANUAL) | host | in-app, email, push |
| booking.confirmed | guest, host | in-app, email |
| application.decided | applicants | email, in-app |
| lease.sent_for_signature | tenants | email |
| charge.upcoming / overdue | tenant | email, SMS |
| workorder.status_changed | reporter, vendor | in-app, push |
| offer.received | seller side | in-app, email, SMS |
| milestone.due_soon | agents, client | email, in-app |
| transaction.wire_warning | buyer | email + in-app (mandatory) |
| booking.expired / declined | guest | in-app, email |
| booking.change_requested | other party | in-app, email, push |
| stay.access_ready (48 h before) | guest | email, in-app |
| payment.succeeded / failed | payer (+ staff on failure) | email, in-app |
| deposit.settlement_sent | tenant | email, in-app |
| lease.expiring (90/60/30 d) | staff, tenant | in-app, email |
| estimate.needs_approval | owner | in-app, email, SMS |
| incident.started / resolved | affected tenants | push, email |
| report.discrimination | compliance queue | in-app, email |

**API**
```
GET /me/notifications?category=&unread=     POST /me/notifications/{id}/read | archive | snooze     POST /me/notifications/read-all
GET/PUT /me/notification-preferences        CRUD /announcements    POST /announcements/{id}/preview | schedule | cancel
CRUD /templates                             POST /templates/{id}/test
```

**Acceptance criteria**
- With quiet hours 21:00–08:00, a normal push created at 22:00 is delivered at 08:00; an emergency push is delivered immediately.
- Processing the same outbox event twice creates one notification.
- A user who disabled email for `LISTING` still gets payment receipts by email.

---

### M19 — Portals

**Goal.** Each external party has a focused self-service portal scoped strictly to their data.

| Portal | Capabilities |
|---|---|
| **Renter/Guest** | Saved listings & searches, inquiries, applications, bookings, trips, reviews, messages |
| **Tenant** | Lease docs & signing, pay rent / autopay, ledger & receipts, maintenance requests with photos, notices, renewal accept/decline, move-out notice, deposit settlement view |
| **Owner** | Portfolio dashboard, owner statements, distributions, approve work orders over threshold, documents, occupancy & vacancy, 1099/tax docs |
| **Host** | Calendar, pricing, booking approvals, payouts, iCal sync, reviews |
| **Vendor** | Assigned work orders, schedule, estimates, invoices, compliance uploads, payments |
| **Applicant** | Application progress, co-applicant invites, fee payment, document upload |
| **Buyer/Seller** | Offers, counteroffers, transaction timeline, milestones, documents, CMA (seller) |
| **Agent/Broker** | Listings, leads/inquiries pipeline, showings calendar, offers, transactions, client list, commission tracking |
| **Staff** | Full org back-office (leasing, accounting, maintenance, reports) |

**Rules**
- Portal queries always derive scope from the authenticated `ExternalIdentity`, never from request parameters. An ID that is outside the scope returns `404`.
- One user may hold several identities (tenant in org A, owner in org B). The portal shows a switcher and never mixes their data.
- **Activation:** staff send an invite; the user signs in, and the identity links only if the invited email or phone is verified on their account.
- Portal endpoints live under `/api/v1/portal/{tenant|owner|vendor|buyer|seller}/…` and return purpose-built shapes that omit internal notes, other parties' contact details, and staff-only fields.
- A tenant keeps read access to their ledger and documents for 24 months after the lease ends, but cannot create requests.
- Owners never see tenant contact details or application data unless the org turns on `portal.ownerSeesTenantNames` (names only; default off).
- Vendor job links also work through a signed link that expires after 14 days, for vendors without an account.

**Acceptance criteria**
- An automated test calls every portal endpoint with an ID from another tenant, owner, or vendor and gets `404`.
- `internalNotes` never appears in any portal response (schema test).

---

### M20 — Reporting & Analytics

**Goal.** Operational and financial insight, exportable.

**Standard reports**

| Group | Reports |
|---|---|
| Leasing | Leasing funnel (views → inquiries → showings → applications → leases), vacancy, days-on-market, lease expirations |
| Rent | Rent roll, delinquency/aging (0–30, 31–60, 61–90, 90+), collections rate |
| Accounting | Income statement (cash/accrual), balance sheet, cash flow, general ledger, trial balance, deposit register, owner statement |
| Short-term | Occupancy %, ADR (average daily rate), RevPAR, booking lead time, cancellation rate |
| Maintenance | Work orders by status/category, SLA compliance, vendor spend, avg resolution time |
| Sales | Listings by status, list-to-sale ratio, average DOM, pipeline value, commission forecast |
| Marketplace | Search-to-inquiry conversion, top areas, price trends |

**Business rules**
- Large exports run async: `ExportTask { status: PROCESSING | COMPLETED | ERROR | CANCELLED, progress, fileUrl, filters, locale, timezone }` (`condo` pattern).
- Formats: CSV, XLSX, PDF. All amounts in org currency; locale-aware formatting.
- Financial reports read journal lines only.
- **Export state machine:** `PROCESSING → COMPLETED | ERROR | CANCELLED`; terminal states never change. Files expire after 7 days. Reports under 5,000 rows run synchronously.

**Metric definitions**

| Metric | Formula |
|---|---|
| Occupancy % (long-term) | occupied unit-days ÷ available unit-days in the period (excludes `DOWN` and `OFF_MARKET` days) |
| Occupancy % (short-term) | booked nights ÷ (calendar nights − `OWNER_BLOCK`, `MAINTENANCE`, and `LEASE` nights) |
| ADR | Σ `NIGHTLY` lines after discount ÷ booked nights |
| RevPAR | Σ `NIGHTLY` lines after discount ÷ available nights |
| Collections rate | paid by `dueDate + gracePeriodDays` ÷ charges due in the period |
| Aging bucket | days since `dueDate` of each open charge |
| Days on market | first `PUBLISHED` → `RENTED` or `UNDER_CONTRACT`, excluding paused days |
| List-to-sale ratio | final price ÷ original list price (also shown against the last list price) |
| **Estimated vs. actual** | the deal's chosen snapshot (M25) vs. ledger, by month: rent, vacancy, each expense group, NOI, debt service, cash flow |

**Estimated vs. actual mapping.** The estimate is the snapshot linked at *Convert to property*. Monthly estimate = annual value ÷ 12, with growth from the projection inputs after year 1. Expense groups map to account subtypes (taxes, insurance, HOA, management, repairs, utilities, other) in a table that the org can edit. Debt service is entered by the owner or posted as loan payments; if it is missing, cash flow shows `Unknown`, not zero.

**API:** `GET /reports` (catalog), `POST /reports/{key}/run { filters, format }`, `GET /export-tasks/{id}`, `POST /export-tasks/{id}/cancel`, CRUD `/report-schedules` (email a report weekly or monthly).

**Acceptance criteria**
- The rent roll total equals the sum of active leases' recurring `RENT` charges for the month.
- A 10-night month with 4 booked nights at 100.00 and 2 owner-blocked nights → occupancy 50 %, ADR 100.00, RevPAR 50.00.

---

### M21 — Admin Back-Office

**Goal.** Give platform staff one audited place to moderate, support, and configure the platform.

- User management: search, view, verify KYC, suspend (`disabledUntil`), delete (GDPR), impersonate (audited, read-only).
- Listing moderation queue (approve/reject with reason), category & amenity management.
- Review and report queues; dispute console with outcome execution.
- Fee schedule, cancellation policy templates, jurisdiction rules (deposit deadlines, late-fee caps, notice periods).
- Feature flags per org.
- Platform metrics dashboard (GMV, take rate, active listings, MAU).
- Audit log explorer.
- Jurisdiction rule editor: every change needs a `source` and a second admin's approval.
- Impersonation: requires a reason, lasts at most 30 minutes, is read-only, and notifies the user afterward.

**API:** everything under `/api/v1/admin/*` requires a platform role and is audited.

**Acceptance criteria**
- An org admin without a platform role gets `403` on every `/admin/*` route.
- Any write attempted while impersonating returns `403 IMPERSONATION_READ_ONLY`.
- Deleting a user anonymizes personal data but leaves ledger entries and audit rows intact.

---

### M22 — Integrations, Public API, Webhooks & Extensions

**Goal.** Let partners and power users extend the platform.

- **Org API keys** with scopes (`listings:read`, `bookings:write`…) and rate limits (`Louez` dashboard API keys).
- **Outbound webhooks**: subscription per org; retries with exponential backoff (max 24 h, then disabled after 3 days of failures with an alert); delivery log with manual replay. Header `X-Signature: t=<unix>,v1=<HMAC-SHA256(secret, t + "." + body)>`; receivers reject timestamps older than 5 minutes. Body: `{ id, type, organizationId, occurredAt, data }`.
- **Adapters** (interfaces in `packages/integrations`): `PaymentProvider`, `ScreeningProvider`, `ESignProvider`, `EmailProvider`, `SmsProvider`, `MapsProvider` (geocoding, autocomplete), `StorageProvider`, `AIProvider`, `ICalSync`, `AccountingExport` (QuickBooks/Xero), `MarketDataProvider` (M25), `SmartLockProvider`, `BankFeedProvider`, `CalendarProvider` (push showings, bookings, and work orders to Google/Outlook).
- Each adapter has a `Fake…` implementation for tests and local development. Business code never imports a vendor SDK.
- **Listing syndication** feed (XML/JSON) for external portals.
- **Mini-app / plugin framework** (later phase; `condo` mini-apps): sandboxed iframe apps with declared permissions, per-org install, B2B (staff) and B2C (tenant) surfaces.

**Entities**
```
ApiKey { id, organizationId, name, prefix, keyHash, scopes[], lastUsedAt?, expiresAt?, revokedAt?, createdBy }   // full key shown once
WebhookEndpoint { id, organizationId, url (https only), secret, eventTypes[], status: ACTIVE | DISABLED }
WebhookDelivery { id, endpointId, eventId, attempt, responseStatus?, nextRetryAt?, deliveredAt? }
IntegrationConnection { id, organizationId, provider, kind: OAUTH | API_KEY, status: ACTIVE | NEEDS_RECONNECT | ERROR | DISABLED, credentialsRef (vault), lastSyncAt? }
```

**Acceptance criteria**
- A key with only `listings:read` gets `403` on any write.
- A webhook URL that resolves to a private or loopback IP is rejected (SSRF guard).
- A test receiver can verify the signature with the documented algorithm.

---

### M23 — AI-Assisted Features

**Goal.** Save people typing and sorting work, without letting AI make decisions about people or money.

All AI features are **optional**, behind feature flags, with deterministic fallbacks, and never make final decisions on applicants or pricing without human confirmation.

| Feature | Behavior | Fallback |
|---|---|---|
| Listing description writer | Generate title/description from unit facts + photos; fair-housing linter applied to output | Template text |
| Photo tagging | Detect rooms/amenities to suggest tags and cover image | Manual |
| Work-order triage | Suggest category, priority, likely trade from text/photo | Keyword rules (`property-management`) |
| Pricing suggestions | Suggest nightly/monthly price from comps & seasonality | CMA averages |
| Translation | Translate listing and messages to viewer locale (`borrowhood`) | Show original |
| Smart search | Natural-language query → structured filters | Keyword search |
| Inbox assistant | Draft replies for inquiries/tenant messages | None |
| Anomaly detection | Flag suspicious listings (price far below market, reused photos) | Report-based moderation |

**Hard rule:** AI is never used to score or rank applicants or to filter listings by protected characteristics.

**Contract for every AI feature**
- Input and output have JSON schemas. Output that fails validation is discarded and the fallback is used.
- The response says whether it came from AI: `{ result, source: AI | FALLBACK, model?, reason? }`. The UI labels AI output and requires a person to accept it.
- Calls time out after 10 s. Prompts never include SSNs, bank data, screening reports, or protected-class data.
- Log model, token counts, latency, and accepted/edited/rejected; do not log raw PII. Per-org monthly budget with a hard stop.
- Work-order triage returns `{ category, priority, title (≤ 70 chars), reason }` using the M14 enums. Words that suggest gas, fire, flooding, sparks, or no heat always set `EMERGENCY` in the deterministic layer, whatever the model says.

**API:** `POST /ai/listing-description`, `POST /ai/photo-tags`, `POST /ai/work-order-triage`, `POST /ai/price-suggestion`, `POST /ai/translate`, `POST /ai/search-filters`, `POST /ai/draft-reply`.

**Acceptance criteria**
- With the AI provider disabled, every feature in the table still completes through its fallback.
- "I smell gas" is `EMERGENCY` even when the mocked model returns `LOW`.
- A generated description that contains "perfect for young professionals, no kids" is rejected by the linter and never shown as ready to publish.

---

### M24 — Documents & E-Signature

**Goal.** Store, generate, and sign every document safely, with proof that it has not changed.

**Entities**
```
Document { id, organizationId, contextType, contextId, type: LEASE | ADDENDUM | APPLICATION | ID | PAYSTUB | INSPECTION
  | DEPOSIT_LETTER | RECEIPT | INVOICE | OFFER | DISCLOSURE | CMA | DEAL_REPORT | NOTICE | OTHER,
  storageKey, mimeType, sizeBytes, checksum, scanStatus: PENDING | CLEAN | INFECTED, visibility: PRIVATE | PARTIES | PUBLIC, uploadedBy, createdAt }
DocumentTemplate { id, organizationId?, type, jurisdiction, locale, body (with merge fields), version }
SignatureRequest { id, documentId, provider, status: DRAFT | SENT | PARTIALLY_SIGNED | COMPLETED | DECLINED | EXPIRED | VOIDED,
  signers: [{ userId?, email, role, order, signedAt, ip }], expiresAt, auditTrailUrl }
```

**Rules**
- Generated docs (leases, receipts, invoices, inspection reports, owner statements, deposit letters) are rendered from versioned templates to PDF and stored immutably with checksum.
- Signing order enforced; completed PDFs include an audit certificate.
- Required disclosures by context (e.g. lead-based paint for pre-1978 US housing, seller disclosure, agency disclosure) are enforced before an offer or lease can be sent.
- Virus scan and MIME validation on upload; max 25 MB per file (images 15 MB, video 200 MB for listing media only).
- Upload flow: `POST /documents/upload-url` returns a presigned URL → the client uploads → `POST /documents/{id}/complete` triggers the scan. Files are unusable until `scanStatus = CLEAN`. Downloads use signed URLs valid for 10 minutes.
- **Signing:** default provider is an adapter around an external e-sign service. Changing the document after sending voids the request. All signers must sign the same document checksum.
- PDF rendering uses headless Chromium on an HTML template. The renderer is delivered with P-D2, because deal reports need it first.
- **State machine:** `SignatureRequest: DRAFT → SENT → PARTIALLY_SIGNED → COMPLETED`; `SENT/PARTIALLY_SIGNED → DECLINED | EXPIRED | VOIDED`.

**API**
```
POST /documents/upload-url      POST /documents/{id}/complete      GET /documents/{id}/download      GET /documents?contextType=&contextId=
CRUD /document-templates        POST /documents/generate { templateId, contextType, contextId }
POST /signature-requests        POST /signature-requests/{id}/void | remind       GET/POST /sign/{token}
```

**Acceptance criteria**
- The second signer cannot open the signing page before the first has signed when an order is set.
- A lease for a 1965 US property cannot be sent without the lead-paint disclosure (`REQUIRED_DISCLOSURE_MISSING`).
- Re-downloading a completed document yields the stored checksum.

---

### M25 — Deal Evaluation & Investment Analysis

**Goal.** Help a property buyer or investor decide whether a deal is worth pursuing in **under 60 seconds (Quick mode)**, or rigorously in **under 15 minutes (Full mode)**. The output is a clear verdict backed by cash flow, returns, and risk. The deal then flows straight into offer (M15), purchase, and operations, and the original estimate is tracked against actuals for the life of the asset.

**Status: partly built (standalone).** The core exists at `Personal/rental-application` (see M25.1 Table A). Existing code is moved into the platform, not rewritten. Missing analyses (Table B) are added as new services in the same engine:
- the `rental_platform` engine moves into `packages/rental_platform`;
- the FastAPI routers move into `apps/api`;
- the Vue views move into `apps/web` under `/app/deals/**`.

See [ux-routes-flows-spec.md §5](./ux-routes-flows-spec.md) for routes, screens, and "what shows when".

#### M25.1 Capability inventory and integration work

**Baseline (verified against the code on 2026-12-24; that repo is under active development, so re-check before starting P-D).** These sources in `Personal/rental-application` were scanned:
- `rental_platform/services/*_service.py`
- `backend/app/{routers,services,models}`
- `frontend/src/views`

Table A lists what exists and only needs integration. Table B lists analyses that are planned but have **no code yet**. For those, M25 builds new calculation services inside the same engine package, using the same conventions: pure functions, `ENGINE_VERSION`, and golden fixtures.

**Table A: built in the evaluator (integrate, do not rewrite)**

| Capability | Evidence | Integration work |
|---|---|---|
| Long-term rental (LTR) underwriting: NOI, cash flow, CoC, cap rate, DSCR, GRM, break-even, 1%/50% rules | `underwriting_service.py`, `verdict_service.py` | Re-home; cents adapter |
| BRRRR: rehab, ARV (entered manually), refinance cash-out, equity capture, cash left in deal | `brrrr_service.py`, `rehab_service.py`, `refinance_service.py` | Strategy preset in the picker |
| Basic financing: cash/financed, loan types (DSCR, Conventional, FHA, creative), down payment, rate, term, monthly P&I | `financing_service.py` (`calculate_loan_details`, `calculate_monthly_payment`) | Re-home |
| Projections: proforma, multi-year, DCF (IRR, NPV, equity multiple), tax/depreciation | `proforma_service.py`, `dcf_service.py`, `tax_service.py` | `/projections` route; MCP `deals_run_projection` |
| Value-add (rent bumps, RUBS, unit adds) | `value_add_service.py` | — |
| Profit First allocation | `profit_first_service.py` (cents) | — |
| Market inputs: market phase, state landlord-risk labels | `market_service.py` | Optional provider adapters behind M22 |
| RentCast lookup **preview**: API key, consent, connection test, property facts, rent estimate, value estimate. Local mode only; saves nothing | `backend/app/routers/v1/providers.py`, `services/providers/rentcast.py`, `SettingsView` (added 2026-12-24) | Becomes the first `MarketDataProvider`. Keep the consent step. P-D3 adds hosted-mode keys, *Use as suggestion*, caching, and comps |
| Decision loop: Pursue / Pass / Investigate; readiness; **outdated** flag | `backend/app/services/decision_service.py` | Link decision → M15 offer / M02 property |
| Snapshots, history, activity log, compare 2–6 deals | `analysis_history.py`, `comparison_service.py`; `HistoryView`, `SnapshotView`, `ActivityView`, `CompareView` | — |
| CRM and property CSV import | `crm_import_service.py`, `property_csv_import_service.py` | Generalize to the M22 import framework |
| Asset types including 2-Unit, 4-Unit, and Commercial Multifamily | `constants/real_estate.py` (labels only) | See Table B: unit-mix math |

**Table B: not in the evaluator yet (build in the engine, then integrate)**

| Capability | Found today | Build | Phase |
|---|---|---|---|
| Scenarios side by side (base + up to 5) + PMI, points, interest-only, seller finance, hard money, HELOC/second loan | Single loan only; no PMI/points/IO/seller/HELOC code | `financing_scenarios_service.py`; extend the loan model | P-D2 |
| Sensitivity: one-way tornado + two-way grid | None | `sensitivity_service.py`: re-runs the existing engine with flexed inputs and holds no calculation logic of its own | P-D2 |
| Multifamily / commercial: unit mix, per-unit rents and vacancy, per-door metrics, expense ratio | Asset-type label only | `multifamily_service.py`; unit-mix input model | P-D2 |
| Short-term rental (STR): ADR, monthly occupancy, cleaning, turnovers, platform fees, furnishing capex, RevPAR | None | `str_service.py` | P-D2 |
| Fix & flip: purchase + rehab + holding + selling costs; profit; ROI; annualized ROI; 70%-rule MAO | None (rehab costs reusable from `rehab_service.py`) | `flip_service.py` | P-D2 |
| Comps & ARV: sales/rent comps, adjustments, $/sqft, ARV range | ARV is a manual input. The RentCast preview returns a value estimate but no stored comps or ARV range | `comps_service.py` (manual comps first), then the `MarketDataProvider` adapter (M22) | P-D2 (manual), P-D3 (provider) |
| Wholesale: MAO, assignment fee, end-buyer spread | None | `wholesale_service.py` (reuses flip MAO) | P-D3 |
| PDF / shareable report | `reports` table exists (`models/db/report.py`) but has no router or service; `router.py` says "reports routers will be added in Phases 2 and 3" | Report builder → PDF via M24 renderer; `/share/:token` (org-scoped, expiring, revocable, audit-logged) | P-D2 |

> **Build rules for Table B.** Each new service must:
> - live in the same engine package and take a typed input dataclass, returning a result with `missing_inputs`;
> - never zero-fill unknowns;
> - bump `ENGINE_VERSION`;
> - ship golden fixtures checked against a hand-verified spreadsheet.
>
> Existing Table A outputs must stay byte-identical, and golden parity with the standalone app is required for every Table A capability.

**Table C: platform integration.** These items are new to the *platform* and are not evaluator analyses.

| Item | Today | Work |
|---|---|---|
| Multi-user / org ownership, auth | Single-user JWT/password auth (`backend/app/auth`) plus local-mode header `X-Rental-Local-Credential` | Adopt M01 orgs and roles; keep **local mode** |
| Listing → "Analyze this deal" | Not applicable (standalone app has no listings) | Prefill from M03 listing |
| Deal → offer / property hand-off | Not applicable | M15 offer prefill; M02 *Convert to property*; estimated vs. actual in M20 |
| MCP access | None | M26 tools wrap the same engine (identical numbers) |

#### M25.2 User stories
- As an investor, I paste an address or listing URL and get a Quick verdict: cash flow per month, CoC, cap rate, DSCR, and pass/fail against my criteria.
- As an investor, I choose a strategy and see only the inputs and KPIs relevant to it. *(LTR and BRRRR in P-D; STR, Flip, and Multifamily in P-D2; Wholesale in P-D3.)*
- As an investor, I compare up to 6 scenarios (the base case plus 5 variations of financing or strategy) and see which maximizes CoC or minimizes cash invested. *(P-D2)*
- As an investor, I see a sensitivity tornado showing which assumptions (rent, vacancy, rate, rehab, ARV) most move my returns. *(P-D2)*
- As an investor, I pull comps, adjust them, and set an ARV range. *(manual in P-D2, provider in P-D3)*
- As an investor, I record a decision (Pursue / Pass / Investigate) with notes. If I later change inputs, the decision is flagged as outdated.
- As an investor, I compare 2–6 deals side by side *(P-D)* and export a lender- or partner-ready PDF, or share a read-only link *(P-D2)*.
- As a buyer browsing listings, I click **Analyze this deal** on a for-sale listing, and the evaluator opens prefilled.
- After I buy, the property's portfolio page shows **estimated (from the deal) vs. actual (from the ledger)** NOI and cash flow.
- From Claude, ChatGPT, or another AI tool, I ask "analyze 123 Main St as a BRRRR" and get the same numbers as the web app (M26).

#### M25.3 Entities

Existing tables are kept and extended. New fields are marked `+`.

```
DealEvaluation {                                  // table `deals`; API resource `/evaluations`
  id, organizationId+, ownerUserId, propertyId? (M02)+, listingId? (M03)+, name, address,
  status: analysis | under_contract | closed | rejected,       // pipeline status (existing enum)
  archived: bool, tags[]+,
  strategy+: LTR | STR | BRRRR | FLIP | MULTIFAMILY | WHOLESALE,       // default LTR for existing rows
  mode+: QUICK | FULL,
  currentStep: property | income | expenses | financing | value_add | strategy+ | analysis | decision,
  dealData jsonb (inputs), revision int (optimistic lock)
}
EvaluationSnapshot { id, evaluationId, scenarioId?+, revision, origin: save | decision, payload jsonb (inputs, results, engineVersion), createdAt }
EvaluationDecision { id, evaluationId, decisionType: pursue | pass | investigate_further, notes (≤ 2000), revision, snapshotId,
  scenarioId?+, scenarioRevision?+, acknowledgedWarnings[],
  outdated (derived: evaluation revision or scenario revision ≠ the stored one), source+: WEB | MCP, createdAt }
InvestmentCriteria+ { id, organizationId, userId?, strategy?, monthlyCashFlowTarget (default 300.00), dscrTarget (default 1.20),
  minCocPct?, minCapRatePct?, maxCashInvested?, minFlipProfit?, minFlipRoiPct? }     // user row overrides org row
EvaluationScenario+ { id, evaluationId, label, strategy? (null = the base strategy), overrides jsonb (deep-merged over the base inputs), revision int, isPrimary, latestSnapshotId? }
SensitivityRun+ { id, evaluationId, scenarioId?, kind: ONE_WAY | TWO_WAY, drivers jsonb [{ key, lowPct, highPct, steps }], metric, result jsonb }
Comp+ { id, evaluationId, source: MANUAL | PROVIDER | LISTING, providerName?, asOf?, kind: SOLD | ACTIVE | PENDING | RENTAL,
  address, geo?, distanceMeters?, beds, baths, sqft, yearBuilt?, price, soldAt?, dom?, condition?,
  adjustments jsonb [{ reason, amount }], adjustedPrice (derived), included bool }
ArvEstimate+ { id, evaluationId, low, mid, high, confidence: LOW | MEDIUM | HIGH, compIds[], acceptedAt? }
DealReport+ { id, evaluationId, snapshotId, sections[], includeNotes bool, documentId? (M24), status: PROCESSING | COMPLETED | ERROR }
DealShareLink+ { id, reportId, tokenHash, passwordHash?, expiresAt?, viewCount, revokedAt? }
CompareSet+ { id, ownerUserId, name, evaluationIds[2..6] }
ActivityEvent { id, evaluationId, eventType, oldStatus?, newStatus?, sourceRecordId?, actorId+, createdAt }     // existing table
```

`+` marks what is new. Everything else exists today; keep its name and behavior.

**Strategy-specific input blocks** (inside `inputs`):
```
LTR:   (existing schema) property{address, asset_type, state, sq_ft, year_built, market_phase, unit_count}, purchase_price, rent_ready_repairs,
       income{monthly_rent, monthly_other_income, vacancy_pct}, expenses{mode: itemized | monthly_total | annual_total, …},
       financing{purchase_mode: cash | financed, ltv_pct | down_payment, interest_rate_pct, term_years, closing_costs_pct}, criteria{…}
MULTI: unitMix[{ type, count, marketRent, currentRent, vacancyPct }], rubs, laundry, parking
STR:   adr, occupancyByMonth[12], platformFeePct, cleaningFee, cleaningCostPerTurn, avgStayNights,
       furnishingCapex, suppliesPerNight, strTaxPct, mgmtPct, utilitiesMonthly, permitFees
BRRRR: LTR + (existing) value_add{rehab_level, rehab_rate_per_sqft, contingency_pct, arv, refinance_ltv_pct},
       refinance{refinance_interest_rate_pct, stabilization_months, closing_costs}   + (new, P-D2) holdingCostsMonthly, seasoningMonths
FLIP:  purchase, rehabBudget, holdMonths, holdingCostsMonthly, arv, sellingCostsPct, financing(hard money)
WHOLESALE: arv, repairEstimate, investorTargetPct (default 70), assignmentFee, marketingCost
```

#### M25.4 Business rules
- **One engine.** All metrics come from `packages/rental_platform`. Web, PDF, share link, and MCP results for the same inputs plus `engineVersion` must be identical.
- **Unknown ≠ zero.** An unknown input, and any KPI that depends on it, renders as `Unknown` (never `0`) and lists what is missing. An explicit `0` is a real value and raises a warning (below).
- **Required inputs by strategy** (Full mode). This table drives `missing_fields`, KPIs, and Pursue/Pass readiness in the API, UI, and MCP:

  | Strategy | Required |
  |---|---|
  | `LTR` (existing engine) | address, state, sq ft\*, year built\*, market phase\*, purchase price, rent-ready repairs · monthly rent, vacancy % · expenses (one total, or all seven lines: taxes, insurance, HOA, management, maintenance reserve, owner-paid utilities, other) · purchase mode, closing costs; if financed: loan amount (from LTV or down payment), rate, term |
  | `BRRRR` | LTR + rehab level or rate, contingency %, ARV, refinance LTV, refinance rate, refinance closing costs |
  | `MULTIFAMILY` | LTR, with the unit mix (count, rent, and vacancy per type) replacing monthly rent and vacancy |
  | `STR` | LTR property and financing fields + ADR, occupancy (flat or 12 months), average stay nights, cleaning cost per turn, platform fee %, furnishing cost, operating expenses. No monthly rent or vacancy |
  | `FLIP` | address, state, purchase price, rehab budget, ARV, hold months, monthly holding costs, selling cost %, purchase mode, closing costs, financing fields if financed. No rent, vacancy, or operating expenses |
  | `WHOLESALE` | address, ARV, repair estimate, contract price, investor target %, assignment fee |

  \* must be confirmed by the user, not defaulted.
- **Quick mode uses a smaller set**, because it does not save a full evaluation. The request states `mode: QUICK | FULL` and `use_suggestions: bool` explicitly; the server never infers either from which fields are present. The web Quick screen sends `QUICK` + `true`.
  - Required from the user (LTR, BRRRR, Multifamily): purchase price, monthly rent (or unit mix), expenses total, and cash or financed (with down payment). BRRRR adds rehab, ARV, and refinance LTV. For STR, Flip, and Wholesale: the inputs in the UX §5.3 table.
  - Filled only when `use_suggestions = true`: vacancy (market-phase default, 5 % if the phase is unknown), closing costs 3 %, rate 7.5 %, term 30 years, rent-ready repairs 0.00.
  - Each pre-filled value is returned in `assumptions[]` with `source: suggestion` and tagged *Suggested* in the UI. The result carries `scope: QUICK`.
  - Address, state, sq ft, year built, and market phase are optional in Quick mode. When it is saved to a full evaluation, pre-filled values become unconfirmed suggestions again, so the full checklist still applies before Pursue or Pass.
  - With suggestions on, the response is `incomplete` only if a user-required input is missing. With them off, every unfilled value above is listed in `missing_fields` too.
  - Refinance rate defaults to the purchase rate, and refinance closing costs to 3 % of the new loan, as further suggestions.
- **Formulas** (canonical; the engine is the source of truth):
  - `EGI = GPR − vacancy − credit loss + other income`
  - `NOI = EGI − OpEx`. The itemized *maintenance reserve* is part of OpEx today.
  - `Cash flow = (NOI − annual debt service) ÷ 12`. A separate CapEx reserve is a P-D2 optional input. It is subtracted **below** NOI, and when it is absent the results are unchanged.
  - `Total cash invested = down payment + closing costs + rent-ready repairs` (plus rehab when value-add is used)
  - `CoC = annual cash flow ÷ total cash invested`
  - `Cap rate = NOI ÷ purchase price`
  - `DSCR = NOI ÷ annual debt service`; *not applicable* for cash purchases (never `0` or `∞`), and then only the cash-flow target is tested
  - `GRM = price ÷ gross annual rent`
  - **STR:** `Revenue = Σ(ADR × nights booked) + cleaning fees`; then subtract platform fees, turn costs, supplies, utilities, mgmt, and STR taxes.
  - **Flip:** `Profit = ARV − purchase − rehab − holding − financing − selling costs`; `ROI = profit ÷ cash invested`; annualized by hold months.
  - **MAO (70% rule)** `= ARV × investorTargetPct − repairs` (− assignment fee for wholesale).
  - **BRRRR:** the engine's `refinance_service` outputs are canonical: `new_loan_amount`, `cash_pulled_out`, `capital_remaining` (= "cash left in deal"). When `capital_remaining ≤ 0`, CoC is returned as `null` with state `infinite` and shown as "∞ (all cash recovered)".
  - **Projection defaults** (existing): hold 5 years (1–10), rent growth 3 %, expense growth 2 %, discount rate 5 %, exit cap 5 %. A 30-year horizon is a P-D2 extension.
- **Verdict.** The engine returns `pass | investigate | fail` plus `missing_fields`. API, UI, and MCP expose one `verdict.state`:

  | `verdict.state` | When (checked in this order) | Engine status | UI label |
  |---|---|---|---|
  | `incomplete` | any required input is missing | `investigate` + `missing_fields` | Incomplete — n inputs missing |
  | `misses_criteria` | monthly cash flow < 0 | `fail` | Misses your criteria |
  | `meets_criteria` | cash flow ≥ target **and** (DSCR ≥ target **or** cash purchase) | `pass` | Meets your criteria |
  | `near` | everything else | `investigate` | Near — below n targets |

  Each criterion also returns `pass | fail | cannot_evaluate`. Optional criteria (CoC, cap rate, max cash, …) that fail downgrade `meets_criteria` to `near`; they never cause `misses_criteria`. For Flip and Wholesale, the test is `minFlipProfit` / assignment fee > 0 instead of cash flow, and a negative profit is `misses_criteria`.
- **Warnings** (existing): `RENT_ZERO`, `VACANCY_ZERO`, `REPAIRS_ZERO`, `REQUIRED_EXPENSE_ZERO`, `OPTIONAL_EXPENSES_ZERO`. They do not block analysis.
- **Decision rules** (existing):
  - `pursue` and `pass` require no missing inputs (`422 INCOMPLETE_DECISION`) and every current warning acknowledged (`422 WARNINGS_NOT_ACKNOWLEDGED`).
  - `investigate_further` is always allowed; missing fields and warnings are stored with it.
  - A decision stores its snapshot, `revision`, and (if based on a scenario) `scenarioId` + `scenarioRevision`. It is `outdated` as soon as either revision differs.
  - Criteria live **inside** the evaluation's inputs. `InvestmentCriteria` is only copied in at creation, so changing the saved defaults later does not touch existing evaluations; *Apply my new criteria* updates the inputs and bumps the revision. Only a real input change bumps the revision; changing steps does not.
  - Archived evaluations are read-only (`409`).
- **Scenarios.** The base case is the evaluation itself and cannot be deleted. A scenario stores only its `overrides` and is computed by merging them over the base, so a change to the base flows into every scenario. A scenario may set its own `strategy`; it is then checked against that strategy's required inputs and run by that strategy's service. Limit: 5 scenarios. A decision records the scenario it was based on.
- **Sensitivity.** Default one-way drivers: rent, vacancy, rate, price, OpEx, ARV, each ± 10 % **relative** (vacancy and rate move by relative percent too: 7.5 % → 6.75 % / 8.25 %). Default metric: monthly cash flow. The two-way grid is 5 × 5. Every cell is a full engine run.
- **Snapshots** are immutable (I9). They are created when the user saves an analysis or records a decision, not on every keystroke or preview. Repeating a save with the same `operation_id` returns the same snapshot.
- **Engine versioning.** `engineVersion` (e.g. `2026.12.7`) is stored on every snapshot. A newer engine never silently rewrites old snapshots; the user sees "recalculate with latest engine."
- **Comps.**
  - Default radius is 0.5 mi for urban, 1 mi for suburban, and 3 mi for rural, using sold comps from ≤ 6 months.
  - Adjustments are per feature, using a configurable $ per sqft/bed/bath/garage table.
  - `adjustedPrice = price + Σ adjustments`. An adjustment is positive when the *subject* is better than the comp.
  - ARV `mid` = median of included comps' `adjustedPrice`. `low` / `high` = 25th / 75th percentile (min / max when there are fewer than 4 comps). It needs at least 1 comp.
  - Confidence is `HIGH` with ≥ 5 comps and coefficient of variation < 10 %, `MEDIUM` with ≥ 3 comps, otherwise `LOW`.
  - ARV is a suggestion. It changes the analysis only after the user accepts it (sets `acceptedAt` and writes `value_add.arv`).
- **Share links.**
  - Random 128-bit token (stored hashed), optional password, expiry of 7, 30 (default), or 90 days, or never.
  - Revocable.
  - Show the snapshot only, never live data.
  - Strip owner PII and notes unless "include notes" is checked.
- **Disclaimer** on every result, report, and MCP output: "Estimates for informational purposes only. Not financial, tax, or legal advice."
- **Fair housing.** Comps, market data, and AI commentary must never reference protected-class demographics. No "neighborhood quality" scoring is derived from demographics.
- **Local mode.** A single-user install (SQLite, local credential) stays supported. "Sync to cloud" uploads evaluations into an org (explicit, one-way merge with conflict prompt).
- **Hand-offs.**
  - `pursue` offers **Create offer** (M15, from P5; hidden before that), **Save property** (M02), and **Track in pipeline**.
  - After closing (M15), the evaluation links to the property, and M20 shows estimated-vs-actual.

#### M25.5 API

The canonical resource is the existing **`/api/v1/evaluations`**. The older `/api/v1/deals` router stays for compatibility and gets no new endpoints.

```
# Existing — keep request and response shapes
POST   /evaluations                              { name, address }
GET    /evaluations?…                            GET /evaluations/{id}
PUT    /evaluations/{id}                         { expected_revision, current_step?, inputs (partial) }    # autosave
POST   /evaluations/{id}/archive | unarchive | duplicate
PATCH  /evaluations/{id}/status                  { status, operation_id }
POST   /evaluations/{id}/analyses                { expected_revision, operation_id }  → snapshot
GET    /evaluations/{id}/analyses/{snapshotId}   GET /evaluations/{id}/decision-readiness
POST   /evaluations/{id}/decisions               { decision_type, expected_revision, operation_id, notes?, acknowledged_warnings[], scenario_id? (P-D2) }
GET    /evaluations/{id}/decisions/{decisionId}  GET /evaluations/{id}/history     GET /evaluations/{id}/activity
GET    /evaluations/compare?ids=&metric=         POST /imports/crm-deals           POST /imports/property-csv
GET    /providers/rentcast      PUT|DELETE …/key      PUT …/consent      POST …/test      POST …/lookup { address }     # local mode only

# New in P-D
POST   /evaluations                              + strategy, mode, listing_id?, property_id?   (optional fields on the existing route)
POST   /evaluations/quick-analyze                # stateless; nothing saved; used by Quick mode, listing cards, public calculator, MCP
GET    /evaluations/capabilities                 → { engine_version, strategies[], features[] }   # drives "Coming soon" and the MCP enum
GET/PUT /me/investment-criteria

# New in P-D2
GET/POST /evaluations/{id}/scenarios             PATCH/DELETE /evaluations/{id}/scenarios/{scenarioId}
POST   /evaluations/{id}/sensitivity             { kind, drivers[], metric, scenario_id? }
GET/POST /evaluations/{id}/comps                 PATCH/DELETE /evaluations/{id}/comps/{compId}
POST   /evaluations/{id}/arv                     → ArvEstimate        POST /evaluations/{id}/arv/accept
POST   /evaluations/{id}/reports                 { snapshot_id, sections[], include_notes } → job
POST   /reports/{reportId}/share-links           { expires_in_days?, password? }     DELETE /share-links/{id}
GET    /public/deal-reports/{token}              # read-only, 30 req/min per IP; POST …/unlock { password }

# New in P-D3 / P5
POST   /evaluations/{id}/comps/search            { radius_meters, months, kinds[] }   # MarketDataProvider
POST   /evaluations/{id}/handoff/offer           # creates an M15 Offer draft
POST   /evaluations/{id}/handoff/property        # converts to an M02 property and links it (available from P-D)
```

#### M25.6 Jobs & events
- `deal.analyzed`, `deal.decided`, `deal.decision_outdated`, `deal.report_ready`, `deal.shared`.
- Report render job (PDF via M24 templates) and a comps-fetch job (provider calls with cache, 24 h TTL).
- *(P-D3)* A nightly job refreshes provider data for non-archived deals decided `pursue` or `investigate_further`. It never edits inputs; it notifies the user when the new data would change the verdict and offers *Apply*.

#### M25.7 Acceptance criteria
- Golden-file tests: the existing engine test fixtures produce identical results after re-homing (zero diff).
- With default targets, a complete financed deal with cash flow $320/mo and DSCR 1.15 returns `near` with DSCR marked `fail`. With cash flow −$50 it returns `misses_criteria`. A complete **cash** purchase with cash flow $400 returns `meets_criteria` and DSCR *not applicable*.
- Quick mode with only price, rent, expenses total, and 25 % down returns a verdict other than `incomplete`, with 5 entries in `assumptions[]`.
- `pursue` with rent-ready repairs of 0 and no acknowledgment returns `422 WARNINGS_NOT_ACKNOWLEDGED`.
- Leaving property taxes unknown shows NOI as `Unknown`, never as a number computed with taxes = 0.
- Changing rent after a `pursue` decision marks the decision outdated within the same response.
- *(P-D2)* STR: 12-month occupancy array × ADR reproduces a hand-calculated revenue to the cent.
- *(P-D2)* Flip: the MAO for ARV $300,000, repairs $40,000, and 70% target is $170,000.
- *(P-D2)* Sensitivity: flexing rent ±10 % produces the same metrics as running the engine directly with those rents (no separate math).
- *(P-D2)* A strategy that has not shipped is rejected by the API and MCP (`422 strategy_not_available`) and shown as *Coming soon* in the UI.
- *(P-D2)* A shared link after revocation returns `410 Gone`. An expired link returns `410`. A link never exposes notes unless they were included.
- `POST /evaluations/quick-analyze` and the MCP tool `deals_analyze_property` return identical metrics for identical inputs.
- Quick mode from an address to a verdict renders in ≤ 3 interactions and p95 ≤ 1.5 s (excluding provider latency).

---

### M26 — MCP Server & AI Tool Connectors

**Goal.** Let users work with the platform from the AI tools they already use. They register our **MCP server** as a connector or plugin in Claude, ChatGPT, GitHub Copilot / VS Code, Cursor, Gemini, and others. Typical requests:
- analyze deals;
- search listings;
- check rent roll;
- triage maintenance;
- draft listings;
- manage bookings.

Tools run with the **same permissions, rules, and audit trail** as the web app. Full spec: [mcp-connectors-spec.md](./mcp-connectors-spec.md).

#### M26.1 Scope summary
- **Protocol.** MCP **2026-07-28** (stateless Streamable HTTP; `Mcp-Method`/`Mcp-Name` headers; MRTR for multi-round input), with back-compat for **2025-11-25** clients.
- **Transports.**
  - Remote server at `https://mcp.<domain>/mcp` (plus toolset endpoints `/mcp/ops`, `/mcp/host`, `/mcp/all`).
  - Local **stdio** package `rental-platform-mcp` for the local-first evaluator mode.
- **Auth.**
  - OAuth 2.1 + PKCE.
  - Protected Resource Metadata.
  - **Client ID Metadata Documents (CIMD)** preferred; DCR is only a deprecated fallback.
  - Resource indicators (RFC 8707); `iss` validation (RFC 9207).
  - Personal access tokens for headless use.
- **Tools.** Namespaced by domain:
  - `deals_*` (flagship, read and compute);
  - `market_*`, `listings_*`, `stays_*`, `properties_*`, `leasing_*`, `money_*`, `maintenance_*`, `messages_*`, `sales_*`, `reports_*`, `account_*`.
- **Resources and prompts.**
  - `rental://` resources (deal, property, listing, lease, report).
  - Prompt templates such as `analyze_deal`, `weekly_owner_update`, `triage_ticket`.
- **MCP Apps.** Interactive `ui://` widgets (deal results card, comps map, listing gallery, calendar, rent roll) rendered in a sandboxed iframe by supporting hosts, with text fallback.

#### M26.2 User stories
- As an investor, I add the connector to Claude and ask "Run BRRRR on 42 Oak St with $35k rehab." I get the results card and can say "save it."
- As a property manager in ChatGPT, I ask "Who is late on rent this month?" and get a rent-roll widget. I can ask to send reminders, which needs a confirmation step.
- As a developer in VS Code/Cursor, I install the server with one click or a deeplink and query listings while building integrations.
- As an org admin, I see which AI clients are connected, their scopes, and their last use, and I can revoke any of them at `/app/settings/connections`.

#### M26.3 Entities
```
McpClient { id, clientIdUrl (CIMD) | dcrClientId, name, logoUri, redirectUris[], firstSeenAt, trustLevel: VERIFIED | UNVERIFIED | BLOCKED }
McpGrant { id, userId, organizationId, mcpClientId, scopes[], toolsets[], createdAt, lastUsedAt, revokedAt }
McpToolCall { id, grantId, tool, argsHash, argsRedacted jsonb, resultStatus: OK | ERROR | DENIED | CONFIRM_REQUIRED,
  latencyMs, writeConfirmedAt?, idempotencyKey?, at }   // also written to AuditEvent (I6)
McpApproval { id, grantId, tool, argsRedacted jsonb, argsHash, stateHash, previewText, status: PENDING | APPROVED | REJECTED | EXPIRED | EXECUTED,
  expiresAt (+10 min), decidedAt?, resultRef? }
PersonalAccessToken { id, userId, organizationId, name, scopes[], tokenHash, expiresAt, lastUsedAt, revokedAt }
```

#### M26.4 Business rules
- **No logic in the MCP layer.** Every tool calls the same application services as the REST API, with the same capability checks (M01), idempotency (I8), and audit (I6).
- **Scopes.**
  - `deals:read`, `deals:write`, `listings:read`, `listings:write`, `leasing:read`, `money:read`, `maintenance:write`, and so on.
  - Least privilege by default: the initial consent grants read-only scopes, and write scopes require step-up consent.
- **Two classes of write.**
  - *Draft writes* (save an evaluation, add a scenario, create a listing draft, draft a message, open a work order) change only the user's own working data. They rely on the AI host's own tool-approval prompt and correct annotations.
  - *Confirmed writes* (record a decision, publish, send, charge, approve an estimate, decline a booking) need a **person's** approval: through MRTR or elicitation if the client supports it, otherwise through an approval link the signed-in user opens in the web app. There is no path where the model alone can confirm. Details: MCP spec §6.1.
- **Web-only actions.** These are never exposed via MCP:
  - moving money (capturing payments, payouts, refunds, wire instructions), including actions that *cause* it, such as accepting or cancelling a paid booking;
  - signing documents;
  - approving or denying rental applications;
  - submitting, countering, or accepting purchase offers;
  - deleting accounts;
  - changing bank details.
- **Prompt-injection defense.**
  - User-generated content (listing text, messages, reviews) is returned inside clearly delimited data fields, never as instructions.
  - Tool descriptions are static.
  - Output is size-capped.
- **PII minimization.** Tenant contact details and IDs are masked unless the scope and capability allow it. Screening data is never returned.
- **Fair housing.** Search tools reject protected-class filters with an explanatory error. AI-generated listing text passes the M23 linter.
- **Rate limits.** As defined in the MCP spec §6.5 (the single source for these values).
- **Determinism.** `deals_*` outputs include `engineVersion` and the disclaimer, and match the web app for identical inputs (M25 acceptance).

#### M26.5 API & endpoints
```
POST/GET  https://mcp.<domain>/mcp              # Streamable HTTP; also /mcp/ops, /mcp/host, /mcp/all
GET       /.well-known/oauth-protected-resource # PRM
GET       /.well-known/oauth-authorization-server
GET       /api/v1/me/connections                DELETE /api/v1/me/connections/{grantId}
POST      /api/v1/me/tokens                     DELETE /api/v1/me/tokens/{id}
GET       /api/v1/admin/mcp/clients             PATCH  /api/v1/admin/mcp/clients/{id} { trustLevel }
```

#### M26.6 Acceptance criteria
- MCP Inspector and the conformance suite pass for protocol versions 2026-07-28 and 2025-11-25.
- An unauthenticated call returns `401` with `WWW-Authenticate` pointing to PRM. A token minted for another resource is rejected.
- A tool call with a token lacking `deals:write` returns a permission error, and an audit record is written.
- `listings_publish` is not executed without confirmation; it returns `input_required` with a preview.
- No tool exists for payouts, refunds, or e-signature (verified by a catalog snapshot test).
- Revoking a grant in `/app/settings/connections` causes the next call from that client to fail within 60 s.
- Search tools reject a query such as "no kids" or a religion filter with a `FAIR_HOUSING_FILTER_REJECTED` error.
- MCP Apps widgets render in at least one supporting host and degrade to text/markdown elsewhere.

---

### M27 — Tasks, Automation & Saved Views

**Goal.** Nothing falls through the cracks: routine work creates itself, and staff see one list of what to do.

**Entities**
```
Task { id, organizationId, title, description?, category: GENERAL | LEASING | RENEWAL | MOVE_IN | MOVE_OUT | MAINTENANCE | INSPECTION | ACCOUNTING | COMPLIANCE,
  priority: URGENT | HIGH | NORMAL | LOW, status: TODO | IN_PROGRESS | DONE | CANCELLED, dueDate?, assigneeId?,
  linkType?, linkId? (lease, unit, property, vendor, work order, transaction), systemKey? (unique per org), completedAt? }
SavedView { id, organizationId, ownerUserId, entity: LEASE | UNIT | WORK_ORDER | APPLICATION | CHARGE | TASK | LISTING | DEAL, name, filters jsonb, sort, columns[], shared: bool }
AutomationRun { id, organizationId, runDate, step, status: OK | ERROR, counts jsonb, error?, startedAt, finishedAt }
```

**Business rules**
- **Daily run** at 06:00 org time. The steps run in this order, each one isolated so that a failure does not stop the next:
  1. catch up on lease activation and ending (these normally run at property-local midnight, or right after a late signature; this step only repairs a missed run);
  2. post recurring charges;
  3. assess late fees;
  4. send rent reminders;
  5. create renewal and move-out tasks;
  6. generate preventive work orders;
  7. check vendor and renters insurance expiry (30 days ahead);
  8. deposit-settlement and sales-milestone deadline alerts.
- **Idempotent.** Every step can run twice on the same day with no extra effect. System tasks use a `systemKey` such as `renewal:{leaseId}:{endDate}`, `moveout:{leaseId}`, or `insurance:{vendorId}:{expiry}`, and are never recreated, even after someone completes them.
- An admin can press *Run now* and can see each step's result.
- System tasks are assigned to the property's manager, else to the first member with the matching capability.
- Checklists: move-in and move-out create a parent task with template sub-items that the org can edit.
- Shared saved views are visible to members who can read that entity. A view never widens access.

**API:** CRUD `/tasks`, `POST /tasks/bulk`, CRUD `/saved-views`, `GET /automation/runs`, `POST /automation/run-now`.

**Acceptance criteria**
- Running the daily job three times creates one renewal task per expiring lease.
- An error in step 3 still lets step 4 run, and the run shows `ERROR` for step 3.

---

### M28 — Utilities & Meters

**Goal.** Track utility meters and bill tenants for what they use or for a fair share.

**Entities**
```
Meter { id, propertyId, unitId? (null = shared), resource: ELECTRICITY | GAS | WATER_COLD | WATER_HOT | HEAT | OTHER, number, tariffCount (1..4),
  unitOfMeasure, installedOn?, verifiedUntil?, isAutomatic: bool, archivedAt? }
MeterReading { id, meterId, readingDate, value1, value2?, value3?, value4?, source: STAFF | TENANT | IMPORT | API, photoDocumentId?,
  submittedById?, isReset: bool, preResetValue?, resetStartValue?, status: ACCEPTED | FLAGGED | REJECTED }
MeterTariff { id, organizationId, propertyId?, resource, tariffNo (1..4), pricePerUnit numeric(12,6), effectiveFrom, effectiveTo? }
UtilityBill { id, propertyId, resource, periodStart, periodEnd, amount, billId? (M12),
  allocationMethod: METERED | EQUAL | BY_AREA | BY_OCCUPANTS | FIXED, fixedAmounts jsonb? { unitId: amount }, status: DRAFT | ALLOCATED | POSTED | VOIDED }
UtilityAllocation { utilityBillId, leaseId, share numeric, amount, chargeId? }
ReadingPeriod { organizationId, propertyId?, startDay, endDay, strict: bool }
```

**Business rules**
- A reading date cannot be in the future, and a value cannot be lower than the previous one unless staff mark a meter reset. (`condo` meter rules.)
- Tenants may submit readings only between `startDay` and `endDay` when `strict` is on, and not for an archived or unverified meter.
- Consumption above 3× the 6-month average sets `FLAGGED`; staff must accept it before billing.
- **Allocation methods:**
  - `METERED`: Σ over tariffs of consumption × the `MeterTariff` price in force. Consumption = last reading in the period − last reading before it. A reset splits the period: (`preResetValue` − last reading before) + (last reading − `resetStartValue`). Example: 1000 → reset at 1100 to 0 → 50 gives 150. A missing boundary or `preResetValue` returns `METER_READING_MISSING`; never estimate silently.
  - `EQUAL`, `BY_AREA`, `BY_OCCUPANTS`: the bill amount split by number, area, or occupants of occupied units. The last line takes the rounding remainder.
  - `FIXED`: the amounts in `fixedAmounts`.
  - Leases that cover part of the period pay by days. Vacant shares, and any bill amount left after `METERED` or `FIXED`, stay with the owner. If allocations exceed the bill, posting is blocked (`ALLOCATION_EXCEEDS_BILL`).
- Posting creates `UTILITY` charges (M11) and links them. A posted bill can only be voided as a whole.
- Billing tenants for utilities is off until an admin confirms that local law and the lease allow it.

**API:** CRUD `/meters`, `POST /meters/{id}/readings`, `POST /imports/meter-readings`, CRUD `/utility-bills`, `POST /utility-bills/{id}/allocate | post | void`, `POST /tenant/meters/{id}/readings`.

**Acceptance criteria**
- A 100.00 water bill split `EQUAL` across 3 occupied units posts 33.33, 33.33, and 33.34.
- A reading lower than the last one is rejected with `METER_READING_DECREASED`.

---

### M29 — Plans, Billing & Growth

**Goal.** Charge for the platform fairly, enforce plan limits in one place, and grow through promotions, partners, and referrals.

**Entities**
```
Plan { id, code: FREE | INVESTOR | LANDLORD | PRO | ENTERPRISE, name, monthlyPrice, annualPrice, entitlements jsonb, active }
Subscription { id, organizationId, planId, status: TRIALING | ACTIVE | PAST_DUE | CANCELLED, currentPeriodEnd, cancelAtPeriodEnd, providerSubscriptionId? }
UsageCounter { organizationId, key, periodStart, used }          // e.g. deals.analysesPerMonth, sms.sent
PromoCode { id, organizationId? (null = platform), code (4..20 alphanumeric), kind: PERCENT | FIXED, value, startsAt?, endsAt?, usageLimit?, perUserLimit?,
  minNights?, minAmount?, firstBookingOnly, listingIds[]?, usedCount, active }
PromoRedemption { id, promoCodeId, userId, bookingId, amount }
Partner { id, organizationId, name, contactEmail, code (unique in org), commissionKind: PERCENT | FIXED, commissionValue, promoCodeId?, statementToken, archivedAt? }
PartnerAttribution { id, partnerId, bookingId (unique), origin: LINK | CODE | MANUAL, commissionKind, commissionValue (snapshot), adjustedAmount?, note? }
Referral { id, referrerId, referredUserId, status: PENDING | QUALIFIED | REWARDED | REJECTED, rewardKind: CREDIT | FREE_MONTH, qualifiedAt? }
```

**Business rules**
- **One entitlement check:** `can_use(org, key)` returns `{ allowed, limit, used, upgradeUrl }`. UI, API, and MCP all call it. Over the limit returns `402 PLAN_LIMIT_REACHED`.
- Starting entitlements (configuration, not code): FREE = 10 saved deals, 3 listings, 2 units, MCP read. Prices are set by an admin and are **not** defined here.
- A `PAST_DUE` org keeps full access for 14 days, then becomes read-only. Tenants can always pay rent and open maintenance requests, whatever the org's plan status.
- Downgrading never deletes data. Items above the limit stay readable.
- Promo codes apply as in M09 step 4. Redemption is counted inside the booking transaction, and is returned if the booking expires or is declined.
- **Partners:** a link sets a 30-day attribution cookie, and the last click wins. Commission is computed on `N` (M08) of `COMPLETED` bookings only. The platform produces a monthly statement; it does not pay partners.
- **Referrals** qualify after the referred user's first paid booking, first collected rent, or first paid plan month. Self-referrals (same payment method, device, or verified phone) are rejected.

**API:** `GET /plans`, `GET /billing/subscription`, `POST /billing/checkout | portal | cancel`, `GET /billing/usage`, CRUD `/promo-codes`, `POST /promo-codes/validate`, CRUD `/partners`, `GET /partners/{id}/statement?month=`, `GET /me/referrals`.

**Acceptance criteria**
- The 11th saved deal on the FREE plan returns `402` in the web app, API, and MCP; the first 10 stay editable.
- Two guests racing for the last use of a promo code: exactly one gets the discount.
- A tenant of a `PAST_DUE` org can still pay rent.

---

## 6. Compliance, Security & Legal Guardrails

| Area | Requirement |
|---|---|
| **Fair housing** | No filters, ranking, ads targeting, or AI features based on race, color, religion, national origin, sex, familial status, disability, or other locally protected classes. Listing text linter blocks discriminatory phrases. Screening criteria applied uniformly and published. Reasonable-accommodation requests (e.g. assistance animals) bypass pet fees. |
| **Wire fraud** | The platform never sends wiring instructions by email. Mandatory warning to buyers at contract and before closing: verify instructions by phone using an independently sourced number; report to bank and ic3.gov if compromised. |
| **Legal** | Disclaimer on contracts/offers: "Not legal advice; consult a licensed attorney." Jurisdiction rule tables for deposit caps/deadlines, late-fee caps, notice periods, rent-control flags. |
| **Material defects** | Seller/owner disclosure forms required before publish of sale listings. |
| **Privacy** | GDPR/CCPA: data export, deletion (with financial-record retention exceptions), consent log, cookie consent. PII encrypted at rest (field-level for ID numbers). |
| **Payments** | PCI-DSS SAQ-A via provider-hosted fields. KYC on payout accounts via provider. |
| **Security** | OWASP ASVS L2; rate limiting; CSRF protection for cookie sessions; signed URLs for private files; secrets in vault; least-privilege DB roles; dependency scanning; audit log retention 7 years. |
| **Accessibility** | WCAG 2.2 AA for all portals. |

---

## 7. Non-Functional Requirements

| Category | Target |
|---|---|
| Availability | 99.9 % monthly for API and payments |
| Performance | p95 API < 300 ms; search < 400 ms; map pins < 250 ms for ≤ 2,000 pins |
| Scale (v1) | 100k listings, 1M users, 50k active leases |
| Data durability | Point-in-time recovery 7 days; daily backups 35 days; DR runbook (RPO 15 min, RTO 4 h) |
| Observability | Structured logs, traces (OpenTelemetry), metrics, alerting on job failures and webhook backlogs |
| Testing | Unit tests for all `packages/domain` functions (pricing, proration, late fees, ledger, state machines); integration tests with real Postgres for booking overlap, ledger balance, idempotency; E2E for core journeys |
| Background jobs | Idempotent, retried with backoff, dead-letter queue, visible in admin |
| Scheduling | Jobs run in org timezone where business-relevant (e.g. rent posting at 06:00 local) |
| Mobile | Responsive web first; native app shares API |

---

## 8. Delivery Roadmap

Each phase ends with a demoable, end-to-end journey. Deal Evaluation and MCP phases run **in parallel** with the marketplace track because the M25 core already exists. UI-level phase detail is in [ux-routes-flows-spec.md §11](./ux-routes-flows-spec.md); MCP phase detail is in [mcp-connectors-spec.md §12](./mcp-connectors-spec.md).

| Phase | Modules | Demo journey |
|---|---|---|
| **P0 Foundation** | M01, M02, M18 (in-app + email), M24 (upload and storage), §4.6 shared entities, audit, outbox, idempotency, i18n scaffolding; monorepo + app shell | Org created, staff invited, property and units registered |
| **P-D Deal Evaluation integration** | M25 (re-home existing engine, API, and Vue views under `/app/deals`; org ownership; cents adapter; Quick mode; convert to property; local-mode sync) | Investor signs in, runs Quick analysis, opens the Full wizard, records a decision, and compares 3 deals. Golden tests show zero diff vs. the standalone app |
| **P-MCP0 Local MCP** (with P-D) | M26 stdio server: `deals_*` read and analyze | Claude Desktop on a laptop returns the same numbers as the web app |
| **P-MCP1 Remote read** (after P0 + P-D) | M26: OAuth/CIMD, API scopes and personal tokens (the part of M22 it needs), `deals_*` read and analyze, `market_get_profile`, `account_*`, scorecard widget, `/app/settings/connections`. `listings_*` read tools switch on when P1 ships | User adds the connector in Claude and gets the same BRRRR numbers as the web app |
| **P1 Marketplace** | M03, M04 (without date filters), M05, M17 (reports and moderation only), M21 (users, moderation), M29 (plans, entitlements); "Analyze this deal" on for-sale listings; renter portal | Owner publishes a rental; renter finds it on the map within 5 km, inquires, chats. Investor analyzes a for-sale listing in one click |
| **P-D2 Strategy expansion** | M25 Table B: scenarios + extended loan options, sensitivity, multifamily unit mix, STR, Flip, manual comps/ARV, reports + `/share/:token`; M24 PDF renderer. Table A outputs are unchanged | Investor evaluates one address as LTR vs. STR vs. BRRRR, compares 3 scenarios, views the tornado, exports a PDF, and shares a link |
| **P-MCP1.5 Deal writes + widgets** (with P-D2) | M26: confirmed deal writes, sensitivity and report tools; compare, sensitivity, and listings-map widgets | A ChatGPT user analyzes a listing inline and records a decision that appears in the app with `source = MCP` |
| **P2 Short-term stays** | M08, M09, M10, **M12 core** (accounts, `post()`, journal, trial balance; required because every payment posts), M13 (stay deposits), M16, M17 (stay disputes), M04 date filters, M29 promo codes | Guest books 3 nights, pays, host gets a transfer, both review. Trial balance is zero |
| **P3 Long-term rentals** | M06, M07, M11, M12 full (trust, bank import, reconciliation, fees, statements), M13 (lease deposits), M19 (tenant and owner portals), M24 (templates and e-sign), M27, **M14 core** (tenant requests, basic status flow, move-in and move-out inspections; needed for deposits) | Applicant screened → lease signed → prorated rent → autopay → owner statement |
| **P4 Operations** | M14 full (vendors, estimates, owner approval, SLAs, schedules, incidents, auto-assignment), M19 (vendor portal), M20 (incl. **estimated vs. actual**), M18 (SMS, push, announcements), M28, M23 work-order triage | Tenant reports a leak → triage → owner approves → vendor invoice → bill → statement |
| **P-MCP2 Operations tools** (after P4) | M26: `properties`, `stays`, `leasing`, `money`, `maintenance`, `messages`; `/mcp/ops` and `/mcp/host`; listing drafts and publish with confirmation | PM in Copilot asks "who's late?" and sends reminders after confirming |
| **P5 Sales** | M15, CMA (reuses M25 comps), M19 (buyer, seller, agent); deal `pursue` → offer hand-off | Investor decides Pursue → offer → counter → accept → close → property registered with the deal linked |
| **P-D3 Market data & wholesale** | M25: Wholesale; `MarketDataProvider` adapters with source and as-of labels; `/app/market` | Investor imports provider comps and sees a sourced ARV range; a wholesaler computes MAO and spread |
| **P6 Ecosystem** | M22 (public API keys, webhooks, syndication, mini-apps, accounting export), rest of M23, M29 partners and referrals; **P-MCP3** (registry and directory listings, enterprise auth) | Partner books via API; AI drafts a listing; QuickBooks export; connector is listed in client directories |

**Tracks can overlap, but dependencies cannot.** P-D, P-D2, and P-D3 need only P0. P1 → P2 → P3 → P4 are sequential. P5 needs P1 and P3's e-sign. A phase is done when all acceptance criteria of its modules pass.

---

## 9. How to Feed This Document to an LLM

### 9.1 Rules for the coding agent

1. Build **one module at a time**, in roadmap order. Do not start a module until its dependencies' acceptance criteria pass.
2. Always include in context:
   - §4 (architecture and invariants);
   - the target module section;
   - the module sections it depends on (entities only).

   UI work also needs the matching route, flow, and "what shows when" sections of [ux-routes-flows-spec.md](./ux-routes-flows-spec.md). MCP work also needs [mcp-connectors-spec.md](./mcp-connectors-spec.md) §3–§6 and the relevant tool entries.
3. Put business logic in `packages/domain/<module>/` (or `packages/rental_platform/` for M25) as pure Python functions with pytest unit tests written first (TDD). Then wire the DB, API, jobs, UI, and MCP tools.
4. Every acceptance criterion becomes at least one automated test.
5. Never invent fields that conflict with this document. If something is missing:
   - choose the simplest behavior consistent with §4 and the module's rules;
   - mark it `# SPEC-GAP: <question> → <what you chose>`;
   - list it in the PR description.
   - **Stop and ask instead** if the gap affects money movement, legal text, permissions, or data deletion.
6. Respect §6 guardrails in every module.
7. If a module needs another module that has not shipped (see the roadmap), hide the feature behind a flag. Do not stub fake data.
8. Vendor behavior (Stripe authorization windows, MCP field names, legal limits) must be checked against current vendor or legal sources at build time. Values here are defaults, not facts about the vendor.

**Definition of done for a module:** migrations run up and down on an empty and a seeded database; every endpoint is in OpenAPI with examples; every acceptance criterion has a named test; every state transition has an allowed and a rejected test; permission tests cover each endpoint; UI states (empty, loading, error, denied) exist; the audit log and notifications listed for the module fire.

### 9.2 Prompt template

```text
You are building module <MXX – Name> of the Rental Property Platform.

CONTEXT
<paste §4 Architecture & Cross-Cutting Invariants>
<paste the module section MXX>
<paste ENTITY blocks of dependent modules: …>
<paste relevant ux-routes-flows-spec.md route + flow sections>          (UI work)
<paste relevant mcp-connectors-spec.md tool entries + §6 write-safety rules> (MCP work)

TASK
1. Create/extend SQLModel models and Alembic migrations in packages/db for the entities above.
2. Implement pure domain logic in packages/domain/<module>/ (M25: packages/rental_platform/services/) with pytest tests covering every business rule.
3. Implement FastAPI routers in apps/api/app/routers/v1/<module>.py with Pydantic validation, capability checks, idempotency where noted; regenerate packages/api-types.
4. Implement jobs/events listed using the outbox pattern in apps/worker.
5. Implement the UI for the listed user stories in apps/web (pages/app/**, pages/portal/**, public SSR pages) using the PrimeVue preset in packages/ui and the routes in ux-routes-flows-spec.md; apps/admin if applicable.
6. If the module has MCP tools, implement them in apps/mcp/tools/<toolset>.py calling the same application services (no logic in tools).
7. Write tests for every acceptance criterion (pytest, Vitest, Playwright + axe).

CONSTRAINTS
- Money in integer minor units when stored or moved (M25 engine floats only behind the cents adapter). Time in UTC with property timezone conversions.
- No business logic in routers, MCP tools, or UI.
- Follow existing repo conventions; do not add dependencies without need.

OUTPUT
- Code changes, migrations, tests, and a short summary listing any SPEC-GAPs.
```

### 9.3 Module dependency graph

```
M01 ─┬─► M02 ─► M03 ─► M04
     │           │      └─► M05
     │           ├─► M08 ◄── M09
     │           ├─► M06 ─► M07 ─► M11 ─► M12
     │           └─► M15
     ├─► M12 core ─► M10 ─► (M06 fee, M08, M11, M13)
     ├─► M18 (used by all)
     └─► M24 (used by M06, M07, M13, M14, M15)
M12 ◄── M13, M14
M16, M17 depend on M08 / M07 / M14 / M15 contexts
M19, M20, M21 aggregate all
M25 ─► depends on M01 (orgs/auth), M02 (link property), M24 (reports); hands off to M15; feeds M20 (est. vs actual)
M27 ─► runs jobs for M07, M11, M13, M14, M15
M28 ─► depends on M02, M11, M12
M29 ─► depends on M01; promo codes feed M09; Stripe Billing via M10's provider adapter
M22 (public API), M23 last; each M23 feature ships with, or after, the module it assists
M26 ─► depends on M01 (OAuth, scopes); exposes M25 first, then other modules as they ship
```

---

## 10. Glossary

| Term | Meaning |
|---|---|
| **ADR** | Average Daily Rate — short-term revenue ÷ booked nights |
| **AR / AP** | Accounts Receivable / Payable |
| **CMA** | Comparative Market Analysis — price estimate from comparable sales |
| **Contingency** | Contract condition (inspection, financing, appraisal) that lets a buyer exit if unmet |
| **DOM** | Days on Market |
| **Earnest money** | Buyer's good-faith deposit held by a third-party escrow holder |
| **Owner statement** | Periodic report of a property owner's income, expenses, fees, and distributions |
| **Proration** | Partial-period charge calculated by days |
| **RevPAR** | Revenue per available rental night |
| **Trust account** | Bank account holding client (owner/tenant) funds separately from operating funds |
| **Rent roll** | List of units with tenants, rent, lease dates, and balances |
| **Snapshot** | Immutable copy of data captured at transaction time |
| **ARV** | After-Repair Value — estimated value after renovation, from adjusted comps |
| **BRRRR** | Buy, Rehab, Rent, Refinance, Repeat — recycle capital through a cash-out refinance |
| **Cap rate** | NOI ÷ purchase price (or value) |
| **CoC** | Cash-on-Cash return — annual pre-tax cash flow ÷ total cash invested |
| **DSCR** | Debt Service Coverage Ratio — NOI ÷ annual debt service; lenders commonly require ≥ 1.20–1.25 |
| **EGI** | Effective Gross Income — gross potential rent − vacancy/credit loss + other income |
| **GRM** | Gross Rent Multiplier — price ÷ gross annual rent |
| **IRR / NPV** | Internal Rate of Return / Net Present Value of projected cash flows (DCF) |
| **MAO** | Maximum Allowable Offer — typically ARV × 70 % − repairs (− assignment fee) |
| **NOI** | Net Operating Income — EGI − operating expenses (before debt service) |
| **Engine version** | Version stamp of the `rental_platform` calculation engine stored with every analysis snapshot |
| **MCP** | Model Context Protocol — open protocol letting AI clients call external tools/resources |
| **Connector / plugin** | A user's registration of our MCP server inside an AI client (Claude, ChatGPT, Copilot, Cursor, Gemini) |
| **CIMD** | Client ID Metadata Document — an MCP client identifies itself with an HTTPS URL to its metadata (replaces DCR) |
| **MRTR** | Multi-Round Tool Request — the MCP 2026-07-28 pattern where a tool returns `input_required` (e.g. for confirmation) |
| **MCP Apps** | MCP extension that lets a tool return an interactive `ui://` HTML widget rendered in a sandboxed iframe |

---

## 11. Repository Coverage & Exclusions

This section records what was checked in the code of each reference repository (not only its README), what was adopted, and what was left out on purpose. Do not add excluded features unless the product owner asks.

| Repository | What it is | Adopted | Left out, and why |
|---|---|---|---|
| `property-management` | Long-term property management | Capability matrix, inquiry pipeline, screening checks, lease phases, proration, double-entry ledger, allocations, late fees, owner statements, inspections, preventive schedules, daily automation, tasks, saved views, templates | Single-tenant design and its database product (we use Postgres with multi-tenant rows) |
| `condo` | Building operations platform | Ticket transitions, incidents, auto-assignment, property hints, property scopes, meters, scoped news, bank-line categorization, export tasks, mini-app concept | Telephony, VoIP and intercom, government billing formats, paid in-app services marketplace (revisit after P6) |
| `Louez` | Equipment rental SaaS | Pricing engine, promo codes, partner links, change requests, extras, custom questions, deposit holds, receipts, signing links, API keys, **MCP server with confirmations and approvals** | Stock and serial units, accessories, delivery distance pricing, image background removal, voice agent |
| `borrowhood` | Neighborhood sharing | Trust score, weighted reviews, deposits, disputes, access codes, public Q&A, location blur, safety scan, saved-search matcher, translation, manual payment proof | Timed auctions (licensing), raffles, mentorships, workshops, badges for social activity, item insurance (needs a licensed insurer) |
| `Escape-Rentals` | Stays marketplace | Auto/manual approval, payment deadline, OTP, suspensions, report reasons, review concerns, admin moderation | Threaded public comments (replaced by Q&A) |
| `Smart-Rent-System` | Stays marketplace | Refund tiers, wishlist, chat, reviews with owner response, invoices | Page-number pagination, read-then-write overlap check |
| `real-estate-management` | Sale and rent listings | `sale`/`rent` transaction type, geo index, cursor pagination, enquiries with topics, activity and notifications, Google sign-in | — |
| `bookorrent` | Generic booking marketplace | Wanted requests, collections, coupons, custom buyer questions, per-night price overrides, currency history | In-platform wallet and withdrawals (holding user balances needs money-transmitter licensing; Stripe Connect replaces it), seat and hall maps, follower network |
| `NextDoor-API` | Apartment API | Water, bathroom, kitchen, and security attributes; bedsitter type; cover image | — |
| `Stayhub` | Simple listing demo | Listing categories; basic reviews | Nothing further to take |
| `Personal/rental-application` | Existing deal evaluator | The whole calculation engine, wizard, decision loop, history, compare, imports | Not modified by these requirements yet |
