# Phase 25 Deals Settings: Default Criteria Specification

## Status

Implemented, pending acceptance (e2e partly run): the Phase 25 e2e spec ran through an isolated config; the rest of the e2e suite was not run.
Approved by agent review under the owner's delegation of 2026-12-28 (the owner can overturn it).
It changes behavior (new page, new table, new API, new migration).
It follows the owner's held-item answers in `docs/plans/2026-12-25-platform-roadmap.md` ("Held-item scoping answers"): Alembic migrations are allowed with guardrails.
It builds on the multi-strategy specs (STR, multifamily) and the Analysis criteria panel (`CriteriaPanel.vue`).

## Problem and Goals

Every deal that sets no target of its own is judged against built-in numbers: monthly cash flow target $300 and DSCR target 1.20 [Evidence: code read].
The constants live in five places:

- `VersionedAssessment` field defaults (`domain.py` lines 155-156), used by `build_assessment` (`verdict_service.py` line 575) for LTR; `evaluate_deal_assessment` (line 604) and the `verdict_service.py` function at line 140 (parameter defaults `300.0` and `1.20`) repeat them.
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
- One new constants module, `backend/app/constants/criteria_defaults.py`, holding the built-ins once (REQ-2601), and an additive `*_source` field in the evaluation `criteria` object (REQ-2606).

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
| D5 | Defaults are resolved at evaluation time and the resolved value is written into the result `criteria` object and snapshot payload. Deal profiles do NOT store the resolved default | Copy defaults into each new deal at creation | Copying freezes the default per deal and makes "unset" indistinguishable from "explicit". Resolving live keeps the existing "absent key means default" rule (`user_criteria` docstring) and the `*_is_default` flag. | [Evidence: code read] Verified, no assumption. `build_snapshot_payload` (`backend/app/services/calc/analysis_history.py`) writes `assumptions.criteria` with the resolved values: LTR from `assessment.monthly_cash_flow_target` and `assessment.dscr_target`; STR and multifamily from `block["criteria"][name]["value"]` (`_str_snapshot_payload`, `_multifamily_snapshot_payload`). Snapshots already hold the resolved target, so no payload change is needed. The payload has no `*_is_default` or source key and stays that way (REQ-2605 byte-identity). |
| D6 | A deal's current (unsaved or latest) evaluation uses the new default immediately; only snapshots and recorded verdicts stay frozen | Keep old default on existing deals until re-saved | Matches how defaults already behave: an unset target is "follow the default". The Analysis panel shows the source, so the change is visible. | [Assumption] The owner accepts that an unset deal's live verdict can change when defaults change. Flagged as risk R1. |
| D7 | Validation reuses `CriteriaInputs`: cash flow `Money` type (`ge=0`, `le=1e12`, so negative is rejected), DSCR `0 <= x <= 100`, no NaN or inf | New limits | One rule set for defaults and per-deal values. | Decision (evidence: `backend/app/models/schemas/evaluations.py` lines 17 and 109-113) |
| D8 | `PUT` replaces the whole row. A field sent as `null` means unset (built-in applies); 0 is a value | PATCH per field | Two fields; replacement is simpler to test. Mirrors `CriteriaInputs` ("null reverts to the default"). | Decision |
| D9 | Route lives under Deals (`/app/deals/settings`) and must be registered before `/app/deals/:id/:step` and any `/app/deals/:id` route | Reuse `/app/settings/integrations` | Owner asked for this path. Order matters: `settings` would otherwise match as a deal id. | Decision (evidence: `router/index.ts`) |
| D10 | Migration revision `0003`, `down_revision = '0002'` | Autogenerate | Hand-written like `0001` and `0002`; single head. | Decision |

## Functional Requirements

### REQ-2601: Resolution order

For LTR, STR, multifamily and Quick verdict, the target used is: the deal's explicit value; else the owner's stored default; else the built-in (300.0, 1.20).

The deal's explicit value is read from three storage locations, one per strategy [Evidence: code read]:

| Strategy | Per-deal storage | Read by |
|----------|------------------|---------|
| LTR (and Quick, which builds an LTR profile) | `deal_data.other_details["criteria"]` | `user_criteria` / `build_assessment` (`verdict_service.py` lines 575-632) |
| STR | `deal_data.other_details["str_criteria"]` | `str_inputs_from_profile` (`str_service.py` line 69) |
| Multifamily | `deal_data.other_details["multifamily_criteria"]` | `multifamily_inputs_from_profile` (`multifamily_service.py` line 56) |

An absent key or a `None` value means "not set by the deal" for all three. LTR treats an absent key as unset; STR and multifamily treat a `None` value as unset. The plan unifies nothing here; each location keeps its current rule and the resolution test matrix covers all three (see Testing).

Acceptance criteria:

