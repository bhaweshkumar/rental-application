# Vue Redesign Slice 2 Specification: Decision Loop

## Status

Approved by owner (2026-12-22). Implementation may proceed per the plan
(AGENTS.md, Spec-Driven Development). Builds on the approved
[slice 1 spec](2026-12-21-vue-redesign-slice-1-spec.md). Where this spec
changes a slice 1 decision it says so (ADR-3, ADR-2). Owner decisions of
2026-12-21 are binding and are reflected in ADR-1 to ADR-4 and the scope.
Review round 1 (2026-12-22) findings are applied; see
[Appendix C](#appendix-c-review-round-1-disposition). ADR-8 (warn, not block, for zeros; deviation from
north star FR-05) and ADR-9 (guard on the `/deals` write routes) are accepted by
owner (2026-12-22).

## Problem and Goals

An investor can evaluate a property (slice 1) but cannot keep a record of an
analysis, record a Pursue / Pass / Investigate further decision, or see how a
past conclusion relates to the current inputs. The backend has client-supplied
history endpoints under `/api/v1/deals`, but nothing builds a trustworthy
snapshot, and the two verdict engines disagree (defect register).

**Goals**

1. Explicit **Save analysis**: an immutable, server-built snapshot.
2. **Investment Decision** step: Pursue, Pass, Investigate further, with
   completeness blocking (north star FR-05, backend `INCOMPLETE_DECISION`).
3. **History** tab: analyses and decisions, read-only snapshot views, derived
   "outdated" labels.
4. **Activity** timeline per evaluation.
5. One verdict engine, with the confirmed calc defects fixed test-first.

**Non-goals:** deal status pipeline, revision diff or compare, archive UI,
draft-from-snapshot, rehab/BRRRR, proforma/DCF, tax/refinance, property
comparison, Profit First, criteria editing (FR-04), all-cash financing,
hosted mode, Decimal arithmetic. See the disposition table.

Sources: [requirements 7.7 and section 8](../requirements/rental-investment-platform.md),
[north star FR-04..FR-06](product-north-star-spec.md),
[UI/UX spec REQ-UI-05, REQ-UI-06, NFR-UI-02](2026-12-20-ui-ux-redesign-spec.md).

**Confidence:** High on goals (owner decisions are explicit). Medium on exact
FR-05 wording coverage (Q-2).

## Scope

### In scope

- Calc package: defects D-1 to D-6 fixed test-first (D-7 deferred, see disposition); one evaluation entry point
  `evaluate_deal_assessment`; server-side snapshot builder.
- Backend: evaluation-scoped endpoints under `/api/v1/evaluations/{id}/...`
  (save analysis, decision readiness, record decision, history, snapshot and
  decision detail, activity); derived `outdated`; `response_model` on every new
  endpoint and on the slice 1 evaluation detail (its shape changes in this
  slice, REQ-DEC-02); `/deals` write routes refuse evaluation deals (ADR-9).
- Frontend: Save analysis action, Decision step (6th step), History tab with
  read-only snapshot view, Activity timeline, outdated labels, empty / error /
  conflict states.
- Local mode, no login, as in slice 1. Streamlit is gone.

### Out of scope

