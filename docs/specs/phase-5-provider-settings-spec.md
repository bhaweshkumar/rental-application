# Phase 5 Provider Settings and Lookup Preview Specification

## Status

Approved by the owner on 2026-12-24 after scoping answers (see Decisions), for
subproject 5a. Subproject 5b (enrichment and external ARV) builds on this one.

## Problem and Goals

Feature 9 calls for an external property-data source behind an abstraction
layer, with the key stored locally and a clear failure path. The Feature 9 text
names RealtyMole; that API is legacy and RentCast is its successor
[Evidence: developers.rentcast.io, third-party catalogs]. This subproject adds a
Settings page, a provider interface with one RentCast client, informed opt-in
consent, and a lookup preview that shows standardized results. It saves nothing
into an evaluation (that is 5b).

## Scope

### In scope

- Local-only key storage, a per-provider consent switch, test connection.
- A provider interface and a RentCast client for property records, long-term
  rent estimate and value estimate.
- A lookup preview with standardized results and mapped errors.
- A Settings page in the Vue app.

### Out of scope

- Pre-filling or changing any evaluation, ARV suggestions, caching or storing
  provider data, background or automatic calls, other providers, usage
  counting, hosted-mode support.

## Decisions (owner, 2026-12-24)

| ID | Decision | Alternatives rejected |
| --- | --- | --- |
| D-1 | RentCast behind a small provider interface. Tests use fixtures only. | Interface with no live client |
| D-2 | The key lives in an owner-only (mode 0600) file outside the repository and database. No API ever returns it; the UI shows only "saved" and the last 4 characters. | Environment variable only; database column |
| D-3 | Consent is a per-provider switch, off by default, naming exactly what is sent (the property address) and that calls count against the user's quota. Each lookup repeats the notice. Turning it off blocks all calls. | Consent implied by saving a key |
| D-4 | 5a delivers Settings, test connection and a lookup preview that saves nothing. | Settings only |

Rulings I made, open to correction:

- Provider settings work only in local mode. In hosted mode every provider route
  returns 403 `PROVIDER_LOCAL_ONLY`; hosted deployment has its own gate.
- Nothing returned by the provider is stored, so no caching or retention terms
  are engaged. The RentCast documents I read state no caching or storage terms
  [Evidence: pages read; the security and pagination pages were not read, so
  this is unconfirmed].
- The base URL is fixed in code (`https://api.rentcast.io/v1`), HTTP redirects
  are not followed, and requests time out after 10 seconds.
- `httpx` (already pinned in `backend/requirements.txt` under "Testing") becomes
  a runtime dependency; no new package.
- The provider's home-owner association fee is not standardized because its
  period is not stated in the documents I read.

## Requirements

- REQ-511 (storage): `GET /api/v1/providers/rentcast` returns `configured`,
  `key_hint` (last 4 characters for keys of 16 or more characters, last 2 for shorter keys, or null), `consent` (boolean) and
  `consent_updated_at`. `PUT .../key` accepts `api_key` (8 to 200 printable ASCII characters, `^[\x21-\x7e]{8,200}$`) and writes it atomically to a file with mode 0600 in a directory
  with mode 0700, default `~/.rental-platform/`, overridable by the setting
  `provider_config_dir`. `DELETE .../key` removes it. The key never appears in
  any response, log, error message or snapshot. A key file that fails the same format, is not a regular file owned by the
  current user, is a symlink, or has group or other permissions is treated as
  unavailable. Writes never chmod a pre-existing directory and refuse a symlinked,
  foreign-owned or group/other-writable one (500 `PROVIDER_STORE_UNSAFE`).
- REQ-512 (consent): `PUT .../consent` with `allowed` true or false is stored
  with a timestamp in the same directory (mode 0600). Default is false. Saving
  or removing a key does not change consent. No provider call occurs while
  consent is false.
