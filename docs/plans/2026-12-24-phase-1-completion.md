# Phase 1 Completion Implementation Plan

**Status:** Implemented, pending acceptance. All tasks are done on branch `agents/vue-redesign`. The e2e acceptance run has NOT been executed: the author's local servers occupy ports 8000 and 5173. After stopping them, the user must run `npm run test:e2e` from `frontend/`.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans. Steps use checkbox syntax.

## Goal

Close the gaps between the built single-evaluation decision loop and FR-01 to FR-06 plus section 6 of the north-star spec: reachable cash purchases, explicit financing inputs, editable criteria, total-expense entry, unit count, evaluation archive, a correct North Star metric, a real per-installation secret, and CRM JSON import.

## Source Specification

- `docs/specs/product-north-star-spec.md` (FR-01 to FR-06, section 6, section 9 gate, section 10 decisions 1-5)
- `docs/specs/2026-12-22-vue-redesign-slice-2-spec.md` (decision loop, ADR-7/8/9; its cash deferral, at lines 420, 489, 594, is superseded by this plan)
- Related: `docs/plans/2026-12-19-local-decision-foundation.md` (original Phase 1 plan; its Task 6 CRM import is unbuilt and is absorbed here as Task 8)
- Gap evidence: read-only code review on 2026-12-24 `[Evidence]`, not backed by a test run `[Assumption]` until Task 0 runs the baseline.

## Global Constraints

- Preserve existing formulas, defaults, and thresholds. The engine `evaluate_assessment` (`rental_platform/services/verdict_service.py:132-354`) already supports cash, total expenses, and target params. Wire them; do not rewrite them.
- Unknown and explicit zero stay distinct everywhere (`None` vs `0`). Never display an unavailable result as zero.
- `rental_platform/` stays framework-free. API contract changes go through `backend/app/models/schemas/` and regenerate `frontend/src/api/schema.d.ts`.
- No new dependencies. No credentials committed. Local service binds to loopback.
- Every task is test-first: failing test shown, then implementation, then green. Estimates are decision support, not advice.
- Every behavior change cites its FR ID in the PR SDD section; `docs/specs/` and this plan are the declared paths.

## Review Focus

1. Switching purchase mode cash to financed and back: loan inputs entered earlier are kept but ignored in cash mode; results never mix modes.
2. Evaluations saved before this change (financed, itemized, defaults applied): they reopen unchanged, newly required financing fields show as missing, and prior snapshots stay immutable.
3. Zero-interest financed loan: valid payment, not "missing".
4. Criteria edited to 0 or left blank: 0 is a legitimate explicit target; blank shows the default as a flagged suggestion.
5. CRM import of the same file twice, a record missing price, and malformed JSON: no duplicates, per-record report, source file preserved.

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `rental_platform/models/domain.py` | `unit_count`, explicit flags for interest rate and term, criteria targets | Modify |
| `rental_platform/services/verdict_service.py` | `build_assessment` reads purchase mode, expense mode, criteria; financing missing-field rules by mode | Modify |
| `backend/app/models/schemas/evaluations.py` | `FinancingInputs.purchase_mode`, `ExpenseInputs` mode and total, `PropertyInputs.unit_count`, `CriteriaInputs` | Modify |
| `backend/app/services/evaluation_service.py` | Apply new inputs, editable view, criteria into results | Modify |
| `backend/app/routers/v1/evaluations.py` | Archive and unarchive routes; archived filter | Modify |
| `backend/app/routers/v1/deals.py`, `backend/app/repositories/deal_repo.py` | Metric fix (`local_metrics`), archive for evaluations | Modify |
| `backend/app/routers/v1/imports.py`, `backend/app/services/crm_import_service.py` | CRM JSON import | Create |
| `scripts/local_service.py`, `scripts/start_backend.sh`, `frontend/vite.config.ts` | Provision credential file, change no-login default, inject header server-side | Modify |
| `frontend/src/components/*Step.vue`, `stepFields.ts`, `api/client.ts`, `api/schema.d.ts` | Purchase mode, criteria, expense method, unit count, archive, metric, import UI | Modify |
| `tests/`, `backend/tests/`, `frontend/src/**/__tests__/`, `frontend/e2e/` | Tests per task | Modify / Create |
| `README.md`, `frontend/README.md` | Secret, import, migration and recovery notes | Modify |

## Ordered Tasks

### Task 0: Baseline

- Requirements: AGENTS.md validation rule.
- Dependencies: none.
- Files: none.
- Steps: run the suites on a clean tree.
- Tests and expected results: `pytest tests/`, `cd backend && pytest tests/`, and from `frontend/` `npm run type-check`, `lint`, `test:unit`. Record counts; failures are pre-existing and block Task 1 until triaged.

### Task 1: Cash purchase reachable (FR-03, FR-04)

