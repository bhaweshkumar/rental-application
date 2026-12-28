# Phase 29 Attachments and Inspection Checklist Specification

## Status

Draft, awaiting review. It follows the owner's held-item scoping answers of 2026-12-27 in `docs/plans/2026-12-25-platform-roadmap.md` ("Held-item scoping answers"): Alembic migrations are allowed with guardrails, and no new dependency is approved for this item. No code, migration file or plan starts until the owner approves this spec. This is a behavior change with new stored data, so it needs this spec and a plan traced to the REQ ids below.

## Problem and Goals

A deal today holds numbers only. The owner walks a property and has photos, a PDF inspection report, a seller disclosure and mental notes, but nowhere to keep them with the deal [Evidence: no attachment or checklist model in `backend/app/models/db/` or `backend/app/routers/v1/`]. Goals:

- Attach files and photos to a deal, stored on local disk only and never uploaded anywhere.
- Run an inspection checklist per deal: templated items, each pass, fail or unknown, with a note.
- Compare two photos of the same deal as before and after.
- Keep the data local, safe to serve, accessible, and deleted for real when the owner deletes it.

## Scope

### In scope

- New tables `attachments`, `inspection_checklists` and `inspection_items`, one Alembic migration file `backend/alembic/versions/000N_attachments_inspection.py`, where `N` and `down_revision` follow the single-head rule in the Data section (several sibling specs also want a new revision; none may assume `0003`).
- A local file store under a new config setting, upload, list, download and delete routes under `/api/v1/deals/{deal_id}/...`.
- Filename sanitization, type and size limits, metadata removal for JPEG and PNG by whitelist (D8), path-traversal defense.
- An inspection checklist (one built-in template, per-item state and note) and a before/after photo compare view.
- Frontend: an Attachments tab and an Inspection tab on the deal, alt text and keyboard use.
- Backend and unit tests; one isolated e2e spec.

### Out of scope

- Cloud storage, sharing links, any upload to a third party, OCR, image editing or thumbnails beyond the browser's own scaling.
- Tenant data, documents for tenants, e-signature, a public API, multi-user sharing.
- Custom or editable checklist templates (one built-in template; the owner can add and remove items on a checklist, see D6).
- Video, HEIC, WebP, Office documents, virus scanning.
- Any new dependency (no Pillow; see D8).
- Money calculations: the feature stores no money values and the frontend computes none (ADR-6).

## Users and Scenarios

- **Owner on site (phone, 320px):** opens the deal, taps Add photo, picks several images, sets a caption and alt text later, and marks checklist items pass, fail or unknown with a note.
- **Owner at the desk:** uploads the inspection PDF, opens it in the browser, and picks two photos as before and after.
- **Owner cleaning up:** deletes one attachment, or deletes a whole deal's files.
- **Screen reader and keyboard user:** reaches every control, hears each image's alt text or caption, and sets checklist state without a mouse.

## Assumptions and Decisions