- With no row, every existing backend test passes and every existing output key keeps its value. The only permitted output difference is the new additive `*_source` keys (REQ-2606), which are not a REQ-2601 violation: "byte-identical" applies to existing keys and values, and to snapshot payloads and `deal_verdicts` rows (no `*_source` is written there). Existing tests that assert a whole `criteria` dict by equality are updated to add the `*_source` keys; the plan lists them.
- With a row (500, 1.35) and no deal value, the result `criteria` shows 500 and 1.35 with `*_is_default: true` and the reasons read "$500" and "1.35".
- With a row and an explicit deal value 150, the result shows 150 and `*_is_default: false`.
- A row with `monthly_cash_flow_target = NULL` and `dscr_target = 1.35` uses the built-in 300 for cash flow and 1.35 for DSCR.
- Built-in constants exist once, in `backend/app/constants/criteria_defaults.py` (`BUILT_IN_MONTHLY_CASH_FLOW_TARGET = 300.0`, `BUILT_IN_DSCR_TARGET = 1.20`). `domain.py`, `str_service.py`, `multifamily_service.py`, `quick_service.py` and the `verdict_service.py` parameter defaults import them. A test greps `backend/app` for a second literal definition. `CriteriaPanel.vue` stops carrying them (REQ-2606). The constants module imports nothing from FastAPI or SQLModel, so `calc/` may import it.
- `backend/app/services/calc/` stays framework-free: the resolved defaults are passed in as plain floats by the caller, never read from the database inside `calc/`.

#### Caller inventory and signature change

Every code path that reads a target must receive the resolved defaults, or a recorded verdict can disagree with the displayed one. Signature change: each function below gains two keyword-only plain parameters, `default_monthly_cash_flow_target: float = BUILT_IN_MONTHLY_CASH_FLOW_TARGET` and `default_dscr_target: float = BUILT_IN_DSCR_TARGET`, forwarded to the next function down. Existing `calc/` tests pass unchanged because the parameters default to the built-ins. The single resolver `resolve_criteria_defaults(db, user_id)` lives in `backend/app/services/criteria_defaults_service.py` (outside `calc/`) and returns the two floats; routers and services call it once per request.

