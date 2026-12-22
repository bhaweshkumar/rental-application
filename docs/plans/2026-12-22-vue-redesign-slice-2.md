# Vue Redesign Slice 2 Implementation Plan

**Status:** Approved by owner 2026-12-22 (spec, ADR-8 warn, ADR-9, Q-1 to Q-8). No task may start until the
specification is approved and ADR-8 and ADR-9 are signed off.

## Goal

Close the decision loop for an evaluation: one verdict engine with the confirmed
calculation defects fixed, server-built immutable snapshots (Save analysis), an
Investment Decision step with completeness blocking, a History tab with
read-only snapshot views and derived "Outdated" labels, and a per-evaluation
Activity timeline.

## Source Specification

- `docs/specs/2026-12-22-vue-redesign-slice-2-spec.md` (REQ-DEC-01 to 14,
  NFR-DEC-01 to 09, ADR-1 to 9, defects D-1 to D-6)
- `docs/specs/2026-12-21-vue-redesign-slice-1-spec.md` (amended by pointer)
- `docs/specs/product-north-star-spec.md` (FR-05, deviation in ADR-8)

## Execution order and gates

Phase A (baseline and failing tests) → Phase B (calculation package) → Phase C
(backend) → Phase D (frontend) → Phase E (end to end and release). Every task is
test-first: write the test, run it, show it failing for the stated reason, then
implement, then show it passing. Each task ends with its suites green.

- **Gate 0 (before Task 1):** owner approves the spec, ADR-8, ADR-9, and answers
  Q-1 to Q-8 (defaults apply if unanswered).
- **Gate B (before Phase C):** `pytest tests/` green; parity and defect tests
  pass; `ENGINE_VERSION` is `2026.12.2`.
- **Gate C (before Phase D):** `cd backend && pytest tests/` green;
  `alembic upgrade head` on a copy of an existing database succeeds with head
  unchanged (`0001_initial_schema`) unless Q-4 or Q-5 flipped.
- **Gate D (before Phase E):** `npm run type-check`, `lint`, `test:unit` green
  against regenerated `schema.d.ts`.

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `rental_platform/services/underwriting_service.py` | `None` for non-positive denominators (D-4) | Modify |
| `rental_platform/services/verdict_service.py` | No-debt cash flow, repairs rule, zero rent, `evaluate_deal_assessment`, status reasons, `ENGINE_VERSION` | Modify |
| `rental_platform/services/analysis_history.py` | `build_snapshot_payload` (schema v2); `restore_snapshot` v1-only guard | Modify |
| `rental_platform/services/__init__.py` | Re-exports | Modify |
| `tests/test_underwriting.py`, `tests/test_service_gap_coverage.py` | Six assertions to `is None`, negative-denominator cases | Modify |
| `tests/test_verdict_workflow.py`, `tests/test_analysis_history.py`, new `tests/test_assessment_parity.py` | Defect, parity, builder, determinism tests | Modify / Create |
| `backend/app/services/evaluation_service.py` | Results from the new engine, `output_states`, `missing_fields_by_step`, `editable_view`, `ENGINE_VERSION` | Modify |
| `backend/app/models/schemas/evaluations.py` | `STEPS` + `decision`; request and response models; shared envelope | Modify |
| `backend/app/models/schemas/decisions.py` | Save, decision, readiness, history, activity models; code enums | Create |
| `backend/app/repositories/deal_repo.py` | `bump_revision` flag, no `outdated` write, server-built save and decision methods, namespaced ids, `IntegrityError` re-lookup | Modify |
| `backend/app/routers/v1/evaluations.py` | Existing routes plus the eight new routes (or a sibling module under the same prefix) | Modify |
| `backend/app/routers/v1/deals.py` | `reject_if_evaluation` guard, derived `outdated`, deprecations | Modify |
| `backend/app/services/history_service.py` | Merge, classify decision-linked, legacy reader, `to_utc_z` | Create |
| `backend/app/models/db/deal_verdict.py` | Comment only (column dormant) | Modify |
| `backend/tests/test_evaluations_api.py`, `test_wizard_analysis_creation.py`, deal revision tests | Updated for lowercase status, derived outdated | Modify |
| `backend/tests/test_evaluation_snapshots_api.py`, `test_evaluation_decisions_api.py`, `test_evaluation_history_api.py`, `test_deals_guard.py`, `test_revision_rule.py` | New suites | Create |
| `frontend/scripts/dump-openapi.py`, `frontend/src/api/schema.d.ts` | Regenerate | Modify |
| `frontend/src/steps.ts`, `stepFields.ts`, `components/StepNav.vue`, `AppShell.vue`, `router` | Sixth step, section, routes | Modify |
| `frontend/src/api/client.ts` | Typed save, readiness, decision, history, activity calls | Modify |
| `frontend/src/stores/history.ts`, `stores/decision.ts` | New setup-style stores | Create |
| `frontend/src/components/steps/AnalysisStep.vue`, `format.ts` | Lowercase status, `output_states`, "no debt", Save analysis | Modify |
| `frontend/src/components/steps/DecisionStep.vue` | Decision step | Create |
| `frontend/src/views/HistoryView.vue`, `SnapshotView.vue`, `ActivityView.vue`, `components/EvaluationTabs.vue` | History, snapshot, activity | Create |
| `frontend/src/__tests__/noMoney.spec.ts` | NFR-DEC-05 gate | Create |
| `frontend/e2e/decision-loop.spec.ts`, `decision-restart.spec.ts`, `decision-a11y.spec.ts` | End to end | Create |
| `AGENTS.md`, `docs/specs/README.md`, `docs/plans/README.md`, slice 1 spec and plan pointers, north star FR-05 pointer | Docs | Modify |