See [Disposition of deferred work](#disposition-of-deferred-work).

## Users and Scenarios

- **Investor finishing an analysis:** saves a snapshot to keep the numbers as
  they were, then continues editing.
- **Investor deciding:** records Pursue or Pass only when inputs are complete;
  records Investigate further at any time and sees what is missing.
- **Returning investor:** reopens an evaluation after edits and sees the
  earlier decision marked "Outdated", with the original inputs and results
  still viewable.

## Assumptions

- A-1 [Evidence]: Baseline before any change: `.venv/bin/python -m pytest
  tests/` 778 passed, 1 xfailed; `cd backend && .venv/bin/python -m pytest
  tests/` 153 passed. Git tree at `6cec5a0` had no tracked changes; this spec was the only untracked
  file. The numbers are from the discovery session and are re-measured in plan
  Task 1 before any change.
- A-2 [Evidence]: An evaluation is a `deals` row; evaluation id equals deal id
  (`evaluations._detail`, slice 1 ADR-3).
- A-3 [Evidence]: Backend `make_snapshot`/`restore_snapshot` are not called
  anywhere in `backend/app` (grep). Stored snapshots can still be of two
  shapes: legacy client-supplied payloads (accepted by
  `/deals/{id}/analyses`, schema 1, validated only for key presence) and, after
  this slice, server-built payloads. The two are told apart by
  `schema_version` (ADR-6), so no data migration is needed.
- A-4 [Evidence]: `AnalysisSnapshot` rejects ORM update and delete
  (`analysis_snapshot.py` listeners). `ActivityEvent` likewise.
- A-5 [Assumption]: Local, single-user scale: hundreds of evaluations,
  tens of history entries each. In-process merging of history lists is
  acceptable (marked `shortcut:` in code).
- A-6 [Assumption]: No customer data exists, so existing
  `deal_verdicts.outdated` values may be ignored (slice 1 Q-B precedent).

## Decisions (ADR-style)

**Decision Scope** (all ADRs): the snapshot, decision, history, and outdated
behavior of evaluations. Excludes status pipeline, archive, hosted auth.
**Change Impact:** see the section of that name below.

### ADR-1: The server builds snapshots and decision metrics

| Option | Pros | Cons | Cost | Complexity | Reversibility |
| --- | --- | --- | --- | --- | --- |
| A. Reuse `/deals/{id}/analyses` and `/decisions`; Vue builds payload and metrics | Zero backend change | Client authors the "immutable" record; Vue would need to assemble money values (violates ADR-5 of slice 1); server cannot verify | Low | Medium (client) | Easy |
| B. New evaluation-scoped endpoints; client sends intent only; server builds from stored `deal_data` | Record is reproducible from stored inputs; no money in Vue; one trust boundary | New endpoints and schemas; `/deals` POSTs stay as an unused, weaker path | Medium | Medium | Moderate |
| C. Server-built payload hidden behind the existing `/deals` POSTs (ignore client payload) | Fewer routes | Silently changes a documented contract; two meanings for one route | Medium | Medium | Hard |

- **Decision:** B [owner decision 1]. The client sends decision type, notes,
  `expected_revision`, `operation_id`, and acknowledged warning codes. The
  server reads `deal_data` at `expected_revision`, builds the snapshot with the
  calc package, and persists it.
- **Rationale:** `make_snapshot` already shows the shape; the gap is the trust
  boundary [Evidence: `deals.py` stores client `snapshot_payload` and `metrics`
  as-is]. Option A cannot satisfy "reproducible" (requirements section 8).
- **Pros:** integrity, reproducibility. **Cons:** more API surface.
- **Trade-offs:** `/deals/{id}/analyses` and `/decisions` POST stay callable for
  non-evaluation deals only. For evaluation deals every `/deals` write route
  refuses (ADR-9), so a client cannot author a record that History would show as
  authoritative.
- **Risks:** server and display disagree on numbers. Mitigation: ADR-2, the
  Analysis step reads the same engine.
- **Reversibility:** Moderate. **Blast radius:** evaluations API, Vue history.
  **Status:** accepted by owner (2026-12-21).
- **Open questions:** none.

### ADR-2: One verdict engine, `evaluate_assessment`

- **Decision:** Snapshots, decisions, and live evaluation results all use
  `evaluate_assessment` (status `pass` | `fail` | `investigate`) wrapped by a
  new `evaluate_deal_assessment(deal)` that (a) maps a `DealProfile` to a
  `VersionedAssessment`, (b) unions step-level missing fields into
  `missing_fields`, and (c) forces `investigate` when any field is missing.
  `classify_verdict` output (`Pass` | `Caution` | `Fail`) is not stored in new
  snapshots and is not shown. [owner decision 2]
- **Alternatives:** (a) keep both engines and store both (today; they disagree,
  D-1 to D-7); (b) make the legacy engine canonical and drop
  `evaluate_assessment`; (c) merge by patching `classify_verdict` to emit the
  new vocabulary.
- **Rationale:** `evaluate_assessment` already models missing, unavailable and
  not-applicable states and takes targets as inputs [Evidence:
  `verdict_service.py:102-316`]. Legacy returns `0.0` for unknowns [Evidence:
  probes D-3, D-4].
- **Supersedes** slice 1 ADR-6 sentence "used for history snapshots later, not
  for live results": live `results.verdict` and `results.outputs` now come from
  the same engine so the Analysis step, snapshot, and decision cannot disagree.
  `refresh_deal_calculations` stays for derived financing (loan, payment, debt
  service), which feed the assessment.
- **Pros:** one vocabulary, no silent zeros. **Cons:** slice 1 live numbers
  change where legacy was wrong (D-3, D-6); API field `verdict.status` changes
  from `Pass/Caution/Fail` to lowercase `pass/fail/investigate`, and
  `results.missing_fields` is renamed (REQ-DEC-02). This is a breaking change to
  the slice 1 contract that Vue consumes; Vue and `format.ts` change in the same
  slice and the slice 1 spec gets a pointer (Change Impact).
- **Status mapping (legacy `classify_verdict` to new engine).** `Caution` has no
  new equivalent; it is a legacy tier for "no failure, but below a target".

| Legacy status | Condition (code read, `classify_verdict`) | New status | Reason text |
| --- | --- | --- | --- |
| Pass | cash flow >= target and DSCR >= target | `pass` | unchanged intent |
| Fail | cash flow < 0 | `fail` | "Monthly cash flow is negative after debt service." |
| Fail | DSCR < 1.00, cash flow >= 0 | `investigate` (new engine has no DSCR-based fail) | "Missing or invalid inputs" is not used; reason lists the unmet DSCR target |
| Caution | cash flow < target, or 1.00 <= DSCR < target, cash flow >= 0 | `investigate` | reason names which target is unmet |
| Fail | inputs missing | `investigate` | "Missing or invalid inputs: ..." |

  This is a deliberate narrowing: only negative cash flow is `fail`. The
  reasons for `investigate` with nothing missing are added to the engine (today
  it emits none), one per unmet target, with text asserted by tests. Parity
  tests cover status and reasons, not only the seven metrics (REQ-DEC-02).
- **Readers of `deal_data.verdict_outputs`** (grep of `backend/app` and
  `rental_platform`): `evaluation_service.compute_results` (switched to the new
  engine), `analysis_history.make_snapshot` (replaced), `serialization`
  (round-trip only), `verdict_service.refresh_deal_calculations` (writer; kept
  for derived financing). `deal_repo.local_metrics` reads `DealVerdict` columns,
  not this field. The legacy field stays written and frozen; no reader remains
  after this slice.
- **Risks:** regression in slice 1 numbers. Mitigation: parity test (REQ-DEC-02).
- **Reversibility:** Easy (git). **Blast radius:** evaluations results shape,
  `AnalysisStep.vue`. **Status:** accepted by owner.
- **Open questions:** Q-3 (display labels).

### ADR-3: Outdated is revision-based and derived on read

| Option | Pros | Cons | Cost | Complexity | Reversibility |
| --- | --- | --- | --- | --- | --- |
| A. Keep writing `DealVerdict.outdated=True` on every deal update (slice 1 ADR-6) | No change | Mutates history rows; step navigation flips it; snapshots have no flag; flag can drift | Low | Low | Easy |
| B. Derive: `outdated = deal.revision != record.assessment_revision` at read time | History never rewritten; works for snapshots and decisions; one rule | Needs revision to move only on real changes (see below) | Low | Low | Easy |
| C. Content hash of inputs per record | Exact "relevant input changed" semantics | New column or payload hash; criteria hashing; more code | Medium | Medium | Moderate |

- **Decision:** B [owner decision 3]. Applies to analysis snapshots and
  decisions, for new and existing records.
- **What happens to existing behavior:**
  1. `deal_repo.update_assessment_with_revision` and
     `deals.revision-analysis` stop writing `DealVerdict.outdated`.
  2. `DealVerdict.outdated` column stays (no migration). It is never written
     (new rows get the default `False`) and never read; `_decision_dict`
     and the new endpoints compute `outdated` from revisions. Dropping the
     column is Q-5.
  3. `/deals/{id}/verdicts` and `_decision_dict` return the derived value too,
     so the two route families agree.
  4. Slice 1 ADR-6 sentence "each autosave marks existing decision records
     outdated; revisit in the History slice" is superseded.
  5. Existing tests asserting the flag flips on update are rewritten to assert
     the derived value. `test_wizard_analysis_creation.py:192` asserts
     `outdated` true for a decision recorded with `allow_historical`: the repo
     stores `outdated = analysis.assessment_revision != expected_revision` and
     keeps `assessment_revision` of the decision as the analysis revision.
     Derivation `current_revision != assessment_revision` gives the same answer
     only while the deal revision has not moved, so that test is rewritten to
     assert the derived value against a fixture with a known revision. It does
     not "still hold unchanged".
  6. **Derivation per record type** (one fixture each in tests):
     new server-built snapshot: `analysis_snapshots.assessment_revision` (equals
     `payload.source_revision`); new decision: `deal_verdicts.assessment_revision`
     (decision-time revision, because the server builds it at
     `expected_revision`); legacy snapshot and legacy decision: the same
     columns, whatever the client stored. The stored `outdated` column is never
     read.
  7. `current_revision` and the records of one response are read in one
     read transaction.
  8. **Archived evaluations:** Save, Decide, and `PUT` return 409
     `EVALUATION_ARCHIVED`; reads work. (`_load` today does not reject
     archived deals.)
  9. **Revision bumps from other routes:** `PATCH /deals/{id}/status` does
     `revision + 1` and `PUT /deals/{id}` / `revision-analysis` bump too
     [Evidence: `deal_repo`, `deals.py`]. For evaluation deals these write routes
     refuse (ADR-9), so the only bump path is `PUT /evaluations/{id}` with a
     real input change.
- **Revision must mean "calculation-relevant change".** [Evidence, code read:
  `update_assessment_with_revision` always sets `revision = revision + 1`, and
  the Vue store sends `current_step` in the same PUT.] Without a fix, moving
  between steps would mark every decision outdated. **Rule:** `PUT
  /evaluations/{id}` bumps `revision` only when the **user-editable input
  groups** differ: `property_details`, `acquisition_details`, `verdict_inputs`,
  `expense_line_items`, the user-set `capital_markets_details` fields (mode,
  LTV or down payment, rate, term; not loan amount, payment, or debt service),
  and non-derived `other_details` keys excluding `evaluation.current_step`.
  The comparison is `editable_view(stored) != editable_view(after apply_inputs)`,
  taken **before** `refresh_deal_calculations`, and never reads
  `verdict_outputs` or derived financing. This matters on upgrade: D-3 to D-6
  change what `refresh_deal_calculations` writes, so a full-`deal_data` compare
  would mark every existing evaluation outdated on its first PUT. Step-only and
  no-op PUTs still pass the compare-and-swap on `expected_revision`, update
  `current_step` and `updated_at`, store the recomputed derived values, and
  return the unchanged revision. Needs a `bump_revision` flag in the repository
  method. Test: load a row stored with stale `verdict_outputs` and legacy float
  or default fields, send a step-only PUT, assert the revision is unchanged.
- **Pros:** no history mutation; simple. **Cons:** a revision-changing edit
  that is later reverted still reads outdated (the revision moved). Accepted:
  "outdated" means "inputs may differ", not "numbers differ" (Q: none).
- **Risks:** a missed revision bump makes a stale record look current.
  Mitigation: test per input group (property, income, expenses, financing,
  price, repairs) asserting a bump.
- **Reversibility:** Easy. **Blast radius:** decision/snapshot labels only.
  **Status:** accepted by owner.

### ADR-4: Evaluation-scoped routes, not `/deals`

| Option | Pros | Cons | Cost | Complexity | Reversibility |
| --- | --- | --- | --- | --- | --- |
| A. `/api/v1/evaluations/{id}/...` | Matches Vue resource and ownership check (`_load`: non-evaluation deals return 404); one router for the workspace | Parallel to `/deals` | Medium | Low | Easy |
| B. Extend `/deals/{id}/...` | No new prefix | `/deals` routes do not verify the deal is an evaluation; mixes legacy client-payload routes with server-built ones | Medium | Medium | Easy |

- **Decision:** A. New handlers live in `backend/app/routers/v1/evaluations.py`
  (or a sibling module included under the same prefix) and reuse
  `deal_repo` methods. `/deals` read routes keep working; `/deals` write routes
  refuse evaluation deals (ADR-9).
- **Status:** proposed. **Reversibility:** Easy.

### ADR-5: Idempotency via client `operation_id`

- **Decision:**
  1. `operation_id` is validated as a UUID4 (Pydantic `UUID4`); anything else is
     422 `VALIDATION_ERROR`. (Existing `/deals` code only checks `len <= 36`.)
  2. **Stored ids are namespaced per evaluation:** snapshot id =
     `uuid5(deal_id, "snapshot:" + operation_id)`; decision id =
     `uuid5(deal_id, "decision:" + operation_id)`; a decision's snapshot id =
     `uuid5(deal_id, "decision-snapshot:" + operation_id)`. The client id is
     never a primary key. A UUID reused on another evaluation or by another
     owner maps to a different stored id, so there is no collision, no 409, and
     no existence oracle. A same-evaluation reuse with different content is the
     only `IDEMPOTENCY_CONFLICT`.
  3. **Replay rule (new repo save methods, not the `/deals` ones):** look up the
     stored id scoped by `deal_id` (and owner through the deal). If found,
     compare only `deal_id`, `assessment_revision` (= `expected_revision`),
     record type, **normalized** notes, and the **sorted, de-duplicated set** of
     acknowledged codes. Do not compare `payload` or `metrics` (the existing
     `_save_analysis_snapshot` compares `existing.payload != payload`, which
     forces rebuild-before-lookup and falsely conflicts after later edits).
     Match returns the stored record unchanged (HTTP 200, no new activity
     event); mismatch is 409 `IDEMPOTENCY_CONFLICT`.
  4. **Normalization (one function, unit tested):** notes: strip, empty or
     whitespace-only becomes `None`, internal text unchanged; codes: validated
     against the code enum (REQ-DEC-04), de-duplicated, sorted.
  5. **Concurrent same-`operation_id`:** both requests may pass the lookup; the
     insert of the second hits the primary key. The repo catches
     `IntegrityError`, rolls back the nested transaction, and re-runs the lookup:
     replay (200) or conflict (409), never 500.
  6. **Metrics:** the new decision insert passes every metric column
     explicitly, `None` when unavailable. It never relies on the repo's
     `metric_default` (0.0 for non-historical decisions).
- **Alternatives:** server-generated ids (a lost response then yields a
  duplicate record); `Idempotency-Key` header (same effect, new mechanism);
  global ids as in the draft (cross-owner 409 leaks existence).
- **Rationale:** same idempotency intent as the existing repository
  [Evidence: `_save_analysis_snapshot`, `record_decision_with_activity`], with a
  replay rule that does not depend on rebuilding.
- **Risks:** page reload loses a pending id, so a retry after reload may create
  a second snapshot. Accepted (R-5).
- **Reversibility:** Easy. **Status:** proposed.

### ADR-6: Snapshot immutability and content

- **Decision:** A snapshot is an `analysis_snapshots` row: append-only,
  ORM-immutable (A-4). Server-built payloads use **`schema_version: 2`**,
  because the shape is not backward compatible with v1: `warnings` are objects
  (legacy `evaluation.reasons` are strings), `inputs.profile` is dropped and
  `inputs.evaluation` added, and `origin`, `engine_version`, `source_revision`
  are new. Readers branch on `schema_version` and `origin` presence; v1 and
  records without `origin` render through the legacy reader (REQ-DEC-06), and
  `restore_snapshot` is valid for v1 only (documented in its docstring, guarded
  by a version check). Contents are deterministic
  functions of `deal_data` at `source_revision` and the engine version; no
  wall-clock value is inside the payload (timestamps live on the row), so
  rebuilding is reproducible.
- **No `DealVerdict` ORM guard this slice.** The draft added
  `before_update`/`before_delete` rejection to `DealVerdict`; no owner decision
  needs it, and it can break cascade deletes and fixtures that mutate rows
  (moved to the disposition table). After ADR-3 no code path updates the row;
  a test asserts that.
- **`engine_version` storage:** `deal_verdicts` has no such column. For both
  snapshots and decisions it lives in the stored payload (a decision's
  `snapshot_payload` and its linked snapshot). NFR-DEC-07 is read that way.
- **Payload shape (schema_version 2):**

```json
{
  "schema_version": 2,
  "engine_version": "2026.12.2",
  "origin": "save",
  "source_revision": 7,
  "inputs": {
    "evaluation": { "...": "evaluation_service.inputs_view output" },
    "assessment": { "...": "VersionedAssessment fields" }
  },
  "assumptions": {
    "criteria": { "...": "every VersionedAssessment target the engine used, e.g. monthly_cash_flow_target, dscr_target" },
    "purchase_mode": "financed", "expense_mode": "itemized",
    "financing_mode": "LTV %", "vacancy_is_override": false
  },
  "results": { "evaluation": {
    "status": "investigate", "reasons": ["..."], "missing_fields": ["..."],
    "metrics": { "noi": {"state": "available", "value": 25800.0, "unit": "USD/year", "reasons": []} }
  }},
  "availability": { "noi": "available", "dscr": "unavailable" },
  "warnings": [ { "code": "VACANCY_ZERO", "message": "...", "fields": ["vacancy_pct"] } ],
  "missing_fields": ["rent_ready_repairs"]
}
```

  `origin` is `save` or `decision`. `inputs.profile` (full `DealProfile`) and
  `results.verdict_outputs` (legacy) are not stored. `missing_fields` is the
  flat, de-duplicated list in step order (canonical names and step mapping:
  REQ-DEC-02 table); the by-step view is derived on read.
- **Trade-off:** without the full profile, "edit a draft from a snapshot" (a
  later slice) rebuilds inputs from `inputs.evaluation`; that mapping is
  slice 3 work.
- **Status:** proposed. **Reversibility:** Moderate (stored shape).

### ADR-7: Decisions create their own linked snapshot; no migration

- **Decision:** `POST /evaluations/{id}/decisions` saves a snapshot
  (`origin: "decision"`), the decision row, and one `decision_recorded`
  activity event in one transaction. No separate `analysis_saved` event is
  written for it. History lists `origin: "save"` snapshots and all decisions;
  decision-origin snapshots appear only inside their decision.
- **Notes and acknowledged warning codes** are stored in the decision's
  `snapshot_payload` under `decision: {type, notes, acknowledged_warnings}`
  (the column is a free JSON object). **No schema change, so no migration:**
  Alembic head stays at `0001_initial_schema`.
- **If a column is later wanted (Q-4):** add revision
  `0002_deal_verdicts_notes.py` with `down_revision = "0001"`, using
  `op.batch_alter_table` for SQLite, nullable column, with downgrade. `0001`
  is never edited (it is the squashed base and databases exist at that head).
- **Alternatives:** reuse an existing snapshot at the current revision (needs
  an equality check and ties a decision to a possibly older engine version);
  a client-named `analysis_snapshot_id` (client chooses which record to bless).
- **Trade-off:** one extra snapshot row per decision; storage is small.
- **Repository contract** (new method `record_decision_with_snapshot`, and a
  sibling `save_analysis_snapshot_server_built`; both new, the `/deals`-path
  methods are not reused because they require a pre-existing snapshot and
  compare payloads):
  1. Open the nested transaction; CAS first via `_assert_deal_revision` (this
     takes the SQLite write lock).
  2. Read `deal_data` in the same nested transaction, after the CAS. Building
     before the CAS is forbidden.
  3. Build payload and metrics with the calc package; insert snapshot, then
     decision (decision path), then the activity event (`analysis_saved` or
     `decision_recorded`, never both).
  4. Nothing commits until the router commits. Exceptions map to HTTP:
     `RevisionConflictError` to 409 `REVISION_CONFLICT`,
     `IdempotencyConflictError` to 409 `IDEMPOTENCY_CONFLICT`, domain
     validation failures to 422, anything else to 500 with rollback.
  5. Rollback tests inject a failure at each of the three inserts (snapshot,
     decision, activity) and assert zero rows in all three tables. These are new
     tests; `test_wizard_analysis_creation.py` shows the pattern only.
- **Status:** proposed. **Reversibility:** Easy.

### ADR-8: Recorded deviations from north star FR-05

- **Decision:** accept three deviations, owner-accepted 2026-12-22.
  1. Zero rent and zero required expense lines **warn** (FR-05 wording), with
     acknowledgment required for Pursue/Pass. Only `None` (never entered) is
     missing and blocks. Reason: the model stores `0.0` defaults, so a zero is
     treated as entered and flagged (Q-2).
  2. "A valid cash or financed purchase choice" is satisfied by a fixed
     `financed` mode; all-cash is deferred (slice 1 constraint, `LtvPct ge=1`).
  3. "Explicitly entered" cannot be enforced for float fields until fields are
     nullable (later slice). The snapshot instead records the full criteria set
     in `assumptions.criteria`, covering FR-05's "criteria" requirement.
- **Alternatives:** (a) nullable fields now (model and storage change, larger
  slice); (b) block zeros (owner rejected: a true 0 would force users to block on a
  valid input).
- **Pros:** matches FR-05; a zero is a valid entry. **Cons:** a decision can be
  recorded on a silent `0.0` default; the warning and acknowledgment gate are
  the only protection. **Risks:** R-9. **Reversibility:** Easy.
- **Pointer:** a note is added under north star FR-05 pointing here (Change
  Impact). **Status:** accepted by owner (2026-12-22).

### ADR-9: `/deals` write routes refuse evaluation deals

- **Problem [Evidence: `deals.py`]:** `POST /deals/{id}/decisions` stores a
  client-authored `pursue` with `missing_fields=[]`, `snapshot_payload` and
  `metrics` as-is; `PUT /deals/{id}` can overwrite `deal_data` and delete
  `other_details.evaluation` (the evaluation then 404s or breaks
  `deal_from_record`); `PATCH /deals/{id}/status` and `/revision-analysis` bump
  revision, so they outdate every record. `deprecated=True` is only a flag.
- **Options:**

| Option | Pros | Cons | Cost | Complexity | Reversibility |
| --- | --- | --- | --- | --- | --- |
| A. Flag only (`deprecated=True`) | None | Owner decision 1 defeated | Low | Low | Easy |
| B. Refuse writes on deals that carry `other_details.evaluation` (409 `EVALUATION_MANAGED`); other deals unchanged | Closes the bypass; existing tests on non-evaluation deals keep passing | One guard function on seven routes | Low | Low | Easy |
| C. Remove the `/deals` write routes | Smallest surface | Breaks existing tests and any non-evaluation deal use | Medium | Medium | Hard |

- **Decision:** B. A shared dependency `reject_if_evaluation(deal)` guards
  `PUT /deals/{id}`, `PATCH /deals/{id}/status`, `POST /deals/{id}/analyses`,
  `POST /deals/{id}/decisions`, `POST /deals/{id}/revision-analysis`, and
  archive/delete if present. Reads stay open.
- **Provenance:** server-built records carry `origin` (and `schema_version: 2`);
  History shows any record without it as "Client-supplied, unverified", with no
  Pursue/Pass authority styling, and never merges it into decision counts.
- **Status:** accepted by owner (2026-12-22). **Blast radius:** `/deals` tests
  that use evaluation-created deals (expected none; plan Task 1 greps).


**Confidence:** High on ADR-1, ADR-2, ADR-3 (owner decisions, code read).
Medium on ADR-5 replay semantics (needs the concurrency tests), ADR-7
(storing notes in JSON is a choice, Q-4), and ADR-8/ADR-9 (need owner
sign-off).
**Unknowns:** behavior under SQLite concurrent writers in local mode is only
partly covered by existing race tests.

## Defect Register: calc package

All reproduced 2026-12-22 with `.venv/bin/python` from the repo root,
read-only. The probes are re-runnable as failing tests: plan Task 2 commits
each as a failing test first and the register cites those test names.
Fixture "base": price 300000, rent 3000/month, taxes 3000, insurance 1200,
management 200/month, maintenance 150/month, 75% LTV, 7.5%, 30 years, 3%
closing, repairs 0, address and state set. Every defect is fixed test-first:
a failing test is committed and shown failing before the fix.

| ID | Defect | Reproduced evidence [Evidence] | Expected behavior | Test (name, location) |
| --- | --- | --- | --- | --- |
| D-1 | Step-level missing fields do not gate status | Base with address and state blank: `evaluation.status` = `pass`, `evaluation.missing_fields` = `[]`, `snapshot.missing_fields` = `['address','state']`, legacy `Fail`. Insurance None (required on the expenses step; zero warns, not missing): `pass` while snapshot lists `annual_insurance` | `evaluate_deal_assessment` unions step-level missing fields; any missing means `investigate` and reason "Missing or invalid inputs: ..." | `tests/test_verdict_workflow.py::test_status_investigate_when_step_fields_missing` (parametrized: address, state, sq_ft, year_built, insurance None) |
| D-2 | Two vocabularies in one snapshot | `results.evaluation.status` = `pass`, `results.verdict_outputs.verdict_status` = `Pass` (also `Caution`); backend defaults `verdict_status` to `metrics.get("status", "investigate")` | New snapshots contain only `pass`/`fail`/`investigate`; no `verdict_outputs` key | `tests/test_analysis_history.py::test_snapshot_has_single_status_vocabulary` |
| D-3 | No-debt monthly cash flow is 0.0 (and DSCR shown as 0) | Down Payment $ = price (loan 0, debt service 0): NOI 25800.0, `monthly_cash_flow` 0.0, `dscr` 0.0 (expected 2150.0 and unavailable). Reachable through the API (slice 1 allows `down_payment` up to `Money`, so equal to price) | `evaluate_deal_verdict`: cash flow = NOI/12 when debt service is 0; DSCR state `not_applicable` with reason "No debt service" (the engine already has this state for cash purchases), so the UI can render "no debt" (slice 1 Financing AC, ~line 262) instead of 0. The financing-step rule (`loan_amount` and `annual_debt_service` > 0) still reports these missing, so status is `investigate`; the Analysis step shows "Incomplete: financing" and labels cash flow "provisional" | `test_verdict_workflow.py::test_cash_flow_without_debt_uses_noi` |
| D-4 | Zero or negative denominators return 0.0 | `calculate_dscr(100, 0)` = 0.0; `calculate_cap_rate(100, 0)` = 0.0; `calculate_cash_on_cash(100, 0, 0)` = 0.0; `calculate_dscr(-5000, -1)` = 0.0. Existing tests `tests/test_underwriting.py:51-53` assert 0 | Return `None` ("unavailable") for price <= 0, debt service <= 0, invested cash <= 0; callers (`evaluate_deal_verdict` only) propagate `None`. Re-exported by `rental_platform/services/__init__.py`. Existing assertions of `0`/`0.0` for non-positive denominators (grep of `tests/` and `backend/tests/`): `tests/test_underwriting.py:51-53` (3) and `tests/test_service_gap_coverage.py:114,127,140` (3 parametrized tests, 2 cases each). All change to `is None`. `test_service_gap_coverage.py:118` (`noi=0`, valid price) stays `0.0` | `tests/test_underwriting.py`, `tests/test_service_gap_coverage.py` (updated asserts + negative-denominator cases) |
| D-5 | Zero rent treated as present | `monthly_rent=0`: `evaluate_assessment` gives `fail`, missing `[]`, reason "Monthly cash flow is negative after debt service."; step rule and legacy say rent missing | `monthly_rent` None is missing `monthly_rent` (status `investigate`); `monthly_rent=0` is entered, raises `RENT_ZERO`, and the step rule matches `evaluate_assessment` (ADR-8) | `test_verdict_workflow.py::test_zero_rent_is_missing`, `test_zero_rent_warns` |
| D-6 | `rent_ready_repairs` (and closing costs) None handled as 0 on one path | Repairs None: legacy `total_cash_required` = 84000.0, CoC = 8.24; `evaluate_assessment` marks them unavailable and lists `rent_ready_repairs` missing; `is_complete()` is `True` while the snapshot lists it missing. Closing costs `else 0.0` in `evaluate_deal_verdict:402-404` [code read; unreachable via API because refresh sets it] | Legacy path yields `None` total cash and CoC when repairs or closing costs are None. `get_missing_fields_for_step("property", deal)` in `verdict_service.py` gains `rent_ready_repairs is None` (it has no repairs rule today). `evaluation_service.is_complete` therefore flips to false for existing evaluations without repairs; Home "incomplete" count and the `/evaluations` list change with it (decided, Q-1 closed). The field already lives on the Property step in `stepFields.ts` | `test_verdict_workflow.py::test_missing_repairs_makes_total_cash_unavailable`, `backend/tests/test_evaluations_api.py::test_incomplete_until_repairs_entered`, `test_is_complete_flips_when_repairs_missing` |
| D-7 | Thresholds hard-coded in `classify_verdict` | `classify_verdict(100, 1.3)` gives `Caution` and has no target parameters | **Deferred.** After ADR-2 nothing stores or displays `classify_verdict`; fixing it is dead-code work no owner decision needs. Listed in the disposition table | none this slice |

**Not defects, recorded as constraints:** `make_snapshot` hardcodes
`purchase_mode="financed"` and `expense_mode="itemized"`; that matches slice 1
(all-cash deferred, API rejects 0% LTV, `LtvPct ge=1`). Cash snapshots are a
later slice. A lead that `refresh_deal_calculations` overwrites
`closing_costs_explicit` values was **not confirmed**; in the evaluations flow
closing costs are always percent-derived, so it is excluded.

**Fix order:** D-4 and D-3 first (they feed the rest), then D-5, D-6, D-1,
D-2. Bump `ENGINE_VERSION` to `2026.12.2` because outputs change.

**Confidence:** High on D-1 to D-5 (reproduced). Medium-High on D-6
(repairs reproduced; closing-costs branch by code read only).

## Functional Requirements

Common conventions: base path `/api/v1/evaluations/{evaluation_id}`; response
envelope `{success, data, error}`; all endpoints require
`Depends(get_current_user)` (local mode: credential or `local_auth_disabled`,
same as slice 1); a missing, foreign, or non-evaluation id returns 404
`Evaluation not found`. Timestamps are ISO-8601 UTC with `Z`.

### REQ-DEC-01: Save analysis (server-built snapshot)

- Behavior: `POST /analyses`, body `{expected_revision: int` in 1..2147483647`,
  operation_id: UUID4}` (extra fields forbidden). The server verifies the
  revision, builds the ADR-6 payload with `origin: "save"`, stores snapshot
  and `analysis_saved` activity atomically. It does not bump `revision`.
- Response `200`, `data: AnalysisSnapshotDetail` (below). Replay per ADR-5.
- Errors: 404; 409 `REVISION_CONFLICT` `{deal_id, expected_revision,
  current_revision}`; 409 `IDEMPOTENCY_CONFLICT`; 409 `EVALUATION_ARCHIVED`;
  409 `SNAPSHOT_LIMIT` (soft cap of 500 snapshots per evaluation, accepted-risk
  bound for R-7); 422 `VALIDATION_ERROR`.
- Saving is allowed for incomplete evaluations; the snapshot records
  `missing_fields` and status `investigate`.
- Acceptance criteria:
  - The stored payload equals the builder output for the stored `deal_data`;
    sending extra body keys (inputs, results) is rejected with 422.
  - Two saves at one revision create two snapshots; neither changes `revision`.
  - A retry with the same `operation_id` returns the same record and adds no
    second event.
  - A snapshot never contains `verdict_outputs` or Title-case statuses.
  - Concurrent saves with one `operation_id` yield one record and no 500
    (ADR-5).

### REQ-DEC-02: Single engine and defect fixes

- Behavior: implement `evaluate_deal_assessment(deal) -> VersionedEvaluation`
  and `build_snapshot_payload(deal, origin, revision, engine_version)` in
  `rental_platform/services/` (framework-free). `evaluation_service.
  compute_results` returns `verdict` and `outputs` from this engine;
  `financing` and `annual_operating_expenses` keep their current sources.
  `results.outputs.*` is `null` when the state is not `available`, and
  `results.output_states` gives each metric's state (`available`,
  `unavailable`, `not_applicable`) so Vue renders "no debt" for DSCR when
  debt service is 0 and "unavailable" otherwise.
  Defects D-1 to D-6 fixed.
