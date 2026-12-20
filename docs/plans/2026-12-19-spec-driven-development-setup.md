# Spec-Driven Development Setup Implementation Plan

> Historical plan: directory paths below describe the earlier setup. See
> [SDD document reorganization](../specs/2026-12-20-sdd-document-reorganization-design.md)
> for the current directory decision.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Establish a shared spec-first workflow for application behavior changes, with templates, synchronized repository guidance, and a CI check for pull-request SDD declarations.

**Architecture:** Keep `_requirements/`, `_spec/`, and `_plan/` as canonical sources. A dependency-free Python validator reads the pull-request event body, validates its SDD declaration and artifact paths, and runs in a new GitHub Actions workflow.

**Tech Stack:** Markdown, Python standard library, pytest, GitHub Actions.

---

## File map

- `scripts/sdd_gate.py` — parse pull-request event JSON and validate SDD declarations and repository-contained artifact paths.
- `tests/test_sdd_gate.py` — unit tests for valid declarations, missing fields, invalid paths, missing artifacts, and exemptions.
- `.github/pull_request_template.md` — require behavior classification, spec and plan paths, or an exemption reason.
- `.github/workflows/sdd.yml` — run the validator on pull-request creation and edits.
- `_spec/templates/spec-template.md` — standard structure for new behavior specifications.
- `_plan/templates/plan-template.md` — standard implementation plan structure with requirement traceability.
- `AGENTS.md`, `GEMINI.md`, `.github/copilot-instructions.md`, `README.md` — document the same SDD process while preserving existing project-specific guidance.

## Task 1: Build and test the SDD declaration validator

**Files:**
- Create: `scripts/sdd_gate.py`
- Test: `tests/test_sdd_gate.py`

- [ ] **Step 1: Write focused validator tests**

Create `tests/test_sdd_gate.py` with tests for the agreed contract:

```python
from pathlib import Path

from scripts.sdd_gate import validate_body


def make_repo(root: Path) -> tuple[Path, Path]:
    spec = root / "_spec" / "sample.md"
    plan = root / "_plan" / "sample.md"
    spec.parent.mkdir()
    plan.parent.mkdir()
    spec.write_text("# Spec\n")
    plan.write_text("# Plan\n")
    return spec, plan


def body(behavior: str, spec: str, plan: str, reason: str) -> str:
    return (
        "## SDD\n"
        f"- Product behavior change: {behavior}\n"
        f"- Spec: {spec}\n"
        f"- Plan: {plan}\n"
        f"- Reason: {reason}\n"
    )


def test_accepts_behavior_change_with_existing_artifacts(tmp_path: Path) -> None:
    make_repo(tmp_path)

    errors = validate_body(
        body("yes", "_spec/sample.md", "_plan/sample.md", ""),
        tmp_path,
    )

    assert errors == []


def test_rejects_behavior_change_without_spec_or_plan(tmp_path: Path) -> None:
    errors = validate_body(body("yes", "", "", ""), tmp_path)

    assert any("Spec" in error for error in errors)
    assert any("Plan" in error for error in errors)


def test_rejects_missing_artifact(tmp_path: Path) -> None:
    errors = validate_body(
        body("yes", "_spec/missing.md", "_plan/missing.md", ""),
        tmp_path,
    )

    assert any("does not exist" in error for error in errors)


def test_rejects_paths_outside_artifact_directories(tmp_path: Path) -> None:
    errors = validate_body(
        body("yes", "README.md", "_plan/sample.md", ""),
        tmp_path,
    )

    assert any("_spec/" in error for error in errors)


def test_rejects_path_traversal(tmp_path: Path) -> None:
    errors = validate_body(
        body("yes", "_spec/../README.md", "_plan/sample.md", ""),
        tmp_path,
    )

    assert any("invalid" in error.lower() for error in errors)


def test_rejects_absolute_and_backslash_paths(tmp_path: Path) -> None:
    absolute = validate_body(
        body("yes", str(tmp_path / "_spec" / "sample.md"), "_plan/sample.md", ""),
        tmp_path,
    )
    backslash = validate_body(
        body("yes", "_spec\\sample.md", "_plan/sample.md", ""),
        tmp_path,
    )

    assert any("invalid" in error.lower() for error in absolute)
    assert any("invalid" in error.lower() for error in backslash)


def test_accepts_non_behavior_change_with_reason(tmp_path: Path) -> None:
    errors = validate_body(
        body("no", "N/A", "N/A", "Documentation-only change."),
        tmp_path,
    )

    assert errors == []


def test_rejects_non_behavior_change_without_reason(tmp_path: Path) -> None:
    errors = validate_body(body("no", "N/A", "N/A", ""), tmp_path)

    assert any("Reason" in error for error in errors)


def test_rejects_missing_or_ambiguous_classification(tmp_path: Path) -> None:
    missing = validate_body("## SDD\n- Spec: N/A\n", tmp_path)
    duplicate = validate_body(
        body("yes", "", "", "") + "- Product behavior change: no\n",
        tmp_path,
    )

    assert any("classification" in error.lower() for error in missing)
    assert any("classification" in error.lower() for error in duplicate)
```

