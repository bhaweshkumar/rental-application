# Phase 25 Deals Settings: Default Criteria Specification

## Status

Draft, awaiting review. It changes behavior (new page, new table, new API, new migration), so it needs approval before a plan.
It follows the owner's held-item answers in `docs/plans/2026-12-25-platform-roadmap.md` ("Held-item scoping answers"): Alembic migrations are allowed with guardrails.
It builds on the multi-strategy specs (STR, multifamily) and the Analysis criteria panel (`CriteriaPanel.vue`).

## Problem and Goals

Every deal that sets no target of its own is judged against built-in numbers: monthly cash flow target $300 and DSCR target 1.20 [Evidence: code read].
The constants live in four places:

- `InvestmentCriteria`-style defaults on `VersionedAssessment` (`domain.py` lines 155-156), used by `build_assessment` (`verdict_service.py` line 575) for LTR.
- `DEFAULT_MONTHLY_CASH_FLOW_TARGET` / `DEFAULT_DSCR_TARGET` in `str_service.py` (lines 15-16) and `multifamily_service.py` (lines 16-17).
- The "suggested" values 300 and 1.2 in `CriteriaPanel.vue` (lines 11-12), shown as hints.
- `quick_service.py` (lines 103-104), which always reports `*_is_default: True`.

The owner cannot change them without editing every deal. Goal: one page, `/app/deals/settings`, where the owner stores default targets that replace the built-ins for new and unset evaluations.

[Evidence] Strategies today do NOT have different defaults: LTR, STR and multifamily all use $300 and 1.20. Flip and wholesale have their own criteria (`mao_pct`, `min_net_profit`, `min_roi_pct`, `investor_target_pct`) with separate built-ins.
So per-strategy defaults are out of scope (D3); the flip and wholesale criteria are listed as a deferred extension (D4).

## Scope

### In scope

- New table `user_criteria_defaults`, one row per user, holding the two shared targets (`monthly_cash_flow_target`, `dscr_target`) as nullable columns.
- Read and write API: `GET /api/v1/deal-settings/criteria` and `PUT /api/v1/deal-settings/criteria`.
- Backend resolution order for LTR, STR, multifamily and Quick verdict: explicit per-deal value, else the owner's default, else the built-in.
- Frontend: route `/app/deals/settings` (name `deal-settings`), a form with two fields, a reset-to-built-in action, and a link from the Deals list.
- `CriteriaPanel.vue` shows the owner's default as the suggestion and labels where the value comes from.
- One Alembic migration (`0003`, next after `0002`) creating the table.

### Out of scope

- Per-strategy defaults, and defaults for flip and wholesale criteria (D3, D4).
- Re-evaluating or rewriting any saved snapshot or `deal_verdict` row. History never changes (REQ-2605).
- Other settings (market, financing, vacancy, expense assumptions).
- Teams, orgs, shared defaults, import and export of settings.
- Changing any formula, rounding or comparison rule. Changing `ENGINE_VERSION`.
- New dependencies.

## Users and Scenarios

- **Owner with a stricter bar:** sets cash flow target $500 and DSCR 1.35. New deals and deals without their own targets show "meets/below the $500 target".
- **Owner overriding one deal:** sets $150 on one deal. That deal keeps $150 after the default changes.
- **Owner who never opens the page:** nothing changes. No row means $300 and 1.20.
- **Owner reading old history:** a snapshot saved at $300 still reads $300 after the default moves to $500.
- **Owner who wants a zero target:** enters 0. It saves as 0 (a real "any cash flow passes" target), not as "unset".
- **Owner resetting:** clears a field and saves. That field returns to the built-in.

## Assumptions and Decisions