- **Slice 1 detail contract changes (breaking, all in this slice):**
  `results.verdict.status` lowercase (ADR-2); `results.outputs` nullable;
  `results.output_states` added; `results.missing_fields` (a dict by step in
  slice 1) is **renamed `missing_fields_by_step`**. One name per shape across
  all endpoints: `missing_fields` is always a flat list of canonical names,
  `missing_fields_by_step` is always the dict. `GET`/`PUT /evaluations/{id}`
  gain a `response_model`, because their shape changes here; `schema.d.ts` is
  regenerated and Vue updated.
- **Canonical field names** (each flat name maps to exactly one step and one
  UI label from `stepFields.ts`; a test asserts every name the assessment or
  step rules can emit is in this table):

| Name | Step | Source |
| --- | --- | --- |
| `address`, `state`, `sq_ft`, `year_built`, `purchase_price`, `rent_ready_repairs` | property | step rule (repairs per D-6) |
| `monthly_rent`, `vacancy_pct` | income | step rule (rent missing only when None, ADR-8) |
| `annual_property_taxes`, `annual_insurance`, `monthly_property_management`, `monthly_maintenance_reserve`, `monthly_hoa` (Condo/Townhome), `monthly_owner_paid_utilities`, `monthly_other_expenses`, `expense_items` | expenses | step rule (only None or negative is missing; zero warns) |
| `loan_amount`, `monthly_payment`, `annual_debt_service`, `closing_costs`, `annual_interest_rate_pct`, `term_years` | financing | step rule |

  Assessment names not in the table are an error caught by that test. Flat
  order: property, income, expenses, financing, then field order within a step.
