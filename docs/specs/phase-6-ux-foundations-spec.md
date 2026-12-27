# Phase 6 UX Foundations Specification

## Status

Approved by the owner on 2026-12-26 after scoping answers (see Decisions). This is the
first scoped spec under Amendment A1 of `docs/specs/product-north-star-spec.md`
(Phase 6, strategy expansion) and traces to `docs/plans/2026-12-25-platform-roadmap.md`.
**Implementation does not start until the owner's Phase 1 to 5 e2e acceptance
run passes** (roadmap decision C13). Writing and approving this spec and its
plan is allowed now.

## Problem and Goals

The Flip, Wholesale and STR screens that follow need shared building blocks. The
frontend has one shared formatter module but three separate local currency
formatters, no toast, no keyboard shortcuts or command palette, a metric card
with an explanation but no compact "show the math" view, and an evaluation tab
bar with a fixed set of three tabs. This spec adds those foundations so later
strategy specs reuse them. It adds no strategy, no new data, no migration and
no dependency.

## Scope

### In scope

- Shared formatting and shorthand number entry.
- An undo toast for archive, unarchive and status change in My Properties.
- A command palette and keyboard shortcuts, with a way to turn the single-key
  shortcuts off.
- A "show the math" popover on metric cards.
- A registry-driven evaluation tab bar, so later specs can add tabs.

### Out of scope

- Any new strategy, scenario, sensitivity, comps or report screen.
- Route moves or redirects. Existing URLs stay as they are.
- Backend changes, API changes, migrations, new dependencies, a chart library.
- Tag changes (tags do not exist in this app), delete-with-undo (there is no
  delete; archive is the removal action).
- Changing any existing formatted output (see REQ-601).
- Dark mode, i18n, analytics.

## Users and Scenarios

- An investor archives the wrong evaluation and restores it with one click.
- An investor jumps to an evaluation by name without leaving the keyboard.
- A beginner opens a metric's popover to see its formula and which inputs are
  missing.
- A user who relies on speech input or assistive technology turns single-key
  shortcuts off.

## Assumptions and Decisions

| ID | Decision | Alternatives rejected |
| --- | --- | --- |
| D-1 | Cover formatters and shorthand, undo toast, command palette and shortcuts, and show-the-math (owner, 2026-12-26). | Subset |
| D-2 | Sub-navigation is section tabs under the existing nav. No URL moves. | Reorganizing under /deals; flat |
| D-3 | No redirects (owner). Because no route moves here, this has no effect now; any later route move ships with its e2e rewrites and no redirect. | Redirect table |

Rulings I made, open to correction:

- **Existing text stays.** `formatCurrency`, `formatPercent` and `formatRatio`
  keep their current output (two decimals, hyphen-minus sign). Existing unit and
  e2e assertions on displayed text must still hold. New formatters are additive.
- **Custom toast, not PrimeVue Toast.** A small component gives exact control of
  the live region and the Undo button. PrimeVue is already installed, so neither
  option adds a dependency.
- **Single-key shortcuts are optional.** WCAG 2.2 success criterion 2.1.4 requires
  that single-character shortcuts can be turned off. Cmd/Ctrl+K stays on
  because it uses a modifier key.
- **Parsing shorthand is input handling, not money math.** The frontend still
  never computes money (ADR-6). Shorthand is converted by decimal-string shift,
  not floating-point multiplication, so `1.1m` becomes exactly `1100000`.

## Functional Requirements

### REQ-601: Shared formatters

- Behavior: `frontend/src/format.ts` is the only place that formats money and
  numbers. It gains `formatCurrencyWhole` (whole dollars, same output as the
  current local helpers in `ProviderSuggestions.vue` and
  `ProviderSourceLabel.vue`) and `formatNumber` (en-US grouping). The three local
  currency formatters (`ProviderSuggestions.vue`, `ProviderSourceLabel.vue`,
  `ExpensesStep.vue`) are replaced by imports. Missing or non-finite values
  return `null`, as today.