## Ordered Tasks

### Phase A: Baseline and failing tests

#### Task 1: Baseline, greps, and guard inventory (no production change)

- Requirements: spec A-1, ADR-9, Change Impact
- Dependencies: Gate 0
- Steps:
  1. Run `pytest tests/` and `cd backend && pytest tests/`; record counts per
     file (draft baseline: 778 passed, 1 xfailed; 153 passed). Run the frontend
     unit suite and record counts.
  2. Grep every reader of `verdict_outputs`, every assertion of `0`/`0.0` on
     the three underwriting functions, every use of `outdated`, and every
     `/deals` write call in `backend/tests` and `frontend/src`; confirm the
     lists in spec ADR-2, D-4, and ADR-9.
  3. Check whether `tests/test_ported_verdict_boundaries.py` asserts statuses
     that change under ADR-2.
  4. Confirm that no existing test creates an evaluation deal and then calls a
     `/deals` write route (ADR-9 blast radius).
- Tests and expected results: baseline and grep results appended to spec
  Appendix A. Stop and report if the baseline fails in unrelated files.

#### Task 2: Commit the defect probes as failing tests

- Requirements: D-1 to D-6, A-1, Appendix A
- Dependencies: Task 1
- Files: `tests/test_verdict_workflow.py`, `tests/test_underwriting.py`,
  `tests/test_analysis_history.py`, `backend/tests/test_evaluations_api.py`
- Steps: write one test per row of the defect register using the "base"
  fixture, with the exact names in the register. Add the status-mapping
  fixtures (ADR-2) and the canonical field-name table test. Run each and record
  the failing message.
- Tests and expected results: every new test fails for the stated reason;
  existing tests are untouched and green. Commit nothing (the owner commits).

### Phase B: Calculation package

#### Task 3: D-4 and D-3, denominators and no-debt cash flow

- Requirements: REQ-DEC-02, D-3, D-4
- Dependencies: Task 2
- Steps:
  1. `calculate_dscr`, `calculate_cap_rate`, `calculate_cash_on_cash` return
     `None` for price, debt service, or invested cash <= 0.
  2. `evaluate_deal_verdict`: cash flow is NOI/12 when debt service is 0; DSCR
     state `not_applicable` with reason "No debt service".
  3. Update the six existing zero assertions to `is None`; keep
     `test_service_gap_coverage.py:118`.
  4. Check `services/__init__.py` re-exports and every caller found in Task 1.
- Tests and expected results: D-3 and D-4 tests pass; negative-denominator
  cases return `None`; `pytest tests/` green.

#### Task 4: D-5, D-6, D-1, D-2, single engine

