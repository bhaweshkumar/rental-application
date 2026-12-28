# Phase 27 Market Page and MarketDataProvider Adapters Specification

## Status

Approved by agent review under the owner's delegation of 2026-12-28 (the owner can overturn it); implemented, pending acceptance (e2e partly run). It builds on `phase-5-provider-settings-spec.md` (key, consent, gating, error codes) and `phase-5-enrichment-arv-spec.md` (provenance labels, "apply" never silent). It adds one read-only endpoint and fills the `/app/market` placeholder. It adds no migration, no dependency and no second provider.

## Problem and Goals

`/app/market` (nav id `deals-market`, `workspaceNav.ts` line 37, status `planned`) renders `ModulePlaceholderView`. Provider data today is reachable only through the Settings lookup preview and the Analysis-step suggestions [Evidence: code read]. `PropertyDataProvider` (`backend/app/services/providers/base.py`) has no field that says what a figure is (rent vs value), its period, or how fresh it is beyond `retrieved_at` [Evidence: code read].

Goals:

1. A `MarketDataProvider` interface whose every figure carries kind, unit, period, source and as-of.
2. A Market page that shows those figures for an address the owner types, labeled on every figure.
3. Market figures never change a user input; the only path into a deal stays the existing Phase 5 "apply" action.
4. A decided, justified caching approach.

## Scope

### In scope

- `MarketDataProvider` interface and a `RentCastMarketAdapter` that wraps the existing `RentCastProvider` (no second HTTP client).
- `POST /api/v1/market/lookup` (local mode only, same gates as Phase 5) returning labeled figures.
- Bounded in-process TTL cache (D4); explicit refresh.
- `/app/market` page: address form, figures with labels, states for no key, no consent, offline, error, stale.
- Nav status of `deals-market` from `planned` to `live`.
- Permitted minimal change to Phase 5 (`backend/app/routers/v1/providers.py`): the `DELETE /key` and `PUT /consent` handlers (only when consent becomes false) and the `PUT /key` handler (a replaced key invalidates cached figures from the old key; decision: clear, since the account may differ) call one `market_cache.clear()` hook after their existing success path. No other edit to those routes.

### Out of scope

- Other providers, market-trend or neighborhood series, saved searches, background or scheduled refresh, bulk lookup.
- Any database table, migration or stored provider data; any change to calc, evaluations, snapshots or `ENGINE_VERSION`.
- Changing Phase 5 routes (`/providers/rentcast/*`) beyond the one permitted hook below; their responses and tests stay unchanged.
- Hosted-mode support (every route returns 403 `PROVIDER_LOCAL_ONLY`).

## Users and Scenarios

- **Owner, no key:** opens Market, sees "Add a RentCast key in Settings" with a link; no request is made.
- **Owner, key but no consent:** sees the consent notice and a link to Settings; no request is made.
- **Owner looks up an address:** sees rent estimate, value estimate and property facts, each with "RentCast, as of <date>" and the provider range where given.
- **Owner offline:** sees a fixed `network` message; if a cached result exists for the address it is shown, marked "Cached, as of <date>".
- **Owner compares to inputs:** reads the figures beside their own deal inputs elsewhere. This phase adds no apply control on Market; the only path into a deal stays the existing Phase 5 action in the Analysis step.

## Assumptions and Decisions