| ID | Decision | Label and reason |
| --- | --- | --- |
| D1 | Storage root: new setting `attachments_dir` (env `ATTACHMENTS_DIR`), default empty meaning `~/.rental-platform/attachments`, resolved with the same `config_dir()` helper and `expanduser` as `provider_config_dir`. Files live at `<root>/<deal_id>/<attachment_id>`. | Decision. Mirrors `PROVIDER_CONFIG_DIR`; the owner's home keeps files out of the repo. The `imports_dir` alternative (`./imports`, cwd-relative) is rejected because photos must not land in the repo tree. |
| D2 | Stored file name is the attachment UUID with no extension. The original name is metadata only (a display and download name). | Decision. A server-generated path cannot contain traversal input. |
| D3 | Allowed types: `image/jpeg`, `image/png`, `application/pdf`. The type is decided by magic bytes (`FFD8FF`, `89504E470D0A1A0A`, `%PDF-`), not by the client header or the extension. | [Assumption] These cover phone photos and inspection reports. HEIC (iPhone default) is excluded because browsers do not render it and decoding needs a new dependency; the owner may overturn. |
| D4 | Size limits: 15 MiB per file (15,728,640 bytes, checked on the raw uploaded bytes before any stripping), 25 files per deal, 200 MiB total per deal (209,715,200 bytes, summed over stored `size_bytes`). Constants in one module. The three limits are consistent: 25 x 15 MiB is 375 MiB, so the total cap triggers before the count cap when files are large (at the 14th file of 15 MiB), and the count cap triggers first when files are small. | [Assumption] A 12 MP phone JPEG is 3 to 8 MiB; the owner may overturn. |
| D5 | Delete is a hard delete: the row and the file are removed. There is no trash. Archiving a deal keeps its attachments and checklist, read-only. The existing deal soft delete (`status = deleted`) hides the deal; it does not touch files. A new "Delete deal files" action removes all of one deal's attachments; it is refused on an archived deal (409, REQ-3010) so archived stays read-only. Every attachment and inspection route treats a soft-deleted deal as not found (404, REQ-3021), as `deal_repo` does for other reads; its rows and files stay on disk and return when the deal is restored. | Decision. The owner asked for hard delete of file and row. Soft-deleted deals are recoverable, so their files stay. [Evidence: `deal_repo` has only a soft delete (`status = deleted`, line 737) and no purge method.] No permanent deal purge exists, so there is no purge-time cascade to build; REQ-3022 instead makes the cleanup service a tested unit that any future purge must call (a plan gate). |
| D6 | One built-in checklist template with about 25 items in groups (Exterior, Roof, Foundation, Plumbing, Electrical, HVAC, Interior, Safety). Creating a checklist copies the template items; the owner can add a custom item or remove an item on that checklist. Template text lives in a backend constant, not the database. | Decision. Smallest thing that is "templated"; no template editor. Item texts are the owner's to review [Assumption]. |
| D7 | Item state is `pass`, `fail` or `unknown`. A new item starts `unknown`. `unknown` means "not yet checked" and is never counted as pass. The summary shows counts of each, never a score. | Decision. Matches the repo rule that unknown stays distinct from an explicit value. |
| D8 | Metadata removal is a whitelist, not a blacklist, done by a small stdlib byte parser. **JPEG:** the output keeps only SOI, EOI and these segments: APP0 with the `JFIF\0` header, APP2 with the `ICC_PROFILE\0` header, DQT, DHT, DRI, the SOF markers (SOF0 to SOF15 except the non-frame codes C4, C8 and CC), DAC, SOS with its entropy-coded data and RSTn, and DNL. Everything else is dropped: every APP1 segment (Exif and XMP `http://ns.adobe.com/xap/1.0/`), APP13 (Photoshop and IPTC), every other APPn including MPF (APP2 without the ICC header), every COM (comment) segment, and any bytes after EOI. **PNG:** the output keeps only IHDR, PLTE, IDAT, IEND, tRNS, gAMA, cHRM, sRGB, iCCP, sBIT, pHYs and bKGD; it drops `eXIf`, `tEXt`, `iTXt` and `zTXt` (including XMP in `iTXt`), `tIME`, and every other or unknown chunk; CRC is verified on kept chunks. PNG orientation is not read (`orientation` stays null). **PDF:** stored as is; the UI warns that PDF metadata is not stripped. If the parser cannot read the structure (bad marker, length past end, missing SOS/EOI or IEND, bad CRC), the upload is rejected with 422 and nothing is stored. `size_bytes` is the stored (stripped) size; the 15 MiB limit applies to the raw size (D4). | Decision with an [Assumption]: a hand-written whitelist strip is safe enough for these two formats and an `iCCP` profile carries no location [Assumption]. The alternative, Pillow, is a new dependency (not approved); storing as is would keep GPS in the file. Orientation lives in EXIF and would be lost, so before dropping APP1 the parser reads the JPEG Exif orientation tag (1 to 8, else null) into the `orientation` column and the frontend rotates with CSS (REQ-3017 asks for a test). |
| D9 | Files are served only by `GET /api/v1/deals/{deal_id}/attachments/{id}/file` behind `get_current_user` (the same dependency and local credential check as the other deal routes). There is no static mount of the folder. | Decision. In local mode `LocalPrincipal` already stands in for the user. |
| D10 | Frontend loads images through `fetch` with the auth header and an object URL, because `<img src>` cannot send the header. It revokes each URL when the view unmounts. | Decision [Assumption]: the local credential is a header, not a cookie; the plan verifies against `frontend/src` auth code. |
| D11 | Before/after compare shows two chosen image attachments side by side (stacked at 480px and below) and stores nothing: the pair is view state only (component state, lost on reload). There is no `compare_pair` column, route or requirement. | Decision. Smallest thing that works; saving a pair would be a separate spec if the owner wants it. |
| D12 | Each image has a required alt text of up to 250 characters, defaulting to the caption, then to "Photo of <address>, <filename>" when both are empty. The `alt_text` column stores only what the owner typed (null when empty). The default is computed by the server on each read and returned as a separate read-only field `effective_alt_text` (the stored alt text, else the caption, else "Photo of <deal address>, <original_name>", else "Photo, <original_name>" if the deal has no address); it is never stored, so it follows later edits. The frontend renders `effective_alt_text` and never builds alt text itself. | Decision. WCAG 1.1.1; the effective value is never empty. [Assumption: the deal address field is `address`; the plan confirms the name.] |
| D13 | Upload uses `multipart/form-data` (python-multipart is already pinned in `backend/requirements.txt`). The server streams the body to a temp file in the target folder, checks size as it reads, then renames atomically. | Decision. No whole-file memory use; no half-written final file. |