- Requirements: REQ-DEC-02, ADR-2, D-1, D-2, D-5, D-6
- Dependencies: Task 3
- Steps:
  1. D-5: `monthly_rent` None is missing, status `investigate`; 0 is entered and warns `RENT_ZERO` (ADR-8).
  2. D-6: `get_missing_fields_for_step("property")` lists `rent_ready_repairs`
     when None; legacy path returns `None` total cash and CoC for None repairs
     or closing costs.
  3. `evaluate_deal_assessment(deal)`: map `DealProfile` to
     `VersionedAssessment`, union step-level missing fields, force
     `investigate` on any missing field, add per-unmet-target reasons for
     `investigate` with nothing missing (ADR-2 table).
  4. Bump `ENGINE_VERSION` to `2026.12.2`.
- Tests and expected results: D-1, D-2, D-5, D-6 tests pass; parity test
  (5 fixtures, metrics within 1e-9, status and reasons per ADR-2 mapping);
  status boundary tests (equal to target passes, below is `investigate`,
  negative cash flow is `fail`); zero-rent, zero-price, zero-debt fixtures
  return `null` metrics, never 0.0.

#### Task 5: Snapshot builder, schema v2

- Requirements: REQ-DEC-02, ADR-6, NFR-DEC-07
- Dependencies: Task 4
- Steps:
  1. `build_snapshot_payload(deal, origin, revision, engine_version)` returns
     the schema v2 payload: `assumptions.criteria` with every target used,
     warning objects, flat `missing_fields`, no `verdict_outputs`, no
     wall-clock value.
  2. `make_snapshot` delegates or is removed; `restore_snapshot` gets a
     `schema_version == 1` guard and docstring.
- Tests and expected results: determinism (same input, equal payload twice);
  isolation from later mutation; `origin` key; flat missing list; by-step
  mapping covers every name in the canonical table; v1 restore tests still pass.

**Phase B exit check (Gate B):** `pytest tests/` green.

### Phase C: Backend

#### Task 6: Revision rule and derived outdated

- Requirements: REQ-DEC-05, ADR-3
- Dependencies: Gate B
- Files: `deal_repo.py`, `evaluation_service.py`, `deals.py`
- Steps:
  1. `editable_view(profile)` over the editable input groups (spec ADR-3),
     excluding `verdict_outputs`, derived financing, and `current_step`.
  2. `update_assessment_with_revision(..., bump_revision: bool)`: CAS always
     enforced; when false, update `deal_data`, `current_step`, `updated_at`
     without a revision change. Stop writing `DealVerdict.outdated`.
  3. `PUT /evaluations/{id}` decides `bump_revision` by comparing
     `editable_view` before `refresh_deal_calculations`.
  4. `_decision_dict` and `/deals/{id}/verdicts` return derived `outdated`
     (ADR-3 item 6); read `current_revision` and records in one transaction.
  5. Archived evaluations: PUT, save, and decide return 409
     `EVALUATION_ARCHIVED`.
- Tests and expected results (`test_revision_rule.py`): per input group bump
  (property, price, rent, each expense, each financing field, repairs, state,
  asset type); step-only and no-op PUT unchanged; stale `verdict_outputs` row
  plus step-only PUT unchanged; `current_step='decision'` unchanged; stale
  `expected_revision` still 409; archived 409; the old flag-flip tests are
  rewritten to assert derived values; `test_wizard_analysis_creation.py:192`
  rewritten per ADR-3 item 5.

#### Task 7: `/deals` guard and provenance

- Requirements: ADR-9, NFR-DEC-06
- Dependencies: Task 6
- Steps: add `reject_if_evaluation` and apply it to `PUT`, status `PATCH`,
  `analyses`, `decisions`, `revision-analysis`, archive and delete; 409
  `EVALUATION_MANAGED`; `deprecated=True` on the two POSTs.
- Tests and expected results (`test_deals_guard.py`): each guarded route
  returns 409 for an evaluation deal, writes nothing, and does not bump the
  revision; each still works for a plain deal; existing `/deals` suites green.

#### Task 8: Repository methods