- Acceptance criteria:
  - Parity: for 5 complete fixtures (house, condo with HOA, high vacancy,
    large price, boundary cash flow 300.00 and DSCR 1.20) the seven metrics
    from the new engine equal the slice 1 legacy values within 1e-9, and
    status and reasons match the ADR-2 mapping table, with one fixture per
    legacy `Caution` case (cash flow below target; DSCR between 1.00 and target)
    asserting `investigate` and the reason text.
  - Fixtures with missing, zero-rent, zero-price, and zero-debt inputs return
    `null` metrics, never 0.0.
  - Status boundaries: cash flow exactly equal to target and DSCR exactly equal
    to target give `pass`; just below give `investigate`; negative cash flow
    with all inputs present gives `fail`.
  - `make_snapshot` is replaced or delegates to the builder; the old
    `restore_snapshot` is kept for v1 payloads only (version guard), unused
    (restoring is a later slice), and its tests continue to pass.

### REQ-DEC-03: Decision readiness

- Behavior: `GET /decision-readiness` returns, from stored `deal_data`:
  `{revision, status, reasons[], missing_fields[], missing_fields_by_step
  {property, income, expenses, financing} (same shape as
  `results.missing_fields_by_step`), warnings[{code, message, fields[]}],
  decisions{pursue{allowed, blocked_by[]}, pass{...},
  investigate_further{allowed: true}}, latest_decision: DecisionSummary|null}`.
  The Decision step renders this response and applies no rule of its own.
- Rules (mirror backend `INCOMPLETE_DECISION` and FR-05):

