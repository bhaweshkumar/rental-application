# Phase 5 Webhook Lead Intake Implementation Plan

**Goal:** Authenticated, duplicate-safe webhook intake that creates incomplete
evaluations marked as leads.

**Spec:** `docs/specs/phase-5-webhook-lead-intake-spec.md` (REQ-531 to REQ-539).

## Global constraints

- No migration, no new dependency, no calculation change, no `ENGINE_VERSION`
  change. Alembic head stays `0001_initial_schema`.
- Reuse the CSV import's value parsing, `EvaluationInputs`, `normalize_address`,
  `_create_deal` and `apply_inputs(scoped_zero=False)`; reuse the provider key
  store's safety rules (`ProviderSettingsStore`, provider name `webhook`).
- Tests must isolate `PROVIDER_CONFIG_DIR` to `tmp_path`. Never touch
  `~/.rental-platform`, `backend/rental_platform.db`, or the servers on :8000
  and :5173. Never run Playwright or `test:e2e`. Dummy secrets only.
- Logs, errors and 422 bodies carry field names only.

## Tasks

1. **Backend secret and intake (REQ-531 to REQ-538).** New
   `backend/app/routers/v1/webhooks.py`, registered like the other v1 routers,
   and `backend/app/services/lead_intake_service.py`. Owner routes under
   `get_current_user`: `GET /webhooks/lead-intake`, `POST /webhooks/lead-intake/secret`,
   `DELETE /webhooks/lead-intake/secret`. Intake `POST /webhooks/leads` with no
   `get_current_user`. Delivery dedupe scans the owner's deals for
   `other_details.lead.delivery_id` (same 10,000-row cap as address dedupe), and
   concurrent identical deliveries need a guard (for example a per-delivery-id
   process lock plus re-check) with a test. Extend the evaluation list item with
   `lead_received_at` and the detail with `inputs.lead`; exclude `lead` from
   `editable_view` and snapshots. Tests in
   `backend/tests/test_webhook_lead_intake.py` per the spec Testing section.
2. **Vue (REQ-539).** Webhook section in `SettingsView.vue`, `Lead` tag in
   `PropertiesView.vue`, read-only Lead details block on the Property step, client
   functions in `frontend/src/api/client.ts`. Vitest for each.
3. **Docs and e2e.** Write (do not run) `frontend/e2e/phase5-webhook-lead.spec.ts`;
   update `frontend/README.md`, `docs/plans/README.md`, `docs/specs/README.md`.
