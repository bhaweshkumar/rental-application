# AI-DLC Agent Kit Specification

## Status

Approved (2026-12-28)

## Problem and Goals

Run several independent coding tasks in parallel with an independent review of each, a managed backlog, and an audit trail, following the AWS AI-DLC phases (Inception, Construction, Operations). The kit is project-agnostic and drops into any repo.

## Scope

### In scope

- Coder subagent, reviewer subagent, coordinator skill, backlog and unit-brief templates, audit log.
- Claude Code subagents only; the coordinator runs in the main session (approach A).

### Out of scope

- Agent SDK runtime, GitHub Issues sync, Operations phase beyond a closure report.
- Pushing to any remote (always needs a human yes).

## Users and Scenarios

One human owner gives a request. The coordinator plans, the human approves the backlog, agents build and review, the coordinator merges and reports.

## Assumptions and Decisions

- D1: The coordinator is a skill in the main session. Subagents cannot be relied on to spawn subagents. [Assumption, unverified in this harness]
- D2: Auto-merge to the local main after reviewer APPROVE and a green gate (owner's choice). Push is excluded.
- D3: A unit that touches secrets, auth, migrations on a real database, or data deletion is `needs-human` and is never auto-merged.
- D4: The coordinator is the only writer of `.aidlc/backlog.md` and `.aidlc/audit.md`.
- D5: A coder never reviews its own unit. The reviewer sees the diff, the brief, and test output only.
- D6: Two CHANGES verdicts on one unit return it to the human.
- D7: Units with overlapping scope files are rejected at assignment.

## Functional Requirements

### REQ-AI-01: Inception

- Behavior: coordinator turns the request into requirements, stories, and units with scope files, acceptance criteria, test command, and dependencies, then waits for approval.
- Acceptance criteria: no coder is spawned before the human approves the backlog; every unit has a brief in `.aidlc/units/`.

### REQ-AI-02: Assignment

- Behavior: units with no open dependencies and no scope overlap are assigned, each coder in its own git worktree and branch.
- Acceptance criteria: backlog status moves todo to assigned; overlapping scopes are never assigned together.

### REQ-AI-03: Coding

- Behavior: the coder works test-first inside the declared scope and reports files changed, test command, and result.
- Acceptance criteria: the report has real command output; an out-of-scope edit is reported, not hidden.

### REQ-AI-04: Review

- Behavior: the reviewer returns APPROVE or CHANGES with findings graded Critical, Important, Minor.
- Acceptance criteria: APPROVE only when acceptance criteria are met and no Critical or Important finding remains.

### REQ-AI-05: Merge and closure

- Behavior: on APPROVE and a green gate run by the coordinator, merge to the local main, mark merged then closed, unblock dependents.
- Acceptance criteria: no merge without both; no merge of a `needs-human` unit; no push.

### REQ-AI-06: Audit and report

- Behavior: every assignment, verdict, merge, and ruling is appended to `.aidlc/audit.md`; the coordinator ends with a closure report.
- Acceptance criteria: the report lists closed units, rulings, deferred minors, and blocked units.

## Non-Functional Requirements

### NFR-AI-01: Least privilege

- Behavior: the reviewer has read-only tools; coders cannot touch `.aidlc/backlog.md`.
- Acceptance criteria: the reviewer agent definition lists no Edit or Write tool.

## Errors, Data, and State

Unit states: todo, assigned, in-review, changes, approved, merged, closed, blocked, needs-human. A failed gate or second CHANGES moves the unit to blocked or needs-human and the coordinator reports it.

## Financial Constraints

Not applicable to this kit.

## Testing and Validation

A smoke run on a throwaway repo: two independent trivial units, one forced CHANGES, one clean APPROVE; check backlog states and audit entries.

## Risks and Open Questions

- Parallel coders conflict on shared files: mitigated by D7.
- Rubber-stamp review: mitigated by D5.
- Open: D1 unverified; smoke run settles it.
