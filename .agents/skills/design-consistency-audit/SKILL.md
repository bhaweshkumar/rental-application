---
name: design-consistency-audit
description: Audit that a requirement's sources/02-architecture, 03-services, 04-shared, 05-traceability tell one consistent story (diagrams, actions, flows, contracts, counts, names, permissions), then fix all findings in one pass. Use after a batch of edits, before publishing, or when the user says "make sure everything is consistent / up to date / accurate".
---

# design-consistency-audit

Run from `Requirements/<name>/sources/`. Read `../DESIGN_MAP.md` first: its latest decisions win over older prose.

## Steps

1. Fan out read-only agents, one per area (architecture narrative, diagrams `.puml`, flows, actions, each 03-services folder group, 04-shared, 05-traceability). Each returns findings as `file:line | claim | contradicting file:line | proposed fix`. Agents do not edit.
2. Checks every agent applies:
   - Same name for the same thing everywhere (services, topics, permissions, roles, UI labels). Live references only; skip `archive/` and history sections.
   - Counts in READMEs and the traceability matrix equal counts recounted from each folder.
   - Every endpoint, event, enum and table in a diagram or flow exists in `contracts.md` / `04-shared`, and the reverse.
   - Pattern uses match the decided pattern (outbox, event topics, index ownership).
   - Diagrams: `plantuml -checkonly`; includes present; title, date, description present. Never render images.
   - Links resolve; no orphan files.
3. Merge findings, drop duplicates, classify: `fix` (source of truth is clear) or `ask` (two decisions conflict).
4. Ask the user only the `ask` items, one at a time, with a recommendation.
5. Apply all `fix` items in one pass, append to the DESIGN_MAP change log, rerun the checks. Report what changed and what stays open.

Never mutate an existing ADR decision; supersede it with a note. Tag unverified claims `[Assumption]`.
