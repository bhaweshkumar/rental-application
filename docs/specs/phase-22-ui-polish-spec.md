# Phase 22 UI Polish Specification

## Status

Implemented, pending acceptance (e2e partly run): six unit-tested items; the new e2e spec and the changed Phase 16 spec ran through an isolated config. Item 2's NOI and EGI symptom did not reproduce (see the plan, Task 1); only the Assumptions money targets were fixed. Approved by agent review under the owner's delegation of 2026-12-27 (the owner can overturn it). It follows the owner's browser look of 2026-12-27; the owner approved this fix wave. It builds on the
print report spec (`phase-14-print-report-view-spec.md`), the sensitivity grid spec (`phase-16-sensitivity-grid-spec.md`) and the
narrow-screen spec (`phase-13-narrow-screen-target-size-spec.md`, which defines `--target-min`).
This is a UI behavior change; it changes no route, API field or stored data.

## Problem and Goals

The owner saw six defects in a browser on 2026-12-27 [Evidence: owner observation; code locations below read on the same day]:

1. **Duplicate verdict reasons.** `ReportView.vue` (lines 116-120) renders `evaluation.reasons` (`report-reasons`) and then, in a second list,
   the `reason` of every entry in `evaluation.criteria_results` (`report-criteria`). The backend emits both (`evaluation_service.py` lines 270-271) [Evidence: code read].
   For the LTR cash flow and DSCR criteria the owner saw the same sentences in both lists, so "Monthly cash flow meets the $300 target." and
   "DSCR meets the 1.20 target." print twice. [Assumption] The two sources hold identical strings for the observed deal; the plan confirms it against a real saved payload as its first step.
2. **Mixed money formats.** The owner saw NOI and effective gross income as "19,536.00" without "$" while monthly cash flow shows "$630.05". The Key figures rows
   all go through `formatKpi(..., 'money')` -> `formatCurrency` (`format.ts` line 13), which always adds "$" [Evidence: code read], so the Key figures path does not
   explain it. Other report tables take other paths: the Assumptions table (`ReportView.vue` lines 63-71) renders raw `String(v)` with no money formatting, and the
   Deal and property rows use `formatKpi` by column. [Assumption] The defect is in one of those other paths, or in how the screen was read; it is not yet located.
   The existing unit tests cover only `$18,000.00`-style Key figures values.
3. **Sensitivity "Pass" on every cell.** `MARKERS` in `SensitivityView.vue` prints the cell's `pass_state` (Phase 16 D5: met, not met, cannot evaluate,
   not applicable) as "Pass", "Fail", and so on. The color comes from a different field: `rank` (quintile of the value within the grid, Phase 16 D13), with
   `heat-0` red, `heat-1` yellow and `heat-4` green. So a cell can say "Pass" (meets the target) and be red (worst in this grid). [Assumption] The owner
   saw every cell as "Pass" because every cell meets the criterion; two meanings of "good" collide on one cell. The backend has no near-target state:
   `_PASS` in `sensitivity_service.py` maps only met, not_met, cannot_evaluate and not_applicable [Evidence: code read].
4. **KPI value wraps mid-number.** `KpiTile.vue` sets `.kpi-value { overflow-wrap: anywhere }`, which breaks "$150,000.00" into "$150,000.0" and "0" in a narrow tile.
5. **Generic "Deal" crumb.** `AppShell.vue` builds the crumb from `dealLabel(id, evaluation)`; it falls back to "Deal" when the evaluation store does not hold this deal
   and the read-only fetch has not run. The fetch is driven in `App.vue`: `routeId` is non-null only when `showHeader` is true, and `showHeader` tests the route name against
   `DEAL_ROUTES = ['deal-step', 'deal-history', 'deal-snapshot', 'deal-activity']` [Evidence: code read]. `deal-sensitivity` and `deal-comps` are not in that list, so they never fetch.
   History, Activity and Snapshot are already in the list and already fetch; they need no fix. Adding the two routes to `DEAL_ROUTES` would also show the `PageHeader` there, which is out of scope.
   Quick verdict (route `deal-quick`, `/app/deals/quick`) has no `:id`, but its name starts with `deal-`, so `AppShell.vue` builds a deal crumb from `String(route.params.id)` (the text "undefined") and shows "Deal".
6. **Tiny Sensitivity selects.** The three selects use browser defaults. `FieldInput.vue` styles its select with `font: inherit; padding: var(--space-2)`; the Sensitivity form does not.

Goals: fix these six items and nothing else, with the existing tokens and formatters.

## Scope

### In scope

