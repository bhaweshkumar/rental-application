# Phase 22 UI Polish Specification

## Status

Draft, awaiting review. It follows the owner's browser look of 2026-12-27; the owner approved this fix wave. It builds on the
print report spec (`phase-14-print-report-view-spec.md`), the sensitivity grid spec (`phase-16-sensitivity-grid-spec.md`) and the
narrow-screen spec (`phase-13-narrow-screen-target-size-spec.md`, which defines `--target-min`). No code starts until the owner approves this spec and its plan.
This is a UI behavior change; it changes no route, API field or stored data.

## Problem and Goals

The owner saw six defects in a browser on 2026-12-27 [Evidence: owner observation; code locations below read on the same day]:

1. **Duplicate verdict reasons.** `ReportView.vue` renders `evaluation.reasons` (`report-reasons`) and then, in a second list,
   the `reason` of every entry in `evaluation.criteria_results` (`report-criteria`). For the LTR cash flow and DSCR criteria both
   lists carry the same sentences, so "Monthly cash flow meets the $300 target." and "DSCR meets the 1.20 target." print twice.
   [Assumption] The two backend sources hold identical strings for the observed deal; the plan confirms it against a real saved payload before fixing.
2. **Mixed money formats in Key figures.** The owner saw NOI and effective gross income as "19,536.00" without "$" while monthly cash flow
   shows "$630.05". All money rows go through `formatKpi(..., 'money')` and `formatCurrency` in `format.ts`, which always
   adds "$", so the code read does not explain it. [Assumption] The cause is a payload or path difference (for example a value that
   reaches the table by another route); the plan reproduces it with the real payload first. The existing unit tests cover only `$18,000.00`-style values.
3. **Sensitivity "Pass" on every cell.** `MARKERS` in `SensitivityView.vue` prints the cell's `pass_state` (Phase 16 D5: met, not met, cannot evaluate,
   not applicable) as "Pass", "Fail", and so on. The color comes from a different field: `rank` (quintile of the value within the grid, Phase 16 D13), with
   `heat-0` red, `heat-1` yellow and `heat-4` green. So a cell can be "Pass" (meets the target) and red (worst in this grid). [Assumption] The owner
   saw every cell as "Pass" because every cell meets the criterion; two meanings of "good" collide on one cell.
4. **KPI value wraps mid-number.** `KpiTile.vue` sets `.kpi-value { overflow-wrap: anywhere }`, which breaks "$150,000.00" into "$150,000.0" and "0" in a narrow tile.
5. **Generic "Deal" crumb.** `AppShell.vue` builds the crumb from `dealLabel(id, evaluation)`; it falls back to "Deal" when the evaluation store does not hold this deal
   and the read-only fetch in `useDealLabel.ts` has not run. Sensitivity, Comps and the other non-step deal pages do not trigger that fetch the way the step page does.
   Quick verdict (`/app/deals/quick`, route `deal-quick`) has no saved deal and currently shows a Deals crumb path.
6. **Tiny Sensitivity selects.** The three selects use browser defaults. `FieldInput.vue` styles its select with `font: inherit; padding: var(--space-2)`; the Sensitivity form does not.

Goals: fix these six items and nothing else, with the existing tokens and formatters.

## Scope

### In scope

- `ReportView.vue` verdict section (item 1) and Key figures formatting (item 2).
- `SensitivityView.vue` pass markers (item 3) and select sizing (item 6).
- `KpiTile.vue` value wrapping (item 4); `MetricCard.vue` is the caller and needs no change unless the plan finds otherwise.
- `AppShell.vue` crumbs and the deal-label fetch for Sensitivity and Comps (item 5); Quick verdict crumb.
- Unit tests for each item; e2e selector updates only where a visible label changes.

### Out of scope

- Everything else. In particular: the Quick verdict "Purchase type" box styling, the Deals toolbar spacing and the New analysis button gap are NOT included.
- Any calculation, backend, API, route, stored-data or migration change; `ENGINE_VERSION` stays as is.
- New dependencies, new colors, new pixel values, or `tokenUse.baseline.json` entries.
- Changing the heat color rules (`rank`) or the criteria rules (`pass_state`) of Phase 16.

## Users and Scenarios

- **Owner reading a printed report:** sees each verdict reason once and every money figure as dollars.
- **Owner scanning the sensitivity grid:** reads a cell's words and its color and they agree; a screen reader or a grayscale print gives the same answer.
- **Owner on the Analysis step:** reads a full dollar value on one line.
- **Owner navigating:** the crumb names the deal and returns to its steps; Quick verdict does not pretend to be a saved deal.

## Assumptions and Decisions