## Functional Requirements

### Attachments

- **REQ-3001** `POST /api/v1/deals/{deal_id}/attachments` stores one file and returns the row (id, original name, content type, size, caption, alt text, kind `photo` or `document`, created time). Acceptance: a valid JPEG returns 201 and the file exists at `<root>/<deal_id>/<id>`; a missing deal or a deal of another user returns 404.
- **REQ-3002** Type check by magic bytes (D3). Acceptance: a `.jpg` name with PDF bytes is stored as `application/pdf`; a `.png` name with text bytes returns 415 with a fixed message; a SVG, HTML or `.exe` returns 415.
- **REQ-3003** Limits (D4). Acceptance: a file one byte over 15 MiB returns 413 and leaves no file or row; the 26th file (using small files so the total cap is not hit first) returns 409 with a "too many files" code; a file that would raise the deal's stored total above 200 MiB returns 413 `deal_quota_exceeded` and leaves no file or row. Exact boundary test: with 13 stored files of exactly 15 MiB (195 MiB), a 5 MiB file is accepted (total exactly 209,715,200 bytes) and a following 1-byte file returns 413 `deal_quota_exceeded`; a 15,728,640-byte file is accepted and a 15,728,641-byte file returns 413 `file_too_large`. The size check runs on raw bytes read, not on the `Content-Length` header alone.
- **REQ-3004** Filename sanitization. Acceptance: the display name keeps only the base name (no `/`, `\`, `..`, NUL or control characters), is limited to 120 characters, and falls back to `attachment` when empty. Names such as `../../etc/passwd`, `C:\x.jpg`, `a\0b.jpg` and a 5,000-character name are stored safely and never change the path on disk.
- **REQ-3005** Path-traversal defense. Acceptance: the on-disk path comes only from two server UUIDs; the route validates both as UUIDs; a test resolves the final path and asserts it is inside the root (`Path.resolve()` parent check); a `deal_id` such as `../x` returns 404 or 422 and touches no file. The root folder and each per-deal folder `<root>/<deal_id>` are created mode 0700 (explicit `chmod` after `mkdir`, so umask cannot widen it; the per-deal folder is created on first upload) and refused if a symlink or owned by another user, using the same checks as `settings_store._prepare_dir`. Acceptance: a test asserts mode 0700 on both folders and that a symlinked per-deal folder returns 500 `storage_unsafe`.
- **REQ-3006** Metadata removal by whitelist (D8). Acceptance, with small fixtures generated in the test from bytes: (1) a JPEG with an Exif APP1 holding GPS tags is stored with no `Exif` APP1 and no GPS bytes (the test greps the stored bytes for a unique GPS marker string); (2) a JPEG with an XMP APP1 containing `<exif:GPSLatitude>` stores with no APP1 and no `GPSLatitude` bytes; (3) a JPEG with a COM segment, an APP13 segment and trailing bytes after EOI stores with none of them; (4) a PNG with an `eXIf` chunk, a `tEXt` chunk and an `iTXt` chunk holding XMP GPS stores with none of them and still decodes (header and CRCs valid); (5) an ICC APP2 and a `JFIF` APP0 survive. Orientation 6 in the Exif fixture is returned as `orientation: 6`. A truncated JPEG or a PNG with a bad CRC returns 422 and stores nothing. PDFs are stored unchanged and the response carries `metadata_stripped: false`. `size_bytes` equals the stored byte length (a test compares it to the file size on disk); a raw 15 MiB file that strips smaller is still accepted by the raw check.
- **REQ-3007** `GET /api/v1/deals/{deal_id}/attachments` lists attachments, newest first, including those of archived deals. `PATCH` updates caption and alt text only. Acceptance: a caption over 250 characters returns 422; the original name and type cannot be changed.
- **REQ-3008** `GET .../attachments/{id}/file` returns the bytes with the stored content type, `X-Content-Type-Options: nosniff`, `Content-Disposition: inline` for images and PDFs with the sanitized name (RFC 5987 encoded), and `Cache-Control: private, no-store`. Acceptance: no token returns 401 as for other deal routes; an attachment of another deal returns 404; the response never contains the disk path.
- **REQ-3009** `DELETE .../attachments/{id}` removes the file, then the row. Acceptance: after 204 both are gone; a second delete returns 404; if the file is already missing the row is still deleted and the call returns 204; if the file delete fails (permissions) the row stays and the call returns 500 with a fixed message. An archived deal returns 409 "deal is archived" for upload, patch, delete and "Delete deal files". Deleting an attachment also removes its id from every inspection item that links it (REQ-3013).
- **REQ-3010** "Delete deal files" (`DELETE /api/v1/deals/{deal_id}/attachments`) removes every attachment and the deal's folder. It runs the cleanup service of REQ-3022 for attachments. Acceptance: needs a confirm step in the UI; the folder is gone and no attachment rows remain; item photo links are cleared; on an archived deal it returns 409 "deal is archived" and changes nothing (no exception); on a soft-deleted deal it returns 404 (REQ-3021).

### Inspection checklist

- **REQ-3011** `POST /api/v1/deals/{deal_id}/inspection` creates the checklist from the template (D6) once per deal; a second call returns 409. `GET` returns it with items. Acceptance: items arrive in template order, all `unknown`, with their group names.
- **REQ-3012** `PATCH .../inspection/items/{item_id}` sets `state` (`pass`, `fail`, `unknown`) and `note` (up to 1,000 characters). `POST .../inspection/items` adds a custom item; `DELETE` removes any item. Acceptance: a state outside the three returns 422; an empty note is stored as null; setting a note on an `unknown` item keeps it `unknown`; the checklist summary returns the three counts and `unknown` is not folded into pass.
- **REQ-3013** Photo link: an item may reference up to 5 attachment ids of the same deal, set through `PATCH .../inspection/items/{item_id}` field `attachment_ids` (images only). Acceptance: an id from another deal or a non-image returns 422; a sixth id returns 422; deleting an attachment removes its links and the item stays.
- **REQ-3014** Archived deals keep the checklist readable and reject changes with 409 (as REQ-3009).
- **REQ-3021** Soft-deleted deals: every attachment and inspection route (including the file route and "Delete deal files") returns 404 when the deal has `status = deleted`, the same as a missing deal; nothing on disk or in the tables changes. Acceptance: after the deal is soft-deleted each route returns 404 and the stored file and rows are untouched; after restore they are listed again.
- **REQ-3022** Explicit cleanup, no reliance on cascade. SQLite foreign keys are not enabled [Evidence: no `PRAGMA foreign_keys` in `backend/app`], so `ondelete=CASCADE` does nothing at runtime. One service function `delete_deal_children(deal_id)` deletes, in order, the deal's inspection items, its checklist, its attachment files and folder, and its attachment rows. "Delete deal files" calls it for attachments (checklist data is kept unless the owner also uses a separate "Delete checklist" action, `DELETE /api/v1/deals/{deal_id}/inspection`, which removes items and the checklist and returns 204, 404 if none, 409 if archived). Acceptance: a test with foreign keys off builds a deal with 3 attachments and a checklist with items, calls the function, and asserts zero rows in all three tables and no folder. Plan gate: any future permanent deal delete or purge must call this function, and the plan states there is none today.

### Frontend

- **REQ-3015** An Attachments tab: upload button (also a file input reachable by keyboard), grid of images and a list of documents, caption and alt-text edit, download, delete with a confirm dialog, and the metadata notice from D8. Acceptance (unit): the input has an accessible name; the accept list matches D3; server error codes map to the messages in the Errors table.
- **REQ-3016** Every `<img>` has a non-empty `alt` taken from the server's `effective_alt_text` (D12). Acceptance: a unit test fails if any rendered image lacks `alt`. Decorative use is not allowed.
- **REQ-3017** Image display applies the stored orientation (D8) with CSS and sizes with `max-width: 100%` so nothing widens the page at 320px. Object URLs are revoked on unmount. Acceptance: a unit test of orientation 6 applies the matching CSS rotation, and a unit test asserts `revokeObjectURL` is called for each created URL on unmount.
- **REQ-3018** An Inspection tab: groups as headings, each item a radio group (Pass, Fail, Unknown) with the state also shown as text and an icon, never color alone (WCAG 1.4.1); a note field; each target at least `--target-min`. Acceptance: arrow keys move within a group; state changes announce through a polite live region; a failing item is reachable from the summary.
- **REQ-3019** Before/after compare: two selects (Before, After) list the deal's images by caption; the pair shows side by side, each with its alt text and a visible "Before" or "After" label; at 480px and below they stack. Acceptance: choosing the same image twice shows a message and no compare; fewer than two images disables the control with a reason.
- **REQ-3020** Item photo links in the Inspection tab: each item has a button named "Link photos to <item label>" opening a dialog with a checkbox per deal image (accessible name is the image's `effective_alt_text`), a maximum of 5 selectable (the sixth checkbox is disabled with a reason), and linked photos show as small images with `alt` and a button "Unlink photo <alt text>" per photo. Acceptance (unit): the dialog traps and restores focus; linking, unlinking and the 5-limit work by keyboard; a deleted attachment disappears from the item after reload; target size at least `--target-min`.

## Non-Functional Requirements

- **NFR-3001** Performance: a 15 MiB upload on localhost completes in under 3 seconds and uses under 5 MiB resident memory growth (streaming, D13) [Assumption: measured in the plan, not yet].
- **NFR-3002** Privacy: no network call leaves the machine for attachments; logs never contain file names beyond the attachment id, nor disk paths, nor file bytes.
- **NFR-3003** Accessibility: WCAG 2.2 AA on both tabs; axe passes at 320px and 1280px in the isolated e2e.
- **NFR-3004** Compatibility: the migration upgrades from the previous head (whatever the single head is at merge time, not a literal `0002`) on an empty and on a populated throwaway database and downgrades cleanly; deals and their analysis are unchanged.

## Errors, Data, and State

### Errors

| Case | Response | User message |
| --- | --- | --- |
| Disk full or write error during upload (`ENOSPC`, `OSError`) | 507 `storage_full` or 500 `storage_error`; temp file removed; no row | "Not enough disk space. Free some space and try again." or "The file could not be saved." |
| File missing on download (row exists, file gone) | 410 `file_missing`; row kept so the owner can delete it | "This file is missing from disk. Delete this entry or upload it again." |
| Root folder unsafe (symlink, wrong owner, group-writable) | 500 `storage_unsafe`, fixed text, no path | "The attachments folder is not safe to use." |
| Disk read error on download | 500 `storage_error` | "The file could not be read." |
| Type, size, count | 415, 413, 409 | Fixed messages naming the limit |
| Archived deal write | 409 | "This deal is archived." |

A startup or first-use check never creates the folder outside the resolved root.

**Upload sequence (one order; row before rename).** Row first means a crash leaves at worst a row without a file, which REQ-3009 and the 410 case already handle; rename first would leave a file nobody can list or delete.

| Step | Action | On failure |
| --- | --- | --- |
| 1 | Check the deal (404 missing or soft-deleted, 409 archived), then the file count (409) and the stored total (413 `deal_quota_exceeded`). | Return the error; nothing written. |
| 2 | Create or verify the per-deal folder (0700, safe checks). | 500 `storage_unsafe`; nothing written. |
| 3 | Stream the body to a temp file `<root>/<deal_id>/.tmp-<uuid>` counting raw bytes. | Over 15 MiB: stop, delete the temp file, 413 `file_too_large`. `OSError`: delete the temp file, 507 or 500. |
| 4 | Check magic bytes, then strip metadata (D8) into the temp file (a second temp file, then the first is deleted). | Unknown type 415; parse failure 422; delete the temp files; no row. |
| 5 | Insert the row (with the stripped `size_bytes`) and commit, re-checking count and total in the same transaction. | Roll back, delete the temp file, 409, 413 or 500; no row. |
| 6 | Atomic rename of the temp file to `<root>/<deal_id>/<id>`. | Delete the temp file, then delete the row in a new transaction, return 500 `storage_error`, no row and no file. If that compensating delete also fails, the row stays without a file, the response is still 500, and the 410 path lets the owner delete the entry. |

Acceptance: tests inject a failure at each step. A failed insert (step 5) leaves no temp file and no row. A failed rename (step 6) with a working compensating delete leaves no row and no file. A failed rename with a failing compensating delete leaves a row; its file route returns 410 `file_missing`, and delete returns 204. Stale `.tmp-` files from a crash are ignored by all routes; cleanup of them is out of scope [Assumption: low impact].

### Data (migration, one revision, single Alembic head)

Guardrails: the builder tests only against a throwaway SQLite database, never runs Alembic on `~/.rental-platform` or the owner's database, and the owner applies it.

**Single-head rule.** Several sibling specs (at least Phases 25, 26, 28 and 29) each propose a new revision after `0002`; at most one can be `0003`. The migration file is `backend/alembic/versions/000N_attachments_inspection.py`. Its `down_revision` is the single head at merge time. Migrations merge one at a time; if another migration merged first, the builder rebases, renames the file to the next number, sets `revision` and `down_revision` to match, and reruns the migration test before merging. The migration test never hardcodes a revision id: it asserts exactly one head and upgrades from the previous head. Use `op.create_table` and `batch_alter_table` only where SQLite needs it, as `0002` does.

**`attachments`**

| Column | Type | Constraint |
| --- | --- | --- |
| id | String(36) | primary key (UUID) |
| deal_id | String(36) | not null, foreign key `deals.id`, `ondelete=CASCADE` |
| user_id | String(36) | not null, foreign key `users.id` |
| original_name | String(120) | not null |
| content_type | String(50) | not null, check in the three D3 types |
| kind | String(10) | not null, check in (`photo`, `document`) |
| size_bytes | Integer | not null, check `> 0` |
| caption | String(250) | null |
| alt_text | String(250) | null |
| orientation | SmallInteger | null, check 1 to 8 |
| metadata_stripped | Boolean | not null, default false |
| created_at | DateTime | not null |

Index: `ix_attachments_deal_id` on (`deal_id`, `created_at`).

**`inspection_checklists`**: `id` String(36) pk; `deal_id` String(36) not null, foreign key `deals.id` `ondelete=CASCADE`, unique (one per deal); `user_id` foreign key `users.id`; `template_version` String(20) not null; `created_at`, `updated_at` DateTime. Index: the unique constraint on `deal_id` covers lookup.

**`inspection_items`**: `id` String(36) pk; `checklist_id` String(36) not null, foreign key `inspection_checklists.id` `ondelete=CASCADE`; `group_name` String(40) not null; `label` String(200) not null; `position` Integer not null; `state` String(10) not null default `unknown`, check in (`pass`, `fail`, `unknown`); `note` String(1000) null; `attachment_ids` JSON not null default `[]` (up to 5 ids; ids validated in the service, not by foreign key, so SQLite stays simple [Assumption]); `is_custom` Boolean not null default false. Index: `ix_inspection_items_checklist_id` on (`checklist_id`, `position`).

**Downgrade:** drop `inspection_items`, then `inspection_checklists`, then `attachments` (indexes first). Files on disk are not touched by a downgrade; the owner removes the folder by hand. The `ondelete=CASCADE` clauses document intent only: SQLite foreign keys are off in this app [Evidence: no `PRAGMA foreign_keys` in `backend/app/database.py`], so deletion is done explicitly by the service (REQ-3022). This spec does not turn foreign keys on.

Config: add `attachments_dir: str = ""` to `backend/app/config.py` with a comment like `provider_config_dir`; document `ATTACHMENTS_DIR` in the backend README or `.env` example.

## Financial Constraints

None. No money, rate or period is stored or computed. Photo and checklist content is the owner's observation; the UI does not turn a fail into a repair cost or a score (any cost estimate would be a separate spec, with explicit units and a disclaimer).

## Security and Privacy

- **Authentication:** every route uses `get_current_user`; the file route is the only way to read bytes (D9). The object is checked as belonging to the deal and the user.
- **Trust boundary:** the upload body, filename, content type and multipart fields are untrusted. Validated: magic bytes, size on read, UUID path parts, sanitized display name.
- **Active content:** SVG, HTML and scripts are rejected by type; served with `nosniff`; a PDF is served `inline` with `Content-Security-Policy: sandbox` [Assumption: browsers' PDF viewers tolerate this; verify, else use `attachment` for PDFs].
- **Location privacy:** EXIF GPS is removed from JPEG and PNG (REQ-3006, whitelist D8). A PDF can still carry author and location text; the UI says so (D8).
- **Data class:** photos of a property are personal data (they may show people or documents); they stay on the owner's disk. Backups of the app folder do not include them unless the owner includes the folder; the UI names the folder.
- **Threats considered:** path traversal (REQ-3005), decompression or parser abuse (no image decode on the server), disk exhaustion (D4), symlink swap (the unsafe-folder check, plus `O_NOFOLLOW` on read), MIME confusion (REQ-3002, REQ-3008), stored XSS through names (rendered as text, never `v-html`).
- **No secrets:** none added.

## Testing and Validation

- Backend (`cd backend && pytest tests/`), against temp directories and a throwaway database: each REQ above, including traversal names, magic-byte mismatch, limits at the boundary, a simulated `ENOSPC` (monkeypatched write), a deleted-file download (410), EXIF fixtures (small fixture images generated in the test from bytes, no binary files committed beyond tiny ones), archived-deal 409, cross-deal and cross-user 404, soft-deleted deal 404 (REQ-3021), archived "Delete deal files" 409, the cleanup service with foreign keys off (REQ-3022), the upload failure sequence, and the 401 case.
- Migration test: read the previous head from the Alembic script directory (the new file's `down_revision`), upgrade a throwaway database to it, populate a deal, upgrade to the new head, check tables, columns, constraints and indexes, downgrade, and assert exactly one head. Throwaway SQLite only.
- Frontend (from `frontend/`, `NODE_USE_SYSTEM_CA=1`): `type-check`, `lint`, `test:unit`, `build`; unit tests for alt text, radio-group keyboard use, object-URL revoke, error messages, compare rules.
- E2E: one spec through an isolated config (own ports, throwaway database and attachments folder) covering upload, checklist, compare and delete, with axe at 320px. Never against the owner's config or default ports.
- Root `pytest tests/` passes unchanged. A manual look by the owner on a phone-width window [Assumption].

## Risks and Open Questions

- **Hand-written metadata stripping** may mishandle an exotic JPEG or PNG layout. Mitigation: a whitelist (D8) drops XMP, APP13, COM, MPF, PNG text chunks and unknown segments by default, rejects files that fail to parse, and is tested with XMP GPS fixtures and real phone files; fallback is to ask for Pillow as a separate approved dependency.
- **Disk growth.** 200 MiB per deal (25 files at most) is still sizeable on a laptop; the owner may want a lower global cap.
- **Orphan files** after a crash; low impact, handled by the 410 path and manual delete.
- **HEIC exclusion** may annoy iPhone owners (Safari can convert on upload; others cannot) [Assumption: most uploads come from a desktop or an Android or converted file].
- **Soft-deleted deals keep files** (D5, REQ-3021): their routes return 404, so the owner must restore the deal before using "Delete deal files"; confirm this is wanted.
- Open: keep PDFs `inline` or force download? Is 25 items in one template the right size? A deal purge does not exist; adding one is a separate spec and must call REQ-3022. (Compare pair is decided: view state only, D11.)

**Confidence:** Medium. The storage and auth patterns follow existing code (`settings_store.py`, `config.py`, `deal_repo.py`); the EXIF parser, the PDF CSP and the SQLite foreign-key behavior are unverified.
