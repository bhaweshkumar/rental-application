# Phase 6 UX Foundations Implementation Plan

## Goal

Add the shared UX building blocks (formatters, shorthand entry, undo toast,
command palette and shortcuts, show-the-math popover, registry-driven tabs) that
the Flip, Wholesale and STR screens will reuse, with no backend, API, data or
dependency change.

**Start gate:** do not begin Task 1 until the owner reports that the Phase 1 to 5
e2e acceptance run passed (roadmap decision C13). Frontend only.

## Source Specification

- `docs/specs/phase-6-ux-foundations-spec.md` (REQ-601 to REQ-609, NFR-601, NFR-602)
- `docs/specs/product-north-star-spec.md` section 2.1 (Amendment A1)
- `docs/plans/2026-12-25-platform-roadmap.md` (decisions C9, C13)

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `frontend/src/format.ts` | The only money and number formatters | Modify |
| `frontend/src/components/steps/ProviderSuggestions.vue`, `components/ProviderSourceLabel.vue`, `components/steps/ExpensesStep.vue` | Drop local currency formatters | Modify |
| `frontend/src/components/MetricCard.vue` | Negative tone, info button and popover | Modify |
| `frontend/src/metricFormulas.ts` | Static formula text per metric id | Create |
| `frontend/src/shorthand.ts` | Parse `250k` and `1.2m` by decimal-string shift | Create |
| `frontend/src/components/FieldInput.vue` | Apply shorthand on blur for currency fields | Modify |
| `frontend/src/components/UndoToast.vue`, `frontend/src/composables/useUndoToast.ts` | Undo toast | Create |
| `frontend/src/views/PropertiesView.vue` | Use the toast for archive, unarchive, status | Modify |
| `frontend/src/components/CommandPalette.vue`, `ShortcutHelp.vue`, `frontend/src/composables/useShortcuts.ts` | Palette, help, key handling | Create |
| `frontend/src/components/AppShell.vue` | Mount palette, toast, shortcuts | Modify |
| `frontend/src/views/SettingsView.vue` | Keyboard shortcuts toggle | Modify |
| `frontend/src/evaluationTabs.ts`, `frontend/src/components/EvaluationTabs.vue` | Tab registry | Create, Modify |
| `frontend/e2e/a11y.spec.ts`, `keyboard.spec.ts` | Extend for new parts (written, not run) | Modify |
| Unit tests beside each of the above | Vitest | Create |

## Ordered Tasks

### Task 1: Shared formatters and negative tone

- Requirements: REQ-601, REQ-602.
- Dependencies: start gate.
- Files: `format.ts`, the three components with local formatters, `MetricCard.vue`, `format` tests.
- Steps:
  1. Write failing tests pinning `formatCurrency`, `formatPercent`, `formatRatio` (current output) and the new `formatCurrencyWhole` and `formatNumber` for negative, zero, null, NaN and large values.
  2. Add the two formatters; replace the three local formatters with imports.
  3. Add a `MetricCard` test for the danger class plus minus sign on negative values, and none on zero or positive. Implement.
  4. Grep: no `Intl.NumberFormat` or currency `toLocaleString` remains outside `format.ts`.
- Tests and expected results: all existing unit tests unchanged and green; new tests green.

### Task 2: Shorthand entry

- Requirements: REQ-603.
- Dependencies: Task 1.
- Files: `shorthand.ts`, `FieldInput.vue`, tests.
- Steps:
  1. Failing tests for every case listed in REQ-603 (including `1.1m` equals exactly `1100000`).
  2. Implement `parseShorthand(text): string | null` by decimal-string shift (no float multiplication).
  3. Wire it into `FieldInput.vue` on blur for currency-unit fields only; percent, rate, year and count fields keep current validation.
- Tests and expected results: the typed value saved equals the expected number exactly; existing field tests unchanged.

### Task 3: Undo toast

- Requirements: REQ-604.
- Dependencies: none beyond the start gate.
- Files: `UndoToast.vue`, `useUndoToast.ts`, `PropertiesView.vue`, `AppShell.vue` (mount), tests.
- Steps:
  1. Failing component tests with fake timers for each acceptance case in REQ-604.
  2. Build the composable (one active toast, 8 s timer, pause on focus or hover, Escape) and the component (`role="status"`, Undo button).
  3. In `PropertiesView.vue`, show the toast after archive, unarchive and status change, wired to the inverse store call. Keep the existing announcement element and test id.
