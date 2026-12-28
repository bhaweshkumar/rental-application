# Phase 21 CSV Import Dry-Run Specification

## Status

Approved by agent review under the owner's delegation of 2026-12-27 (the owner can overturn it); not yet implemented.

It extends `phase-5-property-csv-import-spec.md` (REQ-501 to REQ-507). A grep of `docs/specs/` for "dry run"
and "preview" found no existing requirement [Assumption: grep only, no deeper audit]. This is a behavior
change to one route and one component, so it needs this spec. It adds no migration and no dependency.
No code starts until this spec and its plan are approved.

## Problem and Goals

Today `POST /api/v1/imports/property-csv` creates evaluations as soon as the investor picks a file. A bad
export (wrong columns, many unreadable cells) is only discovered after good rows were already created and
cleanup means archiving or deleting each one by hand [Evidence: `import_property_csv` in
`backend/app/routers/v1/imports.py` creates rows with no confirmation step; `CrmImport.vue` calls the
endpoint from the file `change` event].

Goals:

- Let the investor preview the whole import: what would be created, skipped and failed, with the
  row-level reason for each, before anything is written.
- Make commit an explicit second action on the same file.
- Keep one validation path so the preview and the real import cannot disagree.

## Scope

### In scope

- A dry-run mode on `POST /api/v1/imports/property-csv`.
- A preview step in the property CSV format of the import panel (`CrmImport.vue`, route
  `/app/deals/import`).
- Per-row error detail: row number, field names, reason (never cell values).

### Out of scope

- CRM JSON import (stays unchanged; its panel flow is not touched).
- Editing rows or fixing the file inside the app, column-mapping UI, downloadable error report.
- Persisting a preview or a staged import between requests.
- Provider calls, new fields, new file formats, any change to the Phase 5 header, value or
  duplicate rules.

## Users and Scenarios

- **Investor with a fresh export:** chooses the file, reads "Would import 38, skip 2, fail 5", sees
  "row 14: invalid fields: monthly_rent", fixes the file in a spreadsheet, chooses it again.
- **Investor with a clean file:** previews, sees zero failures, presses "Import these rows".
- **Keyboard and screen reader user:** hears the preview summary as a status message and reaches the
  commit button by keyboard.

## Assumptions and Decisions

| ID | Decision | Reason |
| --- | --- | --- |
| D1 | Dry run is a query flag on the existing route: `POST /api/v1/imports/property-csv?dry_run=true`. The default (flag absent or false) is the current behavior. | One route and one validation path; no new URL to keep in sync. [Assumption] A query flag is preferred over a new `/property-csv/preview` route; the owner may choose the new route. |
| D2 | A dry run writes nothing: no evaluation, no deal row, and no preserved source file. | "Preview" must be side-effect free; the committing request preserves the file as REQ-501 requires. [Assumption] Not preserving a previewed file is acceptable. |
| D3 | The dry run runs the same parse, row validation and duplicate checks as the real import, with the create step replaced by a no-op that returns no id. | One code path (`import_csv_rows` with an injected `create`); parity is by construction. |
| D4 | The dry-run response keeps the Phase 5 shape plus `"dry_run": true`. Entries in `imported` have `index` and `name` and no `id`. Whole-file rejections (413, 422) are unchanged. | The client report renderer can be reused. [Assumption] Reusing the key `imported` (read as "would import" when `dry_run` is true) is clearer to the client than a new key; the owner may prefer `would_import`. |
| D5 | The UI holds the chosen `File` in memory after a preview. "Import these rows" re-posts that same file without the flag. No server-side staging. | Stateless server, no temp storage, no expiry rules. |
| D6 | The commit re-runs all checks. If data changed since the preview (for example an evaluation with the same address was added), the commit report is authoritative and may differ. The UI says so. | Duplicates are checked against current data; locking would need server state. |
| D7 | Preview is always the first step for the CSV format; there is no "import without preview" toggle. | The point of the feature is a confirm step. [Assumption] No power-user bypass is needed for a single-user app. |
| D8 | Row failures from a dry run list at most the first 200 failed rows in the UI with a "and N more" line; the API returns all (the file cap of 2,000 rows bounds it). | Keeps the page readable; no data loss at the API. [Assumption] 200 is a reasonable display limit. |

## Functional Requirements

### REQ-2201: Dry-run mode on the API

- Behavior: with `dry_run=true` the route returns the Phase 5 report computed by the same service
  (D1, D3) and creates nothing (D2). Auth, size cap (413), encoding, header and row-cap rules (422) are
  identical to the real import.
- Acceptance criteria:
  - A dry run on a file with valid, duplicate and invalid rows returns `imported`, `skipped`, `failed`
    and `ignored_columns` and the counts equal those of a real import of the same file on the same data.
  - After a dry run the evaluations list, the deal count and the imports directory are unchanged.
  - `dry_run=false` and an absent flag behave exactly as Phase 5 (REQ-501 to REQ-507 tests still pass).
  - A value that is not a boolean (for example `dry_run=maybe`) returns 422.

### REQ-2202: Response shape for a preview

- Behavior: the response is wrapped in the standard `ResponseEnvelope` (`success`, `data`, `error`) and
  `data` gains `dry_run: true` (D4). `imported` entries carry `index` and `name` and no `id`. Real imports
  do not gain the key, or carry `dry_run: false` [Assumption: either is acceptable to clients; pick one in
  the plan].
