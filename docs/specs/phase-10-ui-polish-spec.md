# Phase 10 UI Polish Specification

## Status

Implemented, pending acceptance (e2e and visual review not done). Approved by the owner on 2026-12-27 (decisions D1 to D10 stand as written). It changes presentation only. It follows the owner's request of
2026-12-27 for a polished UI, using a local reference build for study.

## Problem and Goals

The app looks like stock PrimeVue (Aura) with a teal primary and a thin layer of one-off
CSS. [Evidence] The frontend has one 23-line global stylesheet (`src/assets/base.css`),
a preset that only changes the primary and surface palettes (`src/theme.ts`), and about
34 components with their own `<style>` blocks. Spacing, radii and font sizes are chosen
per file (for example `border-radius` 6px, 8px and 999px; paddings of `0.75rem 1rem`,
`0.25rem 0.75rem`, `1rem 1.5rem`; hex colors such as `#475569` and `#0f766e` written
inline). Layouts use a few `auto-fill` card grids and one two-column shell grid. There
is no shared type scale, no spacing scale, no layout primitives and no tabular
numerals for money.

The reference build (a compiled Vue product kept locally in `docs/Fiduciary Manager ·
Morningstar Retirement_Lates/`, ignored by git) reads as polished for reasons that can be
measured. This spec adopts those principles in our own tokens. It copies none of the
reference's fonts, images, colors or code.

What the reference does (measured from its compiled CSS, `[Evidence]`):

| Principle | Measured in the reference | What it gives |
| --- | --- | --- |
| Modular type scale | Sizes are 0.694, 0.833, 1, 1.2, 1.44, 1.728, 2.074 rem (ratio 1.2); most text is 0.833rem | Few sizes, clear hierarchy, dense but readable |
| 4 and 8 point spacing | Gaps 2, 4, 8, 12, 16, 24, 32 px; 8 and 16 dominate; paddings 8, 16, 24, 32 | Rhythm and alignment with no one-off values |
| Crisp, flat surfaces | Radius 2px on most controls; 1px hairline borders; one soft shadow (`0 2px 4px` at 20%) only on floating layers | A precise, calm look |
| Neutral palette, one accent | Gray text, secondary gray labels, light hover tint, one blue accent; green, amber and red only for status | Color carries meaning, not decoration |
| Grids that cannot overflow | `minmax(0, 1fr)` columns throughout; `repeat(auto-fit, minmax(min(100%, 13rem), 1fr))` for card rows; fixed `repeat(2..5, minmax(0,1fr))` for KPI and form rows; `minmax(8rem, 12rem) minmax(0, 1fr)` for label and value rows; `subgrid` to align columns across rows | Layout that adapts without many media queries |
| Dense data tables | 32px rows and header, 15px cell padding, hairline rules, hover tint, filter row | Many rows visible, easy scanning |
| Strong focus | Double ring: 2px accent inside plus 1px white | Visible on any background |
| Disciplined motion | Three durations (0.1, 0.15, 0.25s), one easing, every animation gated by `prefers-reduced-motion: no-preference`; collapse by animating `grid-template-rows` 0fr to 1fr | Subtle, accessible motion |
| Few breakpoints | 599, 767, 999 px and 52, 80 rem | Predictable behavior |
| Tokens as custom properties | Namespaced variables for grid, drawer, status and motion | One place to tune |

Goals:

- One design-token layer (CSS custom properties) and a PrimeVue preset driven by it.
- Layout primitives built on the grid patterns above, used by every view.
- Consistent type, spacing, radius, borders, status colors, focus and motion everywhere.
- No behavior change, no new dependency, no brand assets from the reference.

## Scope

### In scope

- `src/assets/tokens.css` (spacing, type scale, radius, border, shadow, status, motion,
  layout sizes) and a rewritten `base.css`.
- A PrimeVue preset update (radius, focus ring, font sizes, component density) that reads
  the tokens.
- Layout primitives: `PageSection`, `CardGrid`, `KpiGrid`, `FieldRow` (label and value
  grid) and a shared `KpiTile`, in `src/components/ui/`.
- Applying them to the shell, Home, Deals, step forms, Analysis (LTR, Flip, Wholesale),
  History, Compare, Settings and the placeholder module page.
- Tabular numerals for money and percentages, and compact table density for lists.

### Out of scope