- [ ] **Step 2: Run tests and confirm they fail**

Run: `python -m pytest tests/test_sdd_gate.py -q`

Expected: collection fails because `scripts.sdd_gate` does not exist yet.

- [ ] **Step 3: Add the minimal importable validator interface**

Create `scripts/sdd_gate.py` with `validate_body(body: str, root: Path) -> list[str]`. Initially return a non-empty error list so behavior assertions fail rather than collection.

```python
from pathlib import Path


def validate_body(body: str, root: Path) -> list[str]:
    return ["SDD declaration validation is not implemented."]
```

- [ ] **Step 4: Run tests and confirm behavior assertions fail**

Run: `python -m pytest tests/test_sdd_gate.py -q`

Expected: tests collect, and the valid declaration tests fail because the stub returns an error.

- [ ] **Step 5: Implement declaration and path validation**

Replace the stub with this implementation:

```python
import json
import os
import re
import sys
from pathlib import Path, PurePosixPath
from typing import List, Optional, Tuple


def _section(body: str) -> Tuple[Optional[str], List[str]]:
    headings = list(re.finditer(r"(?m)^## SDD[ \t]*$", body))
    if len(headings) != 1:
        return None, ["Pull request must contain exactly one '## SDD' section."]

    start = headings[0].end()
    next_heading = re.search(r"(?m)^## (?!#)", body[start:])
    end = start + next_heading.start() if next_heading else len(body)
    return body[start:end], []


def _field(section: str, label: str) -> Tuple[Optional[str], List[str]]:
    prefix = f"- {label}:"
    values = [
        line[len(prefix):].strip()
        for line in section.splitlines()
        if line.startswith(prefix)
    ]
    if len(values) != 1:
        return None, [f"SDD section must contain exactly one '{label}' field."]
    return values[0].strip("`").strip(), []


def _validate_artifact(
    value: str,
    directory: str,
    label: str,
    root: Path,
) -> List[str]:
    if not value or value == "N/A":
        return [f"{label} path is required for a behavior change."]
    if "\\" in value:
        return [f"{label} path is invalid; use a repository-relative POSIX path."]

    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or ".." in path.parts
        or len(path.parts) < 2
        or path.parts[0] != directory
        or path.suffix.lower() != ".md"
    ):
        return [f"{label} path is invalid; use a Markdown file under {directory}/."]

    checkout = root.resolve()
    target = (root / Path(*path.parts)).resolve()
    try:
        target.relative_to(checkout)
    except ValueError:
        return [f"{label} path resolves outside the repository."]
    if not target.is_file():
        return [f"{label} file does not exist: {value}"]
    return []


def validate_body(body: str, root: Path) -> List[str]:
    section, errors = _section(body)
    if section is None:
        return errors

    behavior, field_errors = _field(section, "Product behavior change")
    errors.extend(field_errors)
    spec, field_errors = _field(section, "Spec")
    errors.extend(field_errors)
    plan, field_errors = _field(section, "Plan")
    errors.extend(field_errors)
    reason, field_errors = _field(section, "Reason")
    errors.extend(field_errors)
    if errors:
        return errors

    if behavior not in {"yes", "no"}:
        return ["Product behavior change must be exactly 'yes' or 'no'."]
    if behavior == "no":
        if not reason:
            return ["Reason is required when Product behavior change is 'no'."]
        return []

    errors.extend(_validate_artifact(spec, "_spec", "Spec", root))
    errors.extend(_validate_artifact(plan, "_plan", "Plan", root))
    return errors


