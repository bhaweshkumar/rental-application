# Phase 13 Narrow-Screen and Target-Size Specification

## Status

Implemented, pending acceptance (e2e partly run). Approved by the owner on 2026-12-27. It follows the owner's scoping answers of 2026-12-27 recorded
in `docs/plans/2026-12-25-platform-roadmap.md` (Task 4 block, "Phase 13 scoping answers").
It builds on the UI polish spec (`phase-10-ui-polish-spec.md`) and the PrimeVue tables spec
(`phase-12-primevue-tables-spec.md`). No code starts until the owner approves this spec and
its plan. This is a UI behavior change, so it needs this spec; it changes no route, API or
stored data.

## Problem and Goals

After the Phase 12 merge, an isolated e2e run (about 120 tests, ports 5273 and 8200,
throwaway database) left 12 UI tests failing [Evidence: the run and the agent's probe on
2026-12-27]:

- **Top bar overflow.** At a 320px viewport the page scrolls sideways: `scrollWidth` is 509px
  against a 320px client width. The top bar (Menu, brand, "Search or jump…", "+ New",
  Notifications, Account) is one flex row that cannot shrink. This fails nine tests.
- **`target-size` on the strategy picker.** `StrategyPicker.vue` has no styles. Its buttons are
  unstyled inline elements with no gap, below axe's 24px minimum. This fails three tests.
- **`target-size` on Deals.** The "Resume <name>" links in table cells are small inline text
  links. The Deals table is also 556px wide at 320px and must not widen the page.

Goals:

- No page-level horizontal scroll at 320px on any app screen; wide tables scroll inside their
  own container.
- Every interactive target on the failing screens is at least 24 by 24 CSS pixels (WCAG 2.5.8,
  level AA) or has enough spacing, as axe measures.
- The 12 failing e2e tests pass with no new failures.

## Scope

### In scope

- `TopBar.vue` layout at 768px and below, and the `--target-min` token in `tokens.css`.
- `StrategyPicker.vue` styling as cards, and the Deals "Resume" and "View history" links.
- A scroll container for any table that is wider than the viewport, if the Deals, History or
  Activity table still widens the page after the top bar is fixed.
- Unit tests for the picker and the top bar labels, and e2e selector updates only where a
  label changes.

### Out of scope

- A global rule giving every link and button a 24px minimum (owner: only the failing spots).
- The 44px target level (WCAG 2.5.5), a drawer for Notifications and Account, a wrapping top
  bar, new icons, dark mode and any new dependency or route.
- The flaky axe test in `decision-loop.spec.ts` (cause unknown; tracked separately).
- Layout changes to the sidebar, tab bar or any screen not named above.

## Users and Scenarios

- **Phone user (320px):** opens Deals or Compare, scrolls the page vertically only, and
  reaches Menu, Search, New, Notifications and Account without sideways scrolling.
- **Touch or low-precision pointer user:** picks a strategy and taps "Resume" without hitting
  a neighbor.
- **Screen reader and voice-control user:** hears the same control names as today; a visible
  label is always part of the accessible name (WCAG 2.5.3).

## Assumptions and Decisions

Owner decisions (2026-12-27): shorten and hide in the top bar at 768px and below; 24px
minimum target as a `--target-min` token; fix only the failing spots; done means the 12 tests
pass plus unit tests for the picker.

My calls in this spec (the owner can overturn any of them):

| ID | Call | Reason |
| --- | --- | --- |
| D1 | At 768px and below: the brand is hidden; Search shows "Search"; Notifications shows "Alerts"; "+ New" and "Account" keep their text. Padding and gap tighten at 480px and below. | The owner chose "shorten and hide"; these are the shortest labels that still read well. |
| D2 | Shortened visible text keeps the full text as visually hidden text (`.sr-only`), so each control's accessible name is unchanged and contains its visible label. Existing test ids and names such as "Notifications, no new leads" stay. | Avoids breaking WCAG 2.5.3 and the existing specs and tests. |
| D3 | At 768px and below the Notifications badge is positioned over the button corner, so it adds no width. | The badge ("99+") would otherwise push the row past 320px. |
| D4 | `--target-min: 24px` goes in `tokens.css`. The picker and the Deals links use it as `min-height` and `min-width`. | One named value instead of a repeated number; the token-use test forbids new hard-coded pixels. |
| D5 | Picker cards use the existing tokens (`--space-2` gap, `--radius`, `--border`, the double focus ring). The selected card is marked by border weight and a check mark, not color alone. "Coming soon" cards stay `aria-disabled`, keyboard reachable, muted. | Matches Phase 10 and WCAG 1.4.1. |
| D6 | "View history (read-only)" on the archived view gets the same minimum as "Resume". | Same cell, same element type, same failure. |
| D7 | If, after D1 to D3, the top bar still exceeds 320px, the plan stops and reports the measured widths. The owner then picks a fallback (wrap to two rows, or move items into the Menu drawer). | [Assumption] My estimate is about 313px without the badge; it is unmeasured. The fallback is a product choice. |

