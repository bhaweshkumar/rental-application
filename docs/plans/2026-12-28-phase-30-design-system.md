# Phase 30 Design System and Screen Restyle Implementation Plan

> **For agentic workers:** use `superpowers:subagent-driven-development` or `superpowers:executing-plans`. Steps use checkboxes.

## Goal

Restyle PrimeVue into an enterprise-light design system and bring every routed screen to one layout anatomy, in four mergeable slices (30a to 30d). Frontend only.

## Source Specification

- `docs/specs/phase-30-design-system-spec.md` (REQ-3001 to REQ-3006, NFR-3001 to NFR-3004), approved 2026-12-28.

## Global Constraints

- No route, API, store, `format.ts` or calculation change (NFR-3002). No new dependency (D7).
- Keep `data-testid`, roles and labels; update an e2e selector only where the PrimeVue DOM forces it, and list it in the slice PR (D8).
- `PageHeader` keeps `data-testid="page-title"` and is not a heading; each view owns its one `h1`.
- `EvaluationTabs` stays a router-link `nav` (routes, not panels); PrimeVue `Tabs` does not fit route navigation.
- Currency fields stay `InputText` with shorthand parsing (Phase 6 REQ-603).
- Each slice runs on its own branch `agents/p30<a-d>-<slug>`, merges alone, and passes every gate below.

## Review Focus

- Larger controls overflow at 768px and 320px: a unit or e2e check at those widths per slice.
- `Select` and `Checkbox` change keyboard and `aria` behavior: axe plus `keyboard.spec.ts` per slice.
- `Dialog` must keep focus return and Escape: existing `ModalDialog` tests must pass unchanged.
- `Toast` must keep the undo action reachable for the Phase 6 duration.
- Bundle growth over 15% gzip needs owner sign-off (NFR-3003).

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `frontend/src/assets/tokens.css` | Tokens per D2, D4, D5 | Modify |
| `frontend/src/theme.ts` | Preset: control height, button, card, dialog, toast, tag, select, checkbox, table | Modify |
| `frontend/src/main.ts` | Register `ToastService` and `Tooltip` | Modify |
| `frontend/src/components/ui/PageSection.vue` | Card-based section | Modify |
| `frontend/src/components/PageHeader.vue` | Add `description` prop, keep slots | Modify |
| `frontend/src/components/ui/EmptyState.vue`, `DataToolbar.vue` | New shared parts | Create |
| `frontend/src/components/FieldInput.vue`, `ui/FieldRow.vue` | PrimeVue controls, label above, hint and error | Modify |
| `frontend/src/components/ModalDialog.vue` | On PrimeVue `Dialog`, same props and events | Modify |
| `frontend/src/components/UndoToast.vue`, `composables/useUndoToast.ts` | On PrimeVue `Toast`, same API | Modify |
| `frontend/src/components/AppShell.vue`, `TopBar.vue`, `EvaluationTabs.vue`, `StepNav.vue` | Shell restyle | Modify |
| Views and step components listed per slice | Restyle to REQ-3005 | Modify |
| Unit tests beside each file; `frontend/e2e/*` selectors | Update per D8 | Modify |

## Ordered Tasks

### Task 1 (30a): Tokens and preset

- Requirements: REQ-3001, NFR-3001, NFR-3004.
- Dependencies: none.
- Files: `tokens.css`, `theme.ts`, `assets/__tests__/`.
- Steps:
  1. [ ] Write a failing test that reads `tokens.css` and pins: `--radius: 6px`, `--control-height: 40px`, `--text-md: 1rem`, `--target-min: 24px`, `--space-7: 40px`, `--space-8: 48px`, `--card-padding: 24px`, `--radius-card: 8px`.
  2. [ ] Run it; expect FAIL.
  3. [ ] Edit `tokens.css`: add the new tokens, change the values above, add `--shadow-card-hover`. Keep every existing token name.
  4. [ ] In `theme.ts` set `formField` paddings to give 40px height, button and select sizes to `--control-height`, card radius `--radius-card`, dialog and toast to the overlay shadow, tag and select to token colors.
  5. [ ] Run the token test and `npm run test:unit`; expect PASS.
  6. [ ] Commit `feat(ui): Phase 30 tokens and preset`.