- Tests and expected results: existing archive and status tests green; new tests green.

### Task 4: Show the math

- Requirements: REQ-607.
- Dependencies: Task 1.
- Files: `metricFormulas.ts`, `MetricCard.vue`, the views that render `MetricCard`, tests.
- Steps:
  1. Read `rental_platform/services/underwriting_service.py`; write one formula sentence per current metric id, with units and periods, in `metricFormulas.ts`.
  2. Failing tests per REQ-607 (open, close, focus return, formula text per id, missing list and links when null, no button without an entry, closed-state text unchanged).
  3. Add the info button and popover (PrimeVue Popover or a small disclosure; no new dependency).
- Tests and expected results: tests green; the reviewer checks each formula string against the service code.

### Task 5: Command palette and shortcuts

- Requirements: REQ-605, REQ-606.
- Dependencies: Task 3 (shared mounting in `AppShell.vue`).
- Files: `CommandPalette.vue`, `ShortcutHelp.vue`, `useShortcuts.ts`, `AppShell.vue`, `SettingsView.vue`, tests.
- Steps:
  1. Failing tests for each acceptance case in REQ-605 and REQ-606 (the `g` sequence timeout uses fake timers).
  2. Implement the palette (combobox and listbox roles, focus trap, focus return, 50-item cap, store load failure line).
  3. Implement `useShortcuts` (ignore in fields, selects, editable elements, with a dialog open, with modifiers) and the Settings toggle stored in `localStorage`, tolerating unavailable storage.
  4. Add the "Keyboard shortcuts" command to the palette.
- Tests and expected results: tests green; Cmd/Ctrl+K works with shortcuts off.

### Task 6: Registry-driven tabs

- Requirements: REQ-608.
- Dependencies: none.
- Files: `evaluationTabs.ts`, `EvaluationTabs.vue`, the views that pass `current`, tests.
- Steps:
  1. Failing tests: existing three tabs unchanged; a registered fourth tab renders with `aria-current`; no horizontal overflow at a narrow width.
  2. Move the tabs to the registry; make `current` a registry key; make the bar wrap.
- Tests and expected results: existing tab tests unchanged and green.

### Task 7: E2E specs and full verification

- Requirements: REQ-609, NFR-601, NFR-602.
- Dependencies: Tasks 1 to 6.
- Files: `frontend/e2e/a11y.spec.ts`, `keyboard.spec.ts`.
- Steps: extend the a11y and keyboard specs for the toast, palette, shortcuts and popover. Do not run e2e. Run the commands under Release Verification. Confirm manifests and `backend/` are unchanged.
- Tests and expected results: see Release Verification.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-601, REQ-602 | 1 | Pinned formatter tests; grep check; existing tests green |
| REQ-603 | 2 | Shorthand unit tests including exactness |
| REQ-604 | 3 | Toast component tests with fake timers |
| REQ-607 | 4 | Popover tests; formula review against the service |
| REQ-605, REQ-606 | 5 | Palette and shortcut tests |
| REQ-608 | 6 | Registry tests; existing tab tests unchanged |
| REQ-609, NFR-601, NFR-602 | 7 | Commands below; empty manifest diff; network-call grep |

## Release Verification

- Exact commands, from `frontend/`: `NODE_USE_SYSTEM_CA=1 npm run type-check`, `NODE_USE_SYSTEM_CA=1 npm run lint`, `NODE_USE_SYSTEM_CA=1 npm run test:unit`, `NODE_USE_SYSTEM_CA=1 npm run build`. From the repo root: `pytest tests/`, then `cd backend && pytest tests/`.
- Expected results: all pass with the same Python counts as before (root 856 passed and 1 xfailed; backend 585 passed). Do not run `test:e2e` or Playwright; the owner runs it with servers stopped.
- Data or migration checks: none. `git diff` of `backend/`, `frontend/package.json` and `frontend/package-lock.json` is empty. `~/.rental-platform` is not created.