| ID | Decision | Alternatives | Rationale | Label |
|----|----------|--------------|-----------|-------|
| D1 | Dedicated table `user_criteria_defaults` with typed nullable columns | Generic key-value `user_settings`; JSON column on `users` | Typed columns keep the `ge/le` limits, make NULL (unset) explicit, and need no parse step. A key-value store adds untyped values for two fields. Cost: one more migration per new default (acceptable, reversible). | Decision |
| D2 | One row per `user_id` (unique), even though the app is single-user | Global singleton row without `user_id` | `deals`, `reports` and `activity_events` are already user-scoped; the same ownership check applies and nothing breaks if a second login is ever added. | [Assumption] The app stays single-user; the column costs nothing. |
| D3 | One shared pair of defaults for all strategies | Per-strategy columns | Code does not distinguish strategies: all use 300 and 1.20. Splitting now invents a need. | Decision (evidence: code read) |
| D4 | Flip and wholesale criteria are not covered | Add `mao_pct`, `min_net_profit`, `min_roi_pct`, `investor_target_pct` now | The task names only criteria that exist as shared defaults; the others have different units and meanings. Adding later is one nullable column each. | [Assumption] The owner wants only cash flow and DSCR now; confirm in review. |
| D5 | Defaults are resolved at evaluation time and the resolved value is written into the result `criteria` object and snapshot payload. Deal profiles do NOT store the resolved default | Copy defaults into each new deal at creation | Copying freezes the default per deal and makes "unset" indistinguishable from "explicit". Resolving live keeps the existing "absent key means default" rule (`user_criteria` docstring) and the `*_is_default` flag. | [Assumption] The snapshot payload already stores `criteria` with the resolved targets (it stores the evaluation payload, `analysis_snapshot.py` line 64); the plan verifies this against a real snapshot before any code. |
| D6 | A deal's current (unsaved or latest) evaluation uses the new default immediately; only snapshots and recorded verdicts stay frozen | Keep old default on existing deals until re-saved | Matches how defaults already behave: an unset target is "follow the default". The Analysis panel shows the source, so the change is visible. | [Assumption] The owner accepts that an unset deal's live verdict can change when defaults change. Flagged as risk R1. |
| D7 | Validation reuses `CriteriaInputs`: cash flow `Money` type, DSCR `0 <= x <= 100`, no NaN or inf | New limits | One rule set for defaults and per-deal values. | Decision (evidence: `evaluations.py` lines 109-113) |
| D8 | `PUT` replaces the whole row. A field sent as `null` means unset (built-in applies); 0 is a value | PATCH per field | Two fields; replacement is simpler to test. Mirrors `CriteriaInputs` ("null reverts to the default"). | Decision |
| D9 | Route lives under Deals (`/app/deals/settings`) and must be registered before `/app/deals/:id/:step` and any `/app/deals/:id` route | Reuse `/app/settings/integrations` | Owner asked for this path. Order matters: `settings` would otherwise match as a deal id. | Decision (evidence: `router/index.ts`) |
| D10 | Migration revision `0003`, `down_revision = '0002'` | Autogenerate | Hand-written like `0001` and `0002`; single head. | Decision |

## Functional Requirements

### REQ-2601: Resolution order

For LTR, STR, multifamily and Quick verdict, the target used is: the deal's explicit value; else the owner's stored default; else the built-in (300.0, 1.20).

Acceptance criteria:

- With no row, every existing backend test passes unchanged and outputs are byte-identical.
- With a row (500, 1.35) and no deal value, the result `criteria` shows 500 and 1.35 with `*_is_default: true` and the reasons read "$500" and "1.35".
- With a row and an explicit deal value 150, the result shows 150 and `*_is_default: false`.
- A row with `monthly_cash_flow_target = NULL` and `dscr_target = 1.35` uses the built-in 300 for cash flow and 1.35 for DSCR.
- Built-in constants exist once and are imported by the STR, multifamily and Quick code (no new duplicate).
- `backend/app/services/calc/` stays framework-free: the resolved defaults are passed in as plain values by the caller (`evaluation_service`, `quick_service`), never read from the database inside `calc/`.

### REQ-2602: Explicit zero and unset stay distinct

Acceptance criteria:

- Default 0 for cash flow resolves to 0.0, and a deal with cash flow 0 passes ("meets the $0 target"); it does not fall back to 300.
- Default 0 for DSCR resolves to 0.
- `NULL` resolves to the built-in. No code uses truthiness (`or`) to pick a default; tests cover 0 and `None` for both fields and both layers (deal and default).
- API returns `null` for an unset field, never 0 and never the built-in as if stored; the built-in is returned in a separate read-only `built_in` object.

### REQ-2603: Settings API

