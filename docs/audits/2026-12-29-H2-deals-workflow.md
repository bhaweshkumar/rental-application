# H2 audit: evaluation steps, decision, history, snapshot, activity

Date: 2026-12-29. Scope per `.aidlc/units/H2.md`. Confidence: Medium. Backend endpoints were probed with a scratch API test; frontend screens were read and checked against the existing unit specs, not run in a browser.

## Verified working
- Owner isolation (404, no leak) for another user on: GET/PUT deal, archive, status PATCH, save analysis, list/get analyses, verdicts, task create/patch/delete.
- 401 without auth on analyses and activity.
- Validation: invalid status returns 422; `limit=0` returns 422; blank task title returns 422; naive-datetime snooze returns 422.
- Task patch with `due_on: null` clears the date; inbox returns empty groups for a new user.
- History and Activity views: loading, error with retry, empty, load-more, filter and sort states covered by `HistoryActivity.spec.ts`.
- Decision rules (`decision_service.py`): pursue and pass block on missing fields and unacknowledged warnings; investigate is always allowed.

## Defects fixed
1. ActivityView did not reload when the route `id` changed while the component was reused (HistoryView already did). It showed the previous deal's data. Test: `src/views/__tests__/ActivityRouteChange.spec.ts` "reloads when the route id changes (same component, new deal)". It failed first (`expected last "vi.fn()" call to have been called with [ 'e2', +0 ]`), passes now.
   Review fix: the reload had no stale-response guard. The load now captures the id at call time and drops results, errors and the `loading` reset from a superseded id; `filter` and `next` also reset on deal change. Tests: same file, "drops a slow stale response for the old id and resets filter" and "stale failure for the old id sets no error and keeps loading for the new id" (failed first: `expected 'x' to be ''`, `expected 'Could not load activity.' to be ''`).
2. SnapshotView read `id`/`kind`/`recordId` once and loaded in `onMounted`, so a reused component kept the old record. It now watches the three route params and drops stale responses. Test: `src/views/__tests__/SnapshotRouteChange.spec.ts` "reloads when route params change and ignores the slow stale response" (failed first: last call not `['e1','r2']`).
3. PUT `/api/v1/deals/{id}` on an archived deal returned 200. Spec slice-2 section 8 requires 409 `EVALUATION_ARCHIVED` for Save, Decide and PUT. Evaluation-route Save, Decide and PUT (`/api/v1/evaluations/...`) already returned 409 (verified, test added); the plain `/deals` PUT now does too. Tests: `backend/tests/test_deals_guard.py::test_archived_plain_deal_put_returns_409` (failed first: `assert 200 == 409`) and `::test_archived_evaluation_put_save_decide_return_409` (passed already).

## Defects not fixed
- A load-more failure in History/Activity replaces the already-loaded table with the error panel. Behavior change, so recorded as a suggestion.
- Code-read only, not exercised (no browser run, no new tests): EvaluationStepView, step components, TasksPanel, TaskItem, LocalMetricsPanel, StepNav, SaveStatus, MetricCard, RiskLabel. SnapshotView and ActivityView were exercised only through the new route-change unit tests; HistoryView only through its existing spec.

## Improvement suggestions (ranked)
1. Keep loaded rows visible when load-more fails; show the error inline. S
2. `/deals` Save and Decide routes (deprecated) do not reject archived deals; the spec covers evaluations only. S
3. Backend tests for task owner isolation on every task endpoint (probed here, not committed as tests). S
4. Browser-level pass (Playwright) on SnapshotView and EvaluationStepView for unsaved-change loss and double submit. M