- Requirements: ADR-5, ADR-7, NFR-DEC-01
- Dependencies: Task 6
- Steps:
  1. Namespaced ids: `uuid5(deal_id, "snapshot:" + op)`, `"decision:"`,
     `"decision-snapshot:"`.
  2. `save_analysis_snapshot_server_built` and `record_decision_with_snapshot`
     per the ADR-7 contract: CAS first, read `deal_data` after, build, insert,
     one activity event, no commit.
  3. Replay by stored id scoped to the deal, comparing revision, type,
     normalized notes, and sorted code set; catch `IntegrityError`, roll back
     the nested transaction, re-lookup. One `normalize_notes_and_codes`
     function. Explicit `None` metric columns. Soft cap of 500 snapshots.
- Tests and expected results (repo level): replay, mismatch conflict, concurrent
  same-`operation_id` (two sessions, no 500), cross-evaluation and cross-owner
  reuse independent, no metric column 0.0 when unavailable, rollback with
  failure injected at each of snapshot, decision, and activity inserts (zero
  rows in all three tables).

#### Task 9: Evaluation detail contract and `decision` step

- Requirements: REQ-DEC-02, REQ-DEC-08, REQ-DEC-10
- Dependencies: Tasks 4, 6
- Steps: `compute_results` from `evaluate_deal_assessment`; lowercase status,
  nullable `outputs`, `output_states`, `missing_fields_by_step`; add `decision`
  to `STEPS`; response models and shared `ApiEnvelope[T]` for `GET`/`PUT`;
  `is_complete` follows the new property rule.
- Tests and expected results: updated `test_evaluations_api.py`;
  `test_incomplete_until_repairs_entered`; `test_is_complete_flips_when_repairs_missing`;
  Home counts reflect incomplete evaluations; no-debt shows `not_applicable`
  DSCR and `investigate`; `current_step` values `analysis` and `decision` both
  accepted; response validates against its model.

#### Task 10: Save, readiness, and decision endpoints

- Requirements: REQ-DEC-01, 03, 04, NFR-DEC-06
- Dependencies: Tasks 5, 8, 9
- Steps: `POST /analyses`, `GET /decision-readiness`, `POST /decisions` with
  UUID4 ids, bounded inputs, code enum, check order from REQ-DEC-04, error
  bodies (`INCOMPLETE_DECISION`, `WARNINGS_NOT_ACKNOWLEDGED`), exception to
  HTTP mapping from ADR-7.
- Tests and expected results: all REQ-DEC-01/03/04 acceptance criteria;
  pursue and pass blocked per missing-field class; investigate allowed with
  missing fields stored; warning acknowledgment; invalid type 422; extra body
  keys 422; archived 409; cap 409; cross-owner and non-evaluation 404; the
  stored payload equals the builder output.

#### Task 11: History, detail, and activity endpoints

- Requirements: REQ-DEC-06, 07, NFR-DEC-09
- Dependencies: Task 10
- Steps: `history_service` (algorithm of REQ-DEC-06, decision-linked
  classification, legacy reader per `schema_version`, `legacy_status`,
  provenance); `GET /history`, `/analyses/{id}`, `/decisions/{id}`,
  `/activity` (uses `list_activity_events(deal_id=...)`); `to_utc_z`.
- Tests and expected results (`test_evaluation_history_api.py`): ordering;
  paging with decision-linked snapshots on boundaries; legacy snapshot linked
  by a decision appears once; legacy statuses `Pass`, `Caution`, `Fail`; v1 and
  v2 fixtures; client-supplied provenance; mixed naive and aware timestamps;
  owner and evaluation scoping; every timestamp ends in `Z`; duplicate
  evaluation has empty History and Activity; responses validate against models.

#### Task 12: Migration check

- Requirements: spec Data model changes
- Dependencies: Task 11
- Steps: confirm no model column changed; run the round trip. If Q-4 or Q-5
  flipped, add `0002_*.py` (`down_revision = "0001"`, `batch_alter_table`,
  nullable, with downgrade); never edit `0001`.
- Tests and expected results: `alembic upgrade head`, `alembic check`, and
  upgrade of a copy of an existing database leave head at `0001` (or `0002`)
  with no autogenerate diff.