def main() -> int:
    event_path = os.environ.get("GITHUB_EVENT_PATH")
    if not event_path:
        print("GITHUB_EVENT_PATH is not set.", file=sys.stderr)
        return 2

    try:
        event = json.loads(Path(event_path).read_text(encoding="utf-8"))
        body = event["pull_request"]["body"]
        if not isinstance(body, str):
            raise TypeError("pull_request.body must be text.")
    except (OSError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"Could not read pull-request event: {exc}", file=sys.stderr)
        return 2

    errors = validate_body(body, Path.cwd())
    if errors:
        for error in errors:
            print(f"SDD check: {error}", file=sys.stderr)
        return 1

    print("SDD declaration and artifact paths are valid.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 6: Run validator tests**

Run: `python -m pytest tests/test_sdd_gate.py -q`

Expected: all tests pass.

- [ ] **Step 7: Commit the validator**

```bash
git add scripts/sdd_gate.py tests/test_sdd_gate.py
git commit -m "test: add spec-driven development declaration validator" -m "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
```

## Task 2: Add the pull-request declaration and CI workflow

**Files:**
- Create: `.github/pull_request_template.md`
- Create: `.github/workflows/sdd.yml`
- Modify: `tests/test_sdd_gate.py`

- [ ] **Step 1: Add a test for the pull-request template contract**

Add this test to `tests/test_sdd_gate.py`:

```python
def test_pr_template_contains_required_fields() -> None:
    template = Path(".github/pull_request_template.md").read_text()

    for label in ("Product behavior change", "Spec", "Plan", "Reason"):
        assert f"- {label}:" in template
```

Run: `python -m pytest tests/test_sdd_gate.py::test_pr_template_contains_required_fields -q`

Expected: the new test fails because the template does not exist.

- [ ] **Step 2: Add the pull-request template**

Create `.github/pull_request_template.md`:

```markdown
## SDD

Choose `yes` or `no`. Replace each placeholder before requesting review.

- Product behavior change: yes or no
- Spec: `_spec/<file>.md` or `N/A`
- Plan: `_plan/<file>.md` or `N/A`
- Reason:
```

The PR author must replace the classification placeholder with exactly `yes` or `no`. For `yes`, replace both paths with existing artifacts. For `no`, enter a specific reason on the `Reason` line.

- [ ] **Step 3: Add the GitHub Actions workflow**

Create `.github/workflows/sdd.yml`:

```yaml
name: SDD evidence

on:
  pull_request:
    types: [opened, edited, reopened, synchronize, ready_for_review]

permissions:
  contents: read

jobs:
  validate:
    name: SDD evidence
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.13"
      - name: Validate SDD declaration
        run: python scripts/sdd_gate.py
```

- [ ] **Step 4: Run the focused tests**

Run: `python -m pytest tests/test_sdd_gate.py -q`

Expected: all validator and template-contract tests pass.

- [ ] **Step 5: Commit the PR gate**

```bash
git add .github/pull_request_template.md .github/workflows/sdd.yml tests/test_sdd_gate.py
git commit -m "ci: require SDD evidence in pull requests" -m "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
```

## Task 3: Add reusable specification and plan templates

**Files:**
- Create: `_spec/templates/spec-template.md`
- Create: `_plan/templates/plan-template.md`

- [ ] **Step 1: Add the specification template**

Create `_spec/templates/spec-template.md` with these sections:

```markdown
# <Topic> Specification

## Status
Draft | Approved

## Problem and Goals

## Scope
### In scope
### Out of scope

## Users and Scenarios

## Assumptions and Decisions

## Requirements
### REQ-001: <Requirement>
- Behavior:
- Acceptance criteria:

## Errors, Data, and State

## Financial Constraints
- Formulas:
- Units and periods:
- Defaults and benchmarks:
- Estimate and disclaimer requirements:

## Testing and Validation

## Risks and Open Questions
```

- [ ] **Step 2: Add the implementation-plan template**

Create `_plan/templates/plan-template.md` with these sections:

```markdown
# <Topic> Implementation Plan

## Goal

## Source Specification
- `_spec/YYYY-MM-DD-<topic>.md`

## File Map
| Path | Responsibility | Action |
| --- | --- | --- |

## Ordered Tasks
### Task 1: <Task>
- Requirements:
- Dependencies:
- Files:
- Steps:
- Tests and expected results:

## Requirement Mapping
| Requirement | Task | Acceptance evidence |
| --- | --- | --- |

## Release Verification
- Exact commands:
- Expected results:
- Data or migration checks:
```

- [ ] **Step 3: Check template paths and required headings**

Run: `test -f _spec/templates/spec-template.md && test -f _plan/templates/plan-template.md && grep -q 'REQ-001' _spec/templates/spec-template.md && grep -q 'Requirement Mapping' _plan/templates/plan-template.md`

Expected: exit code `0`.

- [ ] **Step 4: Commit the templates**

```bash
git add _spec/templates/spec-template.md _plan/templates/plan-template.md
git commit -m "docs: add SDD specification and plan templates" -m "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
```

## Task 4: Align shared guidance and README

**Files:**
- Modify: `AGENTS.md`
- Modify: `GEMINI.md`
- Modify: `.github/copilot-instructions.md`
- Modify: `README.md`

- [ ] **Step 1: Add the same SDD workflow guidance to shared agent entry points**

Update `AGENTS.md` and `GEMINI.md` to state:

```markdown
## Spec-Driven Development

- Read relevant `_requirements/`, `_spec/`, and `_plan/` artifacts before changing application behavior.
- For behavior changes, write or update an approved spec with acceptance criteria before implementation, then create a plan traced to its requirement IDs.
- For bug fixes that match existing specified behavior, cite the existing spec. If no spec update is needed, state the reason in the pull request.
- Classify every pull request using the SDD section. Behavior changes require existing `_spec/` and `_plan/` paths; non-behavior changes require an exemption reason.
- Use `_spec/templates/spec-template.md` and `_plan/templates/plan-template.md` for new artifacts.
- The CI check validates declarations and paths, not behavioral intent. Reviewers verify classification. Repository administrators must mark the check required to block merges.
```

Keep all current rental-domain constraints, test commands, and skill guidance.

- [ ] **Step 2: Update Copilot instructions**

Add this subsection to `.github/copilot-instructions.md`:

```markdown
## Spec-Driven Development

Follow the approved spec-first workflow in `AGENTS.md`. Use
`_spec/templates/spec-template.md` and `_plan/templates/plan-template.md`.
Behavior changes require an approved specification, a traced plan, and a
completed SDD pull-request declaration.
```

Preserve existing architecture and exact test commands.

- [ ] **Step 3: Update README development guidance**

Add this subsection under `Development Principles`:

```markdown
### Spec-Driven Development

- Record originating requests in `_requirements/`, approved behavior in
  `_spec/`, and implementation tasks in `_plan/`.
- For behavior changes, approve a specification before writing a
  requirement-traced implementation plan.
- Start new artifacts from
  [`docs/specs/templates/spec-template.md`](../specs/templates/spec-template.md) and
  [`docs/plans/templates/plan-template.md`](../plans/templates/plan-template.md).
- Classify every pull request. Behavior changes need spec and plan paths;
  other changes need an exemption reason.
- CI validates declarations and paths, not behavioral intent. Branch
  protection must require the `SDD evidence` check to block merges.
```

- [ ] **Step 4: Review all four guidance files for consistency**

Run: `git diff --check`

Expected: no whitespace errors. Manually compare the SDD rules across `AGENTS.md`, `GEMINI.md`, `.github/copilot-instructions.md`, and `README.md`; preserve any existing instructions not covered by this setup.

- [ ] **Step 5: Commit guidance**

```bash
git add AGENTS.md GEMINI.md .github/copilot-instructions.md README.md
git commit -m "docs: define repository SDD workflow" -m "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
```

## Task 5: Verify the full repository setup

**Files:**
- Verify: `scripts/sdd_gate.py`
- Verify: `tests/test_sdd_gate.py`
- Verify: `.github/pull_request_template.md`
- Verify: `.github/workflows/sdd.yml`
- Verify: `_spec/templates/spec-template.md`
- Verify: `_plan/templates/plan-template.md`
- Verify: `AGENTS.md`, `GEMINI.md`, `.github/copilot-instructions.md`, `README.md`

- [ ] **Step 1: Run focused validator tests**

Run: `python -m pytest tests/test_sdd_gate.py -q`

Expected: all tests pass.

- [ ] **Step 2: Run the project frontend suite**

Run: `pytest tests/`

Expected: all tests pass, or report exact pre-existing failures without attributing them to SDD setup.

- [ ] **Step 3: Validate whitespace and working tree**

Run: `git diff --check && git status --short`

Expected: no whitespace errors. The worktree contains only intended SDD setup files.

- [ ] **Step 4: Confirm the enforcement handoff**

After the workflow appears in GitHub, an administrator must enable branch protection for the default branch and require the `SDD evidence` check. Do not claim merges are blocked until that repository setting is confirmed.

## Requirement Mapping

| Design requirement | Task |
| --- | --- |
| Preserve canonical `_requirements/`, `_spec/`, `_plan/` structure | 3, 4 |
| Provide reusable spec and plan templates | 3 |
| Require approved spec and traceable plan for behavior changes | 4 |
| Allow bug-fix and non-behavior exceptions with reasons | 1, 2, 4 |
| Validate PR classification and artifact paths in CI | 1, 2 |
| Preserve all agent instructions and rental-domain guardrails | 4 |
| Test malformed declarations, missing files, and exemptions | 1, 2, 5 |
| Keep application behavior and existing artifacts unchanged | 1–5 |
| Require branch protection to make the check merge-blocking | 2, 5 |