| Caller (file) | Consumes | Required change | Test |
|---------------|----------|-----------------|------|
| `build_assessment` (`calc/verdict_service.py` 575) | `VersionedAssessment` defaults | Takes the two parameters; `chosen.get(key, default_param)`; replaces `VersionedAssessment()` defaults | LTR matrix |
| `evaluate_deal_assessment` (`verdict_service.py` 604) | `build_assessment` | Forwards both parameters | LTR matrix, verdict `reasons` text |
| `compute_ltr_results` (`evaluation_service.py` 250) | both of the above, builds the `criteria` object | Takes and forwards; sets `*_source` | LTR matrix, response shape |
| `compute_results` and `strategies.get(strategy).compute_results` (`evaluation_service.py` 246, `strategies.py`) | dispatch | Forward both parameters to the strategy | one test per strategy through the dispatcher |
| STR compute (`str_service.py` 176-177, `str_inputs_from_profile`) | `DEFAULT_*` | `calculate_str` takes the parameters; `None` deal value falls to them | STR matrix |
| Multifamily compute (`multifamily_service.py` 183-184) | `DEFAULT_*` | Same as STR | Multifamily matrix |
| `compute_quick_results` (`quick_service.py` 73) | `build_assessment`, hard-coded `*_is_default: True` | Takes the parameters; `*_is_default` and `*_source` derive from them; Quick profiles carry no per-deal criteria | Quick matrix |
| `strategies.py` missing-fields helper (line 28, `evaluate_deal_assessment(p).missing_fields`) | `evaluate_deal_assessment` | None required; missing fields do not depend on targets. A test proves this by comparing `missing_fields` under defaults (500, 1.35) and built-ins | missing-fields invariance test |
| `calc/results_blocks.py` (`build_assessment` at lines 45, 82, 126, 188, 222) | market, projection, refinance, depreciation and profit-first blocks | None required; these blocks do not read targets. A test asserts the blocks are identical under both defaults | blocks invariance test |
| `build_snapshot_payload` (`calc/analysis_history.py` 36; LTR lines 77-78, STR and multifamily lines 170-222) | `build_assessment`, `evaluate_deal_assessment`, `calculate_str`, `calculate_multifamily` | Takes and forwards both parameters. `_snapshot_builder` in `routers/v1/evaluations.py` (line 624) resolves them and passes them in | snapshot test per strategy: stored `assumptions.criteria` equals the displayed `criteria` |
| Verdict recording, save-with-decision flow (`deal_repo.py` lines 960-990, builder is `_snapshot_builder`) | `payload["results"]["evaluation"]["status"]` written to `deal_verdicts.verdict_status` | No repo change; the payload comes from `build_snapshot_payload`, so it is correct once that function receives the defaults | test: set default 500, record a decision, assert `deal_verdicts.verdict_status` equals the status of the evaluation response at the same revision |
| Decision route, snapshot-linked branch (`routers/v1/deals.py` 524-544, `deal_repo.record_decision_with_activity`, `verdict_status=request.metrics.get("status", "investigate")` at line 536) | client-echoed `request.metrics["status"]`, stored by `deal_repo.py` lines 298 and 387 | No server change (the status is the one the client displayed from `compute_results`). Recorded here so it is not mistaken for the server-computed path above | test: a linked decision records the echoed status unchanged |
| Decision route, legacy unlinked (`_record_legacy_decision`, `routers/v1/deals.py` 591-644, status at lines 617 and 644, `request.metrics["status"]`) | client-echoed metrics | No server change, same reason. A test records an unlinked decision with the status from a `compute_results` call under default 500 and asserts it is stored unchanged | test as described |
| Quick route (`routers/v1/evaluations.py` line 179, `compute_quick_results(request)`) | `compute_quick_results` | Resolve once per request and pass in | one test: Quick status under default 500 matches the Quick matrix |
| STR and multifamily wrappers (`evaluation_service.py` lines 310 and 314, feeding `calculate_str` and `calculate_multifamily`) | `DEFAULT_*` through the two calculators | Forward both parameters (the STR and Multifamily rows above name the calculators; these are the call sites) | covered by the STR and Multifamily matrices |
| `classify_verdict` (`calc/verdict_service.py` 135, defaults at 140-141, called at 518 inside `evaluate_deal_verdict`) | built-in 300 and 1.20 | None required. Its output feeds only `deal.verdict_outputs.verdict_status` and `verdict_reasons`, which nothing reads for the recorded or displayed status. The call keeps the built-ins through its parameter defaults. Do not thread the defaults through it | grep test lists it as "None required" |
| Flip and wholesale registry wrappers (`strategies.py` 49 and 67) | no targets | Accept and ignore the two keyword-only floats so the widened registry type holds; no behavior change | one dispatcher test per strategy (already required above) |
| Legacy v1 writer (`calc/analysis_history.py` 225-264, `VersionedAssessment(...)`, reads `monthly_cash_flow_target` and `dscr_target` at lines 263-264) | restore fixtures only | None required; retained for restore fixtures and never called for new saves | listed as "None required" so the grep test does not flag it |
| Compare endpoint (`routers/v1/evaluations.py` 271) and report or evaluation GET (lines 108, 719) | `svc.compute_results` | Resolve once per request and pass in | one test per endpoint: status matches the evaluation endpoint |
| Sensitivity grid (`calc/sensitivity_service.py` line 130, `strategies.get(strategy).compute_results`) | every cell is a registry `compute_results` output | The registry type is `Callable[[DealProfile], dict]` (`strategies.py` line 18), so a keyword-only parameter would not reach it. `Strategy.compute_results` widens to the same two keyword-only floats as every other function (`default_monthly_cash_flow_target`, `default_dscr_target`, built-ins as defaults) and the five registry wrappers forward them to `calc/`. `sensitivity_service.run` (called at `evaluations.py` line 942) gains the same two parameters (keyword-only, after `check_base`) and passes them through `_flex_run` (line 78) to every cell's `compute` call, including the base cell at line 131. The sensitivity route resolves the defaults once per request and passes them to `run` | test: with the owner default cash flow target set to 500, each sensitivity cell status equals the status the evaluation endpoint returns for the same inputs |
| Deal list verdict badge, if any, and report generation | any `compute_results` or `deal_verdicts` reader | The plan greps `backend/app` for `compute_results`, `strategies.get`, `compute_quick_results`, `build_assessment`, `evaluate_deal_assessment`, `DEFAULT_MONTHLY_CASH_FLOW_TARGET`, `DEFAULT_DSCR_TARGET` and `VersionedAssessment` and adds any caller not listed here; none may be left on built-ins | grep test: no caller of these names omits the parameters unless listed as "None required" |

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
- Unknown fields return 422 (strict schema). Negative cash flow is rejected: `Money` is `Annotated[float, Field(ge=0, le=1e12, allow_inf_nan=False)]` (`backend/app/models/schemas/evaluations.py` line 17), so `monthly_cash_flow_target: -1` returns 422, as does a value above 1e12. DSCR below 0, above 100, NaN or inf return 422. Tests: PUT with `-1` cash flow returns 422 and writes no row; PUT with `0` cash flow succeeds and stores 0.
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

The evaluation `criteria` object today carries only `*_is_default` (`evaluation_service.py` lines 264-269), which cannot tell the owner's default from the built-in. This phase adds an explicit additive field per target:

