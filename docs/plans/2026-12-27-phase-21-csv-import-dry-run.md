# Phase 21 CSV Import Dry-Run Implementation Plan

## Goal

Add a side-effect-free dry run to the property CSV import and a preview-then-commit step in the import panel.
Decision on REQ-2202 open point: a real import does not gain a `dry_run` key; only a preview carries `dry_run: true`.

## Source Specification

- `docs/specs/phase-21-csv-import-dry-run-spec.md`

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `backend/app/services/property_csv_import_service.py` | Omit `id` when `create` returns None | Modify |
| `backend/app/routers/v1/imports.py` | `dry_run` query flag, no-op create, no file preserve | Modify |
| `backend/tests/test_property_csv_import.py` | Dry-run route and parity tests | Modify |
| `frontend/src/api/client.ts` | `importPropertyCsv(file, { dryRun })`, optional `dry_run`/`id` types | Modify |
| `frontend/src/api/__tests__/client.spec.ts` or existing client test | URL test for both modes | Modify or add |
| `frontend/src/components/CrmImport.vue` | Preview step, held file, commit and reset | Modify |
| `frontend/src/components/__tests__/CrmImport.spec.ts` | Preview tests; existing tests updated for the preview-first CSV flow | Modify |
| `frontend/e2e/phase21-csv-dry-run.spec.ts` | Main journey and axe check | Add |

## Ordered Tasks

### Task 1: Backend dry-run service and route

- Requirements: REQ-2201, REQ-2202, REQ-2203, NFR-2201, NFR-2202
- Dependencies: none
- Files: service, router, backend test
- Steps: write failing tests, then add the flag, the no-op create and the id omission.
- Tests and expected results: dry run creates nothing and leaves the imports dir empty; counts and messages equal a real run; `dry_run=maybe` returns 422; absent flag unchanged.

### Task 2: API client

- Requirements: REQ-2205
- Dependencies: Task 1
- Files: `client.ts`, client test
- Steps: test URL for both modes, then add the option.
- Tests and expected results: `?dry_run=true` only in dry-run mode.

### Task 3: Preview step in the panel

- Requirements: REQ-2204
- Dependencies: Task 2
- Files: `CrmImport.vue`, component spec
- Steps: tests first (preview, disabled commit, commit without flag, reset, 200 cap), then implement.
- Tests and expected results: all pass; CRM flow and existing test ids unchanged.

### Task 4: E2E journey and axe

- Requirements: REQ-2204, NFR-2202
- Dependencies: Task 3
- Files: `phase21-csv-dry-run.spec.ts`
- Steps: preview then commit; axe scan of the preview state.
- Tests and expected results: run only this spec through an isolated config on ports 5321/8321.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-2201 | 1 | backend route tests |
| REQ-2202 | 1 | backend tests |
| REQ-2203 | 1 | backend tests |
| REQ-2204 | 3, 4 | Vitest, e2e |
| REQ-2205 | 2 | Vitest |
| NFR-2201 | 1 | zero-create test |
| NFR-2202 | 1, 4 | parity test, axe |

## Release Verification

- Exact commands: `cd backend && .venv/bin/python -m pytest tests/`; root `pytest tests -q`; `cd frontend && NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`, `build`.
- Expected results: all pass.
- Data or migration checks: none; no migration, no dependency, `ENGINE_VERSION` unchanged.
