# Phase 12 PrimeVue Tables Specification

## Status

Approved by the owner on 2026-12-27; implemented, pending acceptance (e2e not run). It follows the owner's scoping answers of
2026-12-27 recorded in `docs/plans/2026-12-25-platform-roadmap.md` (Task 4 block). It builds
on the UI polish spec (`phase-10-ui-polish-spec.md`). No code starts until the owner
approves this spec and its plan.

## Problem and Goals

PrimeVue 4.5.5 is MIT-licensed, and its core components are free [Evidence: the installed
`package.json` reads `"license": "MIT"`]. The app imports only `Button`, `Message`,
`InputText` and `Menu`. Its lists and tables are hand-written: Deals, History and Activity
are `<ul class="dense-list">`, and Compare is a hand-written `<table>`. No earlier decision
ruled `DataTable` out.

Goals:

- Replace the four hand-written lists and tables with PrimeVue `DataTable`, with column
  sorting and text and status filters, client-side only.
- Keep one theme: PrimeVue styled mode, with the Phase 10 tokens mapped into the Aura preset.
- Keep every route, API call, label, test id and visible behavior the screens have today,
  except where a requirement below says otherwise.

## Scope

### In scope

- Deals (one table per pipeline section), Compare results, History and Activity.
- `DataTable` styling through the preset in `frontend/src/theme.ts`.
- Rewriting the unit tests that pin hand-written markup so they assert behavior.
- Updating e2e selectors that pin the old markup, and a bundle-size measurement.

### Out of scope

- Native `<select>`, checkbox, radio and textarea controls, and the three hand-built dialogs
  (CommandPalette, ChangeStrategy, ShortcutHelp). They stay as they are.
- Pagination, server-side sorting or filtering, column reordering and resizing, row
  selection, virtual scrolling, export, and saved views.
- The Compare selection form, the small static tables in Analysis steps and the STR
  12-month table.
- Unstyled mode, a second theme, dark mode, and any new dependency or route.

## Users and Scenarios

- **Investor with many deals:** sorts a pipeline section by name or strategy and searches
  by name or address.
- **Investor comparing deals:** reads the server's ranking first, then sorts by another
  metric to scan.
- **Investor reviewing one deal:** sorts History or Activity by date or type and filters the
  loaded rows.
- **Keyboard and screen reader user:** reaches every sort control and row action by keyboard
  and hears the sort state.

## Assumptions and Decisions

Owner decisions (2026-12-27): tables and lists only; client-side sort and text and status
filters, no pagination; styled mode with tokens mapped into Aura; tests rewritten to assert
behavior.

My calls in this spec (the owner can overturn any of them):

| ID | Call | Reason |
| --- | --- | --- |
| D1 | Components are imported where used (`primevue/datatable`, `primevue/column`), as `Button` is today. No global registration. | Keeps the bundle tree-shaken and matches the current pattern. |
| D2 | Deals keeps its four status sections. Each section is one `DataTable`. The section heading, count and empty messages stay. | The pipeline sections are the product structure; one table would drop them. |
| D3 | The Deals status filter is the existing section split plus a Strategy filter. A text search matches name and address. The existing "New leads" filter stays and combines with both. | A status filter inside a table already split by status would be redundant. |
| D4 | Compare opens ordered by the server's rank. Sorting a column changes only the display order; the Rank column keeps the server's values. Unknown metric values sort last in both directions. | The server owns ranking (ADR-6); the UI never recomputes it. |
| D5 | History and Activity sort and filter only the rows already loaded. "Load more" stays and appends rows. A note under the table says "Sorting and filtering apply to loaded rows" while more rows exist. | Pagination is out of scope; the note prevents a misleading view of partial data. |
| D6 | The Status select, Resume link, Duplicate and Archive buttons stay in an Actions column as the same elements with the same test ids and labels. | Behavior and e2e hooks stay unchanged. |
| D7 | Bundle size is measured before and after (gzip, `npm run build` output) and reported. No numeric budget is set; the owner decides if the cost is acceptable. | The cost is unknown [Assumption: modest]; inventing a threshold would be a guess. |
| D8 | Date columns sort by the ISO timestamp, not the formatted text. | Text sort of formatted dates is wrong. |

## Functional Requirements

### REQ-1301: DataTable base and theme

- Behavior: `DataTable` and `Column` come from `primevue` and are imported per component.
  `theme.ts` maps the Phase 10 tokens (spacing, type scale, radius, status colors, row
  height, focus ring) into the preset's `datatable` tokens. No hard-coded color or pixel
  value is added outside the preset and `tokens.css`.
- Acceptance criteria:
  - A table renders with the row height token, the 4px radius, the type scale and the
    double focus ring.
  - The token-use test passes with no new entry in `tokenUse.baseline.json`.
  - `package.json` and `package-lock.json` are unchanged.

### REQ-1302: Deals pipeline tables

- Behavior: each pipeline section renders a `DataTable` with columns Evaluation (name, Lead
  tag, New marker, address), Strategy (the chip), State (Complete or Incomplete, and Archived
  on the archived view), Status (the native select, or text on the archived view) and
  Actions (Resume or View history, Duplicate, Archive or Unarchive). Evaluation and Strategy
  are sortable. A search box filters name and address, and a Strategy filter limits the
  rows; both apply across all sections and show the filtered count in each heading. The
  section heading with its count, and the empty messages, keep today's wording.
