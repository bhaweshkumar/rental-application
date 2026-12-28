# Phase 26 Follow-Up Tasks and Inbox Implementation Plan

## Goal

Per-deal follow-up tasks, an Inbox page with derived overdue, due-today, upcoming and snoozed groups, and
the `deal_tasks` migration, with no scheduler and no new dependency.

## Source Specification

- `docs/specs/phase-26-tasks-and-inbox-spec.md`

## File Map

| Path | Responsibility | Action |
| --- | --- | --- |
| `backend/alembic/versions/0003_deal_tasks.py` | `deal_tasks` table, indexes, checks, downgrade | Create |
| `backend/app/models/db/deal_task.py`, `models/db/__init__.py` | ORM model | Create, edit |
| `backend/app/services/task_service.py` | Pure grouping and instant helpers (clock as parameter) | Create |
| `backend/app/routers/v1/tasks.py`, `routers/router.py` | Task and inbox endpoints | Create, edit |
| `backend/tests/test_deal_tasks_*.py` | Migration, API, inbox, archive and delete tests | Create |
| `frontend/src/api/client.ts`, `schema.d.ts` | Client functions, regenerated schema | Edit |
| `frontend/src/taskDates.ts` | Local date parse, format, today, snooze helpers | Create |
| `frontend/src/views/InboxView.vue`, `components/TasksPanel.vue` | Inbox page, deal Tasks panel | Create |
| `frontend/src/workspaceNav.ts`, `router/index.ts`, `views/EvaluationStepView.vue` | Nav live, route, panel host | Edit |
| `frontend/e2e/phase26-tasks.spec.ts` | Journey and axe | Create |

## Ordered Tasks

### Task 1: Migration and model

- Requirements: REQ-2701, NFR-2703
- Dependencies: none
- Files: migration, `deal_task.py`, model `__init__`
- Steps: tests first, then migration with both check constraints in `create_table`.
- Tests and expected results: upgrade/inspect/downgrade/re-upgrade on a tmp SQLite; single head is `0003`.

### Task 2: Task CRUD, complete, reopen, snooze, delete

- Requirements: REQ-2702 to REQ-2707, REQ-2717 to REQ-2719
- Dependencies: Task 1
- Files: `tasks.py`, `task_service.py`, router
- Steps: tests first; owner and deleted-deal scoping in one loader; instants normalized to naive UTC.
- Tests and expected results: status codes, ordering, idempotency, 404 for foreign, deleted and unknown.

### Task 3: Inbox endpoint

- Requirements: REQ-2708, REQ-2710, REQ-2711, NFR-2701
- Dependencies: Task 2
- Files: `tasks.py`, `task_service.py`
- Steps: grouping by `today`, snooze expiry vs injected clock, fixed query count.
- Tests and expected results: boundary days, archive round trip, query count flat at 1,000 tasks.

### Task 4: Frontend client and date helpers

- Requirements: REQ-2716
- Dependencies: Task 2, 3
- Files: `client.ts`, `schema.d.ts`, `taskDates.ts`
- Steps: `npm run gen:api`; helpers; unit test under a negative-offset TZ.
- Tests and expected results: `2026-12-28` shows as December 28.

### Task 5: Inbox page and nav

- Requirements: REQ-2712 to REQ-2714
- Dependencies: Task 4
- Files: `InboxView.vue`, `workspaceNav.ts`, `router/index.ts`, nav tests
- Steps: component tests first; focus management on complete.
- Tests and expected results: group order, empty state, names, focus moves.

### Task 6: Tasks panel on the deal screen

- Requirements: REQ-2715, REQ-2714
- Dependencies: Task 4
- Files: `TasksPanel.vue`, `EvaluationStepView.vue`
- Steps: panel outside the archived read-only fieldset; add, edit, complete, delete.
- Tests and expected results: renders on step and archived deal; Enter adds; empty title message.

### Task 7: E2E

- Requirements: REQ-2713, REQ-2714
- Dependencies: Tasks 5, 6
- Files: `phase26-tasks.spec.ts`
- Steps: add task, see in Inbox, snooze, complete; axe on Inbox. Isolated config on 5326/8326, deleted after.
- Tests and expected results: pass.

## Requirement Mapping

| Requirement | Task | Acceptance evidence |
| --- | --- | --- |
| REQ-2701, NFR-2703 | 1 | migration test |
| REQ-2702 to 2707, 2717 to 2719 | 2 | task API tests |
| REQ-2708, 2710, 2711, NFR-2701 | 3 | inbox tests |
| REQ-2709 | 3 | diff review (TopBar, lead-notifications unchanged) |
| REQ-2716 | 4 | taskDates test |
| REQ-2712 to 2714 | 5, 7 | component, nav and e2e tests |
| REQ-2715 | 6 | panel test |
| NFR-2702 | all | diff review |

## Release Verification

- Exact commands: `cd backend && .venv/bin/python -m pytest tests/`; repo root `pytest tests -q`; `cd frontend && NODE_USE_SYSTEM_CA=1 npm run type-check`, `lint`, `test:unit`, `build`.
- Expected results: all pass.
- Data or migration checks: `DATABASE_URL=sqlite:////tmp/p26-mig.db` upgrade head, downgrade -1, upgrade head. Never the real database.