- Dark mode, a collapsing icon sidebar and any external icon library or icon font
  (roadmap C7; the owner chose inline SVG on 2026-12-27, see REQ-1104), a chart library,
  a font download or webfont (system fonts only), and any rebrand.
- Any reference asset: fonts, images, logos, colors, class names or component code.
- Any change to routes, API, calculations, copy or behavior.
- New screens and the pipeline board (a later spec).

## Users and Scenarios

- **Investor scanning a pipeline:** sees more deals per screen, aligned numbers, a clear
  header row and a visible focus ring when tabbing.
- **Investor filling a form:** sees labels and values on a steady two-column grid that
  stacks on narrow screens, with hints and errors in fixed slots.
- **Investor reading results:** sees KPI tiles on a consistent grid, with status colors
  only on verdicts and warnings.

## Assumptions and Decisions

My calls in this spec (the owner can overturn any of them):

| ID | Call | Reason |
| --- | --- | --- |
| D1 | Keep the teal primary and zinc neutrals as the brand. Add tokens, not a new palette. | The reference palette is another product's identity. |
| D2 | System font stack only. No webfont, no font file in the repo. | The reference fonts are proprietary to another company and must not be used. |
| D3 | Type scale ratio 1.2 anchored at 1rem: `xs` 0.75, `sm` 0.875, `md` 1, `lg` 1.2, `xl` 1.44, `2xl` 1.728 rem. Body is `md`; tables and dense forms use `sm`. | Matches the measured ratio with our own anchor. |
| D4 | Spacing tokens `1`=4px, `2`=8px, `3`=12px, `4`=16px, `5`=24px, `6`=32px. No other spacing values in components. | The measured 4 and 8 point rhythm. |
| D5 | Radius 4px for controls and cards, 999px only for chips and badges. Cards use a 1px border, no shadow. Shadow only on menus, dialogs and toasts. | Crisp, flat surfaces. 4px reads softer than 2px and suits PrimeVue controls. |
| D6 | Status tokens `success`, `warning`, `danger`, `info` each with a text and a surface variant, checked for 4.5:1 contrast on their surface. | Color carries meaning only. |
| D7 | Grid primitives use `minmax(0, 1fr)` and `auto-fit` with `min(100%, <rem>)`. Media queries only at 600 and 768 px; form columns fit their container (see Rulings). | Overflow-safe layouts with few breakpoints. |
| D8 | Motion tokens 100, 150 and 250 ms with one easing. Every transition sits inside `@media (prefers-reduced-motion: no-preference)`. | Accessible motion. |
| D9 | The focus ring is a 2px primary outline with a 1px white inner ring, one rule in `base.css` and the preset. | Visible on any background. |
| D10 | Visual checks are manual by the owner plus existing unit and accessibility tests. No screenshot-diff tool is added. | No new dependency (C7). |

## Functional Requirements

### REQ-1101: Design tokens

- Behavior: `src/assets/tokens.css` defines custom properties for spacing (D4), type
  scale (D3), line heights, radius and border (D5), the overlay shadow, status colors
  (D6), motion (D8), focus ring (D9) and layout sizes (sidebar width, top bar height,
  content max width, drawer width). `main.ts` imports it before `base.css`. New and
  edited component styles use tokens, not literals.
- Acceptance criteria:
  - A lint-style unit test fails if an edited component's `<style>` adds a hex color,
    `px` font size or a spacing value outside the token set (a small script over the
    changed set, run in `test:unit`).
  - Existing tests pass.

### REQ-1102: Theme preset and base styles

- Behavior: `theme.ts` maps the preset to the tokens: border radius, focus ring, font
  sizes and component density (smaller input and button padding on `sm`). `base.css`
  sets the system font stack, the body scale, heading sizes from the scale,
  `font-variant-numeric: tabular-nums` on elements marked `.num`, and the focus rule.
- Acceptance criteria: buttons, inputs, menus and dialogs show the new radius and ring;
  headings use only scale sizes; no webfont is requested.

### REQ-1103: Layout primitives

