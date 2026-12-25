# Phase 5 Property CSV Import Specification

## Status

Approved by the owner on 2026-12-24 after scoping answers (see Decisions); the
spec is written for the first Phase 5 subproject, 5c. Subprojects 5a (provider
settings), 5b (enrichment and external ARV), 5d (webhook lead intake) and 5e
(notifications) each get their own specification.

## Problem and Goals

Investors export property lists (for example from PropStream, Feature 9 Tier 2)
as CSV. Today only the CRM JSON import exists. This subproject lets an investor
bring property facts and operating figures in from a CSV file as incomplete
evaluations, with a clear report, and without any network call or invented
value.

## Scope

### In scope

- `POST /api/v1/imports/property-csv` and a format choice in the existing import
  panel on My Properties.
- Fixed documented headers plus aliases, per-row validation, duplicate
  skipping, preserved source file, an imported, skipped and failed report.

### Out of scope

- Provider API calls, credentials, ARV, rehab or financing columns, updating
  existing evaluations, column-mapping UI, other file formats, export.

## Decisions (owner, 2026-12-24)

| ID | Decision | Alternatives rejected |
| --- | --- | --- |
| D-1 | Fixed documented headers plus aliases. Matching ignores case, spaces, underscores and punctuation. | User column-mapping UI |
| D-2 | A row whose address matches an existing evaluation (archived included) or an earlier row in the file is skipped and reported; nothing existing changes. Same rule as the CRM import. | Filling empty fields |
| D-3 | One import panel on My Properties with a format choice: "CRM deals (JSON)" or "Property list (CSV)". | Second panel |
| D-4 | A row may set only facts and operating figures: address, state, asset type, sq ft, year built, asking price, monthly rent, annual taxes, annual insurance, monthly HOA. No ARV, rehab or financing values. | ARV and rehab columns |

Rulings I made, open to correction: comma delimiter only; UTF-8 with an
optional byte-order mark; at most 2,000 data rows; state accepts a full name or a
two-letter code; asset type matches the allowed list case-insensitively.

## Requirements

- REQ-501 (upload): the route accepts multipart field `file`, at most 5 MB
  (413 above), UTF-8 (a leading byte-order mark is allowed; otherwise invalid
  bytes return 422), comma-separated, with a header row. More than 2,000 data
  rows returns 422 and imports nothing. The raw bytes are preserved unchanged
  under a generated name in the existing imports directory before parsing, with
  a `.csv` extension.
- REQ-502 (headers): the canonical headers and their aliases are
  `address` (property address, street address), `state`, `asset_type` (property
  type, type), `sq_ft` (sqft, square feet, living area), `year_built` (year),
  `purchase_price` (price, asking price, list price), `monthly_rent` (rent,
  estimated rent), `annual_property_taxes` (taxes, property taxes),
  `annual_insurance` (insurance), `monthly_hoa` (hoa). A file with no address
  column returns 422 listing the headers it found. Two columns that resolve to
  the same field return 422. Unrecognized columns are ignored and listed in the
  report as `ignored_columns`; their values are never read.
- REQ-503 (values): money and number cells may carry `$`, thousands commas and
  surrounding spaces. A blank cell means unknown; it is never stored as 0. A
  cell that cannot be read, a negative number, or a value outside the field
  limits fails that row, and the report names the field, never the value. An
  unknown state or asset type fails the row. An address is required, at most 300
  characters. Cells are stored as text or numbers only; nothing is evaluated.
- REQ-504 (create): each valid, non-duplicate row creates one evaluation named
  after its address, status Analysis, current step first, using the same
  creation path as the CRM import. Unknown stays unknown: the import never
  applies the scoped-zero rule of Phase 2 A2 REQ-011 (no itemized expense is
  filled with 0 and `rent_ready_repairs` stays unset).
- REQ-505 (report): the response has `imported`, `skipped`, `failed` (same
  shapes as the CRM import, index being the data row number starting at 1) and
  `ignored_columns`. One bad row never stops the others. Nothing is partially
  created for a failed row.
- REQ-506 (UI): the panel gets a labeled format choice; choosing a format
  changes the accepted file types, the help text and the endpoint. The
  documented headers are listed in the help text. Errors and the report keep the
  current accessible behavior. The list reloads after an import.
- REQ-507 (non-regression and privacy): the CRM JSON import behaves exactly as
  before. No network call occurs. Reports and logs contain field names, never
  cell values.

## Financial and data constraints

- Imported figures are the investor's own file data, shown as entered; they are
  not verified estimates.
- Imported evaluations are incomplete until the investor finishes the property,
  income and expense steps; completeness, verdict and the decision gate are
  unchanged.
- No migration; Alembic head stays `0001_initial_schema`; no new dependency.

## Testing and validation

Service tests for header aliasing, value parsing and each rejection; route tests
for size, encoding, row cap, missing address column, duplicate headers,
duplicates (existing, archived, in-file), preserved file, unknown stays unknown
(no zero-fill), another owner's evaluations ignored for duplicates, CRM import
unchanged; Vitest for the format choice and report.

## Risks and open questions

- [Assumption] Real PropStream headers differ from the aliases; the alias list
  is a first guess and can grow without a spec change to the rules.
- A spreadsheet application can export amounts in other locales (for example a
  decimal comma); those cells fail the row rather than being guessed.

**Confidence:** High on rules; Medium on alias coverage.