| ID | Decision | Alternatives | Basis |
| --- | --- | --- | --- |
| D1 | `MarketDataProvider` is a new Protocol: `market_figures(address) -> MarketSnapshot`. `RentCastMarketAdapter` composes `RentCastProvider` and maps its `PropertyFacts` and `Estimate` results. `PropertyDataProvider` is untouched. | Extend `PropertyDataProvider`; a second client | Phase 5 routes and tests stay stable; one HTTP client keeps the Phase 5 security posture (fixed base URL, no redirects, 1 MB cap) |
| D2 | Every figure is a `MarketFigure`: `key`, `label`, `value` (number or null), `unit` (`usd`, `usd_per_month`, `sqft`, `count`, `year`), `period` (`monthly`, `annual`, `point_in_time`, or null), `range_low`, `range_high`, `as_of` (UTC), `source` ("RentCast"), `kind` (`provider_estimate` or `provider_record`). Unknown is null, never 0. | Bare numbers | AGENTS.md: units and periods explicit; unknown vs 0 distinct |
| D3 | `as_of` is the retrieval time (`retrieved_at`), not a provider valuation date. The UI says "retrieved <date>". [Assumption] RentCast responses give no stated valuation date in the documents read in Phase 5; if one exists, a later change may add it. | Invent a valuation date | Do not claim freshness the provider did not state |
| D4 | Cache: in-process dict, TTL 24 hours, at most 50 entries (oldest evicted), keyed by the lowercase whitespace-normalized address. Not persisted: it is lost on restart. **No table, no migration, no file.** | Cache table + Alembic migration; file cache under `~/.rental-platform` | See trade-off below |
| D5 | Refresh is explicit: `refresh: true` bypasses the cache and counts as a provider call. Nothing refreshes in the background. | Auto refresh on page open | Phase 5 forbids background calls; quota protection |
| D6 | Request budget: a lookup makes up to 3 provider requests (as Phase 5). [Assumption] A per-process soft guard of 20 uncached lookups per hour returns 429 `MARKET_LOCAL_LIMIT` with fixed text, to protect the free plan; the number is a guess and lives in one constant. | No guard | RentCast pricing and the free-plan size (Phase 5 cited 50 requests) are unverified, so a lookup can burn up to 3 of them |
| D7 | The lookup does not use a saved deal's data; the address is typed by the owner on the page. No deal is read or written. | Prefill from deal | Keeps the page read-only and the address send explicit |
| D8 | Rate and cost figures shown in the UI are only the request counts (up to 3 requests per lookup). No dollar cost is displayed. [Assumption] Pricing unverified. | Show dollar cost | Cannot state what is unverified |

### Cache trade-off (D4)

| Option | Pros | Cons | Cost | Complexity | Reversibility |
| --- | --- | --- | --- | --- | --- |
| A. In-memory TTL (chosen) | No schema, no stored third-party data, no retention terms engaged, simple tests | Lost on restart; one process only | None | Low | Easy |
| B. Cache table + migration | Survives restart; auditable | Stores provider data whose terms Phase 5 could not confirm [Assumption]; needs a migration, retention and delete UI; address stored at rest | Migration + purge job | High | Hard |
| C. File cache in config dir | Survives restart; no migration | Provider data and addresses at rest in a new file type; atomic writes and permissions work (`settings_store.py` patterns) | Moderate | Medium | Medium |

Choice: A. The only benefit of B and C is surviving a restart; a single-user local app can re-fetch once per restart. Phase 5 deliberately stored no provider data; A keeps that. Revisit if quota pain is real.

## Functional Requirements

### REQ-2801: MarketDataProvider interface and figures

- Behavior: `market_figures(address)` returns `MarketSnapshot(address_used, figures, retrieved_at, source)` or raises `ProviderError` (existing codes, existing fixed messages). Figures: rent estimate (`usd_per_month`, `monthly`, with range), value estimate (`usd`, `point_in_time`, with range), plus provider records: bedrooms, bathrooms, square feet, year built, lot size, latest annual property tax (`usd`, `annual`, with its tax year in `label`).
- `as_of` derivation: the adapter stamps each section (property record, rent estimate, value estimate) with the `retrieved_at` of the request that produced it; each figure's `as_of` is its section's `retrieved_at`. `MarketSnapshot.retrieved_at` and the response top-level `as_of` are the oldest `as_of` among available figures (the conservative freshness), so a partly cached result never looks fresher than its oldest part. A response with no available figure has `as_of: null`.
- Acceptance criteria: each figure has all D2 fields; figures from sections fetched at different times carry different `as_of`; top-level `as_of` equals the minimum figure `as_of`; a missing provider field yields `value: null`, never 0; a fixture with rent present and value missing returns the rent and a null value figure; no figure lacks `as_of` or `source`; the Protocol has no RentCast import outside the adapter.

### REQ-2802: Lookup endpoint and gating

