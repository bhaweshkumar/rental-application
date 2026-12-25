# Phase 5 Provider Settings Implementation Plan

**Goal:** Local key storage, consent, a provider interface with a RentCast
client, and a lookup preview, without saving anything into evaluations.

**Spec:** `docs/specs/phase-5-provider-settings-spec.md` (REQ-511 to REQ-520).

## Global constraints

- No migration, no calculation change, no new package. `httpx` is already
  pinned; move it from the "Testing" group to a runtime group in
  `backend/requirements.txt` (same version).
- Tests use `httpx.MockTransport` through an injectable client factory; no test
  makes a live call. Never put a real or realistic key in a fixture or doc.
- Never touch `backend/rental_platform.db`; never run Playwright or stop servers
  on :8000 and :5173.
- The key and the address are never logged, returned, or placed in errors.

## Tasks

1. **Backend (REQ-511 to REQ-518, REQ-520).** Add the setting
   `provider_config_dir` to `backend/app/config.py`. New
   `backend/app/services/providers/` with `base.py` (`PropertyDataProvider`,
   result dataclasses, error-code enum), `rentcast.py` (client: fixed base URL,
   `X-Api-Key`, 10 s timeout, no redirects, `compCount=5`, response parsing,
   status mapping) and `settings_store.py` (atomic 0600 write inside a 0700
   directory, read with permission check, consent file). New router
   `backend/app/routers/v1/providers.py` registered under `/providers/rentcast`
   with the routes in the spec; each route first checks local mode (403) and the
   existing auth dependency. Tests: `backend/tests/test_provider_settings.py`
   and `test_rentcast_client.py` per the spec's Testing section.
2. **Vue (REQ-519).** API functions and types in `frontend/src/api/client.ts`;
   `SettingsView.vue` plus route `/settings` and a navigation link in
   `AppShell.vue`; components for the key, consent and lookup sections as needed.
   Vitest for each state: not configured, saved (hint only), consent off, test
   success and failure codes, lookup with mixed section results, hosted-mode
   message, and "Unavailable" never 0.
3. **Docs and e2e.** Write (do not run) `frontend/e2e/phase5-provider-settings.spec.ts`
   with a mocked provider route; update `frontend/README.md`,
   `docs/plans/README.md`, `docs/specs/README.md`, and note the RentCast
   successor fact in `docs/specs/feature-9-data-integration-strategy.md`.

## Review focus

The key never leaves the server (responses, logs, exceptions, test output);
permissions 0600/0700 and unsafe-mode rejection; no network call while gated;
consent default off and independent of the key; mapped errors never forward the
provider body; unknown stays null; hosted mode blocked.
