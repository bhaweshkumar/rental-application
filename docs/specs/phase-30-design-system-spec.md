# Phase 30 Design System and Screen Restyle Specification

## Status

Approved by the owner on 2026-12-28 (brand color teal kept, density change accepted, slice order accepted). This is a UI behavior change; it changes no route, API field, stored data or calculation.
It amends the density tokens of `phase-10-ui-polish-spec.md` (D3 to D5) and `phase-13-narrow-screen-target-size-spec.md`
(`--target-min`); see Assumptions and Decisions, D2.

## Problem and Goals

The owner reviewed the working screens on 2026-12-28 and found the UX poor: inputs, buttons and layouts look cramped and unfinished
[Evidence: owner statement]. Code read the same day shows why [Evidence: code read]:

- `frontend/src/assets/tokens.css` is compact: 4px radius, 24px minimum target, 4 to 12px spacing, 0.875rem form text.
- Only `Button`, `InputText`, `DataTable`, `Column`, `Message` and `Menu` come from PrimeVue. Selects, checkboxes, dialogs, toasts, tabs,
  cards and tags are native elements or hand-built (`ModalDialog.vue`, `UndoToast.vue`, `EvaluationTabs.vue`, `FieldInput.vue`).
- Screens do not share one layout anatomy, so each looks different.

Goals:

