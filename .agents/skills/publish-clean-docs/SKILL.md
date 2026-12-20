---
name: publish-clean-docs
description: Build a developer-ready, throwaway copy of a requirement's design docs (sources/02-architecture, 03-services, 04-shared) with all traceability IDs, evidence tags, decision history and DESIGN_MAP links removed. Use when the user wants to share, publish, hand off, or wiki-post the design with developers. Source stays untouched; the published copy is rebuilt each time.
---

# publish-clean-docs

`sources/` is the traceable truth. `published/` is a disposable projection. Never edit `published/` by hand, never copy edits back, rebuild instead.

## Run

1. Sanity-check the source first: `design-consistency-audit` skill if edits were recent.
2. Mechanical build (deterministic, safe to rerun):
   ```
   cd Requirements/<name>
   python3 -I ../../.agents/skills/publish-clean-docs/scripts/publish.py --src sources --out published
   ```
   It strips `CHG-*`, `FM-*`, `FM-Q-*`, `ADR-*`, `FLOW-*`, `D<nn>` refs, `[Assumption]`/`[Evidence]`/transcript pointers, links to DESIGN_MAP/archive/traceability, date-prefix and `FLOW-NN-` file names (links fixed), PlantUML history comments, emptied table columns, and drops `05-traceability/`, `archive/`, change-log and audit sections. `Open questions` becomes `Open items`. Links to unpublished material become plain text. PlantUML is checked with `plantuml -checkonly` (no images rendered). It exits 1 while markers remain; that is expected before the polish pass.
3. Polish pass (LLM): read `references/polish-prompt.md`, run it as 3-4 parallel agents split by folder. It removes leftover "Reconciled ..." history and repairs sentence fragments.
4. Gate (must pass before reporting done). Do NOT rerun `publish.py` here: it wipes the polish.
   - Leak grep from the polish prompt on `published/`: zero hits.
   - `plantuml -checkonly` on every `published/**/*.puml`: zero failures.
   - Every relative link in `published/**/*.md` resolves.
5. Report counts and any judgment calls. `published/` is git-ignored.

## Rules

- Keep all technical content: endpoints, contracts, enums, events, tables, permissions, "Required fields" notes.
- Do not publish 01-requirements or 05-traceability unless the user asks.
- New ID prefix added to sources? Add it to `ID` and `LEAK` in `scripts/publish.py`.
- Source edits follow the normal DESIGN_MAP workflow; then rebuild here.
