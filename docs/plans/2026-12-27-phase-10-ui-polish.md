# Phase 10 UI Polish Implementation Plan

## Goal

Add a design-token layer, a token-driven PrimeVue preset and shared layout primitives,
then apply them screen by screen. Presentation only: no route, API, copy or behavior
change.

## Source Specification

- `docs/specs/phase-10-ui-polish-spec.md` (REQ-1101 to REQ-1109, NFR-1101 to NFR-1103).
  Status: approved by the owner on 2026-12-27.

## Global Constraints

- US English. No new dependency, font file, image or icon file (NFR-1101). System fonts
  only (D2).
- Nothing from `docs/Fiduciary Manager · Morningstar Retirement_Lates/` is read at build
  time, copied or referenced in code or comments. It is git-ignored reference material.
- No behavior change (NFR-1102): ids, names, labels, error association, keyboard order,
  routes and copy stay. Tests change only where a selector names a restyled class.
- The frontend computes no money (ADR-6). `noMoney` stays green.
- Stage files by explicit path when committing. Never `git add docs` or `git add -A`.
- The agent never runs e2e. The owner runs it with servers stopped. The agent cannot judge
  "polish" visually; it ships the first slice for the owner's review before the rest.

## Tasks

### Task 1: Tokens, preset and base (REQ-1101, REQ-1102, REQ-1108)

- Create `frontend/src/assets/tokens.css` with the custom properties in the spec (spacing
  4/8/12/16/24/32, type scale 0.75 to 1.728 rem, line heights, radius, border, overlay
  shadow, status text and surface pairs, motion 100/150/250 ms and one easing, focus
  ring, layout sizes). Import it in `main.ts` before `base.css`.
- Rewrite `base.css` (system stack, body scale, heading sizes from the scale, `.num` for
  tabular numerals, the double focus ring, a `prefers-reduced-motion: no-preference`
  gate for transitions).
- Update `theme.ts` so the preset reads the tokens (radius, focus ring, font sizes,
  density).
- Tests: a token-contrast unit test (4.5:1 for each status pair, computed from the CSS
  values), a stylesheet test that no transition sits outside the reduced-motion query, a
  test that no webfont is requested.

### Task 2: Layout primitives (REQ-1103)

- Create `frontend/src/components/ui/` with `CardGrid.vue`, `KpiGrid.vue`, `FieldRow.vue`,
  `PageSection.vue`, `KpiTile.vue` using the grid rules in the spec. `FieldRow` wires hint
  and error ids with `aria-describedby`.
- Tests per primitive: slots, classes, stacking below 600px (class or style assertion),
  Unknown state of `KpiTile`.

### Task 3: First slice, shell, Deals list and one step form (REQ-1104, REQ-1105, REQ-1106)

- Restyle `AppShell.vue`, `TopBar.vue`, `PageHeader.vue` with the layout tokens and the
  nav item, current-page and "Coming soon" styling.
- Restyle the Deals pipeline list for density (36px rows, hairline rules, hover tint,
  tabular numerals, status and strategy chips).
- Convert the Property step form to `PageSection` and `FieldRow`.
- Add the token-use check: a unit test that scans the `<style>` blocks of the files
  edited in this phase (listed in the test) for hex colors, pixel font sizes and spacing
  outside the tokens.
- Stop here for the owner's review. Report the commit and what to look at in the browser.

### Task 4: Remaining forms and results (REQ-1106, REQ-1107)

- Convert the other step forms (income, expenses, financing, value-add, Flip plan,
  Wholesale plan) and the Analysis views (LTR, Flip, Wholesale) to the primitives;
  `MetricCard` callers move to `KpiTile`; verdict chips and warnings use status tokens.

### Task 5: Remaining screens, responsive and docs (REQ-1105, REQ-1109, NFR-1103)

- Apply the primitives and density to Home, History, Activity, Compare, Settings, the
  placeholder module page and the Command palette and menus where styles are local.
- Add a 320px and a 1280px viewport pass to the accessibility e2e specs. The owner runs
  e2e.
- Update `frontend/README.md` with the token and primitive guide. Mark the spec
  "implemented, pending acceptance (e2e and visual review not done)".

## Review Focus

- No horizontal scroll at 320px on any form or results page except inside a table wrapper.
- Focus ring visible on rows, menus, chips and inputs, including on tinted backgrounds.
- Status color never the only signal: verdict and warning text stays.
- Reduced motion: no transition or animation runs.
- No inline hex color or off-scale spacing left in the edited files.

## Verification

From `frontend/`: `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`,
`build`. `git diff main --stat -- frontend/package.json frontend/package-lock.json
backend` is empty. `git ls-files` shows no new binary file. A search of `frontend/src` for
the reference product's name and font family returns nothing. Root `pytest tests/` still
passes.
