# H3 audit: deal tools (comps, sensitivity, scenarios, market, inspection, attachments, actuals)

Date: 2026-12-29. Method: code read of the four routers, the attachments service and the seven views against existing tests; one defect fixed test-first. Not exercised in a live browser.

## Verified working
- actuals: owner isolation via `_load`; 409 NO_BASELINE; 422 on bad period, future month, unknown field, over-precision, negative, NaN/Infinity; revision conflict on put/delete/rebaseline; archived and non-LTR writes refused; exact cents from Decimal parsing.
- scenarios: LTR-only 409; 404 on foreign or unknown scenario ids; name uniqueness 409; override and count limits 422; compare is read-only and caps at MAX_COMPARE.
- market: local-mode gate before auth; address length and control-character validation; key and consent 409s; cache, stale-serve and rate-limit paths.
- attachments: 404 for foreign, non-UUID, or deleted deals; 409 on archived writes; magic-byte typing, metadata strip, per-file/per-deal quotas, 410 on missing file, nosniff and no-store headers.
- inspection: single checklist 409, state enum, note and photo-link validation (deal-scoped photos, max 5, no duplicates).
- Frontend: Actuals, Inspection and Scenarios views disable controls while busy, show loading state, and trim input before submit (read only; unit tests exist).

## Defects fixed
1. `POST /deals/{id}/inspection/items` accepted a whitespace-only label (`min_length=1` passes `"   "`), storing an empty-label item. Now 422. Test: `backend/tests/test_inspection_api.py::test_whitespace_only_label_rejected` (failed first: `assert 201 == 422`).

## Defects not fixed
- None found beyond the above. Live-browser keyboard and a11y behavior, and the PDF `Content-Security-Policy: sandbox` viewer assumption (already flagged in code), were not verified.

## Improvement suggestions (ranked)
1. Add shared stripped-string validators to pydantic bodies (ItemCreate, AttachmentPatch) so blank checks live in the schema. S
2. Replace `datetime.utcnow()` in attachments service (deprecation warnings). S
3. Run an axe and keyboard pass on Attachments and Comps views in a real browser. M
4. Stream-strip large images instead of `read_bytes` of a 15 MiB file into memory. M
