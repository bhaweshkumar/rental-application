# Phase 22 UI Polish Implementation Plan

## Goal

Fix the six owner-observed UI defects of 2026-12-27 with existing tokens and formatters. Display only; no backend, route, dependency or migration change.

## Source Specification

- `docs/specs/phase-22-ui-polish-spec.md`

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `frontend/src/views/ReportView.vue` | One merged reasons list; money format for money assumptions | Modify |
| `frontend/src/views/SensitivityView.vue` | Cell words, color legend, select sizing | Modify |
| `frontend/src/components/ui/KpiTile.vue` | No mid-value wrap | Modify |
| `frontend/src/App.vue`, `frontend/src/components/AppShell.vue` | Label fetch on Sensitivity and Comps; crumb rules | Modify |
| `frontend/src/**/__tests__/*` | Unit tests per item | Modify, add |
| `frontend/e2e/phase22-polish.spec.ts` | One browser spec | Add |

## Ordered Tasks

### Task 1: Report reasons print once and money cells format (D1, D2)

- Requirements: REQ-2301, REQ-2302
- Dependencies: none
- Files: `ReportView.vue`, `ReportView.spec.ts`
- Steps:
  1. Write a failing test: `reasons` and `criteria_results[].reason` hold the same two sentences; each must appear once; `report-criteria` absent.
  2. Merge the lists with exact-text de-duplication; drop `report-criteria`.
  3. Reproduction of item 2: the Key figures and Deal and property cells all pass through `formatCurrency`, so no payload reproduces "19,536.00" without "$" there. The one raw-money path is the Assumptions table (`String(v)`), where money criteria targets (`monthly_cash_flow_target`, `min_net_profit`) print unformatted. Add a regex test over LTR NOI, EGI, cash flow, and fix the Assumptions path with a key-to-format map. The NOI/EGI symptom stays [Assumption] unreproduced and is reported to the owner.
- Tests and expected results: new tests fail before, pass after; no arithmetic added.

### Task 2: Sensitivity words, legend and selects (D3, D4, D7)

- Requirements: REQ-2303, REQ-2306
- Dependencies: none
- Files: `SensitivityView.vue`, `SensitivityView.spec.ts`
- Steps: failing tests for "Meets target", "Misses target", the legend, no "Pass"/"Fail" tag, and select `min-height: var(--target-min)` in the source; then edit `MARKERS`, add the legend, style the selects.
- Tests and expected results: pass; `sens-cell` and accessible names unchanged.

### Task 3: KPI value on one line (D5)

- Requirements: REQ-2304
- Dependencies: none
- Files: `KpiTile.vue`, a source-style test
- Steps: failing source test (`white-space: nowrap`, no `overflow-wrap: anywhere` in `.kpi-value`); change the rule; let the unknown text wrap through its own rule.
- Tests and expected results: pass; token-use test passes with no baseline entry.

### Task 4: Deal crumb (D6)

- Requirements: REQ-2305
- Dependencies: none
- Files: `App.vue`, `AppShell.vue`, `AppShell.spec.ts`, `phase22-polish.spec.ts`
- Steps: failing crumb tests (Quick verdict has no deal crumb; the deal name shows when the store holds the deal on Sensitivity and Comps); add `LABEL_ROUTES` in `App.vue`; guard `deal-quick` in `AppShell.vue`; write the e2e spec and run only it through the isolated config.
- Tests and expected results: unit and e2e pass.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-2301 | 1 | ReportView unit test, e2e |
| REQ-2302 | 1 | ReportView unit test, e2e (`$` format) |
| REQ-2303 | 2 | SensitivityView unit test, e2e |
| REQ-2304 | 3 | Source test; browser check [partly run] |
| REQ-2305 | 4 | AppShell and App unit tests, e2e |
| REQ-2306 | 2 | Source style test |

## Release Verification

- Exact commands: from `frontend/` with `NODE_USE_SYSTEM_CA=1`: `npm run type-check`, `npm run lint`, `npm run test:unit`, `npm run build`; `cd backend && .venv/bin/python -m pytest tests -q`; root `python -m pytest tests -q`; the new e2e spec through the temporary isolated config only.
- Expected results: all pass.
- Data or migration checks: none.