| ID | Call | Reason |
| --- | --- | --- |
| D1 | Item 1 fix: render each distinct reason once. The two lists merge into one list (`report-reasons`) of de-duplicated strings, `evaluation.reasons` first, then `criteria_results` reasons not already present. `report-criteria` is removed or kept only if the plan finds criteria text that differs; the plan states which. | The owner wants one print of each sentence; de-duplication by exact text loses no distinct information. [Assumption] Exact-text match is enough; the plan checks other strategies for near-duplicates. |
| D2 | Item 2: the fix is one formatting path for every money row (`formatKpi` with `money`). No arithmetic and no new formatter. | ADR-6: the frontend formats, never computes. |
| D3 | Item 3: the visible words come from the combination of `pass_state` and `rank`, not from color. `pass_state` keeps its meaning (the criterion). New text for criteria cells: `pass` -> "Meets target", `fail` -> "Misses target". The words "Near target" are NOT added unless the backend provides a near-state, because the frontend must not compare values to targets (ADR-6). Rank-based heat is labeled in text as a grid position: "Best in grid" (rank 3 or 4, green), "Mid" (rank 2), "Weak in grid" (rank 0 or 1, red or yellow). | Two meanings must have two distinct labels. [Assumption] The owner wants the color kept and the words made to agree; this reading splits "target" words from "grid position" words so neither contradicts the other. The owner can instead ask for the backend to add a near-target state (a backend change, out of this phase). |
| D4 | Item 3: accessible names and test ids stay (`sens-cell`, `Base case`, `Criteria unknown`, `Criteria not applicable`); the new text is visible text inside the same cell. Color is never the only signal. | WCAG 1.4.1; existing tests. |
| D5 | Item 4: `.kpi-value` uses `white-space: nowrap` for a formatted value and the tile grows (`min-width: 0` removed from the path of the value; the grid column uses `minmax(max-content, 1fr)` if needed). If a value is longer than the tile at 320px, the value may scroll inside the tile rather than wrap. The "Updating…" and "Not available yet" texts may still wrap. Tokens only. | Money must not split; text is free to wrap. [Assumption] No tile needs more than the viewport width at 320px; the plan measures. |
| D6 | Item 5: the crumb shows the deal's name linking to `/app/deals/<id>/<step>` (the same target the Analysis step uses). `useDealLabelFetch` runs for every route with an `:id` deal param, not only the step route. Quick verdict shows `Home > Deals > Quick verdict` with no deal crumb. "Deal" remains only as the fallback while loading or after a fetch failure. | One crumb rule for all deal pages. Quick verdict has no saved deal. [Assumption] "Drop the Deal crumb" for Quick verdict means the deal crumb only; Home and Deals stay. |
| D7 | Item 6: the three selects get the form field styles (`font: inherit; padding: var(--space-2); min-width: 0`) and `min-height: var(--target-min)`. The `--target-min` token is 24px (Phase 13 D4). [Assumption] The owner's "at least var(--target-min)" is a floor, so padding may make them taller. | Reuse the FieldInput select style; no new pixels. |
| D8 | No migration, no new dependency, no `ENGINE_VERSION` bump. | Display-only phase. |

## Functional Requirements

### REQ-2301: Verdict reasons print once

- Behavior: the Strategy and verdict section of the deal report shows each distinct reason sentence once (D1).
- Acceptance criteria:
  - With a payload whose `evaluation.reasons` and `criteria_results[].reason` hold the same two sentences, each sentence appears exactly once in the report text.
  - With distinct strings in both sources, all appear once.
  - With only one source present, it still renders; with neither, no empty list renders.
  - The root cause (two lists over overlapping sources) is stated in the plan and the fix is in `ReportView.vue` only, with no backend change.
  - Print view shows the same single list.

### REQ-2302: Key figures money format

- Behavior: every Key figures row with format `money`, for every registered strategy, shows `$` and two decimals, such as "$19,536.00".
- Acceptance criteria:
  - A unit test covers LTR NOI, effective gross income and monthly cash flow in one payload and asserts all three match `/^-?\$[\d,]+\.\d{2}$/`.
  - The test uses a payload shaped like the real saved one (the plan captures it); if the defect does not reproduce from the code, the plan reports that and the test pins the correct behavior.
  - Percent, ratio and count rows are unchanged; "Not provided" still shows for null.
  - No arithmetic is added to `reportKpis.ts` or the view.

### REQ-2303: Sensitivity cell text agrees with color

- Behavior: each cell's visible text states its criterion result and, separately, its grid position (D3), and the two never read as contradictory.
- Acceptance criteria:
  - A `pass` cell with `rank` 0 shows "Meets target" and "Weak in grid"; neither says "Pass" or "Fail" alone.
  - A `fail` cell shows "Misses target"; `unknown` and `not_applicable` keep "Criteria unknown" and "Criteria not applicable"; cap-rate cells (`pass_state: "none"`) show only the grid-position word.
  - Every `heat-*` class has a matching visible word (rank 0 or 1 weak, 2 mid, 3 or 4 best); a unit test iterates all five ranks and asserts the word.
  - The "Base case" tag, `sens-cell` test id and column and row headers are unchanged; text still carries the meaning with colors removed.
  - The view computes no comparison of a value to a target (ADR-6); it maps `pass_state` and `rank` only.
  - axe reports no new violation on the grid (reduced motion emulated).