- Acceptance criteria:
  - A preview entry has no `id` field.
  - Row numbers follow Phase 5 (data row number from 1, blank lines still counted).
  - The report contains field names and row numbers only, never cell values (REQ-507 still holds).

### REQ-2203: Row-level error detail

- Behavior: every failed row reports its `index` and an `error` that names the invalid fields (for
  example `invalid fields: monthly_rent, year_built`) or the rule that failed (`address is required`,
  `address is too long`). Skipped rows report the reason and, for a match on existing data, `existing_id`.
- Acceptance criteria:
  - A row with two unreadable cells lists both field names, sorted, in one failure.
  - A row failing validation by the domain model (out-of-limit value) names the field path.
  - An unexpected exception yields the generic `row could not be imported` and never the exception text.

### REQ-2204: Preview step in the import panel

- Behavior: in the "Property list (CSV)" format, choosing a file posts a dry run. The panel shows the
  preview summary ("Would import N, skip N, fail N"), the per-row lists (D8), and two buttons:
  "Import these rows" (enabled when `imported` is not empty) and "Choose a different file". The commit
  posts the held file without the flag (D5) and shows the normal report; `imported` is emitted only after a
  commit succeeds. The CRM JSON format is unchanged.
- Acceptance criteria:
  - Choosing a CSV file creates nothing and shows a preview labeled as such ("Preview, nothing imported
    yet").
  - "Import these rows" is disabled when no row would be imported.
  - After commit the report reads as in Phase 5 and the Deals list reloads.
  - Choosing a different file or switching format clears the preview and the held file.
  - The preview summary is announced with `role="status"`; errors use `role="alert"`.
  - Help text states that nothing is imported until "Import these rows" is pressed and that the commit
    re-checks the file (D6).
  - Controls use existing tokens and meet the 24px target minimum (`--target-min`, Phase 13).

### REQ-2205: API client

- Behavior: `importPropertyCsv(file, { dryRun })` in `frontend/src/api/client.ts` sends the flag as a query
  parameter and returns the typed report with an optional `dry_run` field.
- Acceptance criteria: a Vitest test asserts the URL for both modes; existing callers compile unchanged.

## Non-Functional Requirements

### NFR-2201: No side effects and bounded cost

- Behavior: a dry run holds no write transaction and does no more work than a real import of the same file.
- Acceptance criteria: a test counts creates (zero) on a dry run; the 2,000-row maximum file previews
  within the same budget as the real import test [Assumption: no new benchmark, compare against the
  existing row-cap test].

### NFR-2202: Parity and privacy

- Behavior: preview and commit share the code path (D3); neither logs nor returns cell values.
- Acceptance criteria: a parametrized test runs the same fixtures through both modes and compares
  counts, indexes and messages; a log-capture test finds no cell value.

## Errors, Data, and State

| Condition | Result |
| --- | --- |
| File over 5 MB | 413, as Phase 5 |
| Bad encoding, no address column, duplicate field columns, over 2,000 rows | 422 with the Phase 5 message |
| `dry_run` not a boolean | 422 |
| One bad row | listed in `failed`; other rows still evaluated |
| Preview succeeds, commit later differs (D6) | commit report is authoritative |

Data: no new table, field or migration; Alembic head is unchanged. UI state (held file, preview report)
lives only in the component and is lost on reload.

## Financial Constraints

- Formulas: none. The feature validates and counts; it computes no money (ADR-6).
- Units and periods: unchanged from Phase 5 (annual taxes and insurance, monthly rent and HOA).
- Defaults and benchmarks: none changed. A blank cell stays unknown and is never previewed as 0.
- Estimate and disclaimer requirements: imported figures remain the investor's own file data, not
  verified estimates; the preview does not imply the rows are good deals.

## Testing and Validation

- Backend service: dry-run create is never called; counts match a real run (parametrized fixtures).
- Backend route: dry run leaves the evaluations list and the imports directory unchanged; flag parsing
  (`true`, `false`, absent, invalid); real import and CRM import unchanged; another owner's data is not
  used for duplicates.
- Frontend Vitest: preview render, disabled commit, commit posts without the flag, reset on file or format
  change, client URL for both modes, display cap of 200 failed rows.
- Commands: `cd backend && pytest tests/`; `cd frontend && npm run type-check`, `lint`, `test:unit`. No
  Playwright run is part of this spec; an e2e preview-then-commit test is added in the plan and run by the
  owner.

## Risks and Open Questions

- [Assumption] A second upload of the same file (preview, then commit) is acceptable at 5 MB; a very slow
  disk would double the wait.
- Risk: preview and commit disagree after a concurrent change (D6). Mitigation: the UI states that the
  commit re-checks, and the commit report is shown in full.
- Risk: a future change adds a side effect to the create step and breaks preview. Mitigation: NFR-2202
  parity test and the zero-creates assertion.
- Open: query flag or a separate preview route (D1); `imported` or `would_import` key (D4); whether a
  previewed source file should be preserved (D2). Defaults above stand until the owner decides.
- Open: the CRM JSON import has the same problem; a later phase could reuse this design.

**Confidence:** High on the approach and parity design; Medium on UI details (display cap, button copy).
