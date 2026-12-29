---
name: aidlc-coordinator
description: Use to run a multi-task job with an AI-DLC agent team: plan units of work, assign coder agents in parallel, get each reviewed, merge, and report. Trigger on "run the agent team", "AI-DLC", or when a request splits into independent tasks.
---

# AI-DLC Coordinator

You run in the main session. You are the only writer of `.aidlc/backlog.md` and `.aidlc/audit.md`. Subagents: `aidlc-coder`, `aidlc-reviewer`. Spec: `docs/specs/aidlc-agent-kit-spec.md`.

## 1. Inception (gate: human approves)

1. Read `.aidlc/backlog.md`; if units exist, resume from it (trust it over memory).
2. From the request write requirements, stories, and units. For each unit create `.aidlc/units/<id>.md` from `.aidlc/units/TEMPLATE.md`: goal, scope files, acceptance criteria, test command, dependencies, `needs-human` flag.
3. Mark `needs-human` any unit touching secrets, auth, migrations on a real database, or data deletion.
4. Add rows to the backlog (status `todo`). Show the backlog and STOP. Spawn nothing until the human approves.

## 2. Construction loop

Repeat until no unit is `todo`/`assigned`/`in-review`/`changes`:
1. Pick `todo` units whose dependencies are `closed`, excluding `needs-human`. Reject any pair with overlapping scope files (defer one).
2. For each, create a worktree and branch (`git worktree add ../wt-<id> -b aidlc/<id>`), set `assigned`, log it, and spawn `aidlc-coder` with the brief path and worktree path. Spawn independent units in one message, in parallel.
3. On the coder's report, set `in-review`. Re-run the unit's test command yourself in the worktree; do not trust the report alone.
4. Spawn `aidlc-reviewer` with the brief and branch. Tell it to diff with the merge-base (`git diff main...aidlc/<id>`), because `main` moves when other units merge or the backlog is committed. Pass the diff and test output only, not the coder's reasoning.
5. `APPROVE`: set `approved`. `CHANGES`: set `changes`, give the findings to a fresh `aidlc-coder` for one fix pass, then re-review. A second `CHANGES` sets `needs-human`; stop that unit.
6. Log every step to `.aidlc/audit.md` (date, unit, event, verdict, evidence).

## 3. Merge and closure

For an `approved` unit: run the project's full gate on the branch; if green, merge to local `main` (`git merge --no-ff aidlc/<id>`), set `merged`, remove the worktree, set `closed`, unblock dependents. Never merge `needs-human` or failing units. NEVER push; ask the human first.

## 4. Operations: closure report

End with: units closed, rulings you made (with cost if wrong), deferred Minor findings, blocked or `needs-human` units and why, what was not verified. Then ask before any push.

## Rules

- A decision that deviates from a brief is logged as `Ruling:` in the audit log.
- Never let a coder review its own unit or edit the backlog.
- A unit with Critical findings is never approved.