### REQ-2304: KPI value stays on one line

- Behavior: a formatted money value in a KPI tile never breaks inside the value (D5).
- Acceptance criteria:
  - A unit or style test asserts `.kpi-value` has `white-space: nowrap` for a non-null value.
  - In the browser at 1280px and 320px, "$150,000.00" renders on one line in the Analysis KPI tiles, and the page has no horizontal scroll at 320px.
  - No hard-coded color or pixel value is added; the token-use test passes with no new baseline entry.
  - "Updating…" and "Not available yet" may still wrap.

### REQ-2305: Deal crumb names the deal

- Behavior: on Sensitivity, Comps, History, Activity and Snapshot pages of a saved deal, the third crumb is the deal's name and links to its Steps (D6). On Quick verdict the crumb trail has no deal crumb.
- Acceptance criteria:
  - With a deal whose store state is not loaded, the Sensitivity and Comps crumb shows the deal name after the read-only fetch and links to `/app/deals/<id>/<step or property>`.
  - The fetch does not touch the evaluation store (the `useDealLabel.ts` rule); a unit test asserts the store is unchanged.
  - Quick verdict shows `Home > Deals > Quick verdict`; no crumb reads "Deal".
  - If the fetch fails or is pending, the crumb falls back to "Deal" and the page still works.
  - The Analysis step crumb is unchanged.

### REQ-2306: Sensitivity selects sized like other fields

- Behavior: Row input, Column input and Metric selects use the form field style and are at least `var(--target-min)` tall (D7).
- Acceptance criteria:
  - A style test asserts the three selects carry `min-height: var(--target-min)` and the shared padding and font rules.
  - Labels, `data-testid` values (`sens-first`, `sens-second`, `sens-metric`) and option texts are unchanged.
  - No new hard-coded pixel or color; the form still wraps at 320px without page scroll.

## Non-Functional Requirements

### NFR-2301: Display only, no new dependency

- Behavior: no backend, API, route, migration, package or `ENGINE_VERSION` change; no value is computed in the frontend.
- Acceptance criteria: `backend/`, `package.json` and `package-lock.json` are unchanged; the diff adds no arithmetic on money values.

### NFR-2302: Tokens and accessibility

- Behavior: styles use existing tokens; all changed screens keep keyboard, focus and name behavior.
- Acceptance criteria: the token-use test passes with no new `tokenUse.baseline.json` entry; axe (reduced motion emulated) reports no new violation on the Report, Sensitivity and Analysis screens.

### NFR-2303: Non-regression

- Behavior: nothing outside the six items changes.
- Acceptance criteria: the unit suite passes with only the new or updated tests for these items; e2e runs only the specs written or changed in this phase, through an isolated config.

## Errors, Data, and State

- No state, storage or data changes. The crumb fetch is read-only; on failure the crumb says "Deal".
- Empty reasons, missing `criteria_results`, null KPI values and null `pass_state` render as today.

## Financial Constraints

- Formulas: none added or changed.
- Units and periods: dollar values show `$` and two decimals; "(per year)" and "(per month)" labels stay.
- Defaults and benchmarks: the $300 cash flow target and 1.20 DSCR target are read from the saved analysis, not set here.
- Estimate and disclaimer requirements: the report and sensitivity disclaimers stay as they are.

## Testing and Validation

- Frontend (from `frontend/`, `NODE_USE_SYSTEM_CA=1`): `type-check`, `lint`, `test:unit`, `build`.
- Unit tests per requirement above (ReportView, reportKpis, SensitivityView, KpiTile or MetricCard, AppShell crumbs).
- E2E only through the isolated config on ports 5322 and 8322 with a throwaway database; only the specs written or changed.
- A manual browser look by the owner on the Report, Sensitivity, Analysis and Comps screens [Assumption: the owner judges final appearance].
- Backend and root `pytest` pass unchanged.

## Risks and Open Questions

- Item 2 does not reproduce from the code read; the plan must reproduce it first. If a real payload shows another cause, REQ-2302 is updated before the fix.
- Item 3 wording (D3): the owner may prefer a backend near-target state ("Near target"). That is a separate backend and spec change.
- Item 4: `nowrap` can force a tile wider than a 320px viewport; D5 allows inner scroll, which the plan must check.
- Item 5: fetching the label on more routes adds one read request per deal page load when the store is empty.
- [Assumption] "Comps" and "Sensitivity" share the same crumb path (`dealCrumb`), so one fix covers both.