- Behavior: `src/components/ui/` provides:
  - `CardGrid`: `repeat(auto-fit, minmax(min(100%, var(--card-min, 14rem)), 1fr))`.
  - `KpiGrid`: `repeat(auto-fit, minmax(min(100%, 10rem), 1fr))`.
  - `FieldRow`: label and control in `minmax(8rem, 12rem) minmax(0, 1fr)`, stacking
    below 600px, with fixed hint and error slots and `aria-describedby` wiring.
  - `PageSection`: titled block with consistent spacing and an `h2`.
  - `KpiTile`: replaces `MetricCard` use in results, with label, value, formula popover
    slot and an Unknown state.
- Acceptance criteria: each primitive has a unit test for its slots and classes; none
  uses a fixed width that can overflow at 320px; `MetricCard` callers still render the
  same text.

### REQ-1104: Shell and navigation polish

- Behavior: the shell uses the layout tokens (sidebar width, top bar height, content max
  width), consistent nav item padding and radius, `aria-current` styling by token color,
  and the "Coming soon" label as a quiet secondary tag. Below 768px the drawer behavior
  is unchanged.
- Amendment, 2026-12-27 (owner decision, option B): navigation icons and a clear menu
  versus submenu hierarchy.
  - Icons are inline SVG in one `NavIcon.vue`, with no dependency, font or image file.
    Each registry entry in `workspaceNav.ts` gets an `icon` key; the icon is
    decorative (`aria-hidden="true"`, `focusable="false"`), uses `currentColor` and
    scales with the type. The paths are drawn for this app, not copied from a library or
    from the reference. Icons: Home, Deals, Portfolio, Inbox, Reports, Listings, Leasing,
    Stays, Rent and Ledger, Maintenance, Sales, Settings, and the Market sub-entry gets
    none.
  - Top-level entries: icon plus label, medium weight, 40px rows. Sub-entries: no icon,
    smaller text from the type scale, indented 24px under a 1px left rule. A parent with
    children shows a chevron that rotates when open (motion tokens, reduced-motion
    gated). The open parent keeps a tinted background while its children show.
  - The accessible names, `aria-current` rules, link targets and the "Deals, N new
    leads" label are unchanged. The chevron is decorative.
- Acceptance criteria: no existing nav, shortcut or accessibility test changes except
  where a selector names a restyled class; the sidebar and content align to the token
  grid; a unit test asserts every `live` and `planned` top-level entry has an icon that
  renders `aria-hidden` SVG with `currentColor`; a test asserts sub-entries render no
  icon and carry the indent class; a test asserts the chevron has `aria-hidden` and the
  parent's accessible name is unchanged.

### REQ-1105: Lists and tables

- Behavior: the Deals pipeline, History, Activity and Compare lists use the dense
  density (`sm` text, 36px minimum row height), a hairline row rule, a hover tint,
  sticky headers where the page scrolls, right-aligned tabular numerals for money, and
  the focus ring on rows and sort controls. Strategy and status show as chips using the
  status tokens.
- Acceptance criteria: row text and values are unchanged; sorting, filtering and links
  behave as before; keyboard order is unchanged.

### REQ-1106: Forms

- Behavior: all step forms (property, income, expenses, financing, value-add, Flip plan,
  Wholesale plan) lay out fields with `FieldRow` in `PageSection` blocks, two columns of
  fields when the container is wide enough (`auto-fit`, 28rem minimum) and one column below. Source labels and "Suggested" tags sit
  in a fixed slot. Errors show in the error slot with the existing association.
- Acceptance criteria: field names, ids, labels and error association are unchanged;
  existing form tests pass; no horizontal scroll at 320px.

### REQ-1107: Results and status color

- Behavior: Analysis for LTR, Flip and Wholesale uses `KpiGrid` and `KpiTile`. The verdict
  chip and warnings use the status tokens. Money and percentages use `.num`.
- Acceptance criteria: the same values and Unknown text render; the `noMoney` test stays
  green; status text meets 4.5:1 contrast on its surface (unit test over the token
  pairs).

### REQ-1108: Motion and focus

- Behavior: transitions use the motion tokens and live inside the reduced-motion
  `no-preference` query. The navigation submenu is rendered by route section, not toggled, so it does not
  animate; the nav chevron rotates with the motion tokens. Collapsible regions elsewhere
  would animate `grid-template-rows` from 0fr to 1fr. The focus ring (D9) applies to every interactive element.
- Acceptance criteria: with reduced motion on, no transition or animation runs
  (checked by a stylesheet test); tabbing shows the ring on links, buttons, inputs,
  rows and menu items.

### REQ-1109: Responsive behavior