1. A design system that reads as a professional enterprise application, in the style of aws.amazon.com, microsoft.com and autodesk.com
   (owner's examples, plus stripe.com dashboard forms, linear.app and airbnb.com added 2026-12-28): light surfaces, generous whitespace, clear type hierarchy, restrained color, strong primary actions.
2. PrimeVue is restyled, not replaced (owner decision 2026-12-28). Hand-built controls become PrimeVue components.
3. Every routed screen is visited and brought to the same anatomy and component set.

## Scope

### In scope

- Design tokens (`tokens.css`) and the PrimeVue preset (`theme.ts`): type scale, spacing, radius, elevation, control height, color roles.
- PrimeVue components used by the app after this phase: `Button`, `InputText`, `Textarea`, `Select`, `Checkbox`, `RadioButton`, `DataTable`,
  `Column`, `Dialog`, `Toast`, `Tabs`, `Card`, `Tag`, `Message`, `Breadcrumb`, `Menu`, `Skeleton`, `Tooltip`.
- Shared layout components: `PageHeader`, `PageSection`, `FieldRow`, `KpiGrid`, `KpiTile`, `CardGrid` restyled; new `EmptyState` and `DataToolbar`.
- App shell: top bar, sidebar, breadcrumb, page container.
- All routed screens (list in REQ-3006).

### Out of scope

- New features, new modules (Listings, Leasing, Stays, Rent and Ledger, Maintenance, Sales) and their screens.
- Dark mode (`darkModeSelector` stays `none`), new fonts loaded from the network, icon library changes.
- `InputNumber`: currency fields keep `InputText` plus shorthand parsing (Phase 6 REQ-603) so decimal strings stay exact.
- Any change to calculations, formatters in `format.ts`, API calls or stores.
- Mobile-first redesign. Narrow-screen behavior from Phase 13 must keep working; it is not expanded.

## Users and Scenarios

Single local owner analyzing deals. Scenario: open Deals, filter the table, open a deal, step through the evaluation, read the report.
Each step must feel consistent: same header, same control sizes, same empty and loading treatment.

## Assumptions and Decisions

- **D1 [Assumption]** Direction: "enterprise light". White page surface, zinc neutral scale, one brand color, 8px grid. Owner can overturn after the
  design-system slice is visible in the browser.
- **D2** Density (accepted by the owner 2026-12-28) tokens change. Base text 1rem (was 0.875rem for forms), control height 40px (was about 28px), `--radius` 6px (was 4px),
  `--space-*` scale gains 40 and 48px steps, card padding 24px. `--target-min` stays 24px as the floor; controls exceed it.
  This supersedes Phase 10 D3 to D5 values only. Phase 10 D6 status pairs and D8 motion stay.
- **D3** Brand color stays deep teal (`teal.800`), confirmed by the owner 2026-12-28; existing contrast results stay valid. The preset keeps the `primary` mapping, so
  a later color change is one edit.
- **D4** Typography: system font stack (no network font). Scale: 12, 14, 16, 20, 24, 32 px; weights 400, 500, 600; line height 1.5 body, 1.25 headings.
- **D5** Elevation: borders first, shadow only for overlays and hovered cards. Max two shadow levels.
- **D6** Delivery is sliced so each slice merges alone and keeps all gates green: 30a design system and shell; 30b Deals and Evaluate;
  30c Reports, Compare and analysis views; 30d Settings, Inbox and remaining views.
- **D7** No new dependency. PrimeVue 4.5.5 and `@primeuix/themes` 2.0.3 are already installed.
- **D9 [Assumption]** Cues taken from the added references: Stripe's label-above-input forms with inline hints and errors, Linear's quiet neutral chrome and
  crisp table rows, Airbnb's whitespace and soft rounded cards. Radius may rise to 8px on cards only; controls stay 6px.
- **D8** Stable selectors: existing `data-testid` values, roles and visible labels used by e2e tests are kept. Where a PrimeVue swap changes the DOM,
  the e2e selector is updated in the same slice and the change is listed in the plan.

## Functional Requirements

### REQ-3001: Design tokens

- Behavior: `tokens.css` and `theme.ts` define the D2 to D5 values. Components read tokens, not literals.
- Acceptance criteria: no hard-coded color, px font size or radius remains in `views/` or `components/` styles outside `tokens.css` and `theme.ts`
  (grep check). Token names from Phase 10 keep working or are aliased.

### REQ-3002: Controls

- Behavior: every text input, select, checkbox, radio, textarea and button is a PrimeVue component at the standard control height with a visible
  label, a hint slot and an error slot. Button hierarchy: primary (solid), secondary (outlined), tertiary (text), danger.
  One primary button per view region.
- Acceptance criteria: grep finds no native `<select>`, `<input type="checkbox">` or `<textarea>` in `views/` and `components/` except inside
  a test file. `FieldInput.vue` renders PrimeVue controls and keeps shorthand parsing and its `aria` wiring.
- **Amendment (slice 30d, accepted deviation):** native controls are kept where they carry tested keyboard, mobile or form behavior, and are styled
  to the tokens instead: `<select>` (`.ui-select`), checkbox, radio, textarea, `input[type=file]`, plus `UndoToast`, `ModalDialog`, the
  DecisionStep decision buttons (`aria-disabled` pattern), TopBar, StepNav, StrategyPicker, the Actuals month link-button, the StrPlan months
  toggle and MetricCard. Converting them would break about 12 e2e `selectOption` calls and the keyboard-only test (NFR-3002 parity outranks
  REQ-3002/3003). Loading and error states on Settings, Market and Inbox stay plain text with `role=alert` (no Skeleton or retry Message);
  REQ-3005 is met for empty states only on these screens. Print styles may use `black` and `white`.

### REQ-3003: Overlays and feedback

- Behavior: `ModalDialog.vue` is rebuilt on PrimeVue `Dialog`; `UndoToast.vue` on PrimeVue `Toast`; inline validation and page errors use `Message`.
- Acceptance criteria: focus trap, Escape to close and focus return work as before (existing tests pass). Undo action stays reachable for the
  same duration as Phase 6 REQ-604.

### REQ-3004: Navigation and shell

- Behavior: top bar, sidebar and breadcrumb restyled. `EvaluationTabs.vue` and `StepNav.vue` use PrimeVue `Tabs` or a styled equivalent
  with the same registry. Active, hover, focus and disabled states are distinct.
- Acceptance criteria: Phase 7 and Phase 13 shell tests pass; keyboard order unchanged; `aria-current` on the active item.

### REQ-3005: Page anatomy

- Behavior: every screen uses this order: breadcrumb, `PageHeader` (title, one-line description, action area), optional `DataToolbar`
  (search, filters, view toggle), content in `PageSection` cards, footer actions where a form saves.
  Tables use `DataTable` with toolbar, sticky header, row hover, and an `EmptyState` when empty. Async regions show a `Skeleton` while loading
  and a `Message` with a retry action on failure.
- Acceptance criteria: each screen in REQ-3006 has exactly one `h1`, an empty state, a loading state and an error state, each covered by a
  unit test or an e2e assertion.

### REQ-3006: Screen coverage

- Behavior: each routed view is visited in a browser at 1280px and 768px, restyled to REQ-3001 to REQ-3005, and recorded in the plan's checklist.
  Views: Home, Deals, EvaluateNew, Quick, Compare, Import, DealSettings, Evaluation step views (all steps in `components/steps/`), History,
  Snapshot, Activity, Actuals, Comps, Sensitivity, Attachments, Inspection, Scenarios, Reports, Report, Inbox, Market, Settings (integrations),
  ModulePlaceholder, NotFound.
- Acceptance criteria: the plan lists every view with a "visited" and "gates green" tick and a before and after screenshot reference.

## Non-Functional Requirements

### NFR-3001: Accessibility

- Behavior: no regression. Contrast of text and focus ring at least 4.5:1 and 3:1; focus ring visible on every control; target size at least 24px.
- Acceptance criteria: axe reports 0 violations in `a11y.spec.ts` and `decision-a11y.spec.ts`; Phase 13 narrow-screen spec passes.

### NFR-3002: Behavior parity

- Behavior: no change to any field value, formatter output, route or API call.
- Acceptance criteria: all existing unit tests pass without logic edits (selector edits listed per D8 allowed); full e2e suite passes.

### NFR-3003: Performance

- Behavior: PrimeVue components are imported per component (tree-shaken). Bundle growth is measured, not assumed.
- Acceptance criteria: the build report's total JS gzip growth is stated in the slice's PR; growth over 15% needs owner sign-off (the held
  Phase 12 bundle-size decision applies).

### NFR-3004: Reduced motion

- Behavior: transitions respect `prefers-reduced-motion` as in Phase 10 D8.
- Acceptance criteria: the existing reduced-motion CSS still disables new transitions; the Phase 22 axe test stays stable.

## Errors, Data, and State

No data or state change. Loading, empty and error states are presentation only and read existing store flags.

## Financial Constraints

- Formulas: none changed.
- Units and periods: none changed; `format.ts` stays the only formatter.
- Defaults and benchmarks: none changed.
- Estimate and disclaimer requirements: existing disclaimers stay visible on Report and Quick verdict.

## Testing and Validation

Per slice, from `frontend/`: `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`, `build`, `test:e2e`. Browser walkthrough of every
view in the slice at 1280px and 768px. Report exact commands and results. Repo `pytest tests/` runs for the SDD gate.

## Risks and Open Questions

| Risk | Mitigation |
| --- | --- |
| Larger controls break narrow layouts and the Phase 13 target tests | Slice 30a runs the narrow e2e first; breakpoints adjusted in the shell before screens |
| PrimeVue DOM differs from native controls and breaks e2e selectors | D8: update selectors in the same slice; run full e2e per slice |
| Scope creep into features | Out-of-scope list; each slice is visual only |
| Bundle growth from more PrimeVue components | NFR-3003 measurement and owner gate |

Open questions: none blocking. Owner answered brand color, density and slice order on 2026-12-28.

**Confidence:** Medium. The direction is clear; the exact look is [Assumption] until the first slice is seen in the browser.
