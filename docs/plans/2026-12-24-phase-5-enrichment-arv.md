# Phase 5 Enrichment and External ARV Implementation Plan

**Goal:** Let the investor apply individual provider suggestions to an
evaluation, with recorded provenance.

**Spec:** `docs/specs/phase-5-enrichment-arv-spec.md` (REQ-521 to REQ-529).

## Global constraints

- No migration, no calculation change, no `ENGINE_VERSION` change, no new package.
- Tests use `httpx.MockTransport`/fixtures only; never a real key; provider config
  dir in `tmp_path` (the autouse isolation fixture exists).
- Never touch `backend/rental_platform.db` or `~/.rental-platform`; never run
  Playwright or stop servers on :8000 and :5173.
- The address and key are never logged or returned.

## Tasks

1. **Backend (REQ-521 to REQ-524, REQ-529).** Add `asset_type_suggestion` to the
   standardized property result and the lookup response
   (`backend/app/services/providers/`). Add `ProviderSourceEntry` and the
   `provider_sources` input group in `backend/app/models/schemas/evaluations.py`;
   store live entries in `other_details["provider_sources"]` in `apply_inputs`
   with the mismatch check against the post-update field values (422, nothing
   stored); drop stale entries on save; expose live entries in
   `detail_inputs_view` and the saved-only snapshot `inputs`. Tests in
   `backend/tests/test_evaluation_provider_sources.py` per the spec's Testing
   section.
2. **Vue (REQ-525 to REQ-528).** Extend `frontend/src/api/client.ts` types;
   add a suggestions panel component on `PropertyStep.vue` (visible only with key
   and consent, saved address required, not on archived evaluations); apply
   through the evaluation store's normal save with the matching `provider_sources`
   entry; a small source-label component used on Property, Income, Expenses and
   Value-add steps. Vitest for each state in the spec's Testing section.
3. **Docs and e2e.** Write (do not run)
   `frontend/e2e/phase5-enrichment.spec.ts` with a mocked provider route; update
   `frontend/README.md`, `docs/plans/README.md`, `docs/specs/README.md`.

## Review focus

A provider value is never saved without the explicit click; provenance cannot
attach to a value other than the applied one; stale labels never show; ARV is
never labeled after-repair; multi-unit rent never applies silently; the manual
flow and decision gate are unaffected; no auto calls on load, save or create.