`GET /api/v1/deal-settings/criteria` returns `{"monthly_cash_flow_target": number|null, "dscr_target": number|null, "built_in": {"monthly_cash_flow_target": 300.0, "dscr_target": 1.2}, "updated_at": string|null}`.
`PUT` takes `{"monthly_cash_flow_target": number|null, "dscr_target": number|null}` and returns the same shape.

Acceptance criteria:

- Authenticated like the other `/api/v1` owner routes; unauthenticated returns 401.
- No row: GET returns both fields `null`, `updated_at` null, and creates no row.
- PUT upserts the caller's row only; a second PUT updates it (one row per user).
- PUT with both `null` keeps the row with NULL fields (the owner can reset), or deletes it; either way GET shows both `null`. [Assumption] Keep the row; simpler upsert.
- Unknown fields return 422 (strict schema). Negative cash flow is accepted only if `Money` already allows it for per-deal targets; otherwise 422 (same type, D7). DSCR below 0, above 100, NaN or inf return 422.
- Values keep full precision (no rounding on save).

### REQ-2604: Settings page

Acceptance criteria:

- `/app/deals/settings` renders two labeled number fields with units ("Monthly cash flow target (US dollars per month)", "DSCR target (ratio)"), the built-in shown as a placeholder or hint ("Built-in: $300"), Save, and "Reset to built-in" per field.
- An empty field saves as `null`; "0" saves as 0. The frontend sends the typed number and computes no money (ADR-6).
- Field errors from a 422 show next to the field. A failed save keeps the typed text.
- The route resolves before `deal-step`; `/app/deals/settings` never opens an evaluation.
- Reachable from the Deals list (a link) and keyboard operable; controls meet `--target-min` (Phase 13).
- Copy states that targets are estimates for decision support, not advice.

### REQ-2605: History is immutable

Acceptance criteria:

- Saving or changing the default writes no row in `analysis_snapshots`, `deal_verdicts` or `activity_events`, and edits no existing row.
- Test: save a snapshot at built-in defaults; set the default to 500; read the snapshot via the existing history endpoint; the payload is byte-identical (criteria 300 and 1.2).
- Test: a snapshot saved after the default change records the new resolved values and `*_is_default: true`.
- Changing defaults does not bump any deal's `assessment_revision`.

### REQ-2606: Analysis step shows the source

Acceptance criteria:

- `CriteriaPanel.vue` replaces its hard-coded `suggested: 300` and `1.2` with the value from `criteria` in the evaluation result when `*_is_default` is true. It does not fetch settings itself and does not hard-code either number.
- When the value comes from the owner's default, the hint reads "Your default: $500" (vs "Built-in: $300" when no default is set).
- An existing deal with its own target is unchanged in text and value.
- Unit tests cover default-from-settings, built-in, and explicit-override states.

## Non-Functional Requirements

### NFR-2601: Backward compatibility

Acceptance criteria:

- Upgrading with the migration on a database holding existing deals and snapshots changes no existing row and no existing verdict output.
- Downgrade to `0002` drops the table and leaves `deals`, `analysis_snapshots` and all other tables intact.

### NFR-2602: Performance

Acceptance criteria:

- Resolving defaults adds at most one indexed single-row lookup per evaluation request, outside `calc/`. [Assumption] Immaterial for a single-user local app; no cache.

### NFR-2603: Accessibility

Acceptance criteria:

- Each input has a visible label tied by `for`/`id`, error text linked by `aria-describedby`, and save status announced in a live region (same pattern as `.save-status`).

## Errors, Data, and State

### Table `user_criteria_defaults` (migration `0003`)

| Column | Type | Constraints |
|--------|------|-------------|
| `id` | String | primary key (uuid4 string, like `analysis_snapshots.id`) |
| `user_id` | String | NOT NULL, foreign key `users.id`, UNIQUE (`uq_user_criteria_defaults_user_id`, also serves as the lookup index) |
| `monthly_cash_flow_target` | Float | NULL allowed (NULL = unset) |
| `dscr_target` | Float | NULL allowed; CHECK `dscr_target IS NULL OR (dscr_target >= 0 AND dscr_target <= 100)` (`ck_user_criteria_defaults_dscr`) |
| `created_at` | DateTime(timezone) | NOT NULL, UTC via the existing UTC type |
| `updated_at` | DateTime(timezone) | NOT NULL, UTC |

