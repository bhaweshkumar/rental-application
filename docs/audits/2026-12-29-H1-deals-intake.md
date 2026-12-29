# H1 audit: deals list, new analysis, quick verdict, import, compare (2026-12-29)

Scope: DealsView, EvaluateNewView, QuickView, ImportView, CompareView, and the evaluations and imports routers with their services. Method: probed endpoints through the API test client against the specs; frontend covered by the existing unit suites (not re-driven in a browser).

## Verified working

- POST /evaluations/quick-analyze: auth required, strict schema (422 for unknown field, bad mode or strategy, negative rent), stateless (no Deal or snapshot rows), zero rent accepted, down payment of 0 complete, 0% rate complete, cash mode, 100% vacancy, suggestions off lists missing fields.
- Down payment at or above price returns 200 with `complete: false` and loan fields missing (no 500, no division error).
- GET /evaluations/compare: bad metric 422, fewer than 2 or more than 6 distinct ids 422, duplicates collapsed, foreign and missing ids reported as `not_found` without leaking, read-only, unreadable data becomes an Unknown row.
- GET /evaluations: owner scoped, archived filter, counts.
- POST /imports/crm-deals and /property-csv: 5 MB cap (413), malformed JSON 422, duplicates (existing and in-file) skipped, per-row failures isolated with rollback, source file preserved with generated name, dry run writes nothing.
- Existing suites: test_quick_api, test_quick_service, test_crm_import, test_evaluation_compare, test_evaluations_api.

## Defects fixed

1. POST /evaluations accepted whitespace-only `name` or `address` (schema `min_length=1` passes spaces), creating a deal with an empty address and an untrimmed name. Now 422, and values are stored trimmed.
   Test: `tests/test_evaluations_api.py::test_h1_create_rejects_blank_name_or_address` (failed first: `assert 200 == 422`).

## Defects not fixed

- `EvaluationCreate` should own the blank check (`schemas/evaluations.py`); that file is out of H1 scope, so the check lives in the router.
- Frontend screens (empty, loading, error, double submit, unsaved-change loss, keyboard and a11y) were not re-driven in a browser; only existing unit and e2e coverage was relied on.

## Improvement suggestions (ranked)

1. Move the blank-text check into the schema validators for every text input (create, quick name and address, property address). Effort S.
2. Quick mode: surface "down payment at or above price" as an explicit validation message instead of a generic incomplete result. Effort S.
3. Paginate GET /evaluations and the import duplicate lookup (both load up to 10000 rows and sort in Python). Effort M.
4. Browser-level a11y and double-submit audit of the five views (axe plus a rapid-click test). Effort M.
