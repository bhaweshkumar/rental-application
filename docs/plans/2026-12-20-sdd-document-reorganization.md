# SDD Document Reorganization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Consolidate existing SDD documentation under `docs/` without losing historical content or breaking the SDD gate.

**Architecture:** Move requirements, specs, and plans into their respective `docs/` directories. Update active links and guidance and adapt the existing Python PR validator to the new paths. Historical process documents remain historical records, not current instructions.

**Tech Stack:** Markdown, Git, Python, pytest, GitHub Actions.

---

**Approved design:** `docs/specs/2026-12-20-sdd-document-reorganization-design.md`.

**Workspace:** `/Users/bhawesh.kumar/LocalProjects/Personal/rental-application/.worktrees/sdd-setup`, branch `sdd/setup`. Preserve the existing branch and unrelated changes. Baseline: 81 passed, 4 skipped, and 5 errors from missing `client` and `mocker` fixtures.

## File map

- `_requirements/*.md` → `docs/requirements/*.md`: originating requests.
- `_spec/*.md` → `docs/specs/*.md`: existing product specifications.
- `_plan/*.md` → `docs/plans/*.md`: existing product and test plans.
- `_spec/templates/spec-template.md` → `docs/specs/templates/spec-template.md`.
- `_plan/templates/plan-template.md` → `docs/plans/templates/plan-template.md`.
- `docs/superpowers/specs/*.md` → `docs/specs/*.md`: historical process designs, including the approved design for this work.
- `docs/superpowers/plans/*.md` → `docs/plans/*.md`: historical SDD setup plan.
- New indexes: `docs/requirements/README.md`, `docs/specs/README.md`, `docs/plans/README.md`.
- `scripts/sdd_gate.py`, `tests/test_sdd_gate.py`: enforce new spec/plan paths.
- `GEMINI.md` (also exposed through the `AGENTS.md` symlink), `.github/copilot-instructions.md`, `.github/pull_request_template.md`, `README.md`: current workflow and paths.

## Task 1: Change SDD gate paths with tests first

**Files:** `tests/test_sdd_gate.py`, `scripts/sdd_gate.py`

- [x] Update existing test fixtures and expected paths from `_spec` to `docs/specs` and `_plan` to `docs/plans`. In `make_repo`, create parents with `mkdir(parents=True)`. Keep all tests for missing files, duplicate classifications, backslashes, traversal, and symlinks.

- [x] Add a test proving old paths are no longer accepted:

```python
def test_rejects_legacy_artifact_paths(tmp_path: Path) -> None:
    errors = validate_body(
        body("yes", "_spec/sample.md", "_plan/sample.md", ""),
        tmp_path,
    )
    assert any("docs/specs/" in error for error in errors)
    assert any("docs/plans/" in error for error in errors)
```

- [x] Run `.venv/bin/python -m pytest tests/test_sdd_gate.py -q`. Expect failures because the validator still enforces the old directories.

- [x] In `_validate_artifact`, replace `path.parts[0] != directory` with `path.parts[:len(PurePosixPath(directory).parts)] != PurePosixPath(directory).parts`, and replace `len(path.parts) < 2` with `len(path.parts) <= len(PurePosixPath(directory).parts)`. Pass `"docs/specs"` and `"docs/plans"` in `validate_body`. Keep existing checks for absolute paths, `..`, backslashes, extensions, existence, and resolved checkout boundaries.

- [x] Run `.venv/bin/python -m pytest tests/test_sdd_gate.py -q`. Expect all tests to pass. Do not commit this task until the document moves in Task 2 are staged, so the resulting change can be reviewed coherently.

## Task 2: Move artifacts without rewriting history

**Files:** all tracked paths in the file map.

- [x] Record the tracked inventory before moving:

```bash
git ls-files _requirements _spec _plan docs/superpowers
```

Save this output in the session workspace, not in the repository. Confirm no target filename collisions before each `git mv`.

- [x] Create target directories and move exactly the tracked artifacts:

```bash
mkdir -p docs/requirements docs/specs/templates docs/plans/templates
git mv _requirements/*.md docs/requirements/
git mv _spec/*.md docs/specs/
git mv _spec/templates/spec-template.md docs/specs/templates/
git mv _plan/*.md docs/plans/
git mv _plan/templates/plan-template.md docs/plans/templates/
git mv docs/superpowers/specs/*.md docs/specs/
git mv docs/superpowers/plans/*.md docs/plans/
```

The current plan already lives at `docs/plans/2026-12-20-sdd-document-reorganization.md`; do not move or overwrite it.

- [x] Correct relative links in moved documents. In particular:
  - In `docs/specs/product-north-star-spec.md`, paths to repository-root files such as `../NORTH_STAR.md`, `../rental_platform/...`, and `../backend/...` become `../../...`.
  - In `docs/plans/2026-12-19-local-decision-foundation.md`, `../_spec/` becomes `../specs/` and `../NORTH_STAR.md` becomes `../../NORTH_STAR.md`.
  - In `docs/plans/2026-05-11-full-stack-architecture-plan.md`, change the source requirement reference to `docs/requirements/20260511-requirement.md`.
  - In `docs/plans/templates/plan-template.md`, change the example source path to `docs/specs/YYYY-MM-DD-<topic>.md`.
  - Inspect all moved Markdown links for additional relative-path changes; preserve anchors and substantive wording.

