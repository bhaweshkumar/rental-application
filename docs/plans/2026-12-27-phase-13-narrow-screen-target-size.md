# Phase 13 Narrow-Screen and Target-Size Implementation Plan

## Goal

Make the top bar fit a 320px viewport, give the strategy picker and the Deals row links
24px-minimum targets, and keep wide tables from widening the page. No route, API or
backend change.

## Source Specification

- `docs/specs/phase-13-narrow-screen-target-size-spec.md` (REQ-1401 to REQ-1405, NFR-1401,
  NFR-1402, D1 to D7). Status: approved by the owner on 2026-12-27.

## Global Constraints

- US English. No new dependency, route or API change (NFR-1401); `package*.json` and
  `backend/` stay unchanged.
- No new hard-coded pixel or color value outside `tokens.css`; no new entry in
  `tokenUse.baseline.json`. Never open or reference the Fiduciary Manager folder.
- Keep every existing label text, accessible name, test id and link target (D2).
- Layouts above 768px are unchanged (NFR-1402).
- E2E runs only through a temporary isolated Playwright config on ports 5273 and 8200 with a
  throwaway database, `PROVIDER_CONFIG_DIR` and `IMPORTS_DIR` under `/tmp`. Never use the
  default config, ports 5173, 8000, 4173, 5174 or 8100, the owner's servers, or
  `~/.rental-platform`. Delete the temporary config and `frontend/test-results` when done.
- Stage commits by explicit path only. Backend and root suites stay unchanged.

## Tasks

### Task 1: Token and top bar (REQ-1401, REQ-1402, D1 to D3, D7)

- Add `--target-min: 24px` to `frontend/src/assets/tokens.css` (REQ-1401).
- `TopBar.vue`: at 768px and below hide the brand; render Search as "Search" and
  Notifications as "Alerts" with the removed text kept as `.sr-only` so accessible names are
  unchanged (D2); place the badge over the button corner (D3); at 480px and below tighten
  padding and gap with existing `--space-*` tokens.
- Measure first: with Playwright (isolated config) or a probe, record the top bar's width at
  320px with the badge showing "99+". If it still exceeds 320px after the changes above, STOP
  and report the measured widths (D7); do not wrap or move items.
- Unit test (`frontend/src/components/__tests__/TopBar.spec.ts`): the accessible names of
  Search, New, Notifications (with and without unread) and Account are unchanged.

### Task 2: Strategy picker cards (REQ-1403, D4, D5)

- `StrategyPicker.vue`: scoped styles using `--space-2`, `--radius`, `--border`,
  `--target-min`, the double focus ring and the muted "Coming soon" tone; wrapping layout;
  selected card has a heavier border and a check mark that is hidden from the accessible name
  (`aria-hidden`).
- Unit test (`StrategyPicker.spec.ts`, extend or create): selection by click, Enter and Space;
  disabled cards stay `aria-disabled` and cannot be selected; the check mark shows only on
  the selected card.

### Task 3: Deals row links and wide tables (REQ-1404, REQ-1405, D6)

- `DealsView.vue`: the "Resume" and "View history (read-only)" links get `min-height` and
  `min-width` of `var(--target-min)` with centered content; labels and `aria-label` text stay.
- After Task 1, re-measure at 320px on Deals, Compare, History and Activity. Where a table
  still widens the page, wrap it in the Compare `.table-wrap` pattern, with a focusable
  scroll region and an accessible name (REQ-1405).
- Unit test: the Resume link keeps its label and target (existing Deals specs stay green).

### Task 4: Verification and bookkeeping (all REQs, NFR-1402)

- From `frontend/`: `type-check`, `lint`, `test:unit`, `build`; confirm `package*.json`,
  `backend/` and `tokenUse.baseline.json` are unchanged.
- Run the full isolated e2e twice. The 12 target tests (three picker axe tests and nine 320px
  tests) must pass and no test that passed before may fail. Report each remaining failure
  with its cause; do not edit unrelated specs. Update specs only where a visible label
  changed.
- Mark the spec "implemented, pending acceptance" and update both index READMEs.
- Report: commits, the measured top bar widths, unit and e2e totals, and anything not run.
