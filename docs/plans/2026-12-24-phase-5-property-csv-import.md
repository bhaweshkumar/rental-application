# Phase 5 Property CSV Import Implementation Plan

**Goal:** Import property facts and operating figures from a CSV file as
incomplete evaluations.

**Spec:** `docs/specs/phase-5-property-csv-import-spec.md` (REQ-501 to REQ-507).

## Global constraints

- No migration, no calculation change, no `ENGINE_VERSION` change, no new
  dependency (use the standard library `csv`).
- The CRM JSON import must behave exactly as before.
- Never touch `backend/rental_platform.db`; never run Playwright or stop servers
  on :8000 and :5173.

## Tasks

1. **Backend (REQ-501 to REQ-505, REQ-507).** Add
   `parse_property_csv(raw: bytes) -> ParsedCsv` and `import_csv_rows(...)` in a
   new `backend/app/services/property_csv_import_service.py`: header
   normalization and aliases, value parsing, row validation through
   `EvaluationInputs`, reuse of `normalize_address`, `preserve_source` (add an
   optional `prefix` and `extension` parameter, default unchanged) and the CRM
   import's duplicate and create flow. `evaluation_service.apply_inputs` zero-fills
   unset itemized expenses and `rent_ready_repairs` (REQ-011); add a keyword
   `scoped_zero: bool = True` and pass `False` from the CSV import only. Add the
   route `POST /imports/property-csv` in `backend/app/routers/v1/imports.py`.
   Tests in `backend/tests/test_property_csv_import.py` per the spec's Testing
   section, including blank stays unknown, a `$1,250.50` cell, a BOM file, a
   file with only some expense columns not zero-filling the rest, a
   formula-looking address stored as text, row cap, and CRM import tests
   passing unchanged.
2. **Vue (REQ-506).** Add `importPropertyCsv(file)` and the
   `ignored_columns` field to `frontend/src/api/client.ts`; extend
   `CrmImport.vue` with a labeled format choice (radio group), per-format
   accept and help text, the header list, and an ignored-columns line in the
   report. Vitest: format switch changes endpoint and accept, report with
   ignored columns, error path, existing CRM tests unchanged.
3. **Docs and e2e.** Write (do not run) `frontend/e2e/phase5-property-csv.spec.ts`;
   update `frontend/README.md`, `docs/plans/README.md`, `docs/specs/README.md`.

## Review focus

Blank never becomes 0 (including the scoped-zero path); no cell value in any
report or log; row numbers match the file; one bad row never aborts others;
duplicate detection includes archived and ignores other owners; the CRM import
is untouched.
