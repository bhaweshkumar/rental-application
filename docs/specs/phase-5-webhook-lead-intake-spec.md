# Phase 5 Webhook Lead Intake Specification

## Status

Proposed on 2026-12-24 after owner scoping answers (see Decisions). This is
subproject 5d of Phase 5. Subproject 5e (notifications) is separate and depends
on the lead marker defined here.

## Problem and Goals

Feature 8 wants leads from tools such as Zapier or Make.com to arrive in the app
as incomplete evaluations. This subproject adds one authenticated inbound
endpoint, a secret the owner manages in Settings, duplicate-safe creation and a
lead marker. It is the only Phase 5 piece that accepts inbound traffic, so
defaults are closed: no secret means no intake.

## Scope

### In scope

- `POST /api/v1/webhooks/leads` (the intake) and owner routes to generate, rotate
  and delete the intake secret.
- A Webhook section on the Settings page, a "Lead" tag in My Properties and a
  read-only lead details block on the Property step.

### Out of scope

- Any tunnel, public hosting, TLS termination or port opening. The endpoint
  listens where the backend already listens. Reaching it from a sender is the
  owner's responsibility.
- Automatic provider lookups (5b stays click-only), unread badge and
  notification list (5e), signature (HMAC) schemes, hosted-mode intake, updating
  existing evaluations, a new activity event type, contact database columns,
  estimated equity and motivation fields.

## Decisions (owner, 2026-12-24)

| ID | Decision | Alternatives rejected |
| --- | --- | --- |
| D-1 | Localhost only. The owner brings any tunnel. | Built-in tunnel; polling an external inbox |
| D-2 | Shared secret in a request header, stored locally in an owner-only file. | HMAC body signature; secret in the URL |
| D-3 | A repeat delivery id and a repeat address are skipped; nothing existing changes. | Delivery id only; merge into existing |
| D-4 | No automatic enrichment. A lead arrives unenriched; the owner clicks Look up. | Auto-enrich with a second opt-in; auto-apply |
| D-5 | Address required. Facts and contact are optional. | Address only; full Feature 8 list |
| D-6 | Contact name, phone and notes are stored on the lead, never in logs. | Reject contact fields; dedicated columns |
| D-7 | 5e stays separate; 5d only marks leads. | Merge 5e into 5d |

Rulings I made, open to correction:

- **No activity event.** `activity_events` has a CHECK constraint on event type;
  a new type needs an Alembic migration. The lead marker lives in the evaluation
  instead, so Alembic head stays `0001_initial_schema`.
- **Payload facts equal the CSV import fields** (D-4 of the CSV spec): no ARV,
  rehab or financing values.
- **Local mode only.** Hosted mode returns 403.
- **Browser requests are refused.** A request carrying an `Origin` header is
  rejected, so a web page cannot post to the endpoint.
- **No rate limiter.** A 256-bit secret is not guessable and the body is capped;
  a flood by a holder of the secret is accepted risk, recorded below.

## Requirements

- REQ-531 (closed by default): hosted mode returns 403 `WEBHOOK_LOCAL_ONLY`. In
  local mode with no secret configured, every intake request returns 401
  `WEBHOOK_UNAUTHORIZED`, the same response as a wrong secret, so the response
  does not reveal whether a secret exists. The intake never calls
  `get_current_user`, because senders cannot supply the local credential; it
  authenticates only by the secret.
- REQ-532 (secret): the owner generates the secret in the app
  (`secrets.token_urlsafe(32)`). It is shown once in the response, stored in
  `~/.rental-platform/webhook.key` (mode 0600, directory rules of REQ-514 in the
  provider settings spec, overridable with `provider_config_dir`), and compared
  with `secrets.compare_digest`. Generating again replaces it (rotation);
  deleting disables intake. State responses carry `configured` and a hint of the
  last 4 characters, never the secret. Owner routes require the normal local
  credential and origin check.
- REQ-533 (request rules): the sender posts JSON with header `X-Webhook-Secret`
  and optional `X-Delivery-Id` (1 to 128 printable ASCII characters). Body at most
  64 KB (413). Content type other than `application/json` returns 415. A request
  with an `Origin` header returns 403 `WEBHOOK_BROWSER_ORIGIN`.