- Tests and expected results: token test green; no existing unit test fails.

### Task 2 (30a): Shared layout parts

- Requirements: REQ-3005.
- Dependencies: Task 1.
- Files: `PageHeader.vue`, `ui/PageSection.vue`, `ui/EmptyState.vue`, `ui/DataToolbar.vue`, their tests, `main.ts`.
- Steps:
  1. [ ] Failing tests: `PageHeader` renders `description` prop under the title and keeps `data-testid="page-title"`; `EmptyState` renders `title`, optional `description` and an `action` slot; `DataToolbar` renders `search` and `filters` slots and an `actions` slot.
  2. [ ] Implement `EmptyState` (props `title: string`, `description?: string`), `DataToolbar` (slots only), `PageHeader` (new prop `description?: string`), `PageSection` on PrimeVue `Card` (props unchanged).
  3. [ ] Register `ToastService` and the `Tooltip` directive in `main.ts`.
  4. [ ] Run unit tests; expect PASS. Commit.

### Task 3 (30a): Controls

- Requirements: REQ-3002.
- Dependencies: Task 1.
- Files: `FieldInput.vue`, `ui/FieldRow.vue`, tests.
- Steps:
  1. [ ] Failing tests: select-type field renders PrimeVue `Select` with its label, `aria-describedby` for hint and error; boolean field renders `Checkbox`; text-area field renders `Textarea`; currency blur still turns `250k` into `250000` (existing test stays).
  2. [ ] Swap native controls for `Select`, `Checkbox`, `Textarea`, `InputText`; keep emitted values and `aria` wiring.
  3. [ ] Run `FieldInput` and `FieldRow` tests; expect PASS. Commit.

### Task 4 (30a): Overlays

- Requirements: REQ-3003.
- Dependencies: Task 1, Task 2.
- Files: `ModalDialog.vue`, `UndoToast.vue`, `useUndoToast.ts`, tests.
- Steps:
  1. [ ] Run the existing `ModalDialog` and `UndoToast` tests as the contract; they must pass unchanged after the swap.
  2. [ ] Rebuild `ModalDialog` on `Dialog` (`modal`, `closeOnEscape`, header from `title`); keep props `open`, `title` and event `close`.
  3. [ ] Rebuild `UndoToast` on `Toast`; keep the `useUndoToast` public API and the Phase 6 timeout.
  4. [ ] Run unit tests; expect PASS. Commit.

### Task 5 (30a): Shell and tabs

- Requirements: REQ-3004, REQ-3006 (Home, ModulePlaceholder, NotFound).
- Dependencies: Tasks 1 to 4.
- Files: `AppShell.vue`, `TopBar.vue`, `EvaluationTabs.vue`, `StepNav.vue`, `HomeView.vue`, `ModulePlaceholderView.vue`, `NotFoundView.vue`, `e2e/shell.spec.ts`, `phase13-narrow.spec.ts`.
- Steps:
  1. [ ] Restyle sidebar, top bar, breadcrumb (PrimeVue `Breadcrumb` if the crumb tests allow, else styled), tabs and step nav with distinct active, hover, focus and disabled states; keep `aria-current`.
  2. [ ] Put Home, ModulePlaceholder and NotFound on the REQ-3005 anatomy with `EmptyState` where applicable.
  3. [ ] Update shell and narrow e2e selectors only where needed (D8).
  4. [ ] Run `npm run test:unit` and `npx playwright test shell phase13-narrow a11y keyboard`; expect PASS.
  5. [ ] Browser-visit Home, a placeholder module, Not found at 1280px and 768px; record before and after in the slice PR. Commit.

### Task 6 (30a): Slice gate and merge

