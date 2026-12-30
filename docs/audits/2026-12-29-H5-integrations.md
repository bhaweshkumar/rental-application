# H5 Audit: Integrations, providers, webhooks (2026-12-29)

Audit only. No code or tests changed. Specs read: `docs/specs/phase-5-provider-settings-spec.md`, `phase-5-webhook-lead-intake-spec.md`, `phase-27-market-data-adapters-spec.md`. Code read: `backend/app/routers/v1/providers.py`, `webhooks.py`, `backend/app/services/providers/{settings_store,rentcast}.py`, `lead_intake_service.py`, `frontend/src/views/SettingsView.vue`, `frontend/src/api/client.ts`.

## Verified working

Tests run (existing only):
- `cd backend && /Users/bhawesh.kumar/LocalProjects/Personal/rental-application/backend/.venv/bin/python -m pytest tests/test_provider_settings.py tests/test_webhook_lead_intake.py tests/test_rentcast_client.py tests/test_market.py -q` result: 107 passed, 15 warnings.
- `cd frontend && NODE_USE_SYSTEM_CA=1 npx vitest run src/views/__tests__/SettingsView.spec.ts` result: 14 passed.

Verified by code read (and covered by those tests where named):
- Hosted mode: `_local_only` runs before auth on both routers (providers.py:31, webhooks.py:32), so hosted mode returns 403 and never reaches key code.
- Owner isolation: provider routes require `get_current_user`; webhook owner routes require it per route (webhooks.py:45,50,61). Intake runs as `LocalPrincipal` owner. The app is single-user local mode, so "isolation" is the local-mode gate plus auth.
- Outbound SSRF: there is no user-supplied URL anywhere. RentCast base URL is a constant (rentcast.py:10), `follow_redirects=False`, 10 s timeout, 1 MB response cap, only 200 bodies read. Address is a query param, not a URL. SSRF checks (localhost, private IP, schemes) are not applicable.
- Key validation: `KEY_RE` `[\x21-\x7e]{8,200}` rejects whitespace-only, spaces and control chars (settings_store.py:16) and is applied on read too (line 88).
- Address validation: trimmed, 5 to 300 chars, no control chars (providers.py:67-73). Whitespace-only fails after strip.
- Secret storage: file mode 0600 in a 0700 dir, symlink/ownership/permission checks, O_NOFOLLOW read, atomic write with fsync (settings_store.py:26-71). Key never returned; only a hint. No logging in provider code (grep for log calls found none).
- Webhook secret returned once with `Cache-Control: no-store` (webhooks.py:52); UI clears it on unmount and on delete.
- Webhook auth: `secrets.compare_digest`, runs even with no key (webhooks.py:110); 401 body is uniform. Origin header rejected (403), content type 415, 64 KB cap enforced on header and stream (413), bad payload 422 names fields only, `X-Delivery-Id` validated, duplicate delivery and address are idempotent, concurrency serialized by lock. Covered by `test_constant_time_compare`, `test_origin_size_and_content_type`, `test_concurrent_identical_deliveries_create_one`.
- Gating order on test and lookup: 409 PROVIDER_NOT_CONFIGURED then 409 PROVIDER_CONSENT_REQUIRED, zero provider calls; lookup stops after a quota-burning failure code (providers.py:139).
- UI: busy flag disables buttons during requests (double submit); Look up disabled when address under 5 chars; key input is `type=password`, cleared after save; live region announces results; focus moves to the secret after generate and to Generate after delete; fixed error texts keyed by code; hosted, load-error and webhook-load-error states exist.

## Defects fixed

none: audit only

## Defects not fixed