- Behavior: `POST /api/v1/market/lookup` body `{address, refresh?}`; address rules as Phase 5 REQ-518 (5 to 300 characters trimmed, no control characters). Order: hosted-mode 403 `PROVIDER_LOCAL_ONLY`, authentication, 409 `PROVIDER_NOT_CONFIGURED`, 409 `PROVIDER_CONSENT_REQUIRED`, cache, local limit (D6), provider. A cache hit never consults or increments the limit.
- Acceptance criteria: each gate returns its status and code and makes no provider call (fake client asserts zero calls); response carries `cached` (boolean), `as_of`, and the figures; hosted mode never reaches provider code. A warm cache hit succeeds with the counter at 20 and leaves the counter unchanged. The 21st uncached lookup in a rolling hour returns 429 `MARKET_LOCAL_LIMIT` with zero provider calls. The counter counts one per lookup that reaches the provider stage: refresh lookups count; partial and fully failed lookups count (they spent provider requests); gate rejections (403, 409, 400) and cache hits do not. A 429 `MARKET_LOCAL_LIMIT` response does not count.

### REQ-2803: Partial results and errors

- Behavior: as Phase 5 REQ-518, one failed request marks only its figures unavailable with a REQ-516 code; after `auth`, `forbidden_or_billing`, `rate_limited`, `network` or `timeout` the remaining requests are skipped with the same code. A partial result is cached only for the sections that succeeded; a fully failed lookup is never cached.
- Acceptance criteria: fixture with 404 on rent and 200 on value returns value plus an unavailable rent with `not_found`; a 429 on the first request makes zero further requests; a failed lookup leaves the cache unchanged.

### REQ-2804: Cache behavior

- Behavior: per D4 and D5. A cached hit makes zero provider calls and returns the original `as_of` with `cached: true`. `refresh: true` bypasses the cache and replaces it on success. Entries older than 24 hours are not served. Deleting the key or turning consent off clears the cache.
- Acceptance criteria: second identical lookup makes no provider call; address differing only in case or spacing hits the same entry; 51st distinct address evicts the oldest; an injected clock past 24 hours forces a provider call; removing the key, replacing the key, or turning consent off empties the cache; Phase 5 provider route responses and existing tests are otherwise unchanged; no cache file or table exists (test lists the config directory and the schema).

### REQ-2805: Offline and error serving

- Behavior: when the provider call fails with `network` or `timeout` and an unexpired cached entry exists, the response returns the cached figures with `cached: true` and `stale_reason` equal to the failing code (`"network"` or `"timeout"`); `stale_reason` is null otherwise. The UI labels both "Cached, as of <date>; RentCast could not be reached" (timeout text: "did not answer in time"). With no cache it returns the fixed error for that code. Partial cache plus failure: sections present and unexpired in the cache are served from cache (`cached: true`, original `as_of`); sections not cached show `unavailable` with the failure code in `sections`; if no section is cached the fixed error is returned. Other codes (`auth`, `forbidden_or_billing`, `rate_limited`, `not_found`) never serve stale and return their error; cached sections are kept.
- Acceptance criteria: fake network failure and fake timeout failure each with a warm cache return figures and `stale_reason` `network` and `timeout` respectively; partial cache (rent cached, value not) plus failure returns rent from cache and value unavailable with the code; `auth` failure with a warm cache returns the error, not stale figures; with a cold cache returns the `network` message; an expired entry is never served as stale.

### REQ-2808: Concurrency

- Behavior: [Assumption] the app runs one uvicorn worker, so process memory is shared by all requests. The cache and the hourly counter sit behind one `threading.Lock` (sync routes run in a thread pool). Identical concurrent lookups (same normalized address, no warm cache) are serialized per address so the second waits and then hits the cache: one provider request set, not two. The lock is not held across unrelated addresses' provider calls beyond what the per-address serialization needs. With more than one worker the cache and limit are per worker; that is accepted and documented.
- Acceptance criteria: test runs N concurrent identical lookups against a fake client and asserts one provider request set and N identical responses; concurrent distinct lookups never exceed the 50-entry bound or the counter limit; counter increments are not lost under concurrency.

### REQ-2806: Market page