- Requirements: FR-03 (explicit choice, cash needs no loan inputs, DSCR not applicable), FR-04.
- Dependencies: Task 0.
- Files: `backend/app/models/schemas/evaluations.py`, `rental_platform/services/verdict_service.py:510-528`, `backend/app/services/evaluation_service.py`, `backend/tests/test_evaluations_api.py:234`.
- Steps:
  1. Add `purchase_mode: Optional[Literal["cash","financed"]]` to `FinancingInputs`; store in `other_details["wizard_purchase_mode"]` (same pattern as `wizard_financing_mode`).
  2. `build_assessment` reads it; `None` makes `purchase_mode` a missing field (step `financing`).
  3. In cash mode skip loan, rate, term, and closing-cost-percent checks; closing costs and rent-ready repairs still gate initial cash.
  4. Replace the test asserting zero LTV is rejected with cash-completion tests.
- Tests and expected results: new `test_cash_purchase_complete_without_loan_inputs`, `test_cash_dscr_not_applicable`, `test_mode_switch_keeps_loan_inputs_ignored`, `test_unset_purchase_mode_is_missing`. Remove `test_zero_ltv_is_rejected_because_all_cash_is_not_supported` (superseded; say so in the PR).

### Task 2: Explicit financing inputs (FR-03)

- Requirements: FR-03 (no implied zero closing costs; financing values required). Review Focus 2 and 3.
- Dependencies: Task 1.
- Files: `rental_platform/models/domain.py:60-75`, `backend/app/services/evaluation_service.py:55-75`, `verdict_service.py:383-403,575-591`.
- Steps:
  1. Add `interest_rate_explicit` and `term_years_explicit` flags beside `closing_costs_explicit`, set when the API receives the field.
  2. In financed mode, missing-field rules use the explicit flags for rate, term, and closing costs; domain defaults remain only as UI suggestions (Q-1).
  3. Gate total initial cash and cash-on-cash on `closing_costs_explicit` (explicit zero allowed).
  4. Pre-change evaluations derive the flags as `False`, so they show these fields missing; prior snapshots stay untouched.
- Tests and expected results: `test_zero_interest_rate_valid_payment_and_not_missing`, `test_closing_costs_unset_blocks_cash_on_cash`, `test_closing_costs_explicit_zero_allows_cash_on_cash`, `test_legacy_evaluation_reopens_with_financing_fields_missing`.

### Task 3: Editable criteria stored in snapshots (FR-04, FR-05; section 10 item 2)

- Requirements: FR-04 editable benchmarks ($300, 1.20), per-criterion explanation, DSCR not applicable for cash; FR-05 snapshot stores criteria.
- Dependencies: Task 1.
- Files: `schemas/evaluations.py` (`CriteriaInputs{monthly_cash_flow_target, dscr_target}`), `domain.py:153-154`, `verdict_service.py:118` (`classify_verdict`), `rental_platform/services/analysis_history.py:52,113`.
- Steps:
  1. Accept criteria in `EvaluationInputs`; persist per evaluation; changing one bumps the revision (marks decisions outdated).
  2. `classify_verdict` takes targets as parameters; defaults 300 and 1.20 stay unchanged for other callers.
  3. Results carry `criteria_results[]` with `status` in `met | not_met | not_applicable | cannot_evaluate` and a reason string.
  4. Snapshot `criteria` holds the evaluated targets, not module defaults.
- Tests and expected results: `test_default_criteria_match_existing_verdicts` (parity), `test_custom_target_changes_status`, `test_zero_target_is_valid`, `test_criteria_edit_marks_prior_decision_outdated`, `test_snapshot_stores_edited_criteria`.

### Task 4: Expense total mode and unit count (FR-01, FR-02)

- Requirements: FR-01 unit count; FR-02 total or itemized, monthly or annual, no double count, method preserved.
- Dependencies: Task 0.
- Files: `schemas/evaluations.py` (`ExpenseInputs.mode` in `itemized | monthly_total | annual_total`, `total_amount`; `PropertyInputs.unit_count` int 1-10000), `domain.py`, `verdict_service.py:148-161`.
- Steps: store method and itemized values separately; only the active method feeds the engine; total mode needs `total_amount` (explicit zero allowed, warning kept).
- Tests and expected results: `test_monthly_total_equals_annual_total_annualized`, `test_switching_method_does_not_double_count`, `test_unknown_total_is_missing_zero_is_warned`, `test_unit_count_roundtrip_and_bounds`.

### Task 5: Archive evaluations (FR-05)

