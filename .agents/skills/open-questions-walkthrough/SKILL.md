---
name: open-questions-walkthrough
description: Walk the user through a requirement's open questions one at a time, record each answer, and propagate it to the design docs. Use when the user says "talk about open questions one by one", "ask questions and I will answer", or after an audit leaves open items.
---

# open-questions-walkthrough

1. Collect open items from `DESIGN_MAP.md` section 10, open-questions docs, and any `ask` items from `design-consistency-audit`. Dedupe; order by how many other items depend on the answer.
2. Ask ONE question at a time: what the doc says now, why it matters (what changes), 2-3 options with the recommendation first. Allow follow-ups on the same item before moving on. Skip questions that the code, `Output/` data or earlier decisions already answer (look first, cite the evidence).
3. On each answer, immediately: record it with the date in DESIGN_MAP (append-only; supersede, never delete); update every affected doc (use `apply-global-rename` for naming changes); note newly raised questions.
4. After the last question, run `design-consistency-audit` once, then summarize decisions made, items still open, and docs touched.

Do not batch questions. Do not move to design changes while two or more structural unknowns remain.
