# Polish prompt (give to each parallel agent; fill SLICE)

Polish pass on generated developer docs. Work ONLY in `Requirements/<name>/published/`. Never touch `../sources`. Your slice: SLICE.

A script stripped traceability IDs from these files. Remaining work is prose repair for developers who know nothing of the design history.

Per file:
1. Delete every sentence, clause, parenthetical or paragraph that only records design history: "Reconciled <date>", "new 2026-..", "since ADR..", "was dropped/retired/moved on <date>", "restored", "superseded", "Earlier:", "amended". Keep a fact only if a developer needs it to build; state it in present tense with no date or history. Remove work-item count tables and totals.
2. Remove remaining D<nn> decision numbers, ADR, DESIGN_MAP, archive, traceability, "user decision", "audit", and dates used as provenance.
3. Repair fragments left by ID removal: empty backticks, `()`, `** (2026-12-03):**`, dangling "gains", "since,", doubled commas, sentences with no subject, tables with empty cells. Rewrite minimally.
4. Never change technical content: endpoints, fields, enums, tables, contracts, event names, permission codes, "Required fields" notes. Add nothing. Keep headings. `Open questions` -> `Open items` as plain bullets.
5. US English.

Verify (zero hits, ignoring real code spans):
`grep -rEi 'Reconciled|DESIGN_MAP|\bD[0-9]{2}\b|ADR-|FM-Q|CHG-|FM-[A-Z]+-[0-9]|FLOW-[0-9]|\[Assumption|\[Evidence|``' <slice>`
For .puml also: `plantuml -checkonly <file>` (never render images).
Reply: files edited, up to 5 lines of doubts.
