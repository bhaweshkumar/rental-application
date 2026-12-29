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

## Defects not fixed
- Archived deals still accept PUT (`expected_revision`+address) with 200. Unclear whether the spec forbids this, so left as is.
- A load-more failure in History/Activity replaces the already-loaded table with the error panel. Behavior change, so recorded as a suggestion.
- Not exercised: EvaluationStepView, SnapshotView, step components, TasksPanel, LocalMetricsPanel beyond existing unit tests (no browser run).

## Improvement suggestions (ranked)
1. Keep loaded rows visible when load-more fails; show the error inline. S
2. Decide and document whether archived deals are read-only; enforce in PUT if so. S
3. Backend tests for task owner isolation on every task endpoint (probed here, not committed as tests). S
4. Browser-level pass (Playwright) on SnapshotView and EvaluationStepView for unsaved-change loss and double submit. M