| Rule | Pursue / Pass | Investigate further |
| --- | --- | --- |
| Any missing field (positive price, rent entered (0 allowed, warns), required expenses entered (0 allowed, warns), rent-ready repairs entered, valid financing, address, state, sq ft, year built) | Blocked | Allowed; missing fields shown and stored |
| Purchase mode | Always `financed` this slice (all-cash deferred) | same |
| Explicit-zero warnings (non-blocking) | Must be acknowledged | Shown, no acknowledgment needed |
| Assessment status `fail` or `investigate` with nothing missing | Allowed, status shown (a decision is distinct from the assessment) | Allowed |

- No-debt evaluation: financing-step rule reports `loan_amount` and
  `annual_debt_service` missing, so Pursue/Pass are blocked and the Analysis
  step shows "Incomplete: financing" (D-3).
- Deviations from FR-05 are recorded in ADR-8 (owner sign-off).
- Warning codes: `VACANCY_ZERO` (vacancy 0%), `REPAIRS_ZERO` (repairs
  explicitly 0), `OPTIONAL_EXPENSES_ZERO` (HOA, owner-paid utilities, other all
  0 for a non-condo/townhome), `RENT_ZERO` (monthly rent 0), and
  `REQUIRED_EXPENSE_ZERO` (a required expense line 0). Zero rent and zero
  required expenses are entered values, not missing fields (D-5, ADR-8); only
  `None` is missing.
- Acceptance criteria: each rule has a service-level test; the response
  contains no value Vue must compute.

### REQ-DEC-04: Record decision

- Behavior: `POST /decisions`, body `{decision_type: "pursue" | "pass" |
  "investigate_further", expected_revision (1..2147483647), operation_id
  (UUID4), notes?: str (max 2000; normalized per ADR-5; control characters other
  than newline and tab rejected with 422), acknowledged_warnings?: str[]
  (max 10 items, each in the warning-code enum; unknown code is 422)}`, extra
  forbidden. A code that is valid but not currently in readiness is ignored
  and not stored. Order of checks: 404, 409 `EVALUATION_ARCHIVED`, replay
  (ADR-5), 409 `REVISION_CONFLICT`, 409 `SNAPSHOT_LIMIT`, 422
  `INCOMPLETE_DECISION`, 422 `WARNINGS_NOT_ACKNOWLEDGED`. One transaction writes snapshot
  (`origin: "decision"`), decision (`verdict_status` = lowercase evaluation
  status; metric columns from the evaluation, `None` for unavailable, never
  0.0), and one `decision_recorded` event. Response `200`, `data:
  DecisionDetail`.
- Error bodies: `INCOMPLETE_DECISION` carries `missing_fields[]` (flat) and
  `missing_fields_by_step`; `WARNINGS_NOT_ACKNOWLEDGED` carries `warnings[]`.
- Acceptance criteria:
  - Pursue and pass with any missing field return 422 and write nothing.
  - Investigate further with missing fields succeeds and stores the list.
  - Missing, unknown, or lowercase-variant `decision_type` returns 422
    `VALIDATION_ERROR` (Pydantic `Literal`).
  - A decision cannot reference a client-supplied snapshot or payload.
  - Activity event, snapshot, and decision exist together or not at all
    (failure-injection test at each of the three inserts, ADR-7 contract).
  - No metric column is 0.0 when the metric is unavailable (test asserts
    `None`).
  - Concurrent decisions with one `operation_id` yield one record and no 500.
  - The same `operation_id` on another evaluation or by another owner creates an
    independent record or 404s; it never returns 409 or reveals existence.

### REQ-DEC-05: Derived outdated and revision rule

- Behavior: every snapshot and decision read returns `source_revision`,
  `current_revision`, and `outdated = source_revision != current_revision`
  (ADR-3). `PUT /evaluations/{id}` bumps revision only on calculation-relevant
  change.
- Acceptance criteria:
  - Edit price, rent, any expense, any financing field, repairs, state, or
    asset type: revision +1, prior records read `outdated: true`.
  - Change step only, or send a no-op PUT: revision unchanged, records stay
    current, `current_step` updated, `expected_revision` still enforced
    (stale value returns 409).
  - Saving or deciding does not change `revision`.
  - New records never have `DealVerdict.outdated` written to `True`.
  - A duplicate evaluation starts with no history: its History and Activity
    lists are empty (assert both; records and events are keyed by the new
    `deal_id`).
  - Outdated is derived per ADR-3 item 6, with one fixture each for
    server-built snapshot, server-built decision, legacy snapshot, and legacy
    `allow_historical` decision.
  - Save and Decide on an archived evaluation return 409
    `EVALUATION_ARCHIVED`.
  - A step-only PUT on a row stored with stale `verdict_outputs` does not bump
    the revision (ADR-3).
  - A PUT with `current_step='decision'` does not bump the revision.

### REQ-DEC-06: History endpoints

- `GET /history?limit=50&offset=0` (`limit` 1..100): merged newest-first list
  of `HistoryEntry {kind: "analysis"|"decision", id, evaluation_id, created_at,
  source_revision, outdated, status, missing_count, decision_type|null,
  snapshot_id, provenance: "server"|"client_supplied", legacy_status|null}`
  plus `{limit, offset, has_more, next_offset}`. Sort key
  `(created_at desc, kind, id desc)`; ties are arbitrary but stable.
  Decision-origin snapshots are excluded as entries (`snapshot_id` links them).
- **Algorithm (A-5 scale):** fetch `offset + limit + 1` rows from each of
  `analysis_snapshots` and `deal_verdicts` (or all of them), classify each
  snapshot, drop decision-linked snapshots, merge, sort, then slice
  `[offset : offset + limit]`; `has_more` is "more than `limit` remain after the
  offset". Filtering happens before slicing, never after per-table paging. A
  snapshot is decision-linked if `payload.origin == "decision"` **or** any
  decision references it through `analysis_snapshot_id` (this covers legacy
  snapshots that have no `origin`, so they never appear twice). Test with
  decision-linked snapshots sitting on page boundaries.
- **Status vocabulary:** `status` is `pass|fail|investigate` or `null`. A
  legacy value outside that set (`Pass`, `Caution`, `Fail`) yields
  `status: null` and `legacy_status` carrying the raw text; it is shown as
  "Legacy status: Caution". Assessment and decision vocabularies never share
  fields (REQ-DEC-13). Test per legacy value.
- **Timestamps:** one helper `to_utc_z(dt)` localizes naive datetimes as UTC;
  it is used for sort keys and serialization (NFR-DEC-09).
- `GET /analyses/{snapshot_id}`: `AnalysisSnapshotDetail {id, evaluation_id,
  created_at, source_revision, current_revision, outdated, origin, payload}`.
  Works for decision-origin snapshots too.
- `GET /decisions/{decision_id}`: `DecisionDetail {id, evaluation_id,
  decision_type, notes, acknowledged_warnings[], status, missing_fields[],
  created_at, source_revision, current_revision, outdated, snapshot_id}`.
- Errors: 404 `Analysis snapshot not found`, 404 `Decision not found`
  (also for records of another evaluation or owner).
- Acceptance criteria:
  - Records of another evaluation under the same owner return 404.
  - Records written through the legacy `/deals` routes (existing rows) appear
    with `provenance: "client_supplied"`, unavailable fields shown as `null`,
    never invented (REQ-UI-05 last item), and are labeled "Client-supplied,
    unverified" (ADR-9). One fixture per payload shape (v1 legacy, v2 server).
  - Merge is in process with a `shortcut:` comment; ordering is stable across
    pages.

### REQ-DEC-07: Activity per evaluation

- `GET /activity?limit=50&offset=0`: items `{id, evaluation_id, created_at,
  event_type: "analysis_saved"|"decision_recorded"|"status_changed",
  source_record_id, old_status, new_status}` plus paging fields. Backed by
  `deal_repo.list_activity_events(deal_id=...)`, which already supports the
  filter [Evidence]. The global `/api/v1/activity` stays unchanged.
- `status_changed` events cannot be produced for evaluations this slice (status
  writes refuse, ADR-9, and there is no status UI); the type stays in the enum
  for contract completeness and renders "Status changed" **without a link**,
  because its `source_record_id` is an operation id, not a record.
- Acceptance criteria: events from other evaluations are excluded; ordering is
  `created_at desc, id desc` (arbitrary but stable on ties, ids are uuid5); a
  save and a decision each produce exactly one event.

### REQ-DEC-08: Typed contract

- Every new route and `GET`/`PUT /evaluations/{id}` (shape changes, REQ-DEC-02)
  declare `response_model` using a generic `ApiEnvelope[T]`. Other slice 1
  routes are untouched. The `/deals` client-payload POSTs get `deprecated=True`
  plus the ADR-9 guard. `frontend/scripts/dump-openapi.py` regenerates
  `schema.d.ts`; new client functions use generated response types, no
  hand-written duplicates.
- Acceptance criteria: OpenAPI contains the schemas for every shape in this
  spec; `tsc` passes; a backend test asserts each new route's response
  validates against its model; the error envelope is documented. An OpenAPI
  snapshot test is optional and not required.

### REQ-DEC-09: Save analysis UI