- REQ-513 (gating): test and lookup return 409 `PROVIDER_NOT_CONFIGURED` with no
  key and 409 `PROVIDER_CONSENT_REQUIRED` without consent, before any network
  call. In hosted mode all provider routes return 403 `PROVIDER_LOCAL_ONLY`.
- REQ-514 (interface): a `PropertyDataProvider` interface with
  `property_facts(address)`, `rent_estimate(address)` and
  `value_estimate(address)`, each returning a standardized result or a mapped
  error. Results are dataclasses whose every provider-sourced field is optional;
  unknown is null, never 0. `source` is "RentCast" and `retrieved_at` is a UTC
  timestamp.
- REQ-515 (standardized results): property: `formatted_address`, `property_type`
  (the provider's text), `bedrooms`, `bathrooms`, `square_feet`, `year_built`,
  `lot_size`, `latest_annual_property_tax` with its `tax_year`. Rent and value:
  `estimate`, `range_low`, `range_high`, `comparable_count`. The range is
  labeled as the provider's stated confidence interval, never as a guarantee.
- REQ-516 (errors): provider outcomes map to fixed codes: `not_found` (404),
  `invalid_address` (400), `auth` (401), `forbidden_or_billing` (403),
  `rate_limited` (429), `timeout` (timeout or 504), `provider_error` (other 5xx),
  `network` (connection failure) and `unexpected_response` (a 200 whose body does
  not parse). Messages are fixed text; provider bodies are never forwarded.
  Nothing is retried automatically.
- REQ-517 (test connection): `POST .../test` makes one provider request and
  returns `{ok, code}`; the UI states it uses one request from the user's quota.
  [Assumption] A 404 `not_found` on the fixed sample address means the provider
  accepted the key, so it reports `ok: true` with `code: not_found`; a 400
  `invalid_address` on the sample address reports `ok: false`.
- REQ-518 (lookup preview): `POST .../lookup` with `address` (5 to 300
  characters after trimming, no control characters) makes up to three provider
  requests (property, rent, value) and returns one section per request, each
  `available`, or unavailable with a code from REQ-516. One failed section does
  not hide the others, except that after `auth`, `forbidden_or_billing`,
  `rate_limited`, `network` or `timeout` the remaining sections are marked
  unavailable with the same code and no further request is made. Provider
  response bodies over 1 MB map to `unexpected_response`. The response saves nothing and changes no evaluation.
- REQ-519 (UI): a Settings page reachable from the main navigation with: key
  entry (password field, no autofill), save and remove, the consent switch with
  the full notice, test connection, and the lookup preview with the per-lookup
  notice ("sends this address to RentCast and uses up to 3 requests"). States
  are announced to assistive technology; errors show the fixed messages;
  unavailable values read "Unavailable", never 0.
- REQ-520 (non-regression and privacy): existing routes and the manual workflow
  are unchanged and work with no key and no consent. Tests make no live network
  call. The address and key are never logged.

## Constraints and risks

- No migration; Alembic head stays `0001_initial_schema`; no calculation change.
- [Evidence] RentCast documents a 20 requests per second limit, a 50-request
  free plan, billing only for 200 responses, no hard usage cap, and the
  `X-Api-Key` header. [Assumption] The overage fee and the current paid tiers are
  unconfirmed.
- [Evidence] The documents show an inconsistency in the default `compCount`
  (stated 15, schema 5); the client sets it explicitly to 5.
- A TLS-inspecting proxy can make provider calls fail with a certificate error;
  that surfaces as `network` and is fixed through the standard `SSL_CERT_FILE`
  environment variable, not by disabling verification.
- Provider values are estimates for decision support, not appraisals or
  guaranteed figures.

## Testing and validation

Fixture-based client tests for every mapped status and a malformed body;
storage tests for file modes, atomic write, unsafe-permission rejection and
no-key-in-response/log; consent and gating order; hosted-mode 403; no network
call when gated; the lookup with one failing section; Vitest for the Settings
page states.

**Confidence:** High on rules; Medium on provider terms and pricing.
**Open questions:** none blocking.