- `monthly_cash_flow_target_source` and `dscr_target_source`, each `"deal"`, `"default"` or `"built_in"`.
- `*_is_default` is unchanged and equals `source != "deal"`.
- STR and multifamily nest it in the existing per-target object: `criteria.<name> = {"value", "is_default", "source"}` (`str_service.py` line 240, multifamily equivalent).
- `"default"` means the value came from the owner's row; `"built_in"` means no row value for that field. An owner default equal to the built-in (for example 300) still reports `"default"`.
- The field is additive and is not written into snapshot payloads or `deal_verdicts` (REQ-2601, REQ-2605). It is not a REQ-2601 byte-identity violation (see REQ-2601).

Acceptance criteria:

- `CriteriaPanel.vue` replaces its hard-coded `suggested: 300` and `1.2` with the `value` and `*_source` from the evaluation result `criteria`. It does not fetch settings itself and does not hard-code either number. Before the first result arrives it shows no suggestion.
- Hint text by source: `"default"` reads "Your default: $500"; `"built_in"` reads "Built-in: $300"; `"deal"` shows the explicit value with no hint, unchanged from today.
- Quick results carry the same fields (source `"default"` or `"built_in"` only).
- An existing deal with its own target is unchanged in text and value.
- Unit tests cover the three source states. A backend test asserts each `*_source` for LTR, STR, multifamily and Quick, including a 0 default (source `"default"`) and a `NULL` field (source `"built_in"`).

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
| `user_id` | String | NOT NULL, `sa.ForeignKeyConstraint(['user_id'], ['users.id'])` (the same form as `0001_initial_schema.py` uses for `deals` and `reports`), UNIQUE (`uq_user_criteria_defaults_user_id`, also serves as the lookup index) |
| `monthly_cash_flow_target` | Float | NULL allowed (NULL = unset) |
| `dscr_target` | Float | NULL allowed; CHECK `dscr_target IS NULL OR (dscr_target >= 0 AND dscr_target <= 100)` (`ck_user_criteria_defaults_dscr`) |
| `created_at` | DateTime(timezone=True) | NOT NULL; model column uses `UTCDateTime` (`backend/app/models/db/analysis_snapshot.py`), timestamps from `utc_now()` |
| `updated_at` | DateTime(timezone=True) | NOT NULL; same type and source as `created_at`, set on every upsert |

- Decision: `sa.Float()` for both targets. [Evidence] `0001_initial_schema.py` stores money metrics as `sa.Float()` (for example `deal_verdicts.monthly_cash_flow`, line 170), per-deal targets are floats in JSON, and `VersionedAssessment` types them `float`. No `Numeric` is used; this follows the existing choice.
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

- Backend (`backend/tests/`): resolution matrix (deal x default x built-in, with 0 and `None`) run separately for each storage location: LTR `other_details["criteria"]`, STR `other_details["str_criteria"]`, multifamily `other_details["multifamily_criteria"]`, plus Quick; one test per row of the caller inventory (REQ-2601), including the `deal_verdicts` write path; the single-definition grep test; API tests (401, 422 cases, upsert, GET without row creates no row); history immutability test (REQ-2605); migration up/down test on a throwaway SQLite file; `tests/calc/` unchanged except to pass resolved defaults.
- Frontend (`frontend/src/**/__tests__`): settings page (empty vs 0 vs value, 422 display, reset), `CriteriaPanel` source labels, router order test (`/app/deals/settings` does not match `deal-step`).
- E2E: one spec for set default, open a new deal, see the target. Builders run it only through an isolated config, on non-default ports.
- Commands: `cd backend && pytest tests/`, `pytest tests/`, and from `frontend/`: `type-check`, `lint`, `test:unit`, `build`.

## Risks and Open Questions

| ID | Risk or question | Mitigation or default |
|----|------------------|-----------------------|
| R1 | Live verdict of an unset deal changes when defaults change (D6). Owner may read the dashboard as a regression | The panel names the source; snapshots stay frozen; confirm D6 in review |
| R2 | A resolved default reaches `calc/` through several callers; one is missed and shows 300, or a recorded verdict disagrees with the displayed one | The caller inventory table in REQ-2601, one resolver (`resolve_criteria_defaults`), a test per caller including the `deal_verdicts` write path, and a grep test for unlisted callers |
| R3 | Migration number collides with another held item's migration | Single head rule; merge one at a time |
| R4 | Snapshot payload does not store resolved criteria | Closed: verified in D5 (`calc/analysis_history.py`). Remaining risk: a future payload change drops `assumptions.criteria`; the REQ-2605 snapshot test per strategy guards it |
| Q1 | Should flip and wholesale defaults join later (D4)? | Deferred; one nullable column each |
| Q2 | Allow negative cash flow targets? | Closed: no. `Money` is `ge=0`, so negative returns 422 (REQ-2603) |