- Acceptance criteria: unit tests pin the output of every shared formatter,
  including negative, zero, null and large values. Every existing test that
  asserts displayed currency text passes unchanged. No `Intl.NumberFormat` or
  `toLocaleString` currency call remains outside `format.ts` (a grep check in the
  plan).

### REQ-602: Negative values never rely on color alone

- Behavior: a metric whose displayed value starts with the minus sign renders
  in the danger color and keeps the minus sign in the text. Color is never the
  only signal.
- Acceptance criteria: a component test shows the danger class and the minus
  sign for a negative value and neither for zero and positive values. Contrast
  of the danger color on the card background is at least 4.5:1.

### REQ-603: Shorthand number entry

- Behavior: in currency fields, `250k` means 250000 and `1.2m` means 1200000
  (case-insensitive, optional `$` and commas, one suffix). Conversion happens on
  blur and the field shows the plain number. Percent, rate, year and count
  fields do not accept suffixes. Anything else that is not a valid number keeps
  the existing validation error. Conversion uses decimal-string shift.
- Acceptance criteria: unit tests cover `250k`, `1.2m`, `1.1m`, `.5k`, `250K`,
  `$1,250k`, `1k1` (rejected), `12kk` (rejected), `-5k` (follows the field's
  existing negative rules), an empty value (unchanged) and a percent field
  rejecting `5k`. The saved value equals the typed number exactly.

### REQ-604: Undo toast

- Behavior: after archive, unarchive or a status change in My Properties, a
  toast shows the result (for example "Maple St archived.") with an Undo button
  for 8 seconds. Undo calls the inverse action through the same store method and
  shows its own result. Only one toast shows at a time; a newer action replaces
  the older one and the older undo is gone. The toast has `role="status"`, the
  Undo button is reachable by keyboard, Escape dismisses it, and the timer
  pauses while it has focus or the pointer is over it. If the undo fails, the
  toast shows the error and the original change stays. A status change undo
  restores the previous status; an archive undo is an unarchive and the reverse.
  The existing screen-reader announcement element and its test id stay.
- Acceptance criteria: component tests with fake timers cover show, expire at 8
  seconds, pause on focus, replace, dismiss with Escape, undo success, undo
  failure and no toast when the original action fails.

### REQ-605: Command palette

- Behavior: Cmd+K (macOS) or Ctrl+K (others) opens a dialog from any page,
  including while a text field has focus. It lists the commands New evaluation,
  Home, My Properties, Compare and Settings, and the owner's active evaluations
  by name (loaded through the existing evaluations store, capped at 50 shown).
  Typing filters by case-insensitive substring. Arrow keys move, Enter runs,
  Escape closes. Focus moves into the input on open, stays inside the dialog,
  and returns to the previously focused element on close. It uses the combobox
  and listbox pattern with an accessible name. An empty result shows "No matches".
- Acceptance criteria: component tests cover open and close with the key,
  filtering, keyboard navigation, running a navigation command, running an
  evaluation entry, focus return, the empty state and a store load failure
  (commands still work, evaluations section shows an error line).

### REQ-606: Keyboard shortcuts

- Behavior: single-key shortcuts: `g` then `h`, `p`, `c` or `s` for Home, My
  Properties, Compare, Settings; `n` for New evaluation; `?` opens a shortcut
  help dialog that also lists Cmd/Ctrl+K. They are ignored while focus is in an
  input, textarea, select or editable element, while a dialog is open, and when
  a modifier key is held. A "Keyboard shortcuts" toggle in Settings turns the
  single-key shortcuts off and on, stored on this device (default on). The
  command palette lists "Keyboard shortcuts" so the help is reachable without
  knowing the key.
- Acceptance criteria: component tests cover each shortcut, the `g` sequence
  timing out after 1.5 seconds, being ignored in fields and dialogs, the toggle
  persisting and disabling them, and Cmd/Ctrl+K working while shortcuts are off.