- Acceptance criteria:
  - Every existing test id (`section-*`, `strategy-label`, `lead-tag`, `new-marker`,
    `status-*`, `archive-*`, `unarchive-*`, `new-filter`) resolves to the same element
    content.
  - Sorting by Evaluation reorders rows within a section only.
  - A search matches name and address, case-insensitively, and an empty result shows the
    section's empty message.
  - Changing a status moves the row to the other section exactly as today, with undo.
  - The `?leads=new` deep link still applies and combines with search and Strategy.

### REQ-1303: Compare results table

- Behavior: the results use a `DataTable` with the caption text, the Rank column, the
  Evaluation row header and one column per metric. The chosen metric column keeps its
  emphasis and the "(ranked by)" cue for screen readers. Metric columns are sortable (D4).
  Excluded evaluations and the direction line are unchanged.
- Acceptance criteria:
  - The initial order equals the server's row order.
  - Sorting a metric column ascending and descending puts `Unknown` rows last both ways.
  - Rank values never change when the order changes.
  - At 320px the table scrolls inside its own container and the page never scrolls sideways.

### REQ-1304: History table

- Behavior: a `DataTable` with columns Record (the link), Created, Assessment and Outdated.
  Created sorts by timestamp (D8); Assessment sorts alphabetically. A text filter matches
  the record label. The loading, error, empty and "Load more" behavior and wording stay.
  The D5 note shows while "Load more" is available.
- Acceptance criteria:
  - Default order is newest first, as today.
  - "Load more" appends rows and keeps the current sort and filter applied.
  - The Outdated cell keeps its warning wording and tone.

### REQ-1305: Activity table

- Behavior: a `DataTable` with columns Event (including the status-change text), When and
  Open (the link, when present). When sorts by timestamp (D8). A text filter matches the
  event text. Loading, error, empty and "Load more" behavior and wording stay, with the D5
  note.
- Acceptance criteria: the default order is newest first; the status-change text still names
  both statuses; the Open link keeps its target.

### REQ-1306: Accessibility and states

- Behavior: every sortable header is a keyboard-operable control that exposes its state
  through `aria-sort`; every table has an accessible name (caption or label); search boxes
  and filters have visible labels; focus order follows reading order; reduced motion is
  honored; status is never conveyed by color alone.
- Acceptance criteria: the accessibility e2e spec covers each of the four screens at 320px
  and 1280px with no serious or critical axe violations (the owner runs e2e); unit tests
  assert `aria-sort` changes and keyboard activation.

### REQ-1307: Tests assert behavior

- Behavior: unit tests that pinned tags, classes or list structure assert visible text,
  roles, sort order and test ids instead. New tests cover sorting, filtering and the D5 note.
- Acceptance criteria: no unit test selects on `ul`, `li` or `.dense-list` for these four
  screens; the suite passes with the counts reported.

## Non-Functional Requirements

### NFR-1301: No new dependency, route or API change

- Behavior: only the installed `primevue` package is used. No route, API field or stored
  data changes.
- Acceptance criteria: `package.json`, `package-lock.json` and backend files are unchanged.

### NFR-1302: Bundle and performance

- Behavior: the gzip size of the built JavaScript is recorded before and after (D7). Tables
  stay responsive with 200 rows on Deals and 100 on History.
- Acceptance criteria: the plan's final task reports both sizes. A unit test renders 200 Deals
  rows and still sorts and filters correctly.

### NFR-1303: Non-regression

- Behavior: no behavior outside the four screens changes. Calculations and results are
  untouched.
- Acceptance criteria: backend and root suites pass unchanged; the frontend suite passes with
  only the test rewrites named in REQ-1307.

## Errors, Data, and State

- Sort, filter and search state live in the component and reset on navigation. They are not
  stored and are not in the URL, except the existing `?leads=new`.
- A failed load keeps today's error state and "Try again" button.

## Testing and Validation

- Frontend (from `frontend/`): `type-check`, `lint`, `test:unit`, `build`.
- E2E: update the selectors in the specs that touched Deals, Compare, History and Activity,
  and add sort and filter cases. The agent cannot run e2e; the owner runs it with servers
  stopped.
- Root and backend `pytest` pass unchanged.

## Risks and Open Questions

- `DataTable` has not been used in this repo. [Assumption] It renders in jsdom unit tests
  without special setup; the first task proves this before the rest is built.
- [Assumption] The Aura `datatable` tokens can express the Phase 10 look. If a gap remains,
  the plan records it and uses the smallest scoped CSS.
- Client-side sort on partly loaded History and Activity can mislead; D5 mitigates it with a
  note, and the owner can ask for server-side sorting later.
- Bundle cost is unmeasured today (D7).
- Rewriting the tests is the largest effort and the main regression risk.

**Confidence:** Medium. The scope and screens are clear from the code. The `DataTable`
theming fit and its jsdom behavior are untested.