- [Assumption] Float matches how per-deal targets are stored (inside JSON as float) and how `VersionedAssessment` types them; the plan confirms whether the codebase stores money columns as Float or Numeric and follows the existing choice.
- No other indexes. No seed row: absence means built-ins (migration of existing behavior).
- `downgrade()`: drop the unique constraint and the table; no data elsewhere is touched. Destroys the owner's stored defaults (acceptable; documented in the migration docstring).
- Models are registered in `models/db/__init__.py` so `SQLModel.metadata` sees them (the test fixtures create tables from metadata).
- Repository follows `repositories/base.py` and the `deal_repo` pattern: `get_for_user`, `upsert_for_user`.

### Migration guardrails (owner decision 2026-12-25)

- The migration file is the only schema change; it has a single head (`0003`).
- Builders test only against a throwaway SQLite database (temp file path passed to the test; never `~/.rental-platform`).
- A test runs upgrade `0002 -> 0003 -> 0002` on that database and asserts table, columns, unique constraint and the CHECK exist and vanish.
- Agents never run Alembic on the owner's real database. The owner runs it.
- Merge this migration alone; if another spec's migration lands first, rebase and renumber so one head remains.

### Errors

| Case | Result |
|------|--------|
| Unauthenticated | 401 |
| Bad type, range, NaN, unknown field | 422, field-level error |
| Settings load fails on the page | Inline error with retry; Analysis still works with built-ins |
| Defaults lookup fails during evaluation | The request fails like any database error; it does NOT silently fall back to built-ins (a silent fallback would show the wrong target) |

## Financial Constraints

- Cash flow target: US dollars per month, no rounding on save. DSCR: unitless ratio. Existing comparison rules are untouched (`>=` at cents for STR; as coded for LTR).
- Unknown vs 0: see REQ-2602.
- Defaults are the owner's benchmarks for decision support, not guaranteed returns or advice.

## Security and Privacy

- Data class: owner preference numbers; not personal or financial-account data.
- AuthN/AuthZ: the same bearer auth as other owner routes. The query filters by the caller's `user_id`; there is no `user_id` in the request body, so a caller cannot write another user's row.
- Strict schemas reject unknown fields; numeric bounds block NaN and inf. No new secrets, no external calls.
- Trust boundary: the browser input is validated server-side; the frontend validation is only a convenience.

## Testing and Validation

- Backend (`backend/tests/`): resolution matrix (deal x default x built-in, with 0 and `None`) for LTR, STR, multifamily, Quick; API tests (401, 422 cases, upsert, GET without row creates no row); history immutability test (REQ-2605); migration up/down test on a throwaway SQLite file; `tests/calc/` unchanged except to pass resolved defaults.
- Frontend (`frontend/src/**/__tests__`): settings page (empty vs 0 vs value, 422 display, reset), `CriteriaPanel` source labels, router order test (`/app/deals/settings` does not match `deal-step`).
- E2E: one spec for set default, open a new deal, see the target. Builders run it only through an isolated config, on non-default ports.
- Commands: `cd backend && pytest tests/`, `pytest tests/`, and from `frontend/`: `type-check`, `lint`, `test:unit`, `build`.

## Risks and Open Questions

| ID | Risk or question | Mitigation or default |
|----|------------------|-----------------------|
| R1 | Live verdict of an unset deal changes when defaults change (D6). Owner may read the dashboard as a regression | The panel names the source; snapshots stay frozen; confirm D6 in review |
| R2 | A resolved default reaches `calc/` through several callers; one is missed and shows 300 | One resolver function in `evaluation_service`, with a test per strategy and Quick |
| R3 | Migration number collides with another held item's migration | Single head rule; merge one at a time |
| R4 | Snapshot payload does not store resolved criteria (D5 assumption false) | The plan checks first; if false, REQ-2605 needs the resolved values added to the payload at save, which is a separate spec change |
| Q1 | Should flip and wholesale defaults join later (D4)? | Deferred; one nullable column each |
| Q2 | Allow negative cash flow targets? | Follow the per-deal `Money` rule (D7) |
