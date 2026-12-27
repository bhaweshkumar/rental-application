# Phase 6 Strategy Foundation Specification

## Status

Approved by the owner on 2026-12-26 (the open items in Risks stay as plan tasks). It is spec 1 of 4 under roadmap Task 4
(`docs/plans/2026-12-25-platform-roadmap.md`) and Amendment A1 of
`docs/specs/product-north-star-spec.md`. The Flip, Wholesale and short-term rental
(STR) specs build on it and are not written yet. No code starts until the owner
approves this spec and its plan.

## Problem and Goals

Every evaluation today is a long-term rental (LTR). There is no `strategy` value on
an evaluation or a snapshot, and completeness, results and decision readiness are
hard-wired to rental inputs (rent, vacancy, expenses, financing). Flip, Wholesale and
STR cannot be added without a shared place that says which strategy an evaluation is,
which inputs make it complete, and which results it computes.

This spec adds only that shared place. It ships no new strategy. After it merges,
the app behaves exactly as before, and each later strategy spec adds one registry
entry plus its own inputs, formulas, criteria and screens.

Goals:

- Store the strategy on each evaluation, and record it on each snapshot.
- Make completeness, results and decision readiness dispatch on the strategy
  through one registry.
- Let the user pick a strategy at creation. Strategies whose spec has not shipped
  show as "Coming soon" and cannot be selected.
- Keep every existing LTR result, default, route and test unchanged.

## Scope

### In scope

- A `strategy` column on evaluations (`deals` table), with an Alembic migration.
- A backend strategy registry and dispatch for missing fields, results and decision
  readiness.
- The `strategy` field in the evaluation API (create, read, update) and in snapshot
  payloads.
- A strategy picker on the new-evaluation screen and a strategy label on the
  evaluation header.
- A strategy-aware step registry in the frontend.
- Switching strategy through the API (`PUT`), tested with a test-only registered
  strategy.

### Out of scope

- Any Flip, Wholesale or STR inputs, formulas, criteria or result screens. Each has
  its own spec.
- A switch-strategy control in the UI. With one enabled strategy there is nothing
  to switch to; the first strategy spec adds it.
- Compare, History and Activity behavior for non-LTR strategies. Each strategy spec
  defines it. Compare keeps working for LTR as today.
- BRRRR as a strategy value. BRRRR stays the optional `value_add` group on an LTR
  evaluation (existing engine conventions win, roadmap C21 to C24).
- Multifamily unit mix, scenarios, sensitivity, Quick mode.
- New dependencies, route moves, data deletion.

## Users and Scenarios

- **Investor starting a deal:** opens New evaluation, sees four strategy cards
  (Long-term rental selectable; Flip, Wholesale, Short-term rental labeled
  "Coming soon"), picks Long-term rental, and continues exactly as today.
- **Investor with existing deals:** opens an old evaluation or snapshot. It reads as
  Long-term rental with identical results.
- **Later, a strategy spec ships:** its card becomes selectable, and the evaluation
  uses that strategy's required inputs and results. This spec makes that possible
  without changing LTR code.

## Assumptions and Decisions

Owner decisions (2026-12-26, recorded in the roadmap): foundation first, then one
spec per strategy in the order Flip, Wholesale, STR; an evaluation can switch strategy
and keeps its inputs; existing rows become `ltr` through a migration default;
criteria are per strategy, editable, with labeled defaults.

My calls in this spec (the owner can overturn any of them):

| ID | Call | Reason |
| --- | --- | --- |
| D1 | Strategy values are lower-case strings: `ltr`, `flip`, `wholesale`, `str`. | Matches existing lower-case enum convention (roadmap C21 to C24). |
| D2 | Strategy is a real column `deals.strategy` (not inside `deal_data`), string, not null, server default `ltr`. | It can be filtered and indexed later, and the owner chose a column. [Assumption] Filtering by strategy is wanted later. |
| D3 | Snapshot payload gets an additive `strategy` key. `schema_version` stays 2. A payload without the key reads as `ltr`. | The key is additive and optional, so no old snapshot or test breaks. A version bump would force changes to the stale validators pinned at version 1 (see Risks). |
| D4 | `ENGINE_VERSION` stays `2026.12.7`. | LTR calculations do not change. |
| D5 | The registry has one enabled entry (`ltr`). The API rejects any other value with 422 and error code `strategy_not_available`. | Strategies must not be selectable before their spec ships. |
| D6 | Criteria for each strategy are stored under that strategy's own key in `other_details`. LTR keeps its current key (`criteria`) and shape. | Switching strategy must not lose criteria. Each strategy spec defines its own key and fields. |
| D7 | Inputs of a strategy that is not the current one stay stored and are ignored, never deleted, on switch. | Owner decision: inputs are kept. |
| D8 | Switching strategy bumps `revision`, which marks existing snapshots outdated through the existing rule (`deal.revision != assessment_revision`). Snapshots keep their recorded strategy. | Reuses the existing outdated mechanism. |