- Behavior: `/app/market` shows an address field, the per-lookup notice ("sends this address to RentCast and uses up to 3 requests"; "a refresh uses up to 3 more"), a Look up button and a Refresh button (only after a result). States: no key, no consent, loading, partial, error, offline-cached, empty (`not_found`). Each figure row shows label, formatted value, unit and period words ("per month", "per year"), the range as "provider range", and "RentCast, retrieved <date>". Unavailable shows "Unavailable", never 0 or a blank. The footer states these are estimates for decision support, not appraisals. Frontend computes no money and no derived ratios (ADR-6); it only formats server values. Statuses are announced through a live region.
- Acceptance criteria: Vitest for every state; each rendered figure contains its source and date text; a null value renders "Unavailable"; no `$0` appears for a null; keyboard-only operation; route test `/app/market` keeps name `module-deals-market`; `workspaceNav` status is `live`.

### REQ-2807: Market never replaces inputs

- Behavior: the lookup endpoint and page read no deal and write no deal. No Market figure is applied automatically anywhere. Phase 5 apply stays an explicit per-field user action with provenance (Phase 5 enrichment REQ-522).
- Acceptance criteria: test saves a deal, runs a lookup, reads the deal back and asserts it is byte-identical; no Market request body or route accepts a deal id; the page has no control that writes a deal in this phase.

## Non-Functional Requirements

### NFR-2801: Security and privacy

- Behavior: reuse `ProviderSettingsStore` and the Phase 5 client limits (fixed base URL, no redirects, 10 s timeout, 1 MB body). The key, address and provider bodies are never logged or placed in an error text. The cache holds addresses and figures in process memory only and is never written to disk, snapshots or logs.
- Acceptance criteria: log-capture test over a lookup, a refresh and each error shows neither key nor address; response and error bodies never include the key; static test that the market module imports no file or database writer.

### NFR-2802: Offline and non-regression

- Behavior: with no key, no consent, or no network, every other route and page works as before; Settings lookup unchanged.
- Acceptance criteria: existing Phase 5 provider tests pass unchanged; no test makes a live network call.

### NFR-2803: Accessibility

- Behavior: label-field association, live-region announcements, target size per `--target-min` (Phase 13), no color-only state.
- Acceptance criteria: component tests assert labels and `role="status"`; e2e is authored by the builder but run only by the owner's isolated config.

## Errors, Data, and State

- Response shape: `{address_used, cached, stale_reason, as_of, source, figures: [MarketFigure], sections: [{name, status: available|unavailable, code}]}`. Codes are the REQ-516 set plus `MARKET_LOCAL_LIMIT` (429).
- Data: no tables, columns, constraints, indexes or downgrade. Alembic head is unchanged (`0002_deal_strategy`). Builders must not add a migration for this phase; if a persistent cache is wanted later it needs a new spec naming the schema.
- State: process memory only (cache, hourly counter, locks); all reset on restart.

## Financial Constraints

- Formulas: none; no calculation.
- Units and periods: rent is USD per month; value is USD at a point in time; property tax is USD per year; areas are square feet.
- Defaults and benchmarks: none changed; no market figure becomes a default.
- Estimate and disclaimer requirements: provider estimates and ranges are labeled as estimates, not appraisals or guaranteed values.

## Testing

Backend (fixtures only, fake clock, fake client factory): adapter mapping incl. nulls; every gate and order; partial and total failure; cache hit, key normalization, TTL, eviction, clear on key delete or consent off; offline stale serve; local limit; log capture; deal-unchanged test. Frontend Vitest: all page states and labels. Run `cd backend && pytest tests/` and the frontend commands from AGENTS.md; report exact output.

## Risks

| Risk | Mitigation |
| --- | --- |
| RentCast terms or pricing differ from what Phase 5 read [Assumption] | In-memory cache stores nothing at rest; request counts shown, no dollars; revisit before any persistence |
| Free plan burned by refresh clicks | Explicit refresh only; D6 guard; notice states request count |
| Stale cache read as current | `as_of` and "Cached" label on every figure; 24 h TTL |
| Retrieval time mistaken for valuation date | D3 wording "retrieved" |
| Owner assumes Market values feed the deal | REQ-2807; footer text; no write path |
| Cache lost on restart surprises owner | Documented in the page note; one refetch |

**Confidence:** High on interface, gating and cache choice; Medium on provider pricing, limits and terms (all [Assumption]).
**Open questions:** none blocking for the six review items; whether the 20-per-hour guard (D6) is wanted at all; whether to show a valuation date if RentCast provides one.
