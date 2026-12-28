# Phase 14 Print-Optimized Deal Report Implementation Plan

## Goal

Add a read-only, print-styled report for one deal at `/app/reports/:dealId`, a deal picker at `/app/reports`, and a
read-only `latest_analysis_at` field on the evaluations list. No dependency, migration or stored data.

## Source Specification

- `docs/specs/phase-14-print-report-view-spec.md` (REQ-1501 to REQ-1505, NFR-1501 to NFR-1504)

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `backend/app/routers/v1/evaluations.py` | `latest_analysis_at` on list items (D5) | Modify |
| `backend/tests/test_evaluation_latest_analysis_at.py` | D5 tests and payload trace (address, LTR metric keys, decision `snapshot_id`) | Create |
| `frontend/src/workspaceNav.ts`, `frontend/src/router/index.ts` | Reports live, two routes, `section: 'reports'` | Modify |
| `frontend/src/api/client.ts` | `latest_analysis_at` on `EvaluationSummary` | Modify |
| `frontend/src/reportKpis.ts` | KPI registry, value readers, formatters (no arithmetic) | Create |
| `frontend/src/views/ReportsView.vue`, `ReportView.vue` | Picker and report, print stylesheet | Create |
| `frontend/src/views/SnapshotView.vue` | "Open report" link (D11) | Modify |
| `frontend/src/views/__tests__/`, `frontend/src/__tests__/` | Unit tests | Create and update |
| `frontend/e2e/phase14-report.spec.ts` | Journey and axe specs | Create |

## Ordered Tasks

### Task 1: Prerequisite check and backend field

- Requirements: D12, D5, REQ-1502, NFR-1501
- Dependencies: none
- Files: `evaluations.py`, `test_evaluation_latest_analysis_at.py`; check `--target-min` in `tokens.css`
- Steps: confirm `--target-min` and the `.table-wrap` pattern exist (stop if not); write the D5 and trace tests; add the field with one query.
- Tests and expected results: new backend tests pass; `cd backend && pytest tests/` unchanged otherwise.

### Task 2: Navigation and routes

- Requirements: REQ-1501, D1, D2
- Dependencies: Task 1
- Files: `workspaceNav.ts`, `router/index.ts`, `AppShell.spec.ts`, `router.spec.ts`, `e2e/shell.spec.ts`
- Steps: update tests first (planned count 9 to 8, `/app/reports` resolves to `reports`, `/app/reports/d1` to `report`); flip the entry to live with `section: 'reports'`; add routes before the planned spread; add the section to `RouteMeta` and `NavSection`.
- Tests and expected results: nav and router unit tests pass.

### Task 3: KPI registry and picker

- Requirements: REQ-1502, D6, D4
- Dependencies: Task 2
- Files: `reportKpis.ts`, `ReportsView.vue`, tests
- Steps: test registry paths against sample payloads per strategy, null versus 0, percent `12.5` renders `12.5%`; picker tests for one list call, "No analysis yet" without a link, empty state.
- Tests and expected results: tests pass; `noMoney` gate passes.

### Task 4: Report view and print stylesheet

- Requirements: REQ-1503, REQ-1504, D7 to D10, NFR-1502, NFR-1503
- Dependencies: Task 3
- Files: `ReportView.vue`, test
- Steps: tests for section text, labels, null versus 0, stale note, not-found, empty state, `window.print` once, stylesheet content (print block rules, no `attr(href)`), no URL text; then implement with two reads (D10).
- Tests and expected results: tests pass; token-use test passes with no baseline growth.

### Task 5: Snapshot entry point

- Requirements: D11
- Dependencies: Task 4
- Files: `SnapshotView.vue`, `SnapshotComps.spec.ts` or a new test
- Steps: test the link for analysis and for decision (uses `snapshot_id`, absent means no link); add it.
- Tests and expected results: existing snapshot tests unchanged and green.

### Task 6: E2E specs and full verification

- Requirements: REQ-1505, REQ-1504 (manual checks recorded)
- Dependencies: Task 5
- Files: `e2e/phase14-report.spec.ts`
- Steps: journey spec (picker, report, print button spy) and axe at 1280px and 320px; run only this spec through a temporary isolated config.
- Tests and expected results: spec passes or the failure is reported.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-1501 | 2 | nav and router unit tests |
| REQ-1502 | 1, 3 | backend D5 tests, picker unit tests |
| REQ-1503 | 3, 4 | report unit tests |
| REQ-1504 | 4, 6 | stylesheet and print-call unit tests; manual print preview pending |
| REQ-1505 | 6 | axe e2e |
| NFR-1501 | 1, 6 | unchanged `package*.json`, no Alembic change |
| NFR-1502 | 3, 4 | `noMoney` gate |
| NFR-1503 | 4 | one list call, D10 reads only |
| NFR-1504 | all | full suites |

## Release Verification

- Exact commands: `cd backend && .venv/bin/python -m pytest tests/`; root `pytest tests -q`; from `frontend/`: `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`, `build`; the new e2e spec through an isolated config.
- Expected results: all pass; `package*.json`, backend requirements, `ENGINE_VERSION` unchanged.
- Data or migration checks: none; no Alembic file added.