## Functional Requirements

### REQ-701: Strategy column and migration

- Behavior: `deals` has a `strategy` column: string, not null, server default `ltr`.
  A new Alembic revision `0002` adds it (SQLite batch mode, as `env.py` already
  renders) and downgrades by dropping it. Existing rows read as `ltr`.
- Acceptance criteria:
  - Upgrading a copy of a database created at `0001` gives every existing row
    `strategy == "ltr"` and loses no other column value.
  - Downgrade to `0001` succeeds on that copy.
  - A fresh `upgrade head` and the SQLModel metadata agree (no drift).

### REQ-702: Strategy in the evaluation API

- Behavior: `EvaluationCreate` accepts an optional `strategy` (default `ltr`).
  `EvaluationUpdate` accepts an optional `strategy` with `expected_revision` as
  today. Every evaluation response, list row and duplicate includes `strategy`.
  A value that is not a known strategy returns 422 as for any invalid field. A
  known strategy that is not enabled returns 422 with code `strategy_not_available`.
  Duplicate copies the strategy.
- Acceptance criteria:
  - Create without `strategy` gives `ltr`. Create with `ltr` gives `ltr`.
  - Create with `flip` returns 422 `strategy_not_available`. Create with `bogus`
    returns 422.
  - Update with a stale `expected_revision` still returns the existing conflict.
  - Update that changes strategy (with a test-registered strategy) bumps `revision`,
    keeps the other strategy's stored inputs, and returns the new strategy.
  - Response shape otherwise matches current snake_case and `ResponseEnvelope`
    conventions (roadmap C5).

### REQ-703: Strategy registry and dispatch

- Behavior: one backend module holds the registry. Each entry names the strategy,
  whether it is enabled, its required-field check, and its results computation.
  `compute_results`, the missing-fields check and decision readiness call through
  the registry using the evaluation's strategy. The `ltr` entry delegates to the
  current functions unchanged (`_missing` and `compute_results` in
  `evaluation_service.py`, `verdict_service`).
- Acceptance criteria:
  - For any LTR input set, results, `missing_fields`, `complete` and decision
    readiness are byte-for-byte equal to before this change (the existing backend
    suite passes unmodified).
  - A test-registered strategy with a different required-field set drives
    `missing_fields` and readiness for an evaluation set to it, while `ltr`
    evaluations are unaffected.
  - Unknown vs explicit `0` stays distinct for every field (A1 principle 4).

### REQ-704: Snapshots record the strategy

- Behavior: `build_snapshot_payload` writes `strategy` at the top level of the
  payload from the evaluation. Reading a snapshot without the key returns `ltr`.
  `schema_version` stays 2 and the immutability rules are unchanged.
- Acceptance criteria:
  - A new snapshot's payload has `strategy` equal to the evaluation's strategy at
    save time.
  - A pre-existing snapshot (no key) is returned with `strategy == "ltr"`.
  - After a strategy switch, an older snapshot still reports its original strategy
    and is marked outdated.

### REQ-705: Decision rules use the evaluation's strategy

- Behavior: `enforce_decision_rules` and the decision-readiness endpoint use the
  strategy registry's missing fields. Investigate further stays always allowed.
  Pursue and Pass still require no missing fields and acknowledged warnings.
- Acceptance criteria:
  - LTR decision behavior and error codes are unchanged (existing decision tests
    pass unmodified).
  - For a test-registered strategy, pursue is blocked with `IncompleteDecisionError`
    when its required fields are missing and allowed when they are present.

### REQ-706: Strategy picker, label and step registry in the frontend

