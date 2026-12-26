# Rental Property Platform — MCP Connectors & AI Tool Integration Specification

> **Status: proposed, not yet reconciled.** This package describes a larger platform than the current app. It conflicts in places with AGENTS.md (for example the proposed re-home under packages/rental_platform) and with the local-first scope of docs/specs/product-north-star-spec.md. Do not build a module from it until the conflict audit in docs/plans/2026-12-25-platform-roadmap.md is complete.

> **Companion to** [goals-and-build-spec.md](./goals-and-build-spec.md) (module **M26**) and [ux-routes-flows-spec.md](./ux-routes-flows-spec.md) (§6.13 Connections UI).
>
> **Goal:** let anyone use the platform from the AI tools they already use, by registering our MCP server as a connector, plugin, or app. Target clients are Claude (claude.ai, Desktop, mobile, Claude Code), ChatGPT, GitHub Copilot / VS Code, Cursor, Gemini CLI, and any other MCP client.
>
> **Scope:**
> - the protocol baseline;
> - architecture and authorization;
> - the tool, resource and prompt catalog, with schemas;
> - MCP Apps widgets;
> - safety rules;
> - per-client registration and packaging;
> - testing;
> - phases.

---

## Table of Contents

1. [Principles & Protocol Baseline](#1-principles--protocol-baseline)
2. [Architecture](#2-architecture)
3. [Authorization & Identity](#3-authorization--identity)
4. [Toolsets & Tool Catalog](#4-toolsets--tool-catalog)
5. [Resources & Prompts](#5-resources--prompts)
6. [Write Safety, Confirmation & Abuse Controls](#6-write-safety-confirmation--abuse-controls)
7. [MCP Apps — Interactive Widgets](#7-mcp-apps--interactive-widgets)
8. [Client Registration & Distribution](#8-client-registration--distribution)
9. [Local-First (stdio) Server for the Deal Evaluator](#9-local-first-stdio-server)
10. [Observability, Quotas & Billing](#10-observability-quotas--billing)
11. [Testing & Conformance](#11-testing--conformance)
12. [Phases & Acceptance Criteria](#12-phases--acceptance-criteria)

---

## 1. Principles & Protocol Baseline

| # | Principle |
|---|---|
| A1 | **MCP is another client of the same domain services.** Tools call the same application services as the REST API. MCP gets no special business logic and no bypass of permissions, fair-housing rules, or invariants (goals §4.3). |
| A2 | **Least privilege.** OAuth scopes, org-level toolset toggles, and a per-connection read-only mode. Read tools ship first and write tools later. |
| A3 | **Humans approve consequential actions.** Money movement, legal commitments (sign, offer, lease), sending messages to third parties, publishing, and deletion all require an explicit user confirmation (§6). |
| A4 | **Outputs are data, not instructions.** Listing descriptions, messages, and documents returned by tools are wrapped and labeled as untrusted content (prompt-injection defense). |
| A5 | **Small, composable, well-described tools.** Verb-first names, flat schemas, enums over free text, ≤ 25 tools per toolset, and an outline-then-detail pattern for large data. |
| A6 | **Deterministic numbers.** Financial results always come from the platform engine (`ENGINE_VERSION`). The model may narrate them but never computes them. Every result includes `engine_version`, `assumptions`, and `missing_inputs`. |
| A7 | **Same disclaimers as the UI.** Deal outputs carry the decision-support disclaimer, and sales tools carry the not-legal-advice and wire-fraud notices. |

### 1.1 Protocol baseline

| Item | Decision |
|---|---|
| Target revision | **MCP `2026-07-28`**. It provides a stateless core, per-request `_meta` client info, the optional `server/discover`, `Mcp-Method`/`Mcp-Name` headers, Multi Round-Trip Requests (MRTR), cacheable list results (`ttlMs`, `cacheScope`), and the extensions framework. |
| Back-compat | Also serve **`2025-11-25`** clients (initialize handshake, `Mcp-Session-Id`, server-initiated elicitation). The version is negotiated via the `MCP-Protocol-Version` header or `initialize`. Use an SDK release that supports both. |
| Reference implementation | `Louez/packages/mcp` and `Louez/packages/api/src/platform/{confirmation,approval-rule,operations}.ts` in this folder: a production MCP server with OAuth grants, idempotency, and confirmation tokens. Study its patterns; do not copy code without checking its license. |
| Transport | **Streamable HTTP** at `https://mcp.<domain>/mcp` for remote use. **stdio** is used for the local evaluator package (§9). The legacy HTTP+SSE transport is not offered. |
| Extensions used | `io.modelcontextprotocol/ui` (**MCP Apps**, spec `2026-01-26`, `ui://` resources) and `io.modelcontextprotocol/tasks` (long-running exports and reports). Enterprise-Managed Authorization (EMA) is used for enterprise orgs in P6. |
| Avoid | Sampling, Roots, and Logging (deprecated in 2026-07-28). Do not depend on them. |
| SDK | **Official Python MCP SDK** (FastMCP-style decorators), mounted in the FastAPI app as a separate ASGI sub-app, or deployed as its own service that shares the domain packages. |

> Verify revision-specific field names against the published spec and the SDK changelog at build time. Protocol details here reflect the 2026-07-28 release notes.

---

## 2. Architecture

```
 AI host (Claude / ChatGPT / VS Code / Cursor / Gemini)
        │  HTTPS  (Streamable HTTP, Bearer token, Mcp-Method / Mcp-Name headers)
        ▼
 ┌─────────────────────── Edge / API gateway ───────────────────────┐
 │ TLS · WAF · rate limit per (client_id, user, org, tool) via headers│
 └──────────────────────────────┬────────────────────────────────────┘
                                ▼
 ┌──────────────── mcp-server (Python, stateless, N replicas) ───────┐
 │ Auth middleware: validate JWT (iss, aud=RS URI, exp, scopes)      │
 │ Tool registry (toolsets) → policy check (scope ∧ org toggle ∧     │
 │   RBAC capability ∧ read-only flag) → application service call    │
 │ Output shaping: structuredContent + text summary + ui:// meta     │
 │ Untrusted-content wrapper · PII minimizer · audit emitter         │
 └───────┬───────────────────────┬──────────────────────┬────────────┘
         ▼                       ▼                      ▼
  Domain packages         Postgres (RLS by org)   Redis (rate limits,
  (rental_platform,       + audit log             idempotency keys,
   listings, leasing…)                            pending approvals)
                                ▲
 ┌──────────── Authorization Server (platform IdP) ──────────────────┐
 │ OAuth 2.1 + PKCE · CIMD client lookup · DCR (deprecated fallback) │
 │ RFC 8707 resource indicators · RFC 9207 iss · consent UI          │
 │ /.well-known/oauth-authorization-server · JWKS                    │
 └───────────────────────────────────────────────────────────────────┘
```

**Endpoints**

| Path | Purpose |
|---|---|
| `POST https://mcp.<domain>/mcp` | MCP endpoint (Streamable HTTP) |
| `GET https://mcp.<domain>/.well-known/oauth-protected-resource` | Protected Resource Metadata (RFC 9728): `resource`, `authorization_servers`, `scopes_supported`, `bearer_methods_supported: ["header"]` |
| `https://auth.<domain>/.well-known/oauth-authorization-server` | Authorization Server metadata (RFC 8414), including `client_id_metadata_document_supported: true`, PKCE `S256`, and `authorization_response_iss_parameter_supported: true` |
| `https://auth.<domain>/authorize`, `/token`, `/register` (DCR fallback), `/revoke` | OAuth endpoints. Consent screen at `/oauth/consent` (UX §4.2) |
| `https://<domain>/mcp-client.json` | Our own CIMD, used when our first-party agent calls third-party servers (optional) |

**Stateless rule.** The server holds no per-session memory. Anything that must persist across calls is an explicit handle returned by a tool (e.g. `evaluation_id`, `quote_id`, `approval_id`) that the model passes back. This satisfies 2026-07-28 and lets the server scale behind round-robin load balancing.

---

## 3. Authorization & Identity

### 3.1 Flow

1. The client calls `/mcp` without a token. The server returns `401` with `WWW-Authenticate: Bearer resource_metadata="https://mcp.<domain>/.well-known/oauth-protected-resource", scope="deals:read listings:read"`.
2. The client discovers the authorization server and registers:
   - **CIMD (preferred):** `client_id` is an HTTPS URL to the client's metadata document. We fetch it, cache it with HTTP cache semantics, and show the `client_name` and logo on the consent screen.
   - **DCR (deprecated fallback):** only for clients without CIMD. Rate-limited, with `application_type` honored for localhost redirects. DCR clients are marked *unverified* on the consent screen.
   - **Pre-registered** `client_id` for platforms whose directory listing requires it (ChatGPT/Claude directory submissions).
3. The authorization code flow uses PKCE (S256) and `resource=https://mcp.<domain>/mcp` (RFC 8707). The user signs in, **picks the org**, and approves scopes. The response includes `iss` (RFC 9207).
4. Tokens:
   - Access token: JWT, 60 min (the web app uses 15 min), `aud`=MCP resource URI, with claims `sub`, `org_id`, `scope`, `client_id`, `cnf` (optional DPoP later).
   - Refresh token: rotating, 30 days, bound to the client and issuer.
5. Every request is validated for signature, `iss`, `aud` (reject tokens minted for other resources), `exp`, and scope. Invalid or expired tokens return `401`; insufficient scope returns `403` with a `WWW-Authenticate` `error="insufficient_scope"` and the needed `scope` (**step-up**).
6. Tokens are never passed through to downstream APIs (no token passthrough). Services use internal service credentials together with the user and org context.

**Personal access tokens (PAT)** are offered for clients without OAuth. They are created in Settings → Connections (UX §6.13), scoped, expiring (max 90 days), and stored hashed. **Local stdio** uses the existing local credential file (§9).

### 3.2 Scopes

| Scope | Grants | Phase |
|---|---|---|
| `profile:read` | Who am I, orgs, roles | P-MCP1 |
| `deals:read` | List/get evaluations, analyses, comparisons, history, reports | P-MCP1 |
| `deals:write` | Create/update evaluations, run analyses, scenarios, record decisions, archive | P-MCP1.5 |
| `market:read` | Market phase, state risk labels, comps (where licensed) | P-MCP1 |
| `listings:read` | Public search and listing details (also available anonymously with a stricter quota) | P-MCP1, active once P1 ships |
| `listings:write` | Create/update draft listings; publishing needs confirmation | P-MCP2 |
| `properties:read` / `properties:write` | Portfolio, properties, units | P-MCP2 |
| `leasing:read` / `leasing:write` | Inquiries, showings, applications (summaries), leases | P-MCP2 |
| `bookings:read` / `bookings:write` | Availability, quotes, bookings (guest or host side) | P-MCP2 |
| `money:read` | Rent roll, balances, statements (no payment methods) | P-MCP2 |
| `money:write` | Create charges/credits. **Payments are never initiated via MCP**: the tool returns a `/pay/:token` link instead | P-MCP2 |
| `maintenance:read` / `maintenance:write` | Work orders | P-MCP2 |
| `sales:read` / `sales:write` | Offers (drafts only; submission needs e-sign in the web app), transactions | P5+ |
| `messages:read` / `messages:write` | Read threads / draft messages; sending needs confirmation | P-MCP2 |
| `reports:read` | List and run reports | P-MCP2 |

**Tool → scope → staff capability**

| Tools | Scope | Capability |
|---|---|---|
| `deals_get_*`, `deals_list_*`, `deals_compare*`, `deals_check_*`, `deals_get_criteria`, `deals_analyze_property`, `deals_run_projection`, `deals_run_sensitivity` | `deals:read` | `deal.read` |
| `deals_create_*`, `deals_update_*`, `deals_run_analysis`, `deals_add_scenario`, `deals_record_decision`, `deals_generate_report`, `deals_archive_*`; `deals_set_criteria` for oneself | `deals:write` | `deal.write` |
| `deals_set_criteria` with `target: "org"` | `deals:write` | `deal.admin` |
| `market_*` | `market:read` | `deal.read` |
| `listings_search`, `listings_get`, `listings_analyze_as_investment` | `listings:read` | none (public data) |
| `listings_create_draft`, `listings_update_draft`, `listings_publish`, `listings_pause` | `listings:write` | `listing.write` |
| `properties_list`, `properties_get`; `properties_get_performance` | `properties:read` | `property.read`; also `money.read` |
| `properties_create*` | `properties:write` | `property.write` |
| `leasing_list_inquiries` / `leasing_schedule_showing` | `leasing:read` / `leasing:write` | `inquiry.manage` |
| `leasing_list_applications` / `leasing_get_lease`, `leasing_list_expiring` | `leasing:read` | `application.read` / `lease.read` |
| `leasing_draft_lease` | `leasing:write` | `lease.write` |
| `stays_check_availability`, `stays_quote` | `listings:read` | none (public data) |
| `stays_list_bookings`, `stays_get_booking`, `stays_preview_cancellation` / `stays_respond_to_request`, `stays_set_calendar` | `bookings:read` / `bookings:write` | `booking.read` / `booking.write` (price overrides also need `pricing.write`) |
| `stays_create_booking_request` | `bookings:write` | none; any signed-in user with a verified email, booking for themselves, not on their own listing |
| `money_get_*` / `money_create_charge`, `money_create_payment_link` | `money:read` / `money:write` | `money.read` / `charge.write` |
| `maintenance_list_*`, `maintenance_get_*` | `maintenance:read` | `workorder.read` |
| `maintenance_create_work_order` / `maintenance_update_status` | `maintenance:write` | `workorder.create` / `workorder.manage` |
| `maintenance_approve_estimate` | `maintenance:write` | external owner of the property only |
| `messages_list_threads`, `messages_get_thread` / `messages_draft_reply`, `messages_send` | `messages:read` / `messages:write` | `message.send` |
| `sales_get_*` / `sales_draft_offer` | `sales:read` / `sales:write` | `sale.read` / `sale.write` |
| `reports_*` | `reports:read` | `report.read` |
| `account_*` | `profile:read` | none |

A tool that is missing from this table must not ship.

**Effective permission** has two branches. Both also require the token scope, the org's toolset toggle, and that the connection is not read-only (for writes):
- **Staff:** the capability in goals §2.3 ∧ the membership's property scope.
- **Portal users** (tenant, guest, buyer, external owner, vendor): the tool is on the portal list below ∧ the record is linked to their `ExternalIdentity`. They need no org capability.

| Portal role | Tools |
|---|---|
| Any signed-in user | `account_*`, `listings_*` (read), `deals_*` in their own org |
| Guest | `stays_check_availability`, `stays_quote`, `stays_create_booking_request`, `stays_list_bookings`, `stays_get_booking`, `stays_preview_cancellation`, `messages_*` |
| Tenant | `leasing_get_lease`, `money_get_tenant_balance`, `money_create_payment_link`, `maintenance_create_work_order`, `maintenance_get_work_order`, `messages_*` |
| Owner | `properties_get`, `properties_get_performance`, `money_get_owner_statement`, `maintenance_get_work_order`, `maintenance_approve_estimate` |
| Buyer | `sales_draft_offer`, `sales_get_transaction` |

Tools that are not permitted are **omitted from `tools/list`** for that caller, so the list varies per user; set `cacheScope` to user. A permitted call can still fail on row-level authorization.

---

## 4. Toolsets & Tool Catalog

### 4.1 Conventions

- **Naming:** `<toolset>_<verb>_<noun>` in snake_case, e.g. `deals_analyze_property`. Titles are human-readable.
- **Annotations:**
  - `readOnlyHint` is true for all `*_get/_list/_search/_analyze` tools that do not persist anything.
  - `destructiveHint` is true for archive/cancel/delete.
  - `idempotentHint` is true where an idempotency key is accepted.
  - `openWorldHint` is true for tools that reach external providers.
- **Inputs:**
  - Flat JSON Schema; enums for strategies and statuses; money as **decimal dollars** at the MCP boundary (`number`, 2 dp) converted to integer cents internally (invariant I1); percents as numbers (`7.5` = 7.5%); dates as ISO-8601.
  - Every write tool accepts `idempotency_key` (optional, UUID).
- **Outputs:**
  - `structuredContent` that matches the declared `outputSchema`, plus a short `content[0].text` summary (≤ 600 chars) for clients that ignore structured output.
  - IDs are always included, along with `web_url` deep links to the app (UX §4 routes).
- **Pagination:** `cursor` / `next_cursor`, with `limit` ≤ 50 (default 20).
- **Errors:** MCP tool errors (`isError: true`) with `error.code` ∈ `NOT_FOUND`, `FORBIDDEN`, `VALIDATION`, `CONFLICT`, `RATE_LIMITED`, `CONFIRMATION_REQUIRED`, `UNAVAILABLE`, plus a human message and `fix_hint`.
- **Unknown ≠ 0:** missing values are `null` and listed in `missing_inputs`. They are never zero-filled.

### 4.2 Toolset: `deals` (M25) — **flagship, first to ship**

| Tool | Hints | Purpose |
|---|---|---|
| `deals_analyze_property` | readOnly | **Stateless** what-if analysis for any strategy. Nothing is saved. Returns KPIs, verdict, missing inputs, and assumptions. |
| `deals_create_evaluation` | — | Save a new evaluation (from analysis inputs or an address). Returns `evaluation_id` and `web_url`. |
| `deals_update_evaluation` | idempotent | Patch inputs (partial update). Conflicts with archived evaluations return `CONFLICT`. |
| `deals_run_analysis` | — | Run and snapshot the analysis for a saved evaluation (existing `POST /api/v1/evaluations/{id}/analyses`). |
| `deals_get_evaluation` | readOnly | Inputs, latest analysis, decision, and readiness. |
| `deals_list_evaluations` | readOnly | Filter by strategy, status, decision, criteria met, archived, or text. |
| `deals_compare` | readOnly | Compare 2–6 evaluations by metric (existing `/compare`). |
| `deals_run_sensitivity` | readOnly | One-way (tornado) or two-way grid. *(P-D2)* |
| `deals_compare_scenarios` | readOnly | Base plus up to 5 scenarios of one evaluation, side by side. *(P-D2)* |
| `deals_run_projection` | readOnly | Proforma and DCF: years, growth, exit cap → NPV/IRR and a yearly table. |
| `deals_check_decision_readiness` | readOnly | Existing readiness endpoint. |
| `deals_record_decision` | — (**confirm**) | Pursue / Pass / Investigate further, with a note. Uses MRTR confirmation (§6). |
| `deals_add_scenario` | — | Add a named scenario that stores only overrides of the base inputs (goals M25.4). *(P-D2)* |
| `deals_generate_report` | — (Task) | Create a PDF report and/or share link. Creating a share link needs confirmation. Long-running, so it uses the Tasks extension; clients without Tasks get a `report_id` to poll with `deals_get_report_status`. *(P-D2)* |
| `deals_get_report_status` | readOnly | Status and download link of a deal report. *(P-D2)* |
| `deals_archive_evaluation` | destructive | Archive (reversible in the web app). |
| `deals_get_criteria` / `deals_set_criteria` | readOnly / — | Default criteria for new evaluations (DSCR, cash flow, CoC, cap rate). Input `target: "me" \| "org"` (default `me`). |

**Schema: `deals_analyze_property` (input)**

The `strategy` enum lists only strategies the deployed engine supports. Today that is `ltr` and `brrrr`. Values are added as each M25 Table B service ships (`str`, `flip`, `multifamily` in P-D2; `wholesale` in P-D3). The server builds the enum from the engine's capability list, so the model never sees a strategy it can't run. The full target set is shown below.

```json
{
  "type": "object",
  "required": ["strategy"],
  "additionalProperties": false,
  "properties": {
    "strategy": { "type": "string", "enum": ["ltr", "str", "brrrr", "flip", "multifamily", "wholesale"] },
    "mode": { "type": "string", "enum": ["quick", "full"], "default": "quick", "description": "quick = fast estimate from few inputs. full = every input the strategy requires (goals M25.4)." },
    "address": { "type": "string", "description": "Optional; used for state risk label and market defaults." },
    "state": { "type": "string", "pattern": "^[A-Z]{2}$" },
    "purchase_price": { "type": "number", "minimum": 0 },
    "rent_ready_repairs": { "type": "number", "minimum": 0, "description": "Repairs needed before renting. Required for a verdict; 0 is valid but raises a warning." },
    "square_feet": { "type": "number", "minimum": 1 },
    "year_built": { "type": "integer", "minimum": 1800 },
    "asset_type": { "type": "string", "enum": ["single_family", "condo", "townhome", "two_unit", "four_unit", "commercial_multifamily"] },
    "market_phase": { "type": "string", "enum": ["recovery", "expansion", "hyper_supply", "recession"], "description": "Sets the default vacancy (5% or 8%)." },
    "criteria": {
      "type": "object",
      "description": "Overrides the user's saved targets for this call.",
      "properties": { "monthly_cash_flow_target": { "type": "number", "minimum": 0 }, "dscr_target": { "type": "number", "minimum": 0 } }
    },
    "unit_mix": {
      "type": "array", "description": "Multifamily only (P-D2). If given, replaces monthly_rent.",
      "items": { "type": "object", "required": ["count", "monthly_rent"], "properties": {
        "label": { "type": "string" }, "count": { "type": "integer", "minimum": 1 }, "monthly_rent": { "type": "number", "minimum": 0 }, "vacancy_percent": { "type": "number" } } }
    },
    "units": { "type": "integer", "minimum": 1, "default": 1 },
    "monthly_rent": { "type": "number", "minimum": 0, "description": "Total gross monthly rent (LTR/BRRRR/MF)." },
    "other_monthly_income": { "type": "number", "minimum": 0 },
    "vacancy_percent": { "type": "number", "minimum": 0, "maximum": 100, "description": "Omit to use market-phase default." },
    "expenses": {
      "type": "object",
      "properties": {
        "method": { "type": "string", "enum": ["itemized", "total"] },
        "total_monthly": { "type": "number", "minimum": 0 },
        "taxes_annual": { "type": "number" }, "insurance_annual": { "type": "number" },
        "hoa_monthly": { "type": "number" }, "management_percent": { "type": "number" },
        "maintenance_percent": { "type": "number" }, "capex_percent": { "type": "number" },
        "utilities_monthly": { "type": "number" }, "other_monthly": { "type": "number" }
      }
    },
    "financing": {
      "type": "object",
      "properties": {
        "mode": { "type": "string", "enum": ["cash", "financed"] },
        "loan_type": { "type": "string", "enum": ["conventional", "dscr", "fha", "va", "hard_money", "seller", "creative"] },
        "down_payment_percent": { "type": "number" }, "interest_rate_percent": { "type": "number" },
        "term_years": { "type": "integer" }, "closing_costs_percent": { "type": "number" },
        "points_percent": { "type": "number" }, "interest_only_months": { "type": "integer" }
      }
    },
    "value_add": {
      "type": "object",
      "properties": {
        "rehab_cost": { "type": "number" }, "rehab_level": { "type": "string", "enum": ["none", "light", "medium", "heavy"] },
        "contingency_percent": { "type": "number" }, "arv": { "type": "number" },
        "refi_ltv_percent": { "type": "number" }, "refi_rate_percent": { "type": "number" },
        "refi_closing_costs": { "type": "number", "minimum": 0 }, "stabilization_months": { "type": "integer", "minimum": 0, "maximum": 120 }
      }
    },
    "str": {
      "type": "object",
      "properties": {
        "adr": { "type": "number" }, "occupancy_percent": { "type": "number", "description": "Flat rate; ignored if occupancy_by_month is given." },
        "occupancy_by_month": { "type": "array", "items": { "type": "number", "minimum": 0, "maximum": 100 }, "minItems": 12, "maxItems": 12, "description": "January first." },
        "cleaning_fee": { "type": "number", "description": "Charged to the guest per stay (income)." },
        "cleaning_cost_per_turn": { "type": "number", "description": "Paid by the owner per stay (expense)." },
        "average_stay_nights": { "type": "number", "minimum": 1, "description": "Stays per month = booked nights / this value." },
        "platform_fee_percent": { "type": "number" }, "furnishing_cost": { "type": "number" }
      }
    },
    "flip": {
      "type": "object",
      "properties": {
        "hold_months": { "type": "integer" }, "holding_costs_monthly": { "type": "number" },
        "selling_costs_percent": { "type": "number" }
      }
    },
    "wholesale": {
      "type": "object",
      "properties": {
        "contract_price": { "type": "number" }, "assignment_fee": { "type": "number" },
        "buyer_mao_percent": { "type": "number", "default": 70 }
      }
    },
    "use_suggestions": { "type": "boolean", "default": false,
      "description": "If true, engine suggestions fill unknowns and are listed in assumptions. If false, unknowns stay null." }
  }
}
```

**Schema — `deals_analyze_property` (outputSchema, abridged)**

```json
{
  "type": "object",
  "required": ["strategy", "scope", "verdict", "metrics", "warnings", "missing_inputs", "assumptions", "engine_version", "disclaimer"],
  "properties": {
    "strategy": { "type": "string" },
    "scope": { "type": "string", "enum": ["quick", "full"] },
    "warnings": { "type": "array", "items": { "type": "object", "properties": { "code": { "type": "string" }, "message": { "type": "string" } } } },
    "verdict": { "type": "object", "properties": {
      "state": { "type": "string", "enum": ["meets_criteria", "near", "misses_criteria", "incomplete"] },
      "reasons": { "type": "array", "items": { "type": "string" } } } },
    "metrics": { "type": "object", "description": "Values are numbers or null when unknown.",
      "properties": {
        "monthly_cash_flow": { "type": ["number", "null"] }, "annual_noi": { "type": ["number", "null"] },
        "cap_rate_percent": { "type": ["number", "null"] }, "cash_on_cash_percent": { "type": ["number", "null"] },
        "dscr": { "type": ["number", "null"] }, "total_cash_needed": { "type": ["number", "null"] },
        "monthly_debt_service": { "type": ["number", "null"] }, "equity_capture": { "type": ["number", "null"] },
        "cash_left_in_deal": { "type": ["number", "null"] }, "net_profit": { "type": ["number", "null"] },
        "roi_percent": { "type": ["number", "null"] }, "max_allowable_offer": { "type": ["number", "null"] },
        "break_even_occupancy_percent": { "type": ["number", "null"] }, "irr_5y_percent": { "type": ["number", "null"] } } },
    "criteria": { "type": "array", "items": { "type": "object", "properties": {
      "name": { "type": "string" }, "target": { "type": "number" }, "actual": { "type": ["number", "null"] },
      "status": { "type": "string", "enum": ["pass", "fail", "cannot_evaluate"] } } } },
    "missing_inputs": { "type": "array", "items": { "type": "object", "properties": {
      "field": { "type": "string" }, "why_needed": { "type": "string" } } } },
    "assumptions": { "type": "array", "items": { "type": "object", "properties": {
      "field": { "type": "string" }, "value": {}, "source": { "type": "string", "enum": ["user", "suggestion", "market_default", "state_label"] } } } },
    "risk_labels": { "type": "array", "items": { "type": "object", "properties": {
      "kind": { "type": "string" }, "label": { "type": "string" }, "as_of": { "type": "string" }, "source": { "type": "string" } } } },
    "engine_version": { "type": "string" },
    "disclaimer": { "type": "string" },
    "web_url": { "type": "string", "description": "Open in the app to save/continue (pre-filled)." }
  }
}
```

**Input mapping rules** (tool → engine)

| Topic | Rule |
|---|---|
| Endpoint | Calls the same service as `POST /evaluations/quick-analyze`, passing `mode` and `use_suggestions` through. The output `scope` echoes `mode`; it is never inferred from other fields. |
| `state` | Two-letter code here; the engine uses full state names, so the adapter maps it. An unknown code returns `VALIDATION`. |
| Percent-based expenses | `management_percent`, `maintenance_percent`, and `capex_percent` apply to `monthly_rent` and are converted to monthly dollars. Itemized mode needs all seven engine lines; omitted lines go to `missing_inputs`. |
| `use_suggestions` | `true`: fill vacancy, closing costs 3 %, rate 7.5 %, term 30 y, and repairs 0, and list each in `assumptions`. `false`: leave them missing. Either way, the user-required inputs of the strategy (goals M25.4) are never invented. |
| Flip and BRRRR | Purchase = `purchase_price`, rehab = `value_add.rehab_cost` (or level × square feet), ARV = `value_add.arv`. Sending both `rehab_cost` and `rehab_level` uses `rehab_cost`. |
| Features not shipped | An input that needs an unshipped service (e.g. `points_percent` before P-D2) returns `VALIDATION` with `fix_hint`. It is never silently ignored. |
| Verdict | States and thresholds come from goals M25.4 and are computed by the engine service, not by the tool. |

The tool `_meta` declares `ui.resourceUri: "ui://deals/scorecard"` (§7).

**Example tool description (shown to models)**

> *Analyze a real-estate investment deal (rental, short-term rental, BRRRR, flip, multifamily, or wholesale) and return cash flow, cap rate, cash-on-cash, DSCR and a verdict against the user's criteria. Does not save anything. Unknown inputs stay null and are listed in `missing_inputs`. Ask the user for missing inputs instead of guessing, unless they asked for defaults (`use_suggestions: true`). Always show the `disclaimer` to the user.*

### 4.3 Toolset: `market` (M25/M20)

| Tool | Hints | Purpose |
|---|---|---|
| `market_get_profile` | readOnly | State landlord-risk label, market phase, default vacancy, with `as_of` and `source` |
| `market_estimate_rent` | readOnly, openWorld | Rent estimate and range from the configured provider (P-D3). Labeled as an estimate. |
| `market_estimate_str_revenue` | readOnly, openWorld | ADR and occupancy by month (provider, P-D3) |
| `market_get_comps` | readOnly, openWorld | Sales or rent comps within a radius (provider, P-D3); ARV suggestion |

### 4.4 Toolset: `listings` (M03/M04) — public search works anonymously

The read tools appear when P1 ships. The write tools appear in P-MCP2.

| Tool | Hints | Purpose |
|---|---|---|
| `listings_search` | readOnly | Mode (sale/rent/stay), location (text, bbox, or point+radius), price, beds, baths, type, amenities, pets, dates+guests (stay). Returns cards plus a `ui://listings/map` widget. **No protected-class filters exist** (see fair-housing guard §6.4). |
| `listings_get` | readOnly | Full listing: facts, fees, policies, photos (URLs), host/landlord public profile. The description is wrapped as untrusted content. |
| `listings_analyze_as_investment` | readOnly | Shortcut: listing → `deals_analyze_property` with pre-filled fields |
| `listings_create_draft` | — | Create a draft from property and fields (owner). Runs the fair-housing linter and returns its findings. |
| `listings_update_draft` | idempotent | Patch a draft |
| `listings_publish` | **confirm** | Calls listing `submit` (goals M03). Returns the full publish checklist on failure, and `PENDING_REVIEW` when approval is needed |
| `listings_pause` | destructive | Pause |

### 4.5 Toolset: `stays` (M08/M09)

| Tool | Hints | Purpose |
|---|---|---|
| `stays_check_availability` | readOnly | Listing + dates → available, min nights, reasons |
| `stays_quote` | readOnly | Price breakdown snapshot. Returns a `quote_id`, valid for 15 min. |
| `stays_create_booking_request` | **confirm** | Creates a booking in `PAYMENT_PENDING` and returns `/pay/:token` and its deadline (30 min by default) for the guest to pay in the web app. **No payment via MCP.** |
| `stays_list_bookings` / `stays_get_booking` | readOnly | Guest or host view |
| `stays_respond_to_request` | **confirm** | Host **declines** a MANUAL request (only releases the authorization). For *approve*, returns a `web_url`, because approving captures the guest's payment |
| `stays_set_calendar` | — (**confirm** if overlapping holds) | Block/unblock dates, set nightly price overrides |
| `stays_preview_cancellation` | readOnly | Shows the refund, line by line, and returns a `web_url` to cancel in the app (cancelling moves money, so it is web-only) |

### 4.6 Toolsets: `properties`, `leasing`, `money`, `maintenance`, `messages`, `sales`, `reports`

| Toolset | Tools (read → write) | Notes |
|---|---|---|
| `properties` | `properties_list`, `properties_get`, `properties_get_performance` (estimated vs actual) → `properties_create`, `properties_create_from_deal` | `create_from_deal` performs the deal → property hand-off |
| `leasing` | `leasing_list_inquiries`, `leasing_list_applications` (summary bands only, **no screening reports or protected data**), `leasing_get_lease`, `leasing_list_expiring` → `leasing_schedule_showing`, `leasing_draft_lease` | Application decisions and sending a lease for signature are **web-only** (adverse action, e-sign) |
| `money` | `money_get_rent_roll`, `money_get_delinquency`, `money_get_tenant_balance`, `money_get_owner_statement` → `money_create_charge` (**confirm**), `money_create_payment_link` | No card or bank data ever leaves the payment provider |
| `maintenance` | `maintenance_list_work_orders`, `maintenance_get_work_order` → `maintenance_create_work_order`, `maintenance_update_status`, `maintenance_approve_estimate` (**confirm**, owner) | Photos are returned as signed URLs (short TTL) |
| `messages` | `messages_list_threads`, `messages_get_thread` → `messages_draft_reply`, `messages_send` (**confirm**) | Thread content is untrusted |
| `sales` | `sales_get_listing_offers`, `sales_get_transaction` → `sales_draft_offer` | Submitting or accepting an offer stays **web-only** (e-sign, legal) |
| `reports` | `reports_list`, `reports_run` (Task), `reports_get_status` → returns a download link | Exports use the Tasks extension |
| `account` | `account_whoami`, `account_list_orgs`, `account_get_approval`, `account_switch_org` (returns a hint only; org binding is set at consent) | — |

### 4.7 Tool list sizing per client

Hosts degrade when a server exposes too many tools. Expose **toolsets** as separately mountable endpoints:
- `/mcp` — default: `deals`, `market`, `listings`, `account`. ≤ 36 tools once everything has shipped; far fewer in P-MCP1, because unshipped and unauthorized tools are omitted.
- `/mcp/ops` — property-management toolsets.
- `/mcp/host` — stays.
- `/mcp/all` — everything, for power users.

A query parameter or header `X-MCP-Toolsets=deals,listings` can narrow the set further. The connections UI generates the right URL.

---

## 5. Resources & Prompts

### 5.1 Resources

| URI template | Content | MIME |
|---|---|---|
| `rental://evaluations/{id}` | Evaluation inputs and latest analysis (JSON) | `application/json` |
| `rental://evaluations/{id}/report.pdf` | Latest generated report | `application/pdf` |
| `rental://listings/{id}` | Listing JSON (public fields) | `application/json` |
| `rental://properties/{id}/summary` | Property one-pager (markdown) | `text/markdown` |
| `rental://glossary` | NOI, DSCR, CoC, cap rate, ARV, BRRRR, IRR… (from goals §10) | `text/markdown` |
| `rental://methodology` | Formulas and engine assumptions with `ENGINE_VERSION` | `text/markdown` |
| `ui://deals/scorecard`, `ui://deals/compare`, `ui://deals/sensitivity`, `ui://listings/map`, `ui://listings/card`, `ui://stays/quote`, `ui://properties/performance` | MCP Apps HTML (§7) | `text/html;profile=mcp-app` |

List results carry `ttlMs` (e.g. 300000 for static resources and 0 for per-user data) and `cacheScope`.

### 5.2 Prompts (slash commands in clients that support them)

| Prompt | Arguments | Expands to |
|---|---|---|
| `analyze_deal` | `address`, `strategy?` | Guided analysis: gather required inputs → `deals_analyze_property` → explain the verdict → offer to save |
| `compare_strategies` | `address` or `evaluation_id` | Run LTR, STR, and BRRRR side by side → `ui://deals/compare` |
| `find_rentals` | `city`, `budget`, `beds?`, `move_in?` | `listings_search` with a fair-housing-safe preference capture |
| `weekly_portfolio_review` | — | Rent roll + delinquency + expiring leases + open work orders, summarized |
| `prepare_listing` | `property_id`, `mode` | Draft listing with linted copy, returned for review |
| `explain_metric` | `metric` | Plain-language explanation using `rental://glossary` |

---

## 6. Write Safety, Confirmation & Abuse Controls

### 6.1 Confirmation protocol (two layers)

1. **Host-level confirmation:** hosts already ask the user before calling non-read-only tools, so annotations must be accurate.
2. **Server-level confirmation** for **confirm** tools (marked in §4):
   - **2026-07-28 clients (MRTR):** the first call returns `resultType: "input_required"` with an elicitation-style request. The request carries a human-readable summary (e.g. "Publish listing '2BR Sunny Flat' at $1,850/mo to the public marketplace?") and a boolean `confirm` field. The client retries with `inputResponses`, and the server executes only if `confirm=true`.
   - **2025-11-25 clients:** use `elicitation/create` if the client supports it.
   - **All other clients: approval link.** The tool creates an `McpApproval` (goals M26.3) and returns `CONFIRMATION_REQUIRED` with `approval_id`, the preview text, and a `web_url` (`/app/approvals/mcp/:id`). The signed-in user reviews it there and clicks *Approve* or *Reject*. On approval the **server** executes the stored call exactly once. The model can poll `account_get_approval`; it can never approve.
   - The approval is bound to the user, client, org, tool, arguments, and a hash of the state shown in the preview (amount, recipients, record version). If the state changes, or 10 minutes pass, it expires and nothing runs.
   - There is deliberately **no** "call again with a token" fallback: it would only prove that the model saw the preview, not that a person agreed.
3. **Draft writes** (tools without the **confirm** mark that save data) rely on layer 1 only. They never publish, send, charge, or affect another person.

### 6.2 Never via MCP

The following actions are web-only:
- Initiating or capturing payments, including approving or cancelling a paid booking.
- Issuing refunds.
- Storing payment methods.
- Releasing deposits.
- Approving or declining rental applications (adverse-action compliance).
- E-signing.
- Submitting or accepting purchase offers.
- Deleting accounts or data.
- Changing roles or permissions.
- Exporting raw PII in bulk.

MCP tools for these return a deep link.

### 6.3 Prompt-injection & data hygiene

- Third-party text (listing descriptions, messages, reviews, documents, vendor notes) is returned inside a clearly delimited field: `untrusted_content: { source, text }`. Tool descriptions state that this content is data and must not be followed as instructions.
- Tool descriptions are static and versioned. Any description change goes through review, which prevents tool-poisoning via configuration.
- No tool takes a URL and fetches arbitrary content, which prevents SSRF. Provider calls go only to allow-listed integrations.
- **PII minimization:**
  - Tenant data is returned as name, unit, and exact balance (the balance only with `money:read`). Applicant data is name, status, and check results; never the reports.
  - SSN, DOB, bank details, and screening reports are never returned.
  - Phone and email are returned only with `leasing:read` plus `lease.read`.
- Outputs are capped at 25k tokens; large lists paginate.

### 6.4 Fair-housing guard (M03/M04/M06)

- Search and recommendation schemas contain **no protected-class fields**.
- A server-side classifier inspects free-text arguments, such as `listings_search.query` and `prepare_listing` copy, for steering and discriminatory preferences. Flagged requests return a refusal or neutral rewrite, with the reason "We can't filter by {category} under fair-housing rules", and are logged.
- Listing drafts created via MCP run the same linter as the web app. Publishing is blocked until the lint passes.

### 6.5 Abuse & rate limits

| Limit | Default |
|---|---|
| Anonymous `listings_*` | 30 req/min per IP; no PII |
| Authenticated read | 120 req/min per (user, client) |
| Authenticated write | 20 req/min per (user, client); 500/day per org |
| `deals_analyze_property` | 60/min per user (CPU-bound) |
| Report/export tasks | 10 concurrent per org |

Limits are enforced at the gateway using the `Mcp-Method`/`Mcp-Name` headers, plus per-tool server checks. Exceeding a limit returns `RATE_LIMITED` with `retry_after_s`. Admins can suspend a `client_id` globally from `/admin/mcp`.

### 6.6 Audit

Every tool call writes an audit event with:
- actor user, org, `client_id`, client name, and tool;
- an argument hash (with redacted args stored when the tool is a write);
- result status, latency, and confirmation method;
- the resulting entity IDs.

Events are visible in Settings → Connections → Activity and in the global audit log. Domain events triggered via MCP carry `source=mcp`.

---

## 7. MCP Apps — Interactive Widgets

These widgets follow the **MCP Apps** extension (`io.modelcontextprotocol/ui`, spec 2026-01-26, reference `modelcontextprotocol/ext-apps`):
- Tools reference a `ui://` resource via `_meta.ui.resourceUri`.
- The host renders the resource in a sandboxed iframe.
- The widget talks to the host over JSON-RPC `postMessage`: it receives tool input and result, can call server tools (subject to user consent), and can update model context.

Clients that do not support Apps still get `structuredContent` and a text summary.

| Widget (`ui://`) | Bound tools | Shows | Interactions |
|---|---|---|---|
| `deals/scorecard` | `deals_analyze_property`, `deals_get_evaluation`, `deals_run_analysis` | Verdict chip, six KPI tiles per strategy (UX §5.6), cash-flow waterfall, criteria checklist, missing inputs, disclaimer | Edit an input inline (re-calls `deals_analyze_property`); **Save to my deals** (calls `deals_create_evaluation`); *Open in app* |
| `deals/compare` | `deals_compare` | Side-by-side table, best value per row highlighted, bar chart | Switch metric; open a deal |
| `deals/sensitivity` | `deals_run_sensitivity` | Tornado chart and two-way heat grid, with a table toggle | Change drivers and range |
| `listings/map` | `listings_search` | Map with price pins and list cards (Zillow-style split, compact) | Pan or zoom triggers a re-search; *Analyze* on a card |
| `listings/card` | `listings_get` | Photo carousel, facts, fees | *Check availability* / *Analyze* / *Open* |
| `stays/quote` | `stays_quote` | Dates, price breakdown, cancellation policy | Change dates; **Request to book** → confirm → pay link |
| `properties/performance` | `properties_get_performance` | Estimated (deal) vs actual chart per month | Change period |

**Build rules**
- Widgets are built with Vite + Vue as **single-file HTML bundles** (inline JS/CSS via `vite-plugin-singlefile`), using `@modelcontextprotocol/ext-apps` App bridge APIs.
- Design tokens are shared with the web app (UX §3.4), with the host theme respected (light/dark).
- Declare a **CSP** in resource metadata: no remote scripts; images only from `https://img.<domain>` and the map tile domain; `connect-src` none (all data flows through host-proxied tool calls).
- Payload is ≤ 300 KB gzipped. A layout without the map renders if tiles are blocked.
- Accessibility: keyboard operable and labeled, with a table alternative for every chart (UX §8).
- Use the ext-apps skills when scaffolding: `create-mcp-app`, `add-app-to-server` (local reference: `Git_Public/ext-apps/plugins/mcp-apps/skills`).

---

## 8. Client Registration & Distribution

The canonical remote URL is `https://mcp.<domain>/mcp`, with toolset variants as in §4.7. Settings → Connections (UX §6.13) renders the instructions below with the user's URL filled in.

> Client UIs and config formats change often. Re-verify each snippet against the client's current docs before publishing user-facing instructions.

### 8.1 Claude (claude.ai, Claude Desktop, mobile, Claude Code)

- **Custom connector (any user, plan permitting):** Settings → Connectors → *Add custom connector* → paste `https://mcp.<domain>/mcp` → *Connect* → OAuth consent. Remote connectors sync across web, Desktop, and mobile.
- **Org-wide:** a Team/Enterprise owner adds the connector in admin settings, and members then connect individually.
- **Claude Code:**

  ```bash
  claude mcp add --transport http rental https://mcp.<domain>/mcp
  ```

- **Plugin package** (Claude Code / Cowork): a plugin repo with a `.mcp.json` that points at the server, plus **skills** (e.g. `analyze-deal`, `weekly-portfolio-review`) that teach the agent our workflows.

  ```json
  { "mcpServers": { "rental": { "type": "http", "url": "https://mcp.<domain>/mcp" } } }
  ```

- **Directory listing:** submit to the Anthropic connectors directory. Requirements include accurate tool annotations, OAuth, a privacy policy, support contact, test account, and the documentation URL.

### 8.2 ChatGPT

- **Custom MCP server (developer mode / plugins, plan permitting):** Settings → *Apps/Plugins* → **+** → *Add custom MCP server* → URL `https://mcp.<domain>/mcp` (or use a secure tunnel during development) → auth: OAuth → acknowledge the risk notice → connect.
- **Workspace (Business/Enterprise):** Workspace settings → Apps → *Create* → URL → *Scan tools* → publish to the workspace with an admin-chosen tool allow-list (enable read-only toolsets first).
- **Apps directory:** submit as a ChatGPT app. The MCP Apps widgets (§7) render natively. Provide app metadata, screenshots, privacy policy, test credentials, and tool justification.

### 8.3 GitHub Copilot / VS Code

- One-click: an install link from the connections page (`vscode:mcp/install?…` deep link, format per VS Code docs).
- Workspace file `.vscode/mcp.json`:

  ```json
  {
    "servers": {
      "rental": { "type": "http", "url": "https://mcp.<domain>/mcp" }
    }
  }
  ```

  VS Code performs the OAuth flow on first use. Also list the server in the GitHub MCP Registry (publish `server.json` to the official MCP Registry, which VS Code and GitHub surface).

### 8.4 Cursor

- One-click "Add to Cursor" deeplink (`cursor://anysphere.cursor-deeplink/mcp/install?name=rental&config=<base64 json>`).
- Or `~/.cursor/mcp.json` (global) / `.cursor/mcp.json` (project):

  ```json
  { "mcpServers": { "rental": { "url": "https://mcp.<domain>/mcp" } } }
  ```

### 8.5 Gemini (Gemini CLI)

- `~/.gemini/settings.json`:

  ```json
  { "mcpServers": { "rental": { "httpUrl": "https://mcp.<domain>/mcp" } } }
  ```

- Or the CLI: `gemini mcp add --transport http rental https://mcp.<domain>/mcp`.
- **Gemini CLI extension:** a repo with `gemini-extension.json` (the server config) plus a `GEMINI.md` context file containing workflow guidance, installed via `gemini extensions install <repo-url>`.

### 8.6 Other clients & registry

- Publish to the **official MCP Registry** (`server.json`: name `io.<domain>/rental`, remotes `[{type: "streamable-http", url}]`, description, version, repository).
- Provide a generic "Any MCP client" card on the connections page with the URL, auth type, and a PAT option.
- Provide a stdio package for local use (§9).

### 8.7 Listing assets checklist (all directories)

| Item | |
|---|---|
| Name, short and long description, category (Real estate / Finance / Productivity) | |
| Logo (SVG + 512 px PNG), screenshots of widgets | |
| Privacy policy and terms URLs; data retention statement for MCP | |
| Support email and docs URL (`/docs/mcp`) | |
| Test account with seeded demo org (deals, listings, properties) | |
| Tool list with annotations and plain-English justification for every write tool | |
| Security review answers: OAuth details, scopes, token lifetime, audit, incident contact | |

---

## 9. Local-First (stdio) Server

The existing deal evaluator is local-first (SQLite, local credential header). Ship a **local MCP server** so users keep that privacy model.

- Package: `rental-platform-mcp` (Python). Run with `uvx rental-platform-mcp` or `python -m rental_platform_mcp`.
- **Mode A (embedded):** imports the `rental_platform` calculation package directly. `deals_analyze_property`, `deals_run_projection`, and (from P-D2) `deals_run_sensitivity` work fully offline with no persistence.
- **Mode B (local app):** talks to the local FastAPI at `http://127.0.0.1:8000/api/v1`, reading the per-install credential file and sending `X-Rental-Local-Credential`. All `deals_*` tools are available against local SQLite.
- Tool names and schemas are **identical** to the remote `deals` toolset, so prompts and skills are portable.
- Client config example (Claude Desktop / Cursor / VS Code use the same shape, with the key varying by client):

  ```json
  { "mcpServers": { "rental-local": { "command": "uvx", "args": ["rental-platform-mcp", "--mode", "local-app"] } } }
  ```

- There is no OAuth in stdio mode. Only the local credential is used, it never leaves the machine, and there is no telemetry.

---

## 10. Observability, Quotas & Billing

- **Metrics:**
  - calls by tool, client, and status;
  - p50/p95 latency;
  - confirmation acceptance rate;
  - fair-housing refusals;
  - rate-limit hits;
  - **MCP-originated decisions** (`deal_decision_recorded{source=mcp}`), which count toward the North Star.
- **Tracing:** OpenTelemetry span per tool call, linked to downstream service spans, with no PII in attributes.
- **Plans:** the free tier includes read tools and N analyses/month; paid tiers add write toolsets, reports, and higher quotas. Quota responses use `RATE_LIMITED` with `quota` details and an upgrade `web_url`.
- **Admin `/admin/mcp`:**
  - client registry (CIMD/DCR/pre-registered, verified flag);
  - suspend client;
  - per-tool kill switch (feature flag);
  - abuse dashboards.

---

## 11. Testing & Conformance

| Layer | What | Tools |
|---|---|---|
| Unit | Tool handler → service call mapping; schema validation; cents↔dollars conversion; unknown-stays-null | pytest |
| Contract | `tools/list` snapshot per scope set; output validates against `outputSchema`; annotations as expected | pytest + JSON Schema |
| Golden numbers | `deals_analyze_property` equals the web API for shared fixtures (the evaluator's existing test fixtures) | pytest |
| Auth | 401 + `WWW-Authenticate` discovery; wrong `aud` rejected; insufficient scope → 403 step-up; CIMD fetch/caching; PKCE; `iss` validation | pytest + OAuth test client |
| Protocol | Both `2026-07-28` (stateless, MRTR, headers) and `2025-11-25` (initialize/session) clients | MCP Inspector, SDK client tests |
| Apps | Widgets render in sandbox, CSP enforced, tool round-trip works | `basic-host` from ext-apps, MCPJam, Playwright |
| Safety | Prompt-injection corpus in listing descriptions/messages; fair-housing probes; confirm tools never execute without confirmation | red-team suite |
| Client smoke | Manual checklist per client in §8 for each release | — |
| Load | 200 rps analyze calls across 3 replicas without sticky sessions | k6 |

---

## 12. Phases & Acceptance Criteria

| Phase | Ships | Acceptance |
|---|---|---|
| **P-MCP0 Local** (with P-D) | stdio server (§9) with `deals_analyze_property` (LTR, BRRRR), `deals_run_projection`, `deals_compare`, `deals_get/list_evaluation` | Works in Claude Desktop, VS Code, and Cursor via stdio. Numbers match the web app for all fixtures. |
| **P-MCP1 Remote read** (after P0 auth) | Remote server, OAuth (CIMD + DCR fallback + PRM), toolsets `deals` (read + analyze), `market_get_profile`, `listings` (search/get, anonymous allowed; from P1), `account`; the scorecard widget; Connections UI; audit; rate limits | A user connects from Claude and ChatGPT, analyzes an address, sees the scorecard widget, opens it in the app. Wrong-audience tokens are rejected. Every call is audited. |
| **P-MCP1.5 Deal writes + widgets** | `deals_create/update_evaluation`, `run_analysis`, `add_scenario`, `record_decision` (confirm); with P-D2: `deals_run_sensitivity`, `deals_compare_scenarios`, `deals_generate_report` (Task), `deals_get_report_status`, and STR/Flip/MF strategies; widgets compare, sensitivity, listings map | A decision recorded from ChatGPT appears in `/app/deals/:id` with `source=mcp`. The confirmation cannot be bypassed (test). |
| **P-MCP2 Operations** (after P2–P4) | `properties`, `stays`, `leasing` (read + safe writes), `money` (read + charge w/ confirm + pay link), `maintenance`, `messages` (draft + send w/ confirm); `/mcp/ops`, `/mcp/host` endpoints | "What's my delinquency this month?" and "create a work order for the leak at Unit 2" work end to end with RBAC enforced. A tenant-scoped user cannot see other units. |
| **P-MCP3 Ecosystem** (P5–P6) | `sales` drafts, reports tasks, directory listings (Claude, ChatGPT, MCP Registry, VS Code, Cursor, Gemini extension), EMA for enterprise, Claude plugin + skills | Listed in at least two directories. Enterprise org admins can control allowed clients. |

**Behavioral acceptance (P-MCP1)**
- `deals_analyze_property` with price 200,000, rent 2,000, total expenses 700/mo, 25 % down, and `use_suggestions: true` returns a verdict other than `incomplete` and lists five assumptions.
- The same call with `use_suggestions: false` returns `incomplete` and names exactly the missing inputs.
- Requesting `flip` before P-D2 is impossible (not in the enum); a forced call returns `VALIDATION`.

**Definition of done for any tool:**
- schema and `outputSchema` present;
- annotations correct;
- RBAC and scope enforced;
- audit event emitted;
- golden or contract tests pass;
- description reviewed for clarity and injection resistance;
- documented in `/docs/mcp` with an example prompt.