- [x] Add a short historical-context notice to `docs/specs/2026-12-19-spec-driven-development-design.md` and `docs/plans/2026-12-19-spec-driven-development-setup.md`: the paths in those records describe the earlier setup and are superseded by `2026-12-20-sdd-document-reorganization-design.md`. Keep the old examples intact as history. Add an equivalent notice to older plans only where their old directory trees could be mistaken for current layout.

- [x] Verify `git diff --find-renames --stat` and `git diff --check`. Compare the inventory with `git ls-files` plus staged paths, accounting for every moved file; explain any intentional reference to an old path.

## Task 3: Add navigation indexes

**Files:** `docs/requirements/README.md`, `docs/specs/README.md`, `docs/plans/README.md`.

- [x] Create `docs/requirements/README.md`:

```markdown
# Requirements

Original requests and earlier requirements are preserved as historical records:

- [Initial request](initial-request.md)
- [Second request](second-request.md)
- [Deal Verdict Wizard requirements](20260511-requirement.md)
```

- [x] Create `docs/specs/README.md`:

```markdown
# Specifications

- [Rental investment decisions](product-north-star-spec.md): phase 1 direction and proposed roadmap.
- [Application specification](application-spec.md) and [comprehensive feature specification](comprehensive-feature-spec.md): earlier product specifications.
- [Feature specifications](./): `feature-1-macro-filter.md` through `feature-9-data-integration-strategy.md`.
- [SDD setup design](2026-12-19-spec-driven-development-design.md): historical process design.
- [SDD reorganization design](2026-12-20-sdd-document-reorganization-design.md): approved reorganization.
- [Specification template](templates/spec-template.md).
```

List all nine feature files individually with descriptive links rather than relying only on the directory link.

- [x] Create `docs/plans/README.md` with links to every existing plan, including `2026-12-19-local-decision-foundation.md`, the earlier dated plans, the SDD setup plan, this reorganization plan, and `templates/plan-template.md`. Describe older plans as historical records without claiming completion or approval.

## Task 4: Align active guidance and PR template

**Files:** `GEMINI.md`, `.github/copilot-instructions.md`, `.github/pull_request_template.md`, `README.md`.

- [x] Update `GEMINI.md` (the target of `AGENTS.md`) by replacing active `_requirements/`, `_spec/`, `_plan/`, and template paths with `docs/requirements/`, `docs/specs/`, `docs/plans/`, and their corresponding template paths. Keep all existing architecture, financial, and test guidance.
- [x] Update `.github/copilot-instructions.md` to point to `docs/specs/templates/spec-template.md` and `docs/plans/templates/plan-template.md`.
- [x] Replace the PR template fields with:

```markdown
- Spec: `docs/specs/<file>.md` or `N/A`
- Plan: `docs/plans/<file>.md` or `N/A`
```

- [x] Update the README project tree and SDD section to link the three new indexes and templates. Keep the warning that branch protection must require the check to block merges.

## Task 5: Validate, review, and commit

- [x] Run `.venv/bin/python -m pytest tests/test_sdd_gate.py -q` and verify all validator cases pass.
- [x] Exercise the CLI with temporary valid and invalid `GITHUB_EVENT_PATH` JSON files. A valid event cites `docs/specs/product-north-star-spec.md` and `docs/plans/2026-12-19-local-decision-foundation.md`; an invalid event cites `_spec/application-spec.md`. Assert exit codes `0` and `1`, respectively.
- [x] Check tracked references using:

```bash
git grep -n -E '(_spec/|_plan/|_requirements/|docs/superpowers/)' -- '*.md' '*.py' '*.yaml' '*.yml'
```

Classify remaining matches as intentional historical examples, skill instructions, or unresolved active references. Fix unresolved active references. Do not alter installed skill files merely to erase their historical examples.

- [x] Check local Markdown links in moved files and new indexes, including anchors where present. Report the exact checking method and any pre-existing broken links separately.
- [x] Compare all original SDD files against their destination versions. Confirm substantive content is preserved and all differences are necessary path, link, or historical-context changes.
- [x] Run `.venv/bin/pytest tests/`. Expected baseline remains 5 fixture errors (`client` and `mocker`) and 4 skips; report actual results, not an assumed pass.
- [x] Run `git diff --check` and inspect `git diff --find-renames --stat`, then commit the reorganization with:

```bash
git add -A -- _requirements _spec _plan docs GEMINI.md .github/copilot-instructions.md .github/pull_request_template.md README.md scripts/sdd_gate.py tests/test_sdd_gate.py
git commit -m "docs: reorganize SDD artifacts" -m "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
```

If Git reports nonexistent old paths after moves, stage the specific deletions and new files instead; never stage unrelated user changes.

## Requirement mapping

| Requirement | Tasks |
| --- | --- |
| Consolidate all SDD artifacts | 2, 3 |
| Preserve original content and accurate statuses | 2, 3, 5 |
| Update links, guidance, templates, PR fields, and gate | 1, 2, 4 |
| Validate new paths, event behavior, links, and inventory | 1, 2, 5 |
| Preserve application behavior | 2, 4, 5 |