**Phase C exit check (Gate C):** both pytest suites green; migration check
passes.

### Phase D: Frontend

#### Task 13: Types and steps

- Requirements: REQ-DEC-08, REQ-DEC-10
- Dependencies: Gate C
- Steps: run `frontend/scripts/dump-openapi.py` and regenerate `schema.d.ts`;
  add `decision` to `steps.ts`; update `StepNav` to six steps; add typed client
  functions; remove hand-written duplicates of API shapes.
- Tests and expected results: `npm run type-check` green; Vitest for six steps,
  resume on `analysis` and `decision`; `stepFields.spec.ts` still mirrors
  backend bounds.

#### Task 14: Analysis step update (status, no-debt, Save analysis)

- Requirements: REQ-DEC-02, 09, 13, 14
- Dependencies: Task 13
- Steps: lowercase status labels from one map (Q-3); `output_states`-driven
  rendering ("no debt" for `not_applicable` DSCR, "unavailable" otherwise, an
  "Incomplete: financing" banner and "provisional" cash flow label);
  Save analysis button (flush, status check, post, same `operation_id` on retry,
  new id after success, live region, snapshot link, conflict and archived
  states).
- Tests and expected results: Vitest for the save state machine (flush then
  status then post, retry reuses id, success regenerates id, failed or conflict
  blocks without a call), formatter test for "no debt" (slice 1 AC preserved),
  label map, disclaimer present.

#### Task 15: History, decision, and noMoney gate stores

- Requirements: REQ-DEC-10, 11, 12, NFR-DEC-05
- Dependencies: Task 13
- Steps: `stores/history.ts` (list, paging by `next_offset`, detail loads,
  error versus empty), `stores/decision.ts` (readiness, submit, warning
  gating, id handling), setup-store style, reading `evaluation.revision` and
  calling `flush()` without touching the save chain; add `noMoney.spec.ts`.
- Tests and expected results: store unit tests for each state; `noMoney.spec.ts`
  fails on a planted arithmetic expression and passes on the tree.

#### Task 16: Decision step

- Requirements: REQ-DEC-10, 13, 14
- Dependencies: Tasks 14, 15
- Steps: `DecisionStep.vue`: status and reasons from API, missing fields
  grouped by step with links and labels from `stepFields.ts`, warning
  checkboxes, notes with a 2000-character counter, three decision buttons
  (`aria-disabled` with text reason when blocked), latest decision card with
  outdated label, error handling from the error body.
- Tests and expected results: component tests for blocked, allowed, warning
  gating, 422 `INCOMPLETE_DECISION` re-render, 409, success reset with a new
  `operation_id`; never shows "recorded" on failure.

#### Task 17: History tab and snapshot view

- Requirements: REQ-DEC-11, 13
- Dependencies: Task 15
- Steps: `EvaluationTabs.vue` (Steps, History, Activity), routes
  `/evaluations/:id/history` and `/history/:kind/:recordId`,
  `HistoryView.vue` and `SnapshotView.vue` (read-only, legacy and partial
  records show "unavailable", "Client-supplied, unverified" label, legacy
  status text, outdated copy, disclaimer).
- Tests and expected results: list ordering, labels as text, empty state, error
  state with retry, load more, read-only (no inputs, no save), legacy fixture
  renders, decision view loads its snapshot.

#### Task 18: Activity timeline

- Requirements: REQ-DEC-12
- Dependencies: Task 15
- Steps: `ActivityView.vue` with labels, times, links to records (none for
  `status_changed`), pagination, empty and error states, "record
  unavailable" on a 404.
- Tests and expected results: component tests for each state and link target.

**Phase D exit check (Gate D):** `npm run type-check`, `lint`, `test:unit` green.

### Phase E: End to end and release

#### Task 19: Playwright flows, restart, accessibility, performance