- Behavior:
  - New evaluation shows four strategy cards: Long-term rental, Flip, Wholesale,
    Short-term rental. Only enabled strategies can be selected. Others show
    "Coming soon" and are disabled (reachable by keyboard, with an accessible
    name that includes "Coming soon"). The enabled list comes from the API, not a
    hard-coded frontend list, so a later spec only changes the backend registry.
  - The evaluation header shows the strategy name.
  - `steps.ts` becomes keyed by strategy. The `ltr` list is the current seven
    steps, unchanged, and `OPTIONAL_STEPS` behavior is unchanged.
- Acceptance criteria:
  - With only `ltr` enabled, the new-evaluation flow takes the same steps as today.
  - Disabled cards cannot be selected by click or keyboard and announce "Coming
    soon".
  - Existing frontend unit tests pass; new tests cover the picker states and the
    strategy-keyed step lookup.
  - The new controls follow the existing accessibility checks (focus order, names).

### REQ-707: LTR non-regression

- Behavior: nothing an LTR user sees or stores changes, other than the added
  `strategy` field and picker.
- Acceptance criteria:
  - `pytest tests/` and `cd backend && pytest tests/` pass with the same counts
    plus the new tests.
  - Frontend `type-check`, `lint`, `test:unit` and `build` pass.
  - `ENGINE_VERSION` is unchanged, and snapshot `schema_version` is still 2.

## Non-Functional Requirements

### NFR-701: No new dependencies

- Behavior: no new Python or npm package.
- Acceptance criteria: `package.json`, `package-lock.json` and backend requirements
  files are unchanged.

### NFR-702: Local data and safe migration

- Behavior: the migration touches only the `deals` table, runs offline, and is
  checked on a copy of the database, never the owner's real file.
- Acceptance criteria: migration verification uses a copy with an explicit
  `DATABASE_URL`. `backend/rental_platform.db` is not modified.

## Errors, Data, and State

- New error code `strategy_not_available` (422) for known but not enabled values.
- Data: one column added to `deals`. No data is deleted. Snapshots are immutable and
  are not rewritten; the missing key is handled at read time.
- State: switching strategy bumps `revision` and so makes saved snapshots outdated.
  It does not change `status`, decisions or history.

## Financial Constraints

- Formulas: none added. LTR formulas are untouched.
- Units and periods: not applicable.
- Defaults and benchmarks: no new benchmark. The default strategy `ltr` only
  preserves current behavior.
- Estimate and disclaimer requirements: unchanged. Outputs remain estimates for
  decision support.

## Testing and Validation

- Backend: migration test on a copy (upgrade, downgrade, default), API tests for
  create, update, duplicate and 422 cases, registry dispatch tests with a
  test-registered strategy, snapshot read-default test, decision-rule tests.
- Frontend: picker states, keyboard access, strategy-keyed steps.
- Commands: `pytest tests/`, `cd backend && pytest tests/`, and from `frontend/`
  `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`, `build`. The
  owner runs `test:e2e`; agents do not (it can write to the real database).

## Risks and Open Questions

| Risk or question | Handling |
| --- | --- |
| Stale validators pin snapshot `schema_version` 1 (`backend/app/models/schemas/deals.py`, `deal_repo.py`, `analysis_history.py` legacy path). Strategy is additive, so they are not touched. | [Evidence] Found by code survey. Left alone; flagged for a later cleanup. |
| A parallel decision check exists in `backend/app/routers/v1/deals.py:502-520`. | The plan must read it and route it through the registry, or state why it is unaffected. |
| Compare with mixed strategies. | Out of scope; defined in each strategy spec. No non-LTR evaluation can exist after this spec. |
| Criteria defaults for new strategies. | Defined in each strategy spec as labeled assumptions (A1 principle 5). |
| [Assumption] The `deals` table has no other writer than the repository layer. | Verify in plan Task 1. |
| Non-LTR snapshots store the LTR engine's `missing_fields`, and `deal_repo.py` (~L1049) counts `decisions_with_gaps` from the payload `missing_fields`. | Recorded, not fixed here (no non-LTR evaluation can exist yet). The Flip spec must define strategy-specific snapshot `missing_fields` and fix that counting. |
| `stepsFor` in `frontend/src/steps.ts` is only used by tests. | The steps views still use `STEPS`. The first strategy spec must wire the strategy into the steps views. |

**Confidence:** Medium-high. The structure follows facts from a read-only code
survey, but the survey did not read the criteria defaults or the full snapshot
`results` shape, and the decision logic in `deals.py` still needs a read.