- `ReportView.vue` verdict section (item 1) and money formatting of every money cell in the report: Key figures, Deal and property, Assumptions (item 2).
- `SensitivityView.vue` pass markers (item 3) and select sizing (item 6).
- `KpiTile.vue` value wrapping (item 4); `MetricCard.vue` is the caller and needs no change unless the plan finds otherwise.
- `App.vue` (fetch id decoupled from the header) and `AppShell.vue` (crumb rules) for item 5; `useDealLabel.ts` needs no change.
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
| D1 | Item 1 fix: render each distinct reason once. The two lists merge into one list (`report-reasons`) of strings de-duplicated by exact text, `evaluation.reasons` first, then `criteria_results` reasons not already present. `report-criteria` is removed. | The owner wants one print of each sentence; exact-text de-duplication loses no distinct information. A near-duplicate with different text would still print twice; that is accepted, and the plan checks the other strategies' payloads for it. |
| D2 | Item 2: the builder first reproduces the "19,536.00" display from a real saved payload (or a fixture shaped like it) and records which table and which format function produced it; REQ-2302 is updated with that location before the fix. Scope is every money cell in the report. The fix uses the existing `formatKpi`/`formatCurrency` path; no arithmetic and no new formatter. Assumptions rows that hold money need a key-to-format map listed by the plan from the real payload; keys not in the map stay as they are. | ADR-6: the frontend formats, never computes. A fix that cannot name its failing path would pass the tests while the owner's bug stays. |
| D3 | Item 3: minimal rename. `pass` -> "Meets target", `fail` -> "Misses target"; `unknown` and `not_applicable` keep their words. No "Near target" (no backend near-state; the frontend must not compare values to targets, ADR-6). No grid-position words per cell. To stop color and text from contradicting, the heat color is explained once, by a legend line above the grid: "Color shows where a value ranks in this grid (green is highest), not whether it meets the target." The legend text uses no new color. | The owner asked for distinct words for meets and misses the target; grid-position words per cell were an addition the owner did not ask for. The legend settles the contradiction without changing the Phase 16 `rank` color rule. [Assumption] The legend is enough for the owner; if not, the owner can ask for per-cell grid-position words or a backend near-state as a separate change. |
| D4 | Item 3: accessible names and test ids stay (`sens-cell`, `Base case`, `Criteria unknown`, `Criteria not applicable`); the new text is visible text inside the same cell. Color is never the only signal. | WCAG 1.4.1; existing tests. |
| D5 | Item 4: in `KpiTile.vue`, the `.kpi-value` rule drops `overflow-wrap: anywhere` and gets `white-space: nowrap` and `overflow-x: auto` for a formatted value, so a value longer than the tile scrolls inside the tile. The tile's own `min-width: 0` stays so the tile cannot widen the page. "Updating…" and "Not available yet" keep wrapping (they use their own element or a modifier class; the plan names it). Tokens only. | Money must not split; text is free to wrap. [Assumption] At 320px no money value exceeds the tile once the tile spans the viewport; the plan measures. |
| D6 | Item 5: (a) in `App.vue`, split the fetch id from `showHeader`: `routeId` is non-null for any route whose name is in a new list `LABEL_ROUTES` = `DEAL_ROUTES` plus `deal-sensitivity` and `deal-comps`; `showHeader` keeps testing `DEAL_ROUTES` only, so Sensitivity and Comps get no `PageHeader`. (b) In `AppShell.vue`, the crumb is the deal's name linking to `/app/deals/<id>/<step>` where `<step>` is `evaluation.currentStep` when the store holds this deal, else `property` (the existing `dealTo` rule; no `deal.current_step` is fetched). (c) For `deal-quick` the crumbs are `Home > Deals > Quick verdict` with no deal crumb: the guard that returns early for `deal-new` also covers `deal-quick`. "Deal" remains only as the fallback while loading or after a fetch failure. | One fetch rule decoupled from header display. Quick verdict has no saved deal and no id. [Assumption] "Drop the Deal crumb" for Quick verdict means the deal crumb only. |
| D7 | Item 6: the three selects get the form field styles (`font: inherit; padding: var(--space-2); min-width: 0`) and `min-height: var(--target-min)`. The `--target-min` token is 24px (Phase 13 D4). [Assumption] The owner's "at least var(--target-min)" is a floor, so padding may make them taller. | Reuse the FieldInput select style; no new pixels. |
| D8 | No migration, no new dependency, no `ENGINE_VERSION` bump. | Display-only phase. |

## Functional Requirements

### REQ-2301: Verdict reasons print once