- Steps:
  1. [ ] From `frontend/`: `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`, `build`, `test:e2e`. Report exact results.
  2. [ ] State bundle gzip growth against `main`; stop for owner sign-off if over 15%.
  3. [ ] Owner reviews the slice in the browser; merge only on approval, then update the spec README line.

### Task 7 (30b): Deals and Evaluate screens

- Requirements: REQ-3002, REQ-3005, REQ-3006.
- Dependencies: Task 6 merged.
- Files (views): `DealsView`, `EvaluateNewView`, `QuickView`, `ImportView`, `DealSettingsView`, `EvaluationStepView`; components `ChangeStrategy`, `CrmImport`, `StrategyPicker`, `CriteriaPanel`, `TasksPanel`, `TaskItem`, and `components/steps/*` (native controls remain in `FinancingStep`, `DecisionStep`, `DepreciationSection`, `ValueAddStep`, `UnitMixStep`, `ExpensesStep`).
- Steps, repeated per screen:
  1. [ ] Visit the screen in the browser at 1280px and 768px; note defects.
  2. [ ] Add a failing unit test for its empty, loading and error state and for one `h1`.
  3. [ ] Swap native controls for PrimeVue; apply anatomy (header, toolbar, card sections); add `EmptyState`, `Skeleton`, retry `Message`.
  4. [ ] Run the screen's unit and e2e specs; expect PASS. Commit.
  5. [ ] Slice gate as Task 6.

### Task 8 (30c): Reports and analysis screens

- Files (views): `CompareView`, `SensitivityView`, `CompsView`, `ScenariosView`, `ActualsView`, `HistoryView`, `SnapshotView`, `ActivityView`, `ReportsView`, `ReportView`, `AttachmentsView`, `InspectionView`.
- Steps: same per-screen loop as Task 7. `ReportView` keeps its print layout (Phase 14) and disclaimers; run `phase14-report.spec.ts`. Slice gate as Task 6.

### Task 9 (30d): Settings and remaining screens

- Files (views): `SettingsView`, `InboxView`, `MarketView`, `ModulePlaceholderView` recheck; any view missed by the REQ-3006 checklist.
- Steps: same loop as Task 7. Then a full-app pass: grep for native controls and hard-coded colors (REQ-3001, REQ-3002 acceptance), final full e2e, update spec and plan status lines.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-3001 | 1, 9 | Token test; grep shows no literal colors, font sizes or radii outside `tokens.css` and `theme.ts` |
| REQ-3002 | 3, 7 to 9 | `FieldInput` tests; grep shows no native select, checkbox or textarea |
| REQ-3003 | 4 | Unchanged `ModalDialog` and `UndoToast` tests pass |
| REQ-3004 | 5 | Shell, narrow and keyboard e2e pass |
| REQ-3005 | 2, 5, 7 to 9 | Per-screen state tests: one `h1`, empty, loading, error |
| REQ-3006 | 5, 7 to 9 | Screen checklist below, each ticked in the slice PR |
| NFR-3001 | 6 to 9 | axe 0 violations in `a11y.spec.ts`, `decision-a11y.spec.ts` |
| NFR-3002 | all | Unit and e2e green; no logic edits |
| NFR-3003 | 6 to 9 | Gzip growth stated per slice |
| NFR-3004 | 1 | Reduced-motion CSS still disables new transitions |

Screen checklist (visited / gates green): Home, ModulePlaceholder, NotFound (30a); Deals, EvaluateNew, Quick, Import, DealSettings, EvaluationStep and its steps (30b); Compare, Sensitivity, Comps, Scenarios, Actuals, History, Snapshot, Activity, Reports, Report, Attachments, Inspection (30c); Settings, Inbox, Market (30d).

## Release Verification

- Exact commands, per slice, from `frontend/`: `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`, `build`, `test:e2e`; from repo root `pytest tests/`.
- Expected results: all green; axe 0 violations; Phase 13 narrow spec green.
- Data or migration checks: none; no backend or schema change.
