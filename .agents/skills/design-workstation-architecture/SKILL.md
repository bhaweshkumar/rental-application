---
name: design-workstation-architecture
description: Architecture guidance for the Design Workstation itself and for any design.md this workstation produces. Use when writing or reviewing code in Engine/requirements-engine, Sources/code/*, Sources/database/*, or when proposing a system design in an impact-analysis/design doc. Not a general "any software task" skill.
risk: safe
source: self
tags: [architecture, python, evidence-grounded, retirement-codebase]
date_added: "2026-12-03"
---

# Design Workstation Architecture

Architecture guidance scoped to this repo (see [docs/northstar.md](../../../docs/northstar.md)):
a single-architect, read-only, evidence-grounded impact-analysis tool over 30-50+ repos,
multiple databases, and AWS resources. Not a general "build any app" skill — skip it
for simple, well-specified, single-file changes.

## Scope check before applying

Only apply this skill's rules when the task is:
- Changing code in `Engine/requirements-engine/`, `Sources/code/repo-catalog/`,
  `Sources/code/resource-catalog/`, or `Sources/database/db-export/` (all Python).
- Designing or reviewing a `design.md` / `impact-analysis.md` under `Requirements/`.

Do not apply it to one-line fixes, config edits, or doc-only changes — see this
workspace's "no TDD ceremony for well-specified work" operating principle in
[AGENTS.md](../../../AGENTS.md). This skill guides design quality, not process ceremony.

## This repo's actual stack (ground recommendations here, not generic defaults)

- **Language: Python only.** `chromadb`, `sentence-transformers`, `networkx`,
  `langchain-text-splitters`, `boto3`, `opensearch-py`, `click`, `PyYAML`, `pytest`.
  No TypeScript/JS/Go/Kotlin, no npm, no Docker/Kubernetes in this repo's own tooling.
- **Retrieval, not a web service.** No FastAPI/Flask server. `requirements_engine`
  is a library + CLI invoked by skills (`analyze-requirement`), not a deployed API.
- **Read-only against source-of-truth catalogs.** `Output/repos/`, `Output/databases/`,
  `Output/cloud-resources/` are generated exports — never hand-edit them; regenerate
  via the exporter scripts in `Sources/*/README.md`.
- **Single architect, no multi-reviewer governance layer.** Don't propose
  scoring harnesses, approval gates, or separation-of-duties machinery the
  northstar doc explicitly rejected.

## Code-level principles (for Engine/Sources Python code)

- **Library-first.** Check PyPI before writing custom retrieval/embedding/graph
  code — `chromadb`, `networkx`, `sentence-transformers` already cover vector
  store, graph traversal, and embeddings. Custom code is justified only for
  this repo's specific retrieval logic (unit extraction, scoring), not generic
  infra.
- **Early returns over nested conditionals.**
- **No generic dumping-ground modules.** Avoid `utils.py`/`helpers.py` grab
  bags; name by responsibility (`code_index.py`, `retrieval.py`).
- **Keep functions/files short, not line-count dogma.** Prefer decomposing a
  180-line function; don't mechanically split a clear 220-line file that reads
  as one coherent unit.
- **Separate retrieval from presentation.** Embedding/index logic
  (`requirements_engine/backends/`) should not know about markdown output
  formatting (`impact-analysis.md` structure) — keep those boundaries.

## Design-doc architecture principles (for `design.md`)

- **Evidence over assertion.** Every architectural claim in a design doc
  traces to `file:line`, a table name, or an AWS resource ARN — or is
  explicitly tagged `UNVERIFIED`. This is the northstar's core requirement;
  violating it (plausible-sounding but unsourced design) defeats the point of
  the whole workstation.
- **Respect the existing confidence-tagging convention**
  (`[track/confidence] label -- evidence`) already used in `impact-analysis.md`
  — don't invent a parallel scoring scheme.
- **Four evidence sources, not opt-in.** Code/repo, data/DB, cloud/AWS, and
  domain docs must all be considered per the northstar's "holistic picture"
  table — flag explicitly if one source wasn't checked, rather than silently
  omitting it.
- **Distinguish confirmed links from inferred ones.** M3 dependency-graph
  edges marked `inferred: true` are hypotheses, not fact — say so in the
  design doc. Same for AWS `attribution.tier: unattributed` resources.
- **No speculative scale-out.** Don't propose sharding, multi-region, or
  service-mesh patterns for a single-architect internal tool unless the
  requirement's actual evidence (e.g. a real latency/volume number from
  `Output/databases/`) justifies it.

## When NOT to use this skill

- Simple, well-scoped single-file fixes (see repo's no-ceremony principle).
- Tasks entirely inside `Output/` (generated, read-only — regenerate, don't edit).
- Anything the `analyze-requirement`, `domain-modeling`, or `architecture-diagrams`
  skills already own more specifically — defer to those for their scope
  (requirement intake, glossary/ADR discipline, and diagram syntax respectively).

## Limitations

- Advisory only — does not replace running the actual test/lint tooling in
  `Engine/requirements-engine/` or the exporter scripts.
- Does not cover UI/frontend architecture — this workstation has no UI.