| # | Sev | Location | Defect and failure scenario |
|---|-----|----------|-----------------------------|
| D1 | Medium | `SettingsView.vue:104,191` | Consent toggle is `:checked` bound but not reverted on failure. If PUT /consent fails (500 store unsafe, network), the checkbox stays in the new visual state while `state.consent` is unchanged. User sees "allowed" when the server says not allowed, or the reverse. Scenario: config dir permissions bad, user ticks consent, error shows, box stays ticked. |
| D2 | Medium | `SettingsView.vue:99,104,116` | Stale data after state change: `result` (lookup) and `testResult` are not cleared on key removal, key replace or consent off. Provider figures from a revoked consent stay on screen, and "Connection works" persists after the key is removed. |
| D3 | Medium | `SettingsView.vue:131,256` | Rotate and Delete secret have no confirmation. One click (or accidental Enter/Space on the focused button) kills the old secret at once and silently breaks live Zapier/Make integrations (spec confirms old secret stops at once). Reverse is impossible. |
| D4 | Low | `SettingsView.vue:41-45,141` | New secret is rendered in the DOM until route change; no timeout or manual dismiss. A shoulder-surfer or screen share sees it. Copy failure path tells user to select manually, but the `<code>` is `tabindex=-1` only, no select-all affordance. |
| D5 | Low | `SettingsView.vue:182-183` | API key input is not trimmed. A pasted key with a trailing space or newline passes the client length check and fails server `KEY_RE` as 422; the UI shows the raw server message `e.message` (`fail`, line 62) instead of a fixed text. Message content is pydantic-derived, not secret, but is untidy. |
| D6 | Low | `providers.py:79` vs `webhooks.py:42` | Hint rules differ. Provider key under 16 chars shows last 2 chars, else last 4. Webhook always shows last 4. Not a leak for 43-char generated secrets; for short provider keys (8 chars) 2 chars is 25% of the key. Acceptable but inconsistent. |
| D7 | Low | `webhooks.py:91-97` | Every intake scans up to 10000 deals and normalizes each address under a process-wide lock, on a thread. A sender with the secret (or a buggy retry loop) can hold the lock and degrade the whole local API. Spec accepts "no rate limiter" (D-spec line 58, 145), so this is a risk not a spec breach. |
| D8 | Low | `webhooks.py:110` | `compare_digest` on different lengths returns early, leaking length only. Secret length is fixed and public in practice (43). Informational. |
| D9 | Low | `SettingsView.vue:243` | Webhook load failure shows an alert with no retry; a transient error requires a page reload. Provider section loads regardless, so partial state is silent otherwise. |
| D10 | Info | `webhooks.py:99-100` | Duplicate-address response returns `{"status":"duplicate_address"}` with 200 and no id, while duplicate-delivery returns an id. Senders cannot correlate. Matches code intent; not checked against spec wording. |

## Improvement suggestions (ranked)

1. S: Revert the consent checkbox to `state.consent` on failure (D1), and clear `result` and `testResult` whenever key or consent changes (D2).
2. S: Add a confirm step for Rotate and Delete secret (D3), for example PrimeVue ConfirmDialog.
3. S: Trim the key input before the length check and send; map 422 to a fixed message (D5).
4. S: Add a "Hide secret" button and auto-clear the secret after a short time (D4).
5. S: Retry button for webhook-load failure (D9).
6. M: Replay hardening for webhooks: make `X-Delivery-Id` optional-but-recommended in docs, or add optional HMAC plus timestamp header (spec defers HMAC). Today a captured request with no delivery id and a changed address replays freely; with the same address it is deduped by address only.
7. M: Index delivery ids or cap the intake scan; add a simple local rate limit (D7).
8. S: Unify key-hint rule (D6).
9. S: Add frontend tests for consent failure revert, stale result, and the Rotate path accessibility.

## What was not verified

- No live run in a browser; no e2e (Playwright) run; no keyboard-tab-order or screen-reader check (a11y findings are from template reading only).
- Frontend `type-check`, `lint`, `build` and the full backend suite were not run (only the four backend files and the one vitest file above).
- `ProviderSettingsStore` permission behavior on non-macOS/Windows not checked.
- Hosted-mode behavior tested only by reading code, not exercised.
- `client.ts` generic 401 handling not read in detail; behavior on an expired local session in Settings is unverified.
- Market lookup (`routers/v1/market.py`) and the Analysis-step provider suggestions are out of this audit's file scope.
- Webhook non-ASCII header values and HTTP/1.1 chunked bodies not exercised.
- Line numbers are from the worktree at commit 1d7fcb3.
