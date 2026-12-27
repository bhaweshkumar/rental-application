# Phase 12 PrimeVue Tables Implementation Plan

## Goal

Replace the hand-written lists and tables on Deals, Compare, History and Activity with
PrimeVue `DataTable`, with client-side sorting and filters, styled through the Aura preset
and the Phase 10 tokens. No behavior, route or API change.

## Source Specification

- `docs/specs/phase-12-primevue-tables-spec.md` (REQ-1301 to REQ-1307, NFR-1301 to
  NFR-1303, D1 to D8). Status: approved by the owner on 2026-12-27.

## Global Constraints

- US English. No new dependency, route or API change (NFR-1301); `primevue` is already
  installed. Import `DataTable` and `Column` per component (D1).
- No new hard-coded color or pixel value outside `theme.ts` and `tokens.css`; no new entry in
  `tokenUse.baseline.json`. Never open or reference the Fiduciary Manager folder.
- Keep every existing label, empty message, test id and link target (REQ-1302 to REQ-1305).
- The agent never runs e2e or touches `~/.rental-platform` or the owner's servers.
- Stage commits by explicit path only. Backend and root suites stay unchanged.

## Tasks

### Task 1: DataTable base, theme and bundle baseline (REQ-1301, NFR-1302)

- Record the gzip size of the built JavaScript from `npm run build` before any change, in the
  task report.
- In `frontend/src/theme.ts`, map the Phase 10 tokens into the preset's `datatable` tokens
  (row height, padding, type scale, radius, header and hover surfaces, focus ring).
- Add a small shared helper only if two screens need it (for example an "unknown last"
  comparator and a text-match function) in `frontend/src/tableUtils.ts` with unit tests.
- Proof test (`frontend/src/components/__tests__/DataTableBase.spec.ts`): a `DataTable`
  mounts in jsdom with the repo's PrimeVue setup, sorts on header click, exposes `aria-sort`,
  and sorts by keyboard. If it does not mount, stop and report before Task 2.

### Task 2: Deals tables (REQ-1302, NFR-1302)

- `DealsView.vue`: one `DataTable` per pipeline section with columns Evaluation, Strategy,
  State, Status and Actions; search box and Strategy filter across sections; the filtered
  count in each heading; existing headings, empty messages, `?leads=new` filter, undo and
  test ids preserved.
- Rewrite `DealsPipeline.spec.ts`, `DealsArchive.spec.ts`, `DealsUndo.spec.ts` and the Deals
  parts of `home.spec.ts` and `LeadNotifications.spec.ts` to assert behavior.
- Tests: sort within a section, search by name and address, Strategy filter, combination with
  `?leads=new`, status change moves the row, archived view, 200-row sort and filter.

### Task 3: Compare table (REQ-1303)

- `CompareView.vue`: `DataTable` for the results with caption, Rank, Evaluation and metric
  columns; initial order is the server's; metric columns sort with `Unknown` last both ways;
  Rank values unchanged; "(ranked by)" cue and emphasis kept; the table scrolls inside its
  own container.
- Rewrite `CompareView.spec.ts` and the Compare parts of `FlipPipelineCompare.spec.ts`.
- Tests: initial order equals server order, ascending and descending with Unknown last,
  Rank stays, excluded list and direction line unchanged.

### Task 4: History and Activity tables (REQ-1304, REQ-1305)

- `HistoryView.vue` and `ActivityView.vue`: `DataTable` with the spec columns, timestamp sort
  on the ISO value (D8), text filter, "Load more" appending with sort and filter kept, and
  the loaded-rows note while more rows exist. Loading, error and empty states unchanged.
- Rewrite `HistoryActivity.spec.ts` (and any other test that selects `li` here).
- Tests: default newest first, sort by date and assessment, filter, Load more keeps the sort,
  the note shows only while more rows exist, status-change text names both statuses.

### Task 5: Accessibility and e2e selectors (REQ-1306)

- Update the e2e specs that selected the old markup for Deals, Compare, History and Activity,
  and add sort and filter cases. Add the four screens to `frontend/e2e/a11y.spec.ts` at 320px
  and 1280px. Write them; do not run them.
- Unit tests assert `aria-sort` changes, keyboard activation and labeled search boxes on each
  screen.

### Task 6: Bundle report and docs (NFR-1302, NFR-1303)

- Record the gzip size after the change and compute the difference; put both figures in the
  task report and in `frontend/README.md`.
- Mark the spec "implemented, pending acceptance (e2e not run)" and update the index rows in
  `docs/specs/README.md` and `docs/plans/README.md`. Update `README.md` if it lists screens.

## Review Focus

- A Deals row must stay in the right section after a status change, with the undo toast and
  without a stale sort or filter hiding it.
- Compare Rank must never change with the display order, and `Unknown` must sort last in both
  directions.
- "Load more" on History and Activity must append without resetting the sort or filter.
- Sorted dates must follow the timestamp, not the formatted text, across month and year
  boundaries.
- At 320px no table may make the page scroll sideways, and every sort control must be
  reachable and operable by keyboard.

## Verification

From `frontend/`: `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`, `build`.
From the repo root and `backend/`: `pytest tests/` unchanged.
`git diff main --stat -- frontend/package.json frontend/package-lock.json` is empty.