- REQ-534 (payload): required `address` (at most 300 characters). Optional
  `state`, `asset_type`, `sq_ft`, `year_built`, `purchase_price`, `monthly_rent`,
  `annual_property_taxes`, `annual_insurance`, `monthly_hoa` with the CSV import
  value rules (numbers or strictly numeric strings, no negatives, field limits,
  blank or null means unknown, never 0), and `contact_name` (100), `contact_phone`
  (40), `notes` (1,000). An unknown field returns 422 with the generic name `unknown_field`
  (sender key text is never echoed). 422 bodies name known fields, never values.
- REQ-535 (create): a valid, non-duplicate payload creates one evaluation named
  after its address, status Analysis, using the same creation path and
  `scoped_zero=False` as the CSV import, and returns 201 with
  `{id, status: "created"}`. Unknown stays unknown.
- REQ-536 (duplicates): a repeat `X-Delivery-Id` for an existing lead returns 200
  `{id, status: "duplicate_delivery"}` with the original id. A normalized
  address matching an existing evaluation (archived included, same owner) returns
  200 `{status: "duplicate_address"}` without an id, and creates nothing. Two
  concurrent identical deliveries create at most one evaluation.
- REQ-537 (lead marker): the evaluation stores
  `other_details["lead"] = {source: "webhook", received_at (UTC), delivery_id?,
  contact_name?, contact_phone?, notes?}`. It is excluded from the editable view
  (no revision bump), from snapshots and from decisions. The list returns
  `lead_received_at` (no contact data). The detail view returns `inputs.lead`.
  Archiving and status changes keep it.
- REQ-538 (privacy): logs, errors and activity never contain the secret, delivery
  id, contact values or notes. Preserved raw bodies are not written.
- REQ-539 (UI): Settings gets a Webhook section: state, endpoint path, a
  Generate or Rotate button (secret shown once with a copy button and a warning
  that it cannot be shown again), a Delete button, and a note that the app does
  not expose itself publicly. My Properties rows with a lead show a "Lead" tag.
  The Property step shows a read-only "Lead details" block. All controls have
  accessible names and focus handling. Rotate (when a secret exists) and Delete ask
  for confirmation in a dialog before acting, because they stop the old secret at
  once (Phase 33 audit H5 D3). A failed consent save reverts the checkbox, and
  removing the key or turning consent off clears the shown test and lookup
  results (D1, D2).

## Financial and data constraints

- Lead values are sender-supplied, unverified and shown as entered. They are not
  estimates. Incomplete evaluations stay incomplete until the owner finishes the
  steps; verdict and the decision gate are unchanged.
- No migration, no new dependency, no `ENGINE_VERSION` or `schema_version`
  change.

## Failure modes

| Failure | Behavior |
| --- | --- |
| No secret, wrong secret, missing header | 401 `WEBHOOK_UNAUTHORIZED`, identical body |
| Hosted mode | 403 before any secret check |
| Sender retries after a timeout | Same `X-Delivery-Id` returns the original id |
| Same property from two sources | Second is `duplicate_address`, nothing changes |
| Key store unsafe | 500 `PROVIDER_STORE_UNSAFE` on owner routes; intake returns 401 |
| Secret leaks | Owner rotates; the old secret stops working at once |

## Testing and validation

Route tests: hosted 403, no secret 401 equals wrong secret 401, constant-time
compare used, Origin rejected, size 413, content type 415, each payload rule,
unknown field, create with unknown staying unknown, delivery and address
duplicates, concurrent identical deliveries, lead excluded from revision,
snapshot and list contact data, secret and contact absent from logs
(`caplog`), key file mode 0600, rotation invalidates the old secret, owner
routes require the local credential. Vitest for the Settings section, tag and
Lead details. E2E spec written, not run.

## Risks and open questions

- Flood by a secret holder creates many evaluations; mitigation is rotation. A
  rate limit can be added later without a contract change.
- A tunnel the owner opens makes the endpoint public; the secret is then the only
  control. Settings text says so.
- [Assumption] Zapier and Make.com can send a custom header and a JSON body.
- [Assumption] Numeric strings are common in these tools, so they are accepted.

**Confidence:** High on rules; Medium on sender compatibility (not tested against
a real sender).