- Requirements: REQ-DEC-09 to 14, NFR-DEC-02, 03, 04
- Dependencies: Gate D
- Steps:
  1. `decision-loop.spec.ts`: create, fill, Save analysis, edit, History shows
     Analysis Outdated; Pursue blocked with gap links; fix gaps, record
     Pursue; edit, decision Outdated, snapshot read-only with original inputs;
     step navigation alone marks nothing outdated; edit then immediate Save
     contains the edit; failed autosave and conflict block the actions;
     backend-down state.
  2. `decision-restart.spec.ts`: save, decide, edit, restart uvicorn, same
     records and Outdated labels.
  3. `decision-a11y.spec.ts`: axe (wcag2a, wcag2aa, wcag21a, wcag21aa,
     wcag22aa, no rule disabled) on `decision`, `history`, snapshot view,
     `activity`, including empty, error, conflict, and blocked states;
     keyboard-only save, decide, open history, open snapshot.
  4. Timing capture against the slice 1 budgets (load < 2 s, interaction
     < 200 ms, server round trip < 500 ms); record in spec Appendix B.
- Tests and expected results: all pass, or deviations are recorded with the
  measured numbers.

#### Task 20: Docs and index

- Requirements: spec Change Impact
- Dependencies: Task 19
- Steps: update `AGENTS.md` application map (History, decisions; remove the
  stale "frontend does not exist" line), slice 1 spec and plan pointers, north
  star FR-05 pointer to ADR-8, spec status to the owner's decision.
- Tests and expected results: link check of changed docs; the PR classifies as a
  behavior change with these spec and plan paths.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-DEC-01 | 8, 10, 14 | Save API tests; store tests; E2E |
| REQ-DEC-02 | 2 to 5, 9 | Defect, parity, boundary tests; contract tests |
| REQ-DEC-03 | 10 | Readiness service tests; blocked-field matrix |
| REQ-DEC-04 | 8, 10, 16 | Decision API tests; rollback at three inserts; concurrency |
| REQ-DEC-05 | 6 | Revision rule suite; derived outdated fixtures |
| REQ-DEC-06 | 11, 17 | History algorithm and legacy tests |
| REQ-DEC-07 | 11, 18 | Activity tests |
| REQ-DEC-08 | 9, 13 | Response model validation; `type-check` |
| REQ-DEC-09 | 14, 19 | Save state machine; E2E |
| REQ-DEC-10 | 9, 13, 16 | Step tests; decision component tests |
| REQ-DEC-11 | 17, 19 | History view tests; E2E |
| REQ-DEC-12 | 18 | Activity view tests |
| REQ-DEC-13 | 14, 16, 17 | Label map; disclaimer assertions |
| REQ-DEC-14 | 14, 16, 19 | Flush-then-check tests; E2E |
| NFR-DEC-01 | 8, 10 | Three-insert rollback tests |
| NFR-DEC-02 | 19 | Restart E2E |
| NFR-DEC-03 | 19 | Timing record in Appendix B |
| NFR-DEC-04 | 19 | axe and keyboard run |
| NFR-DEC-05 | 15 | `noMoney.spec.ts` |
| NFR-DEC-06 | 7, 10, 11 | Guard and scoping tests; no payload in errors |
| NFR-DEC-07 | 5, 8 | No update path; `engine_version` in payload |
| NFR-DEC-08 | none | Optional, not scheduled |
| NFR-DEC-09 | 11 | `to_utc_z` and `Z` tests |
| ADR-8 | 0, 10, 20 | Owner sign-off; FR-05 pointer |
| ADR-9 | 7 | Guard tests |

## Release Verification

- Exact commands:
  - `pytest tests/`
  - `cd backend && pytest tests/`
  - `cd backend && alembic upgrade head && alembic check`
  - `cd backend && alembic upgrade head && alembic downgrade -1 && alembic upgrade head` on a copy of an existing database
  - `cd frontend && npm run type-check && npm run lint && npm run test:unit && npm run build`
  - `cd frontend && npm run test:e2e` (Playwright, including restart and axe)
  - `grep -rn "verdict_outputs" backend/app rental_platform` shows only the
    frozen writer and serialization
- Expected results: all pass; baseline counts from Task 1 plus the new tests;
  no `/deals` write route succeeds on an evaluation deal; no money arithmetic
  in `frontend/src` outside `format.ts`.
- Data or migration checks: existing local database opens, existing evaluations
  show incomplete until repairs are entered, and their first step-only PUT does
  not change any revision; Alembic head unchanged unless Q-4 or Q-5 flipped.