- Behavior: layouts change only at 600 and 768px, plus container-fit grids. Content never forces horizontal
  scroll at 320px except inside a data table wrapper, which scrolls on its own.
- Acceptance criteria: the e2e accessibility specs gain a 320px and a 1280px viewport
  pass; the owner runs e2e.

## Non-Functional Requirements

### NFR-1101: No new dependencies, no reference assets

- Behavior: no new package, font, image or icon file. Nothing from the reference folder
  is read at build time or copied.
- Acceptance criteria: `package.json`, `package-lock.json` and the lockfiles are
  unchanged; `git ls-files` shows no new binary file; a search of `frontend/src` for the
  reference product's name and font family returns nothing.

### NFR-1102: No behavior change

- Behavior: routes, API calls, copy, calculations and keyboard behavior are unchanged.
- Acceptance criteria: all existing unit tests pass, with edits only to selectors or
  snapshots that name a changed class; backend suites are untouched.

### NFR-1103: Accessibility

- Behavior: contrast, focus visibility, reduced motion and touch target size meet WCAG
  2.2 AA.
- Acceptance criteria: the accessibility e2e specs pass (owner runs them); token contrast
  tests pass.

## Errors, Data, and State

- No data, API or storage change. The change is limited to `frontend/src` styles and
  presentational components.

## Financial Constraints

- Presentation only. Money and percentage values render from the server's figures; the
  frontend computes nothing (ADR-6). Numbers align on the decimal with tabular numerals.

## Testing and Validation

- Unit (`cd frontend`: `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`,
  `build`): primitives, token contrast pairs, the token-use check, reduced-motion
  stylesheet check, existing suites.
- Manual by the owner: walk Home, Deals, a new analysis through each strategy's steps,
  History, Compare and Settings at 1280px, 768px and 320px, in a real browser, and tab
  through each page. This is the real test of "polished".
- E2E: the accessibility specs at two viewports. The agent cannot run e2e (it writes to
  the owner's database); the owner runs it with servers stopped.

## Risks and Open Questions

- Polish is subjective. The first slice should be the shell, Deals and one step form so
  the owner can judge the direction before the rest is applied.
- PrimeVue density options are limited. If a control cannot meet the dense look through
  the preset, a scoped override is allowed, and each one is listed in the plan.
- Roughly 34 components carry their own styles. Converting all of them is large; the
  plan stages it by screen and the token-use check applies only to files edited in the
  phase.
- Hand-drawn inline SVG icons (owner decision, 2026-12-27) are simpler than a library
  set, and each new module needs one more path. A library such as `primeicons` stays an
  option for later through its own C7 decision.
- Open: should the Deals list become a data table with column sorting in this phase, or
  stay as it is with only density and alignment changes? This spec assumes the second.

**Confidence:** Medium. The principles are measured from the reference. The exact token
values and how far PrimeVue density can go are my proposals and need the owner's eye on a
first slice.

## Rulings (implementation, 2026-12-27)

- R1, breakpoints and form columns: the 1000px query was not needed. `.form-grid` uses
  `repeat(auto-fit, minmax(min(100%, 28rem), 1fr))`, so two columns appear only when the
  container has room (about 960px of content). At a 1000px viewport the sidebar leaves about
  680px, which stays one column. Supersedes the "1000px" wording in D7, REQ-1106 and REQ-1109.
- R2, reduced motion: a global `prefers-reduced-motion: reduce` rule disables transitions and
  animations (this also covers PrimeVue's own). All authored transitions sit inside the
  `no-preference` query. The submenu collapse animation is not built (the submenu is not a
  toggle); the chevron rotation is.
- R3, KpiTile: `MetricCard` composes `KpiTile` and keeps its math popover, ids and test ids.
  `KpiGrid as="ul"` gives the metric lists list semantics. `CardGrid` has no caller yet because
  Home and Deals use no card grid; it stays for later screens.
- R4, lists: Deals, History and Activity are lists, not tables. They get 36px rows, hairlines
  and hover tint; Deals section headings are sticky. Money columns exist only in Compare, whose
  numeric cells are right-aligned with `.num` inside a self-scrolling wrapper.
- R5, token-use check: it scans every `.vue` file; legacy files not restyled in this phase keep
  their violations frozen in `src/__tests__/tokenUse.baseline.json` (new violations fail).
