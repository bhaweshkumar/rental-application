# Phase 24 Estimated vs Actual Specification

## Status

Implemented, pending acceptance (e2e partly run: only `phase24-actuals.spec.ts` through an isolated config). Approved by agent review under the owner's delegation of 2026-12-28 (the owner can overturn it). It adds new tables and a migration, allowed under the owner's held-item scoping answers of 2026-12-27 (`docs/plans/2026-12-25-platform-roadmap.md`). It is a behavior change: new API, new screen, new stored data. It builds on the decision loop (`2026-12-22-vue-redesign-slice-2-spec.md`, ADR-7) and reuses its `expected_revision` and `ResponseEnvelope` conventions.

## Problem and Goals

Today the app stops at the decision. After the owner acquires a property there is nowhere to record what the property really earns and costs, so the underwriting is never checked against reality [Evidence: code read; no table or route holds post-acquisition figures: `backend/app/models/db/` has deals, snapshots, verdicts, activity events, reports only].

Goals:

1. Record actual monthly income and expense lines for a deal, per calendar month.
2. Compare each month, and the year to date, with the underwriting (the saved analysis), with all variance math in the backend.
3. Keep "not recorded" distinct from an explicit 0 on every line.
4. Show it on a new tab next to History on the deal.

## Scope

### In scope

- Two new tables and one migration (`0003`), SQLModel models, a repository and a service in the framework-free calc layer for variance.
- Four endpoints under `/api/v1/evaluations/{id}/actuals`.
- Frontend: route `deal-actuals` (`/app/deals/:id/actuals`), a tab beside History, and a view with a month list, an entry form and a comparison table.
- Behavior when the deal is archived, deleted, or its analysis is edited.
- Unit, API, migration (throwaway SQLite) and frontend tests.

### Out of scope

- Tenant, lease, payment or bank-feed data; imports of statements or CSV; receipts and attachments (the attachments item is a separate spec).
- Strategies other than LTR (D3); per-unit or per-tenant splits; daily or weekly periods.
- Taxes, depreciation, loan amortization schedules, appreciation or equity actuals.
- Editing the underwriting from the actuals screen; any change to `ENGINE_VERSION`, formulas or defaults.
- Charts beyond a table with a simple variance indicator; export or print of actuals.
- A decision or verdict derived from actuals (no "re-score the deal").
- No new dependency.

## Users and Scenarios

- **Owner after closing:** opens the deal, taps Actuals, adds "2027-01" with rent collected and the month's bills, and sees each line against the underwriting for that line.
- **Owner with partial data:** knows rent and taxes but not utilities yet; leaves utilities blank (unknown), enters 0 for HOA because there is none. The totals say they are partial.
- **Owner after re-underwriting:** edits the analysis; past months still compare against the baseline they were first recorded against, and the owner can move the baseline to the latest analysis on purpose.
- **Owner reviewing an archived deal:** reads actuals, cannot change them.

## Assumptions and Decisions

