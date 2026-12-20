---
name: apply-global-rename
description: Rename a term everywhere in a requirement's design docs (service name, permission, role, topic, UI label, enum) consistently, including diagrams, contracts and DESIGN_MAP. Use for "rename X to Y everywhere", "make X consistent", or when a name or ownership model changes (e.g. peer-reviewer, My Queue, _topic suffix, Workflow API).
---

# apply-global-rename

1. Confirm old -> new, and any semantic change. A rename that changes meaning (role -> permission) needs its own pass over who-holds-what tables and diagrams, not only a text swap. If the new name is unspecified, propose one following existing convention (e.g. UMS permission codes `read|write:<resource>`; check the UMS permissions CSV under `Output/databases/`) and ask.
2. Find every occurrence: `grep -rn` in `Requirements/<name>/` for the term and its variants (case, kebab, snake, plural, quoted forms, `{env}_` prefixes). Exclude `archive/`, `.bak`, `.remember` and historical changelog lines; those keep the old name.
3. Edit live references only. Historical ADR text keeps the old name; add a "renamed" note in DESIGN_MAP instead of rewriting a decision.
4. Update diagrams: edit `.puml` labels and aliases; `plantuml -checkonly` each edited file. Never render images.
5. Re-grep: zero live hits of the old name; list intentional leftovers.
6. Append a DESIGN_MAP change-log line (date, old -> new, scope). If identifiers elsewhere (database schemas, event ids) share the old name but are separate decisions, list them as open and ask; do not rename silently.
7. Report counts of files and occurrences changed.