## Functional Requirements

### REQ-1401: Target-size token

- Behavior: `tokens.css` defines `--target-min: 24px`.
- Acceptance criteria:
  - The token exists and is used by REQ-1403 and REQ-1404.
  - The token-use test passes with no new entry in `tokenUse.baseline.json`.

### REQ-1402: Top bar fits at 320px

- Behavior: at 768px and below the top bar follows D1 to D3. At 1280px it is unchanged.
- Acceptance criteria:
  - At 320px the top bar and the page have no horizontal overflow, with the Notifications
    badge showing "99+".
  - The brand is not visible at 768px and below and is visible above it.
  - Each shortened control keeps its accessible name (D2); a unit test asserts the names.
  - The Menu button keeps its 2.75rem minimum height; every top-bar control is at least
    24px tall and wide.
  - Home, Deals, Compare, Settings, the Property step, Analysis, History and Activity show no
    page-level horizontal scroll at 320px.

### REQ-1403: Strategy picker cards

- Behavior: the picker lays its options out as cards that wrap, with gaps and borders (D5).
  Behavior is unchanged: `role="radiogroup"`, `role="radio"`, `aria-checked`, `aria-disabled`,
  `data-strategy`, Enter and Space selection.
- Acceptance criteria:
  - Every card is at least `--target-min` tall and wide and no two cards touch.
  - The selected card is distinguishable without color.
  - Disabled cards still announce "Coming soon" and cannot be selected.
  - A unit test covers selection, the disabled state and the check mark; axe reports no
    `target-size` violation on the New analysis screen.

### REQ-1404: Deals row links

- Behavior: the "Resume <name>" and "View history of <name>" links in the Actions column
  are at least `--target-min` tall and wide (D6) and keep their labels, targets and
  `aria-label` text.
- Acceptance criteria: axe reports no `target-size` violation on Deals at 320px and 1280px.

### REQ-1405: Wide tables stay inside their container

- Behavior: a table wider than the viewport scrolls inside its own wrapper and never widens
  the page. The Compare `.table-wrap` pattern is reused; no new pattern is added.
- Acceptance criteria: at 320px, `document.documentElement.scrollWidth` is at most the client
  width on Deals, Compare, History and Activity, and the table remains reachable by
  keyboard (the wrapper is focusable with an accessible name when it scrolls).

## Non-Functional Requirements

### NFR-1401: No new dependency, route or API change

- Behavior: no new package, route, API field, backend file or stored data.
- Acceptance criteria: `package.json`, `package-lock.json` and `backend/` are unchanged.

### NFR-1402: Non-regression

- Behavior: layouts above 768px are unchanged, and no calculation or result changes.
- Acceptance criteria: the unit suite passes with only the new picker and top bar tests added;
  the isolated e2e run shows no test failing that passed before this phase.

## Errors, Data, and State

- No state, storage or data changes. Selection and menu behavior are as today.

## Testing and Validation

- Frontend (from `frontend/`): `type-check`, `lint`, `test:unit`, `build`.
- E2E: the isolated run (ports 5273 and 8200, throwaway database and config directory, never
  the owner's ports or database). The 12 target tests are the three picker axe tests and the
  nine 320px tests (including "history and activity tables at 320px" and "deals at 320px").
  Update specs only where a visible label changed.
- Root and backend `pytest` pass unchanged.

## Risks and Open Questions

- D7: the top bar may not fit at 320px with the shortened labels; the plan measures first.
- Deals may still be wider than the viewport after the top bar is fixed; REQ-1405 covers it.
- The picker restyle changes how the New analysis screen looks above 768px too. The owner
  judges the look in a browser; no browser look has been done for Phases 7 to 13.
- [Assumption] axe's `target-size` check passes at 24px with the gaps above. If it does not,
  the plan reports the measurement and adjusts the value in the token, not the rule.

## Implementation Notes (2026-12-27)

- Deviation from D1: Notifications keeps its full visible text "Notifications" (not "Alerts"). With "Alerts" axe reports
  `label-content-name-mismatch`, because the accessible name ("Notifications, N new leads") must contain the visible label
  (WCAG 2.5.3). With the full word and the 480px padding tightening, the top bar measured 320px wide with a "99+" badge
  (322px with only the first set of changes) [Evidence: isolated Playwright probe]. Search shows "Search" at 768px and below.
- REQ-1405: the Profit First allocations table on Analysis widened the page to 486px; it is now in a focusable scroll
  region named "Allocations and sweep schedule table" (same pattern as the Annual projection table).
- E2E run through an isolated config: `phase13-narrow.spec.ts`, `a11y.spec.ts`, `phase12-tables.spec.ts` (47 passed). Other specs were not run.