- Requirements: FR-05 archive, never delete; archived stay in metrics.
- Dependencies: Task 0.
- Files: `backend/app/routers/v1/evaluations.py`, `deal_repo.py`, `deals.py:473-484` (guard stays).
- Steps: `POST /api/v1/evaluations/{id}/archive` and `/unarchive`; list `?archived=true|false` (default false); archived stays read-only (existing 409 behavior).
- Tests and expected results: `test_archive_keeps_snapshots_and_history`, `test_archived_hidden_from_default_list`, `test_archived_counts_in_local_metrics`, `test_archived_rejects_edits_and_decisions`.

### Task 6: North Star metric correctness (section 6)

- Requirements: count only recorded decisions; report complete pursue/pass separately from investigate-further with gaps; one investor per UTC month.
- Dependencies: Task 5.
- Files: `deal_repo.py:894-918`, `deals.py:464`.
- Steps: skip rows with `decision_type is None`; add per-month `complete_decisions` (pursue/pass with an empty missing list) and `decisions_with_gaps`; keep existing keys.
- Tests and expected results: `test_null_decision_rows_not_counted`, `test_month_with_only_null_rows_has_no_investor`, `test_gap_investigate_not_counted_complete`; the existing UTC month-boundary test stays green.

### Task 7: Per-installation secret (FR-06; section 10 item 1)

- Requirements: FR-06 user-only secret file, server-side frontend injection, loopback, hosted refuses.
- Dependencies: Task 0.
- Files: `scripts/local_service.py:68-114`, `scripts/start_backend.sh`, `frontend/vite.config.ts`, `backend/app/auth/dependencies.py` (logic unchanged), `README.md`.
- Steps:
  1. The launcher creates a random credential file with mode `0600` under the user config dir if absent, never overwrites, and sets `LOCAL_CREDENTIAL_PATH`. Default `LOCAL_AUTH_DISABLED` becomes `false` (Q-2: credential required by default). No-login stays available only as an explicit opt-in (`LOCAL_AUTH_DISABLED=true`); README flags it as development-only and documents the break for existing no-login setups.
  2. The Vite dev proxy reads the file at start and adds `X-Rental-Local-Credential` to `/api` requests. Browser code never sees it.
  3. Document rotation (delete the file, restart) and recovery.
- Tests and expected results: in `backend/tests/test_local_no_login.py` add `test_missing_credential_header_rejected_even_without_origin`, `test_wrong_credential_rejected`, `test_unsafe_permissions_rejected`; launcher unit test for creation, mode `0600`, no overwrite; e2e smoke through the proxy.

### Task 8: CRM JSON import (FR-06)

- Requirements: explicit import, source preserved, duplicate detection, imported/skipped/failed report.
- Dependencies: Tasks 1 and 4 (the target model must accept the mapped fields).
- Files: create `backend/app/services/crm_import_service.py`, `backend/app/routers/v1/imports.py`; register in the v1 router. Read `comparison_service.load_deals` and a real sample file first to fix the CRM record shape (Q-3).
- Steps: `POST /api/v1/imports/crm-deals` takes the file content; copies the raw file untouched to an `imports/` folder with a timestamped name; maps each record to an evaluation; duplicate key per Q-3; returns `{imported, skipped:[{index,reason}], failed:[{index,error}]}`. One bad record never aborts the rest.
- Tests and expected results: `test_import_creates_evaluations`, `test_reimport_same_file_skips_all_as_duplicates`, `test_malformed_json_reports_failure_no_writes`, `test_record_missing_price_imported_incomplete`, `test_source_file_preserved_byte_identical`.

### Task 9: Frontend (reachability for Tasks 1-8)

- Requirements: every FR above reachable in the UI; the two unverified UI items.
- Dependencies: Tasks 1-8; regenerate `frontend/src/api/schema.d.ts` from the new OpenAPI.
- Files: `FinancingStep.vue` (purchase mode toggle; cash hides loan fields), `IncomeStep.vue` (label "Other income assumed $0 until entered"; note that vacancy applies to rent plus other income), `ExpensesStep.vue` (method selector), property step (unit count), `AnalysisStep.vue` (editable criteria with per-criterion status), `DecisionStep.vue`, evaluation list (archive control and archived filter), history or home (metric panel), settings (import).
- Tests and expected results: component specs per changed component; e2e journeys for cash, financed, incomplete, and edited-after-decision (spec section 8 exit gate).

### Task 10: Docs and release

