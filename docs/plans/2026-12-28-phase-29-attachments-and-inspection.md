# Phase 29 Attachments and Inspection Checklist Implementation Plan

## Goal

Attach photos and PDFs to a deal on local disk, run a per-deal inspection checklist, and compare two photos before and after, with metadata removal, safe serving and explicit cleanup.

## Source Specification

- `docs/specs/phase-29-attachments-and-inspection-spec.md`

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `backend/alembic/versions/0003_attachments_inspection.py` | Three tables, indexes, checks; downgrade drops them (down_revision is the head at merge time) | Create |
| `backend/app/config.py` | `attachments_dir` setting | Modify |
| `backend/app/models/db/attachment.py`, `inspection.py`, `__init__.py` | ORM models | Create, modify |
| `backend/app/services/attachments/` (`store.py`, `strip.py`, `inspection.py`, `limits.py`) | Folder safety, streaming upload, magic bytes, whitelist strip, cleanup, template | Create |
| `backend/app/routers/v1/attachments.py`, `routers/router.py` | Attachment and inspection routes | Create, modify |
| `backend/tests/test_attachments_*.py`, `test_migration_attachments.py` | Backend tests | Create |
| `frontend/src/api/client.ts` | Typed calls and the blob fetch | Modify |
| `frontend/src/views/AttachmentsView.vue`, `InspectionView.vue`, `router/index.ts`, `main.ts` | Tabs and routes | Create, modify |
| `frontend/src/attachments.ts` | Error message map, orientation CSS, compare rules | Create |
| `frontend/src/**/__tests__`, `frontend/e2e/phase29-attachments.spec.ts` | Unit and e2e tests | Create |
| `backend/README.md` | Document `ATTACHMENTS_DIR` | Modify |

## Ordered Tasks

### Task 1: Migration, models, config

- Requirements: NFR-3004, REQ-3022 (schema), D1.
- Dependencies: none.
- Files: migration, models, `config.py`.
- Steps: write the migration test first (single head, upgrade from previous head with a seeded deal, columns, checks, indexes, downgrade, re-upgrade); add models and migration.
- Tests and expected results: migration test passes on a throwaway sqlite file; conftest builds tables through the migration chain.

### Task 2: Store, limits, magic bytes, whitelist strip

- Requirements: REQ-3002, REQ-3003, REQ-3004, REQ-3005, REQ-3006.
- Dependencies: Task 1.
- Files: `services/attachments/*`.
- Steps: tests first for sanitization, traversal, 0700 and symlink checks, JPEG and PNG fixtures built from bytes (GPS markers, XMP, COM, APP13, trailing bytes, eXIf, tEXt, iTXt, ICC, JFIF, orientation), boundary sizes; then the code.
- Tests and expected results: all fixtures strip as specified; bad structure raises a parse error.

### Task 3: Attachment routes and upload sequence

- Requirements: REQ-3001, REQ-3003, REQ-3007, REQ-3008, REQ-3009, REQ-3010, REQ-3021, D9, D12, D13.
- Dependencies: Task 2.
- Files: `routers/v1/attachments.py`, router include.
- Steps: API tests first (201, 404 cross-user, 415, 413, 409, 422, serve headers, 410, delete cases, archived 409, soft-deleted 404, failure injection at each upload step, 401 hosted mode); then routes.
- Tests and expected results: all pass; no disk path in any response.

### Task 4: Inspection checklist and cleanup service

- Requirements: REQ-3011, REQ-3012, REQ-3013, REQ-3014, REQ-3021, REQ-3022, D6, D7.
- Dependencies: Task 3.
- Files: `services/attachments/inspection.py`, routes.
- Steps: tests first (template order and groups, state and note rules, summary counts, link validation and the 5 limit, link removal on attachment delete, archived 409, cleanup with foreign keys off); then code. There is no permanent deal purge today; any future purge must call `delete_deal_children`.
- Tests and expected results: zero rows and no folder after cleanup.

### Task 5: Frontend tabs

- Requirements: REQ-3015 to REQ-3020, D10, D11, D12.
- Dependencies: Tasks 3 and 4.
- Files: client, views, `attachments.ts`, router, `main.ts`, tests.
- Steps: unit tests first (alt text, error map, accept list, orientation CSS, revoke on unmount, radio keyboard use, compare rules, link dialog limit); then views. The frontend renders `effective_alt_text` and computes no money.
- Tests and expected results: vitest, type-check, lint, build pass.

### Task 6: E2E and docs

- Requirements: NFR-3003, REQ-3015 to REQ-3020.
- Dependencies: Task 5.
- Files: `frontend/e2e/phase29-attachments.spec.ts`, `backend/README.md`.
- Steps: one spec for upload, checklist, compare, delete and axe at 320 and 1280 px, run only through a temporary isolated config (ports 5329 and 8329).
- Tests and expected results: spec passes; temporary config and results deleted.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-3001, REQ-3007, REQ-3008, REQ-3009, REQ-3010 | 3 | `test_attachments_api.py` |
| REQ-3002, REQ-3003, REQ-3004, REQ-3005, REQ-3006 | 2, 3 | `test_attachments_store.py`, `test_attachments_strip.py`, `test_attachments_api.py` |
| REQ-3011 to REQ-3014, REQ-3022 | 4 | `test_inspection_api.py` |
| REQ-3021 | 3, 4 | soft-deleted tests in both API files |
| REQ-3015 to REQ-3020 | 5 | Vitest specs |
| NFR-3001 | 3 | Not measured in this build [Assumption] |
| NFR-3002 | 3 | Routes log no names or paths |
| NFR-3003 | 6 | axe in e2e |
| NFR-3004 | 1 | `test_migration_attachments.py` |

## Release Verification

- Exact commands: `cd backend && .venv/bin/python -m pytest tests/`; root `pytest tests -q`; from `frontend/`: `NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`, `build`; the isolated e2e spec.
- Expected results: all pass; `package*.json` and backend requirements unchanged.
- Data or migration checks: `DATABASE_URL=sqlite:////tmp/p29-mig.db` upgrade head, downgrade -1, upgrade head. The owner applies the migration to the real database.