- Behavior: "Save analysis" button on the Analysis step (and in the Decision
  step header). Click flow: `await store.flush()`; if status is `failed` or
  `conflict`, stop and show the existing save-status guidance ("Not saved,
  retry" or the conflict prompt) without calling the API; otherwise `POST
  /analyses` with `store.revision`.
- Acceptance criteria:
  - The button is disabled with a visible reason while status is `dirty` or
    `saving` is being flushed, during its own request, and on conflict.
  - Success shows "Analysis saved at HH:MM" in a live region with a link to
    the snapshot; failure shows the API message and a Retry that reuses the
    same `operation_id`; 409 `REVISION_CONFLICT` shows "This evaluation
    changed elsewhere" with Reload (uses `reloadFromServer`).
  - The label states what is saved: "Saves a read-only copy of the current
    inputs and results."
  - Disclaimer (REQ-DEC-13) present.

### REQ-DEC-10: Investment Decision step

- Behavior: sixth step `decision` after `analysis` (`STEPS` in
  `backend/app/models/schemas/evaluations.py` and `frontend/src/steps.ts` gain
  `decision`; `FIELDS` excludes it like `analysis`; `_MISSING_STEPS` is
  unchanged). Existing rows with `current_step='analysis'` stay valid and
  resume at Analysis; Home "resume" links use the stored `current_step`, so
  `decision` is a resume target once saved. `StepNav` and the progress bar show
  six steps; the slice 1 AC that counts five steps is amended (Change Impact). Content from `GET
  /decision-readiness`: assessment status with reasons, missing fields grouped
  by step with a link to that step, warnings with acknowledgment checkboxes,
  notes textarea (2000 character counter), three decision buttons, latest
  decision card.
- Acceptance criteria:
  - Pursue and Pass are `aria-disabled` with an associated text reason when
    `allowed` is false; Investigate further is always enabled.
  - Missing-field list is actionable: each item names the field and links to
    its step. Labels come from `stepFields.ts`.
  - Pursue and Pass require every returned warning checked before submit;
    unchecked submit is prevented and the server also enforces it.
  - After success the latest decision card shows type, time, notes, and the
    outdated label if applicable; the form resets with a new `operation_id`.
  - Errors: 422 `INCOMPLETE_DECISION` re-renders the gap list from the error
    body; 409 as in REQ-DEC-09; failure never shows "recorded".
  - "Save analysis" (step header) and "Record decision" both flush first, then
    check `status`; each has its own request state (idle, sending, success,
    error) and each button is disabled while either is sending, so the two
    actions cannot overlap.
  - Gating Pursue/Pass on "every warning checked" is UI interaction logic, not
    money, status, or completeness; the server enforces the same rule.
  - The step reads the status text from the API; it displays no figure Vue
    computed.

### REQ-DEC-11: History tab and snapshot view

- Behavior: routes `/evaluations/:id/history` (list) and
  `/evaluations/:id/history/:kind/:recordId` (`kind` is `analyses` or
  `decisions`), `meta.section = 'properties'`. An "Evaluation" tab bar
  (Steps, History, Activity) shows on all evaluation routes.
- Acceptance criteria:
  - List shows newest first, each row labeled Analysis or Decision (text, not
    color alone), time, status, decision type, and an "Outdated" text badge.
    "Load more" uses `next_offset`.
  - Empty state: "No saved analyses or decisions yet" with a Save analysis
    action. Load failure: "Could not load history" with retry, never the
    empty state.
  - Snapshot view is read-only: no inputs, no save. It shows recorded
    time, source revision, status and reasons, inputs, assumptions
    (targets), metric table (value, unit, explanation from `payload`,
    unavailable rendered as "unavailable"), warnings, missing fields, and the
    estimate disclaimer. When outdated it shows "Outdated: inputs changed after
    this was recorded. Open the current evaluation" linking to the steps.
  - A legacy or partial record renders the fields it has and labels the rest
    "unavailable".
  - Loading a decision view also loads its linked snapshot.

### REQ-DEC-12: Activity timeline

- Behavior: `/evaluations/:id/activity` lists events with text labels
  ("Analysis saved", "Decision recorded", "Status changed"), time, and a
  link to the record. Pagination as in REQ-DEC-11.
- Acceptance criteria: empty state "No activity yet"; failure state with
  retry; linked record 404 shows "This record is unavailable".

### REQ-DEC-13: Labels, estimate disclaimer, vocabulary

- Assessment status labels are presentation only: `pass` "Meets criteria",
  `fail` "Fails criteria", `investigate` "Needs review" (Q-3). Decision labels:
  "Pursue", "Pass", "Investigate further". The two sets never share a word, so
  assessment "pass" cannot be read as decision "Pass" (R-6).
- Acceptance criteria: the existing `data-testid="disclaimer"` text appears on
  the Analysis, Decision, and snapshot views; no copy claims guaranteed
  returns or legal, tax, or investment advice; `AnalysisStep` and
  `format.ts` display only API values.

### REQ-DEC-14: Autosave interaction

- Behavior: Save analysis and Record decision always `flush()` first, then
  check `status`. They never run while `dirty`, `saving`, `failed`, or
  `conflict`. They use `store.revision` after the flush. Neither action
  changes `store.revision` (REQ-DEC-05); the History tab does not edit, so it
  needs no flush, but leaving the step view flushes as today.
- Acceptance criteria (unit and e2e): edit, immediately click Save analysis
  gives a snapshot containing the edit; failed autosave blocks the action and
  the draft is kept; conflict blocks the action; Save then edit then History
  shows the snapshot "Outdated"; navigating steps without edits does not mark
  anything outdated.

## Non-Functional Requirements

### NFR-DEC-01: Atomicity and failure behavior

- Snapshot plus activity (save), and snapshot plus decision plus activity
  (decision), commit in one transaction under the ADR-7 repository contract
  (CAS first, read `deal_data` after, insert, router commits). Acceptance:
  failure injected at the snapshot, decision, and activity inserts each leaves
  zero rows in all three tables. A failed request never returns success.

### NFR-DEC-02: Restart persistence

- Snapshots, decisions, activity, and derived outdated values survive a backend
  restart. Acceptance: e2e as in slice 1 `restart.spec.ts`: save, decide, edit,
  restart uvicorn, History shows identical records and outdated labels.

### NFR-DEC-03: Performance (same budgets as slice 1)

- Initial load < 2 s; interaction < 200 ms; save analysis, record decision,
  readiness, and history page of 100 entries each < 500 ms server round trip
  on the recorded developer machine. Results appended to a new "Appendix B".

### NFR-DEC-04: Accessibility

- Visible labels; errors tied to fields; save/decision outcome in live
  regions; outdated and status never color-only; keyboard-only completion of
  save, decide, open history, open snapshot; axe (wcag2a, wcag2aa, wcag21a,
  wcag21aa, wcag22aa) finds no violations on `decision`, `history`, snapshot
  view, `activity`, including empty, error, conflict, and blocked states; no
  axe rule disabled.

### NFR-DEC-05: No money math in Vue

- Vue computes no financial value, status, completeness, outdated flag, or
  delta; it formats API values. Acceptance (gate chosen): a Vitest test
  `src/__tests__/noMoney.spec.ts` scans `frontend/src/**/*.{ts,vue}` (excluding
  `format.ts` and an explicit allow-list file) for arithmetic operators applied
  to the generated money-field names, and fails with file and line; plus code
  review.
  Floats stay in the calc layer (slice 1 ADR-5).

### NFR-DEC-06: Security baseline

- Every new route is owner-scoped (cross-owner and non-evaluation ids return
  404); bodies use `extra="forbid"`; `notes` max 2000 characters and rendered
  as text (no `v-html`); errors and logs contain no payloads, notes, or
  credentials; no new route serves files; OWASP A01 (IDOR) and A04 (trusting
  client-built records) are addressed by tests below.

### NFR-DEC-07: Immutability and traceability

- No update or delete path exists for snapshots, decisions, or activity
  (ORM guards plus test). Every record stores `engine_version` (in the
  payload, ADR-6) and `source_revision`.

### NFR-DEC-08: Observability (optional hardening, not gating)

- One structured log line per save, decision, and rejected decision:
  `event`, `evaluation_id`, `record_id`, `source_revision`, `decision_type`,
  `outcome` (`ok`, `replay`, `revision_conflict`, `incomplete`,
  `warnings_unacknowledged`, `idempotency_conflict`), `duration_ms`. No
  payload, notes, or amounts. Frontend: failures surface in the UI; no
  analytics. Runbook hook: a snapshot with a mismatched `engine_version` is
  expected after a calc change and is displayed with its recorded version.

### NFR-DEC-09: Time and serialization

- New responses serialize `created_at` as timezone-aware UTC. `DealVerdict.
  computed_at` and `Deal.updated_at` can be naive [Evidence: models, SQLite].
  A single helper `to_utc_z(dt)` localizes naive values as UTC (never
  converts), and is used for both serialization and sort keys, because
  comparing naive and aware datetimes raises `TypeError`. Tests: all timestamps
  in new responses end with `Z`; a History fixture mixing a naive
  `computed_at` and an aware `created_at` sorts without error.

**Confidence:** High on NFR-DEC-01, 02, 05, 07 (mechanisms exist). Medium on
NFR-DEC-03 (not yet measured) and NFR-DEC-05 gate form.

## Failure Modes and Recovery

| Failure | Effect | Handling |
| --- | --- | --- |
| Autosave failed or conflict when Save or Decide clicked | Stale or unsaved data would be snapshotted | Action blocked client-side; server only reads stored data, so it can never snapshot unsaved edits |
| Edit from another tab between flush and POST | Revision mismatch | 409 `REVISION_CONFLICT`; nothing written; Reload prompt |
| Response lost after commit | Client unsure | Retry same `operation_id`; replay returns the record (ADR-5) |
| Reload while a request is pending | `operation_id` lost | Retry creates a second record; both valid and visible (R-5) |
| Activity insert fails | Partial write risk | One transaction; rollback test |
| Calc change after records exist | Old snapshots show old numbers | By design; `engine_version` shown; never recomputed |
| Legacy record with missing keys | Render crash | View renders available keys, labels rest "unavailable" |
| History list partial failure | Wrong empty state | Error state with retry (REQ-DEC-11) |
| Client calls `/deals` write routes on an evaluation | Forged record or lost `evaluation` metadata | 409 `EVALUATION_MANAGED` (ADR-9) |
| Concurrent same `operation_id` | Second insert hits primary key | Catch `IntegrityError`, re-lookup, replay or 409 (ADR-5) |
| First PUT after upgrade | Derived values differ from stored | Revision compares editable inputs only (ADR-3) |

## Security and Trust Boundaries

- **Trust boundary:** the browser is untrusted for record content. It supplies
  intent (decision type, notes, acknowledged codes, ids). Inputs are the
  stored `deal_data`, validated by slice 1 Pydantic models.
- **Authentication:** unchanged (local credential or `local_auth_disabled`);
  hosted mode unchanged and out of scope.
- **Data classification:** property addresses and financial inputs are
  personal financial data [Assumption]; notes are free text and may contain
  anything the user types.
- **Attack surface:** six new read endpoints and two new write endpoints;
  no file or admin interface.
- **Least privilege:** read endpoints cannot create records; write endpoints
  cannot modify inputs or records.
- **Over-broad access closed:** the `/deals` write routes refuse evaluation
  deals (ADR-9, OWASP A04/A01). Plain (non-evaluation) deals keep the legacy
  client-payload routes; History labels any unmarked record "client-supplied,
  unverified".
- **Existence oracle:** `operation_id` is namespaced per evaluation (ADR-5), so
  another owner's id yields no 409.

## Errors, Data, and State

- Error envelope as slice 1. New codes: `REVISION_CONFLICT`,
  `IDEMPOTENCY_CONFLICT`, `INCOMPLETE_DECISION`, `WARNINGS_NOT_ACKNOWLEDGED`,
  `VALIDATION_ERROR` (existing), 404 as string detail (`HTTP_404`).
- Pinia: new `stores/history.ts` and `stores/decision.ts` in the existing
  setup-store style; they do not touch the save chain in
  `stores/evaluation.ts`. They read `evaluation.revision` and call `flush()`.
- **Data model changes:** none. No new table, no new column, **no Alembic
  migration**; head remains `0001_initial_schema`. A later column (Q-4, Q-5)
  would be revision `0002` (never edit `0001`).
- Existing `deal_verdicts.outdated` is dormant (ADR-3).
- Payload `schema_version: 2` for server-built snapshots; v1 and `origin`-less
  records go through the legacy reader (ADR-6). No stored data is rewritten.

## Financial Constraints

- Formulas: none added. D-3 and D-4 change edge-case handling only (unknown
  becomes `None`, no-debt cash flow is NOI/12). Boundary behavior is covered
  by tests.
- Units and periods: carried from `EvaluationValue.unit` (`USD/year`,
  `USD/month`, `ratio`, `percent`, `USD`) into the snapshot and shown.
- Defaults and benchmarks: targets 300 USD/month and DSCR 1.20 are existing
  `VersionedAssessment` defaults, recorded in `assumptions`; not changed.
- Estimate disclaimer: required on every surface that shows results
  (REQ-DEC-13). Status wording never promises returns.

## Testing and Validation

Test-first for every behavior change; commands per AGENTS.md. Baseline in A-1.

**Calc (`pytest tests/`)**
- Defect tests D-1 to D-6 (each shown failing first).
- Parity of new engine versus legacy on complete fixtures.
- Snapshot builder: determinism (same input, same payload, twice), isolation
  from later mutation, `origin` key, no `verdict_outputs`, flat missing list,
  by-step mapping covers every assessment missing name (canonical table test).
- Status boundary and zero/negative denominator cases.

**Backend (`cd backend && pytest tests/`)**
- Save: success, replay, idempotency conflict (same evaluation, different
  content), cross-evaluation and cross-owner id reuse (independent record or
  404, never 409), concurrent same-`operation_id`, revision conflict, archived
  409, extra body keys rejected, non-UUID4 id 422, snapshot unchanged after
  later edit, soft cap.
- Decision: pursue and pass blocked by each missing field class; investigate
  allowed; warning acknowledgment required; invalid type; replay; failure
  injection rollback (activity, decision insert).
- Outdated: derived for snapshots and decisions after each input group edit;
  step-only and no-op PUT do not bump, including a row with stale
  `verdict_outputs`; `PUT current_step='decision'` does not bump;
  `/deals/{id}/verdicts` agrees; per-record-type derivation fixtures (ADR-3).
- `/deals` guard (ADR-9): each guarded write route returns 409
  `EVALUATION_MANAGED` for an evaluation deal and still works for a plain deal;
  no revision bump results.
- History and activity: ordering, paging with decision-linked snapshots on page
  boundaries, owner scoping, evaluation scoping, non-evaluation deal returns
  404, legacy-shaped records render nulls and "client-supplied" provenance,
  legacy status values, mixed naive/aware timestamps.
- Contract: every new response validates against its `response_model`;
  timestamps end in `Z`.
- Immutability: no code path updates `deal_verdicts` after creation (test);
  `AnalysisSnapshot` and `ActivityEvent` guards unchanged.
- Slice 1 regression: existing `test_evaluations_api.py` updated for
  lowercase status and typed models.

**Frontend (Vitest)**: decision store state machine (flush then check status
then post; retry reuses id; id regenerated after success), blocked-state
rendering, warning acknowledgment gating, outdated label, history paging,
conflict handling.

**E2E (Playwright)**: create, fill, Save analysis, edit, History shows
Analysis plus Outdated; Pursue blocked with gap links; fix gaps, record Pursue;
edit, History shows decision Outdated and snapshot read-only with original
inputs; restart backend, same state (NFR-DEC-02); backend-down and conflict
states; axe on all new views; keyboard-only run; timing capture.

## Change Impact

- **Calc package:** `underwriting_service`, `verdict_service`,
  `analysis_history`; tests `test_underwriting.py`, `test_verdict_workflow.py`,
  `test_analysis_history.py` (and the duplicated ports in
  `test_ported_verdict_boundaries.py`).
- **Backend:** `routers/v1/evaluations.py`, `deals.py` (`_decision_dict`,
  revision-analysis, deprecations), `deal_repo.py` (`bump_revision`, no
  `outdated` write, `record_decision_with_snapshot`, server-built save method,
  namespaced ids), `evaluation_service.py`
  (results from the new engine, `ENGINE_VERSION`), `schemas/evaluations.py`
  (`STEPS`, response models), `models/db/deal_verdict.py` (comment only).
- **Frontend:** `steps.ts`, `stepFields.ts` typing, `StepNav`, `AppShell`
  (crumbs), router, `AnalysisStep.vue` (lowercase status, Save), new views and
  stores, `api/client.ts`, regenerated `schema.d.ts`, e2e.
- **Docs:** this spec, the plan `docs/plans/2026-12-22-vue-redesign-slice-2.md`
  (draft), `AGENTS.md` application map (History, decisions; its statement that
  `frontend/` does not exist is stale, since `frontend/` now exists), slice 1
  spec ADR-6 note pointing here, slice 1 disposition rows retargeted (below),
  a pointer under north star FR-05 to ADR-8.
- **Slice 1 spec amendments (pointer notes, content otherwise unchanged):**
  ADR-6 sentence on "mark on every autosave" and "not for live results"
  (superseded); Financing AC "DSCR shown as 'no debt' when debt service is 0"
  (preserved through `not_applicable`, Vue formatter test updated); the AC that
  counts five steps (now six); `results.verdict.status` vocabulary and
  `results.missing_fields` rename (REQ-DEC-02).
- **Also affected:** `rental_platform/services/__init__.py` (re-exports of the
  underwriting functions); `deals.py` guards (ADR-9); `test_service_gap_coverage.py`
  (D-4 asserts); `test_ported_verdict_boundaries.py` is checked in plan Task 1
  (it does not call the three underwriting functions; it may assert statuses).
- **Migration effort:** none for data. Existing local databases keep working.
- **Behavior visible to slice 1 users:** assessment labels and a few numbers
  change (D-3, D-6); `is_complete` flips to incomplete until rent-ready repairs
  are entered, which changes the Home "incomplete" count and the
  `/evaluations` list for existing evaluations (Q-1, closed).

## Risks and Open Questions

| ID | Risk | Mitigation |
| --- | --- | --- |
| R-1 | Slice 1 live numbers change after the single-engine switch | Parity test; `ENGINE_VERSION` bump; changelog entry |
| R-2 | A missed revision bump leaves a stale record looking current | Per-input-group bump tests (REQ-DEC-05) |
| R-3 | The no-bump rule misses a real change (an editable field left out of the compare) or bumps on derived churn | Compare editable input groups only (ADR-3); per-group bump tests; stale-`verdict_outputs` step-only PUT test |
| R-4 | `/deals` client-payload routes remain a weaker path for non-evaluation deals | ADR-9 guard on evaluation deals; provenance label (Q-6) |
| R-5 | Retry after reload creates a second record | Accepted; both are valid records; documented |
| R-6 | "Pass" means two things (assessment versus decision) | Distinct labels (REQ-DEC-13, Q-3) |
| R-7 | Unbounded snapshots from repeated saves | Soft cap of 500 per evaluation (409 `SNAPSHOT_LIMIT`); paging |
| R-8 | Reverted edit still shows outdated | Accepted semantics, stated in the UI copy ("inputs may differ") |
| R-9 | Silent `0.0` defaults can support a decision | Zero warnings with acknowledgment (ADR-8); `None` is the only missing state |

### Open questions (each with recommendation and default)

- **Q-1 (closed, owner may veto):** `rent_ready_repairs` is required on the
  Property step; explicit 0 allowed (warning `REPAIRS_ZERO`). Effect: existing
  evaluations without repairs show incomplete (D-6).
- **Q-2 (now ADR-8, owner answer 2026-12-22):** warn, not block. Alternative
  nullable fields (later slice).
- **Q-3:** Assessment display labels "Meets criteria / Fails criteria / Needs
  review". Default: yes (API values unchanged).
- **Q-4:** Decision notes as JSON inside `snapshot_payload` (no migration)
  versus a `deal_verdicts.notes` column (migration `0002`). Default: JSON.
- **Q-5:** Drop dormant `deal_verdicts.outdated` (migration `0002`) now or in a
  cleanup slice. Default: later.
- **Q-6 (now ADR-9):** guard `/deals` writes for evaluation deals with 409
  (default) versus remove the routes. Needs sign-off.
- **Q-7:** Soft cap of 500 snapshots per evaluation. Default: yes.
- **Q-8:** Legacy `Caution` and DSCR-below-1.00 cases map to `investigate` and
  only negative cash flow is `fail` (ADR-2 table). Default: yes.

## Disposition of deferred work

| Item | Disposition | Target slice |
| --- | --- | --- |
| Deal status pipeline / CRM (status change UI, `status_changed` authoring) | Backend exists; no UI | Later, unscheduled (was 2 in slice 1 table) |
| Revision diff / compare | Not specified anywhere; needs a requirement | Later, unscheduled |
| Archive UI | Backend archives; no UI | Later, unscheduled |
| Draft from snapshot (REQ-UI-05 edit) | Needs snapshot-to-inputs mapping | Later, unscheduled |
| Deal summary report | Merge into Analysis or detail | Later, unscheduled (was 2) |
| Acquisition and rehab (BRRRR) | Advanced tool | Later, unscheduled (was 2) |
| Proforma and DCF | Advanced tool | Later, unscheduled (was 2) |
| Tax and refinance | Advanced tool | Later, unscheduled (was 2) |
| Property comparison | Port | 3 (unchanged) |
| Profit First allocator | Defer | 3 (unchanged) |
| Criteria editing (FR-04), all-cash purchase snapshots | Not in slice 1 or 2 | Later, unscheduled |
| Decimal-safe arithmetic | Deviation stays | Not scheduled |
| D-7 `classify_verdict` target parameters | Dead code after ADR-2; no owner decision needs it | Later, unscheduled |
| `DealVerdict` ORM immutability guard | Not required; may break cascades and fixtures | Later, unscheduled |
| OpenAPI snapshot test | Optional only | Later, unscheduled |
| Structured log taxonomy (NFR-DEC-08) | Optional hardening, not gating | Later, unscheduled |
| Retrofitting `response_model` on unchanged slice 1 routes | Only the evaluation detail, whose shape changes, is typed | Later, unscheduled |
| Hosted mode, multi-user | Out | Not scheduled |
| Analysis history and decisions | Port as History tab | **2 (this slice)** |

Slice 1 rows "2" for advanced tools and CRM are retargeted to "later,
unscheduled" by owner decision 4; this needs no slice 1 content change beyond
a pointer.

## Appendix A: Discovery evidence (2026-12-22) [Evidence]

Probes: read-only, `PYTHONPATH=. .venv/bin/python <script>` from the repo root.
They are converted into committed failing tests in plan Task 2, which are the
re-runnable evidence. Representative outputs:

- D-1: `eval.status pass | eval.missing [] | snap.missing ['address','state']
  | legacy Fail`; insurance 0: `pass | snap.missing ['annual_insurance']`.
- D-2: `pass Pass`.
- D-3: down payment 300000 on price 300000: outputs `monthly_cash_flow 0.0,
  dscr 0.0, noi 25800.0`; financing `loan_amount 0.0, annual_debt_service 0.0`.
- D-4: `dscr(100,0) 0.0 cap(100,0) 0.0 coc(100,0,0) 0.0 dscr neg 0.0`.
- D-5: `fail [] ['Monthly cash flow is negative after debt service.']`.
- D-6: legacy total cash `84000.0` and CoC `8.2395...`; evaluation
  `unavailable`, missing `['rent_ready_repairs']`; `is_complete` `True`.
- D-7: `assess w/ low targets pass 253.27 1.1586`; `classify(100, 1.3)` is
  `Caution`.
- Zero price: `investigate`, missing `['purchase_price','loan_amount']`,
  cap rate `unavailable`.

Backend facts used: `evaluations` router and `evaluation_service` (shapes in
REQ-DEC-02); `deals.py` decision and activity handlers; `deal_repo`
`_save_analysis_snapshot`, `record_decision_with_activity`,
`update_assessment_with_revision` (always `revision + 1`, then bulk
`outdated=True`); `AnalysisSnapshot` immutability listeners; Alembic head
`0001_initial_schema`.

Frontend facts used: steps `property, income, expenses, financing, analysis`;
`StepNav.go()` flushes then checks `failed`/`conflict`; the store sends
`current_step` inside the autosave PUT; `AnalysisStep.vue` reads untyped
`results.verdict`; AppShell has a named header slot and a `Section` union to
extend; `api/client.ts` has no history calls.

**Confidence:** High on probes and code read; nothing here was run against the
API with a live database (the API-level tests will).

## Appendix C: Review round 1 disposition

Each finding was checked against the code before applying.

| Finding | Verified | Disposition |
| --- | --- | --- |
| Blocker: no-bump compare includes derived `verdict_outputs` | Yes: `refresh_deal_calculations` rewrites them on every PUT | Applied: compare editable input groups only; stale-row test (ADR-3, REQ-DEC-05) |
| Blocker: `/deals` routes bypass the rules | Yes: client `snapshot_payload`/`metrics` stored as-is; status change does `revision + 1` | Applied: ADR-9 guard, provenance label |
| Major: replay compares payload; IntegrityError 500; normalization; `metric_default` | Yes (`deal_repo` lines 187, 311, 363) | Applied: ADR-5 rewrite, new repo methods |
| Major: global `operation_id` PK, oracle, no UUID check | Yes (`len <= 36` only) | Applied: UUID4, per-evaluation namespaced stored ids |
| Major: repairs rule absent; no-debt blocked | Yes (`get_missing_fields_for_step` has no repairs rule) | Applied: D-3, D-6, Q-1 closed with exact function |
| Major: slice 1 "no debt" AC regresses | Yes | Applied: `not_applicable` DSCR state, `output_states` |
| Major: FR-05 deviation | Yes | Applied: ADR-8 with sign-off, `assumptions.criteria` |
| Major: `missing_fields` three shapes | Yes (`compute_results` returns dict) | Applied: rename to `missing_fields_by_step`, canonical table |
| Major: schema_version 1 with changed shape | Yes | Applied: v2, legacy reader, `restore_snapshot` v1 only, engine_version in payload |
| Major: History merge algorithm, legacy duplicates, status vocab, ties | Yes (`origin` inside JSON) | Applied: algorithm, derived decision-linked, `legacy_status`, tie order |
| Major: outdated semantics (a to f) | (a) yes; (b) not a defect (a failed PUT writes nothing); (c) covered by ADR-9; (d), (e), (f) yes | Applied: per-type derivation, archived 409, single read transaction, duplicate-evaluation assertions. `test_wizard_analysis_creation.py:192` is rewritten, not preserved |
| Major: atomic repo contract | Yes | Applied: ADR-7 contract, three-insert rollback tests |
| Major: verdict status breaking change, Caution mapping, readers of `verdict_outputs` | Yes (readers: `evaluation_service`, `analysis_history`, serialization, `verdict_service`) | Applied: ADR-2 mapping table, reason text, parity on status |
| Major: `decision` step | Yes | Applied: REQ-DEC-10 criteria, no-bump test, slice 1 AC amendment |
| Minor: input bounds | Yes | Applied: REQ-DEC-04 limits, soft cap (Q-7) |
| Minor: `status_changed` | Yes | Applied: render without link, arbitrary tie order |
| Minor: NFR-DEC-05 gate, disclaimer id | Gate unspecified: yes. Disclaimer id exists in `AnalysisStep.vue` | Applied: Vitest scan gate; UI-gating note; id confirmed |
| Minor: timestamps | Yes | Applied: `to_utc_z` |
| Minor: scope creep | Partly: guard, D-7, snapshot test, logging are not owner-required | Applied: moved to disposition; `response_model` kept on the evaluation detail because its shape changes |
| Minor: evidence reproducibility, assertion count, tree state | Yes: six assertions, `__init__.py` re-export | Applied: probes become committed failing tests; count corrected; tree note |

**Not applied:** none rejected outright. Item (b) of the outdated finding is not
a defect.

## Change Log

| Date | Summary |
| --- | --- |
| 2026-12-22 | Draft created from owner decisions of 2026-12-21; defects reproduced; awaiting owner approval |
| 2026-12-22 | Owner decisions: spec approved; ADR-8 changed to warn for zeros (was block); ADR-9 accepted; Q-1, Q-3, Q-4 (JSON notes), Q-6, Q-7, Q-8 accepted; Q-5 later; D-5 and R-9 updated for warn
| 2026-12-22 | Review round 1 applied (2 blockers, 12 majors, 6 minors); ADR-8 and ADR-9 added; D-7 deferred; schema v2; `missing_fields_by_step` rename |
| 2026-12-22 | Implementation deviation recorded: new evaluations start with `monthly_rent` and all expense fields as None ("never entered"), not 0.0; they show as missing until entered. Owner confirmation pending. Canonical table and D-1 insurance wording aligned to code.

## Appendix B: Timing record (NFR-DEC-03)

Captured 2026-12-21 with `npx playwright test --project=<p> e2e/timings.spec.ts` (developer machine, 5 samples, median). Budgets from NFR-VUE-01 (slice 1). This run covers the slice 1 measurement set, which the decision pages share; decision-specific interaction timings are not separately instrumented.

| Project | Metric | Median ms | Max ms | Budget ms |
|---|---|---|---|---|
| dev (chromium) | load, empty cache | 68.7 | 69.7 | 2000 |
| dev (chromium) | load, cached reload | 63.7 | 66.0 | 2000 |
| dev (chromium) | keystroke to unsaved status | 1.6 | 2.4 | 200 |
| dev (chromium) | blur to saved | 12.4 | 16.8 | 200 |
| dev (chromium) | calc PUT server round trip | 5.4 | 6.6 | 500 |
| dev (chromium) | pointerdown to results shown | 18.1 | 42.3 | 500 |
| preview (prod build) | load, empty cache | 51.6 | 55.6 | 2000 |
| preview (prod build) | load, cached reload | 31.2 | 32.9 | 2000 |
| preview (prod build) | keystroke to unsaved status | 1.4 | 6.5 | 200 |
| preview (prod build) | blur to saved | 13.1 | 17.6 | 200 |
| preview (prod build) | calc PUT server round trip | 5.2 | 5.6 | 500 |
| preview (prod build) | pointerdown to results shown | 17.9 | 32.9 | 500 |

Result: all measured budgets met with wide margin. No deviation recorded.

**Confidence:** High for these numbers on this machine; Low for other hardware, since only one machine was measured.