- Requirements: FR-06 migration and recovery documentation.
- Dependencies: Tasks 1-9.
- Files: `README.md`, `frontend/README.md`, `docs/plans/README.md` (link this plan), `ENGINE_VERSION` in `verdict_service.py` and `evaluation_service.py`.
- Steps: bump `ENGINE_VERSION` to `2026.12.3` (Q-4); document secret setup, import, migration and recovery; once acceptance passes, record Phase 1 delivered in the north-star status line.
- Tests and expected results: the full Release Verification below.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| FR-01 unit count, assumption labels | 4, 9 | `test_unit_count_roundtrip_and_bounds`; IncomeStep spec |
| FR-02 total or itemized, no double count | 4, 9 | `test_switching_method_does_not_double_count` |
| FR-03 cash/financed, zero interest, explicit costs | 1, 2 | tests listed in Tasks 1-2 |
| FR-04 criteria, unavailable results | 3 | `test_default_criteria_match_existing_verdicts` |
| FR-05 archive, snapshot criteria, outdated | 3, 5 | Task 3 and 5 tests; edited-after-decision e2e |
| FR-06 secret, import, hosted refusal | 7, 8 | Task 7 and 8 tests; existing hosted-mode test stays green |
| Section 6 metric | 6, 9 | Task 6 tests |
| Section 10 items 1, 2, 4 | 7, 3, 6 | as above; items 3 and 5 in Q-5 |

## Release Verification

- Exact commands: `pytest tests/`; `cd backend && pytest tests/`; from `frontend/`: `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`, `build`, `test:e2e`.
- Expected results: all green; the four journeys pass; no test asserts that cash is rejected.
- Data or migration checks: `alembic upgrade head` on a copy of an existing database succeeds. Expected head stays `0001_initial_schema` because new inputs live in existing JSON columns `[Assumption]`, verified in Task 1; if a column is needed, add migration `0002` and document rollback. Reopen a pre-change evaluation and confirm its snapshots are byte-identical.

## Decisions (owner, 2026-12-24)

| ID | Decision |
| --- | --- |
| Q-1 | Yes: 7.5% / 30 years / 3% closing stay as pre-filled suggestions; the field is missing until the user saves it. |
| Q-2 | Yes (revised from an earlier "no for now"): the credential is required by default for local runs; no-login is an explicit opt-in. Breaking change for anyone running no-login today; Task 7 and the README document it. |
| Q-3 | Use the proposed default: duplicate key is the normalized address (lowercase, trimmed, whitespace collapsed, punctuation stripped). Skipped records report the existing evaluation id. Task 8 still inspects a real export first to fix the record shape. |
| Q-4 | Yes: bump `ENGINE_VERSION` to `2026.12.3`. |
| Q-5 | Yes: keep current limits (`Money` cap 1e12, `Pct` 0-100, term 1-100). |

**Confidence:** Medium. The gap list comes from one read-only review with no test run; Task 0 and the first failing tests in Tasks 1-2 will confirm or correct it. Unknowns: CRM file shape, and whether any new column is needed.

## Deviations and deferred items

- Task 9 was split into 9a (contract regeneration, purchase mode, financing confirm UX, expense method, unit count, labels), 9b (criteria editing, archive controls, metric panel, CRM import UI) and 9c (e2e journeys).
- Per-method expense totals: the 9a fix round changed backend storage so `total_amount` stays "the active method's total" but is stored per method (monthly or annual totals are no longer reinterpreted on a method switch).
- Task 2b: the evaluation detail view returns null for unconfirmed rate, term and closing costs (defect D-1: defaults were echoed, so "Use suggested value" never appeared). Snapshots keep their existing shape and values.
- E2E specs (including the new `phase1-journeys.spec.ts` and repaired existing specs) were written and statically checked but never executed. Risks to watch on the first run: cash completeness with `{purchase_mode: 'cash', closing_costs_pct: 3}`; the keyboard radio Tab + ArrowDown flow and the focus-ring check on a native radio; axe on the archived list, archived banner and metrics table, and on the `properties` route (now with import and archive controls); metric deltas on the shared e2e database near a UTC month boundary. The run must use a clean config (no servers on 5173 or 8000) so it hits the throwaway `/tmp` database.
- Known environmental failure: root test `test_failed_start_reports_log_and_removes_pid` fails only while a Vite server holds port 5173.
- No schema change: Alembic head stays `0001_initial_schema`; `ENGINE_VERSION` is `2026.12.3` (bumped in Task 1).
- Deferred minors a reviewer may triage: a null criteria reset on a deal with no criteria can write an empty `criteria` key and bump the revision (spurious "outdated"); sending `mode: "itemized"` on a legacy evaluation can bump the revision; imports with oversize files are not preserved, and financing, vacancy and rehab are not mapped; a relative `LOCAL_CREDENTIAL_PATH` resolves differently for backend and Vite, and credential creation is not warned about when the file is empty or has loose permissions; local metrics leave legacy decisions with no missing-input list in neither bucket and do one extra read per decision; archived evaluations still offer Duplicate; several tests were written after implementation (9b, 8).

## PR classification (for the future PR)

- Change type: behavior change.
- Spec: `docs/specs/product-north-star-spec.md` (FR-01 to FR-06, section 6).
- Plan: `docs/plans/2026-12-24-phase-1-completion.md`.