| ID | Call | Reason |
| --- | --- | --- |
| D1 | Data model: a header table `deal_actuals` (one row per deal; holds `revision` and the pinned baseline snapshot) and a month table `deal_actual_months` (one row per deal and month; one nullable cents column per line). Money is stored as integer cents. | The header carries the optimistic-lock `revision` and the baseline without touching `deals.revision` (which counts assessment changes and must not move when actuals change). Integer cents match `round_to_cents` and avoid float drift. [Assumption] Cents suffice; no sub-cent bill is recorded. |
| D2 | Line items mirror `ProformaExpenses`-style engine inputs, converted to monthly: income `rent`, `other_income`; operating expenses `property_taxes`, `insurance`, `hoa`, `property_management`, `maintenance`, `utilities`, `other_expenses`; plus `debt_service` (mortgage principal and interest actually paid). The engine inputs `annual_property_taxes` and `annual_insurance` are divided by 12 for the baseline only; the owner enters the month's real amount. | Names track `domain.py` `ExpenseInputs` (`annual_property_taxes`, `annual_insurance`, `monthly_hoa`, `monthly_property_management`, `monthly_maintenance_reserve`, `monthly_owner_paid_utilities`, `monthly_other_expenses`) so each line has a baseline. Maintenance is a reserve in the engine and an actual spend here; the UI labels it "Maintenance and repairs" and notes the difference. [Assumption] One `other_expenses` line is enough for v1. |
| D3 | LTR only. A deal whose `strategy` is not `ltr` gets 422 `ACTUALS_UNSUPPORTED_STRATEGY` on writes; reads return an empty set. | Flip and Wholesale have no monthly operating model; STR has different lines (`monthly_supplies`, and so on). [Assumption] The owner's acquired deals are LTR first; other strategies need their own line sets later. |
| D4 | Any non-deleted deal may hold actuals regardless of `status`; no gate on `closed`. The UI shows the tab for every saved deal. | There is no endpoint that marks a deal acquired in this codebase [Assumption: verified only by reading `routers/v1/deals.py` and `evaluations.py` for status writes; the plan re-checks]. Gating on a status the owner cannot set would block the feature. |
| D5 | Unknown vs 0: every line column is nullable. `NULL` is "not recorded"; `0` is an explicit zero. The API sends `null` and `0` distinctly; an omitted field in a PUT body is treated as `null` (a PUT replaces the whole month). | Project rule: unknown and explicit 0 stay distinct. |
| D6 | Baseline: the header pins `baseline_snapshot_id` = the deal's latest `analysis_snapshots` row at the first successful month write. Variance always compares against that pinned snapshot's payload, never against live `deal_data`. `POST .../actuals/rebaseline` moves the pin to the latest snapshot. If the deal has no snapshot yet (never saved an analysis), writes return 409 `NO_BASELINE`. | Snapshots are immutable (`analysis_snapshots` rejects update and delete), so history cannot silently change under recorded months. Editing the analysis creates a newer snapshot; the owner chooses when to compare against it. [Assumption] Pinning beats always-latest because a mid-year re-underwrite would otherwise rewrite every past variance. |
| D7 | Baseline per line, read only from the pinned snapshot payload `P` (keys verified against `analysis_history.py` and `evaluation_service.inputs_view`; `V` = `P.inputs.evaluation`, `M` = `P.results.evaluation.metrics`, each metric `{state, value}`, usable only when `state == "available"`). Vacancy applies to rent and other income alike in the engine (`verdict_service.py`: EGI = (rent + other income) x 12 x (1 - vacancy_pct/100)), so: `rent` = `V.income.monthly_rent` x (1 - `V.income.vacancy_pct`/100); `other_income` = `V.income.monthly_other_income` x (1 - `V.income.vacancy_pct`/100); the two sum to `M.effective_gross_income.value` / 12. Expense lines (only when `V.expenses.mode == "itemized"`): `property_taxes` = `V.expenses.annual_property_taxes` / 12; `insurance` = `V.expenses.annual_insurance` / 12; `hoa` = `monthly_hoa`; `property_management` = `monthly_property_management`; `maintenance` = `monthly_maintenance_reserve`; `utilities` = `monthly_owner_paid_utilities`; `other_expenses` = `monthly_other_expenses`. `debt_service` = `M.noi.value` / 12 - `M.monthly_cash_flow.value` (the snapshot holds neither `annual_debt_service` nor `monthly_payment`; the engine defines cash flow as (NOI - annual debt service) / 12 [Evidence: `verdict_service.py` evaluation block]). Totals: see D9. | Actual income is cash collected, so the like-for-like baseline is post-vacancy income, split by line with the engine's own vacancy rule. The frontend never derives these. [Assumption] `M.noi` and `M.effective_gross_income` are annual and `M.monthly_cash_flow` is monthly, as the engine computes them; the plan confirms on a real saved payload and a test pins it. |
| D7a | Unknown vs 0 on the baseline side. A line baseline is `null` (unknown) only when its source key is absent or JSON `null` in `V` (a new evaluation stores `null` for lines never entered, `build_new_profile`; an explicit entered 0 is stored 0 and is a known baseline of 0), when `V.income.vacancy_pct` is null (rent and other income), or when its metric is not `available`. When `V.expenses.mode` is not `itemized` (`monthly_total`, `annual_total`; the engine's opex-only entry), all seven expense line baselines are `null`; only the expense total has a baseline (D9). | The engine dataclass defaults are 0.0, but the snapshot inputs are built from the stored profile, where never-entered expense lines are `null`; the spec relies on that stored `null`, not on the defaults. [Assumption] A legacy payload with 0.0 filled for never-entered lines reads as an underwritten 0; the plan checks real payloads and a test pins both cases. |
| D8 | Variance is computed in the backend, in a new framework-free module `backend/app/services/calc/actuals_service.py`. Per line: `variance_cents = actual_cents - baseline_cents`, where `baseline_cents = round_to_cents(baseline_dollars)` is rounded once, last, from the engine float; `variance_pct = variance_cents / abs(baseline_cents) * 100`, rounded half-even to two decimals with `Decimal`, `null` when baseline is `null` or 0 or actual is `null`. The denominator is the absolute baseline so the sign always means "actual above underwriting" even when the baseline is negative (NOI and cash flow can be). Sign: positive means actual is higher than the underwriting. The API also returns `favorable: true/false/null`: income-like lines and totals (`rent`, `other_income`, `total_income`, `noi`, `cash_flow`) are favorable when actual is higher; expense-like lines and totals (the seven operating lines, `total_expenses`, `debt_service`) are favorable when actual is lower; `null` at zero variance or unknown. | AGENTS.md: explicit units, zero denominators, round at the end. Reuses `round_to_cents` from `profit_first_service.py` (half-even). |
| D8a | Rounding reconciliation with roadmap answer C21 to C24 ("existing engine conventions win; half-up applies only where new cents storage converts"). Input never rounds: money input is parsed exactly (REQ-2501) and limited to two decimals, so dollars to cents is exact and no half-up or half-even choice arises on storage. The only rounding is the baseline float to cents, which uses the existing `round_to_cents` (half-even) because that engine convention wins. | Without this, a reviewer could fail the half-even test or the half-up reading. [Assumption] The owner accepts half-even for the baseline conversion; the two modes differ only at an exact half cent. Overturn by owner call (Risks). |
| D9 | Totals per month (backend only): `total_income` = rent + other income; `total_expenses` = sum of the seven operating lines; `noi` = total income - total expenses; `cash_flow` = noi - debt service. Each total sums only recorded lines and carries `complete: bool` (true only if every contributing line is non-null). A total with no recorded contributing line is `null`. Baseline of a total is like-for-like: the same formula over the lines recorded in that month (a null actual line contributes nothing to actual or baseline), so a partial actual is never compared with the full baseline; if any recorded line has an unknown baseline (D7a) the total baseline is `null`. Exception: when expense mode is not `itemized`, `total_expenses` has no per-line baseline; its baseline is the full `V.expenses.totals` figure (monthly_total as is, annual_total / 12; `M` annual operating expenses is not in the snapshot), and it, `noi` and `cash_flow` show variance only when the actual total is `complete`, otherwise their variance is `null` (the baseline is still returned). Year-to-date rows sum the recorded months of one calendar year with the same rule applied per line (YTD baseline for a line sums only months where that line's actual is recorded) and per total (YTD total baseline is the formula over those per-line YTD sums); `months_recorded` is returned. | Treating unknown as 0 would flatter or punish the result silently, and a partial actual against a full baseline would show false savings. A `complete=false` flag lets the UI label it "Partial". |
| D9a | Amendment 2026-12-28 (owner request): in a month's line table, a line with no recorded actual still returns its own underwritten amount as `baseline` (never `null` for that reason), with `actual`, `variance` and `variance_pct` `null`; the UI shows the amount under Underwritten and "Not recorded" under Actual and Variance. Totals and year-to-date rows are unchanged: they stay like-for-like over recorded lines (D9). | The Underwritten column answers "what did I plan for this line", independent of whether the month is recorded. A baseline is `null` only for D7a reasons. |
| D10 | Period key: `period` is the string `YYYY-MM` (UTC calendar month, no day), unique per deal. Future months beyond the current month are rejected (422 `PERIOD_IN_FUTURE`). Months before the deal's `created_at` month are allowed. | A month is the unit the owner reconciles. [Assumption] No future entry; budgets are the underwriting's job. |
| D11 | Concurrency: `expected_revision` in every write body is the header's `revision`. A first write (no header yet) must send `expected_revision: 0`. Mismatch returns 409 `REVISION_CONFLICT` with `expected_revision` and `current_revision`, the same shape as `_revision_error` in `evaluations.py`. Each successful write bumps the header revision by 1. | Same convention as save and decision. A distinct revision keeps `deals.revision` clean. |
| D12 | Archive and delete: archived deal -> reads allowed, writes (PUT, DELETE, rebaseline) return 409 `EVALUATION_ARCHIVED` (existing code in `_archived_error`). Unarchiving restores writes. A soft-deleted deal (`status=deleted`) returns 404 like other evaluation routes. Archiving never touches actuals rows. | Matches "archiving never touches revision, snapshots, or decisions" in `_set_archived`. |
| D13 | Analysis edited: no effect on stored actuals or on the pinned baseline (D6). The screen shows "Compared with analysis revision N" from the pinned snapshot's `assessment_revision`, and a notice with a Re-baseline button when a newer snapshot exists. | Predictable history; the owner stays in control. |
| D14 | No activity-feed event for actuals writes in v1. | `ActivityEventType` is tied to the decision loop; extending its enum is an extra migration surface. [Assumption] The owner does not need an audit trail of bookkeeping edits; add later if wanted. |
| D15 | Migration guardrails (roadmap answers): the spec names tables, columns, constraints, indexes and downgrade (see Errors, Data, and State); builders test only against a throwaway SQLite file; `down_revision` is the single current head (`0002` today; [Assumption] it is still the head at build time, else the plan rebases); builders never run Alembic against `~/.rental-platform`; the owner applies it. | Roadmap "Held-item scoping answers". |
| D16 | Frontend: a "Actuals" tab after "History" in the deal tab set, route `deal-actuals`, view `ActualsView.vue`, Pinia store or composable following the History view's pattern. The frontend formats money (`formatCurrency`) and percent; it computes no variance, totals or favorable flag (ADR-6). The form sends dollars as the user typed them; the backend converts to cents. | ADR-6. [Assumption] A dollars-in, cents-stored API boundary keeps the form simple; the response also returns dollars (two decimals) so the UI never converts. |

## Functional Requirements

### REQ-2501: Record a month

- Behavior: `PUT /api/v1/evaluations/{id}/actuals/{period}` upserts one month for a saved LTR deal (D2, D5, D10, D11).
- Acceptance criteria:
  - Body: `expected_revision` (int >= 0) plus the ten line fields, each a non-negative money value or `null`; omitted equals `null`. Response `ResponseEnvelope` with the month, its comparison (REQ-2503) and the new `revision`.
  - First write on a deal creates the header (revision 1) and pins the baseline (D6); a second PUT to the same period replaces that month and bumps revision to 2.
  - A value of `0` is stored as 0 and returned as 0; an omitted or `null` field is stored `NULL` and returned `null` (tested for all ten lines).
  - Money parse rule: each field accepts a JSON number or a numeric string and is parsed as an exact `Decimal` from its literal text, never through binary float arithmetic; it is valid only if it is finite, non-negative, has at most two decimal places after dropping trailing zeros (`12.50` is valid), and is at most `99,999,999.99`. Anything else returns 422 with the field name (no silent rounding of input). Tests: `12.345` returns 422; `0.1` stores 10 cents; `19.99` stores 1999 cents (not 1998); `-0.01` and `100000000.00` return 422.
  - Invalid `period` format (`2027-13`, `2027-1`) returns 422 `INVALID_PERIOD`; a future month returns 422 `PERIOD_IN_FUTURE`.
  - Non-LTR strategy returns 422 `ACTUALS_UNSUPPORTED_STRATEGY`; no snapshot returns 409 `NO_BASELINE`; wrong `expected_revision` returns 409 `REVISION_CONFLICT` and writes nothing; another user's deal or unknown id returns 404.

### REQ-2502: List and read actuals

- Behavior: `GET /api/v1/evaluations/{id}/actuals` returns the header (`revision`, baseline info), all months newest first, and the year-to-date rows (D9).
- Acceptance criteria:
  - A deal with no actuals returns `success: true` with `revision: 0`, `months: []`, `baseline: null` (not 404).
  - Each month carries its ten lines (`null` kept as `null`), its totals with `complete` flags, and its comparison.
  - Works on an archived deal (D12); returns 404 for a deleted or foreign deal.
  - `baseline` holds `snapshot_id`, `assessment_revision`, `created_at` and `newer_available: bool`.

### REQ-2503: Variance is computed in the backend

- Behavior: every comparison figure is produced by `actuals_service.py` (D7, D8, D9).
- Acceptance criteria:
  - For each of the ten lines and the four totals the comparison returns `actual`, `baseline`, `variance`, `variance_pct`, `favorable`, all in dollars with two decimals (percent with two decimals).
  - Rounding (D8a): input is exact to two decimals so storage conversion never rounds; baseline `1234.565` dollars is rounded once via `round_to_cents` and a test pins half-even (123456 cents); variance equals actual cents minus baseline cents exactly (no float residue, for example a baseline built from 0.1 + 0.2 style engine floats).
  - Baselines (D7, D7a): a test with a real-shape payload checks every line and total baseline against the keys in D7 (rent and other income split by vacancy; debt service from NOI and monthly cash flow). A key that is `null` gives a `null` baseline and `variance = null`; an explicit `0.0` key gives baseline 0 (known), `variance_pct = null` because the denominator is 0. A non-itemized expense mode gives `null` line baselines and a total-only expense comparison.
  - Negative baseline: baseline cash flow `-500.00` and actual `-200.00` gives `variance = 300.00`, `variance_pct = 60.00` (denominator `abs(baseline)`), `favorable = true`.
  - `baseline = 0` or `null` gives `variance_pct = null` with no exception; `actual = null` gives `variance = null` and `variance_pct = null`, never a variance against 0.
  - `actual = 0` against a non-zero baseline gives `variance = -baseline` and `variance_pct = -100.00`.
  - `favorable` (D8): true for `rent`, `other_income`, `total_income`, `noi`, `cash_flow` above baseline and for the seven operating lines, `total_expenses` and `debt_service` below baseline; false for the reverse; `null` at zero variance or unknown. Tested for one income-like, one expense-like, `noi`, `cash_flow` and `debt_service`.
  - Totals follow D9: a total is `null` if no contributing line is recorded; otherwise it is the sum of the recorded lines, with `complete` false unless every contributing line is recorded. A month with rent and taxes only has `total_income.complete = false` and `total_expenses.complete = false`, and its `total_income` baseline is rent only and `total_expenses` baseline is taxes only (like-for-like, D9); a test shows no variance against the full baseline total. With a non-itemized expense mode, `total_expenses`, `noi` and `cash_flow` variance is `null` while `complete` is false.
  - Year to date: three recorded months give summed lines and `months_recorded = 3`; a month with a `null` line contributes nothing to that line's sum, and that line's YTD baseline sums only the months where the actual is recorded, and each YTD total baseline is the D9 formula over those per-line sums (like-for-like, tested).
  - The module imports neither FastAPI nor SQLModel.

### REQ-2504: Remove a month

- Behavior: `DELETE /api/v1/evaluations/{id}/actuals/{period}?expected_revision=N` removes that month.
- Acceptance criteria:
  - Deleting an existing month removes the row and bumps revision; the response is the refreshed list payload.
  - Unknown period returns 404 `ACTUALS_MONTH_NOT_FOUND`; stale revision returns 409 `REVISION_CONFLICT`; archived returns 409 `EVALUATION_ARCHIVED`.
  - Deleting the last month keeps the header (baseline stays pinned) and returns `months: []`.

### REQ-2505: Move the baseline

- Behavior: `POST /api/v1/evaluations/{id}/actuals/rebaseline` with body `{expected_revision}` re-pins the header to the deal's latest snapshot (D6, D13).
- Acceptance criteria:
  - After it, every month's comparison uses the new snapshot and `baseline.newer_available` is false.
  - If the pin already equals the latest snapshot it is a no-op that does not bump the revision.
  - Requires an existing header, otherwise 409 `NO_BASELINE`; archived and revision rules as REQ-2504.

### REQ-2506: Actuals tab and screen

- Behavior: a tab "Actuals" beside History opens `/app/deals/:id/actuals` (D16).
- Acceptance criteria:
  - The tab appears for every saved deal in the same tab set as History, with the same active-state and keyboard behavior; the route is registered with `meta.section = 'deals'` and title "Actuals".
  - Layout: a header line "Compared with analysis revision N, saved <date>"; a month list (newest first) with total income, total expenses, cash flow actual and variance; selecting a month shows a line table with columns Line, Actual, Underwritten, Variance, Variance %; an "Add month" form with a month input and ten money fields.
  - Blank field sends `null`; typing `0` sends 0; the form never turns blank into 0 (unit test).
  - A "Partial" badge (text, not color only) shows when a total's `complete` is false; variance cells show "Not recorded" for `null` actual and "n/a" for a `null` baseline or percent.
  - Favorable and unfavorable variance use text ("Favorable", "Unfavorable") with existing tokens; no new color or pixel value; touch targets at least `--target-min`.
  - The view contains no arithmetic on money or percent values; a test asserts no `+`, `-` or `*` over API money fields in `ActualsView.vue` beyond formatting calls.
  - Estimate wording: the screen states that figures compare the owner's records with an estimate and are not tax or accounting advice.

### REQ-2507: Empty, error and notice states

- Behavior: every state of the screen is explicit.
- Acceptance criteria:
  - Empty (no months): "No actuals yet" with the Add month action and one sentence naming the baseline analysis; if the deal has no saved analysis, the message says to save an analysis first and the form is disabled (`NO_BASELINE`).
  - Loading shows the existing loading pattern; a failed fetch shows an error with Retry and keeps any entered form values.
  - `REVISION_CONFLICT` shows "Actuals changed elsewhere; reload", reloads on confirm and keeps the user's typed values for review (tested).
  - Archived: the form, delete and re-baseline controls are hidden or disabled and a line says "Archived deals are read-only"; the table still renders.
  - A newer analysis exists: a notice "Analysis has changed since this baseline" with a Re-baseline button (hidden when archived).
  - Unsupported strategy: the tab shows "Actuals are available for long-term rental deals only" and no form.
  - 422 field errors render beside the field with the field's label, in plain text.

## Non-Functional Requirements

### NFR-2501: Migration safety and reversibility

- Behavior: `backend/alembic/versions/0003_deal_actuals.py` creates the two tables and their downgrade drops them in reverse order.
- Acceptance criteria:
  - Against a throwaway SQLite file only: upgrade from 0002 to 0003 succeeds, tables, unique constraints and indexes match D15 and the data section; downgrade returns to 0002 with both tables gone; upgrade again succeeds. `alembic heads` shows one head.
  - No existing table or column is altered; no data is backfilled.
  - A test (or the plan's documented check) proves no `~/.rental-platform` path is touched.
  - The model modules are imported in `app/models/db/__init__.py` so `SQLModel.metadata` and the migration agree (a metadata-vs-migration comparison test on the throwaway DB).

### NFR-2502: Ownership and isolation

- Behavior: every route resolves the deal through the same owned-deal lookup as other evaluation routes.
- Acceptance criteria: a second user gets 404 on every endpoint for the first user's deal (tested for GET, PUT, DELETE, POST).

### NFR-2503: Layering

- Behavior: variance logic lives only in `services/calc/actuals_service.py`; the router maps HTTP; the repository does persistence.
- Acceptance criteria: an import test (like the existing calc-layer checks) shows `actuals_service.py` has no web or ORM imports; calc tests live in `backend/tests/calc/`.

## Errors, Data, and State

### Tables (migration `0003`)

`deal_actuals` (header, one per deal)

| Column | Type | Null | Notes |
| --- | --- | --- | --- |
| `id` | VARCHAR (uuid string) | no | primary key |
| `deal_id` | VARCHAR | no | FK `deals.id`; unique constraint `uq_deal_actuals_deal_id`; indexed through the unique constraint |
| `baseline_snapshot_id` | VARCHAR | no | FK `analysis_snapshots.id`; composite FK `(deal_id, baseline_snapshot_id)` to `analysis_snapshots(deal_id, id)` using the existing `uq_analysis_snapshots_deal_id_id` so a baseline cannot belong to another deal |
| `revision` | INTEGER | no | default 1; check `revision >= 1` |
| `created_at` | DATETIME (UTC) | no | `UTCDateTime`, same decorator as snapshots |
| `updated_at` | DATETIME (UTC) | no | `UTCDateTime`; set on every write |

`deal_actual_months`

| Column | Type | Null | Notes |
| --- | --- | --- | --- |
| `id` | VARCHAR (uuid string) | no | primary key |
| `deal_id` | VARCHAR | no | FK `deals.id`; indexed `ix_deal_actual_months_deal_id` |
| `period` | VARCHAR(7) | no | `YYYY-MM`; check `period GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]'` is optional on SQLite, validation is in the service |
| `rent_cents`, `other_income_cents`, `property_taxes_cents`, `insurance_cents`, `hoa_cents`, `property_management_cents`, `maintenance_cents`, `utilities_cents`, `other_expenses_cents`, `debt_service_cents` | INTEGER | yes | `NULL` = not recorded; check each `>= 0` when not null and `<= 9999999999` |
| `created_at`, `updated_at` | DATETIME (UTC) | no | `UTCDateTime` |

Constraints and indexes: unique `uq_deal_actual_months_deal_id_period (deal_id, period)`; index `ix_deal_actual_months_deal_id`; the unique constraint serves the period lookup. Downgrade: drop `deal_actual_months`, then `deal_actuals` (and their indexes). `[Assumption]` SQLite enforces foreign keys only when `PRAGMA foreign_keys=ON`; the existing engine setup decides, and the plan checks and does not rely on it.

### Endpoints (prefix `/api/v1/evaluations/{id}/actuals`)

| Method and path | Purpose | Success | Errors |
| --- | --- | --- | --- |
| `GET /` | list, header, YTD (REQ-2502) | 200 envelope | 404 |
| `PUT /{period}` | upsert month (REQ-2501) | 200 envelope | 404, 409 `EVALUATION_ARCHIVED` `REVISION_CONFLICT` `NO_BASELINE`, 422 |
| `DELETE /{period}?expected_revision=N` | remove month (REQ-2504) | 200 envelope | 404, 409 |
| `POST /rebaseline` | re-pin baseline (REQ-2505) | 200 envelope | 404, 409 |

All responses use `ResponseEnvelope`; error bodies use `detail: {"code": ...}` like the existing routes. The `evaluation_id` path segment matches current routes (not `/deals`).

### State and rules

- Header revision: 0 (no header) -> 1 on first write -> +1 per write, delete or effective rebaseline. It is independent of `deals.revision`.
- Archived and deleted rules: D12. Analysis edit: D13.
- Strategy changes on a deal after actuals exist: reads still return the stored data; writes follow D3. [Assumption] This is rare for an acquired deal.
- Failure order on write: auth/ownership (404), archived (409), strategy (422), baseline (409), revision (409), validation (422). Pinned in a test so clients see a stable code.

## Financial Constraints

- Formulas: `variance = actual - baseline`; `variance_pct = variance / abs(baseline) * 100`; `noi = total_income - total_expenses`; `cash_flow = noi - debt_service`; baseline rent and other income = monthly figure x (1 - vacancy_pct/100); baseline tax and insurance lines = annual / 12; baseline debt service = NOI / 12 - monthly cash flow (D7). All in the backend.
- Units and periods: dollars with two decimals at the API edge, integer cents in storage; percent as a number with two decimals (12.5 means 12.5 percent); one calendar month per row; year to date means the recorded months of one calendar year.
- Defaults and benchmarks: none added. Unknown is never defaulted to 0. No target or benchmark changes.
- Estimate and disclaimer requirements: the screen labels the underwriting as an estimate and the comparison as decision support, not accounting, tax or legal advice (REQ-2506).

## Security and Privacy

- Single-user, local-first; auth and ownership as other evaluation routes (NFR-2502). No new credentials, secrets or external calls.
- Data class: financial, personal to the owner; stored only in the local database. No property-tenant personal data is recorded (no names or lease terms). Not logged: request bodies with amounts are not written to application logs.
- Input is validated at the boundary (type, range, decimals, period format); no free text fields, so no injection or XSS surface beyond the existing UI escaping.
- Deletion: removing a month deletes the row; there is no soft delete or history of edits (D14).

## Testing and Validation

- Calc: `backend/tests/calc/test_actuals_service.py` for REQ-2503 (rounding, zero and null denominators, partial totals, YTD like-for-like, favorable flags, import check).
- API: `backend/tests/` for REQ-2501, 2502, 2504, 2505, error order, archive, foreign user, unknown vs 0 round trip, revision conflict.
- Migration: upgrade, downgrade, upgrade on a throwaway SQLite file; single head; metadata matches (NFR-2501).
- Frontend: `ActualsView` unit tests (blank vs 0, partial badge, empty, error, archived, conflict, notice, unsupported strategy); router and tab test; token-use test unchanged; axe on the screen; e2e through the isolated config (ports 5322 and 8322) for the add-month path. If e2e is not run, report it as not verified.
- Commands per AGENTS.md: `cd backend && pytest tests/`, `pytest tests/` at root, frontend `type-check`, `lint`, `test:unit`, `build`, `test:e2e`. Report exact results.

## Risks and Open Questions

| Risk or question | Mitigation or owner call |
| --- | --- |
| Annual vs monthly units of `M.noi` and `M.effective_gross_income`, and legacy payloads that store 0.0 for never-entered lines (D7, D7a). | Plan task 1 only confirms D7 against a real saved payload with a test; a mismatch updates the spec, the builder does not choose a rule. A line with no usable baseline shows "n/a". |
| Owner may prefer half-up for the baseline float to cents conversion (D8a). | Half-even chosen under "existing engine conventions win"; differs only at an exact half cent; owner may overturn. |
| Pinned baseline surprises an owner who expects "always latest". | Visible baseline revision line and the newer-analysis notice (D13); owner may overturn D6. |
| Maintenance reserve vs actual repairs compare poorly. | Label in the UI (D2); owner may ask for a split line later. |
| Migration merges out of order with another held item. | Single head rule (D15); the plan rebases `down_revision` at merge time. |
| No acquired-status gate (D4) lets the owner log actuals on an unbought deal. | Harmless local data; owner may request a gate once a status endpoint exists. |
| Open: should actuals ever feed the verdict or Compare ranking? | Out of scope; owner decision for a later phase. |
| Open: is `other_expenses` enough, or does the owner want custom line labels? | D2 assumes enough. |