- Behavior: the Strategy and verdict section of the deal report shows each distinct reason sentence once (D1).
- Acceptance criteria:
  - With a payload whose `evaluation.reasons` and `criteria_results[].reason` hold the same two sentences, each sentence appears exactly once in the report text.
  - With distinct strings in both sources, all appear once.
  - With only one source present, it still renders; with neither, no empty list renders.
  - `report-criteria` no longer exists in the DOM; the fix is in `ReportView.vue` only, with no backend change.
  - Print view shows the same single list.

### REQ-2302: Money cells show "$" and two decimals

- Behavior: every money cell in the deal report (Key figures, Deal and property, and Assumptions rows that hold money) shows `$` and two decimals, such as "$19,536.00", for every registered strategy.
- Acceptance criteria:
  - Reproduce first: the plan's first task records the real saved payload (or a fixture shaped like it), the table and the format function that print NOI or EGI without "$", and a failing test that shows the defect. If no path reproduces it, the plan reports that to the owner and stops before changing code.
  - After the fix, a unit test over that payload asserts LTR NOI, effective gross income and monthly cash flow all match `/^-?\$[\d,]+\.\d{2}$/`, and every Assumptions money row in the map (D2) does too.
  - Percent, ratio and count rows are unchanged; "Not provided" still shows for null.
  - No arithmetic is added to `reportKpis.ts` or the view.

### REQ-2303: Sensitivity cell words name the criterion result; a legend explains the color

- Behavior: each cell's visible tag states its criterion result in the words of D3, and a legend states what the color means, so the words and the color are not read as one signal.
- Acceptance criteria:
  - `pass` shows "Meets target"; `fail` shows "Misses target"; neither "Pass" nor "Fail" appears as a cell tag.
  - `unknown` and `not_applicable` keep "Criteria unknown" and "Criteria not applicable"; cap-rate cells (`pass_state: "none"`) show no criterion tag.
  - The legend text of D3 renders once above the grid and is not color-only information.
  - The "Base case" tag, `sens-cell` test id and column and row headers are unchanged.
  - The view computes no comparison of a value to a target (ADR-6); it maps `pass_state` to words only. Heat classes and `rank` are unchanged.
  - A unit test asserts the four words and the legend; axe reports no new violation on the grid (reduced motion emulated).

### REQ-2304: KPI value stays on one line

- Behavior: a formatted money value in a KPI tile never breaks inside the value (D5).
- Acceptance criteria:
  - A source-style test, like the token-use test, reads `KpiTile.vue` and asserts the `.kpi-value` rule contains `white-space: nowrap` and no `overflow-wrap: anywhere` (jsdom does not apply scoped CSS, so a mounted-component test cannot check this).
  - Browser check through the isolated e2e config (ports 5322 and 8322): at 1280px and 320px "$150,000.00" renders on one line in the Analysis KPI tiles, and the page has no horizontal scroll at 320px. If the e2e is not run, this is reported as not verified.
  - No hard-coded color or pixel value is added; the token-use test passes with no new baseline entry.
  - "Updating…" and "Not available yet" may still wrap.

### REQ-2305: Deal crumb names the deal

- Behavior: on Sensitivity and Comps pages of a saved deal, the third crumb is the deal's name after the read-only fetch; History, Activity and Snapshot already fetch and keep that behavior. On Quick verdict the crumb trail has no deal crumb (D6).
- Acceptance criteria:
  - With a deal whose store state is not loaded, the Sensitivity and Comps crumb shows the deal name after the fetch and links to `/app/deals/<id>/property`; with the store holding the deal, the link ends in `evaluation.currentStep`.
  - `PageHeader` still does not render on Sensitivity and Comps (`showHeader` unchanged for them).
  - The fetch does not touch the evaluation store (the `useDealLabel.ts` rule); a unit test asserts the store is unchanged.
  - Quick verdict shows `Home > Deals > Quick verdict`; no crumb reads "Deal" and no request is made for an id "undefined".
  - If the fetch fails or is pending, the crumb falls back to "Deal" and the page still works.
  - The Analysis step, History, Activity and Snapshot crumbs are unchanged.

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

- Item 2 does not reproduce from the Key figures code; the plan must reproduce it first (REQ-2302). If a real payload shows another cause, REQ-2302 is updated before the fix.
- Item 3 (D3): the owner may prefer per-cell grid-position words or a backend near-target state ("Near target"). Both are separate changes; the owner confirms the legend approach when approving this spec.
- Item 4: `nowrap` can force a tile wider than a 320px viewport; D5 gives the value inner scroll, which the plan checks in the isolated e2e or by a manual look.
- Item 5: fetching the label on more routes adds one read request per deal page load when the store is empty.
- Comps and Sensitivity share the same crumb path (`dealCrumb` in `AppShell.vue`) [Evidence: code read], and both need the `App.vue` fetch change.