### REQ-607: Show the math

- Behavior: each metric card gets an info button next to its title with
  `aria-expanded` and `aria-controls`. It opens a popover showing the metric's
  formula in words (from a static text map keyed by metric id, no calculation
  in the frontend), the existing "Driven by" text and the existing explanation.
  When the value is unavailable it also lists the missing inputs with links to
  their steps, reusing the card's `missing` data. Escape closes it and focus
  returns to the button. Formula text is reviewed against
  `rental_platform/services/underwriting_service.py` and states units and
  periods.
- Acceptance criteria: component tests cover open, close, focus return, the
  formula text for each current metric id, the missing-input list and links when
  the value is null, and no popover button on a card without a formula entry.
  The card's current text content is unchanged when the popover is closed.

### REQ-608: Registry-driven evaluation tabs

- Behavior: `EvaluationTabs.vue` renders from a registry of tab entries (key,
  label, route name). The registry holds today's three tabs, Steps, History and
  Activity, in the same order with the same labels and URLs. Later specs add
  entries. The `current` value is a registry key. The bar wraps instead of
  overflowing at narrow widths.
- Acceptance criteria: existing tab tests pass unchanged. A test registers a
  fourth entry and sees it render with the correct `aria-current` and link. A
  test at a narrow width shows no horizontal overflow of the page.

### REQ-609: Non-regression and accessibility

- Behavior: no existing route, API call, result value or stored data changes.
  New interactive parts meet WCAG 2.2 AA (visible focus, 4.5:1 text contrast,
  44 px touch targets for the new buttons, names for every control).
- Acceptance criteria: `type-check`, `lint`, `test:unit` and `build` pass. The
  e2e a11y and keyboard specs are extended for the toast, palette and popover and
  are written but not run by the implementer. The owner runs e2e.

## Non-Functional Requirements

### NFR-601: No new dependencies

- Behavior: `frontend/package.json` and the backend requirements are unchanged.
- Acceptance criteria: `git diff` of both manifests is empty.

### NFR-602: Local data only

- Behavior: the shortcuts setting uses browser storage on this device. Nothing is
  sent anywhere, and evaluation names are not logged.
- Acceptance criteria: a grep check shows no new network call outside the
  existing API client.

## Errors, Data, and State

| Failure | Behavior |
| --- | --- |
| Undo request fails | Toast shows the error; the earlier change stays |
| Evaluations fail to load for the palette | Navigation commands still work; an error line shows |
| Browser storage unavailable | Shortcuts default to on and the toggle works for the session |
| Two toasts in a row | Newest wins; the older undo is dropped |
| Shorthand has two suffixes or a stray character | Existing validation error |

No new persisted data except the shortcuts flag in browser storage.

## Financial Constraints

- Formulas: none added or changed. The popover shows existing formulas in words.
- Units and periods: the popover text states them for each metric.
- Defaults and benchmarks: none added.
- Estimate and disclaimer requirements: the popover states these are estimates for
  decision support. Existing disclaimers stay.

## Testing and Validation

Vitest for every REQ above. E2E specs extended, not run by the implementer.
Commands: `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`,
`build` from `frontend/`, and both Python suites to confirm nothing outside the
frontend moved. The owner runs `test:e2e` with servers stopped.

## Risks and Open Questions

- The popover formula text is hand-written, so it can drift from the backend. The
  review checks each string against the service code; a later spec may serve
  formulas from the backend.
- Changing the three local formatters could shift a displayed digit. REQ-601's
  pinned tests exist to catch this.
- [Assumption] Cmd/Ctrl+K does not collide with a browser or extension shortcut
  on the owner's setup; the browser may capture it in some cases.
- The palette scans the loaded list only; it does not search server-side.

**Confidence:** High on rules; Medium on the e2e behavior of focus handling in
the palette, which only the owner's e2e run will confirm.
