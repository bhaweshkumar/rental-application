# Spec-Driven Development Setup

> Historical design: directory paths below describe the earlier setup. See
> [SDD document reorganization](2026-12-20-sdd-document-reorganization-design.md)
> for the current directory decision.

## Status

Design approved by the user on 2026-12-19. This document defines the setup to
implement after user review. It does not authorize application feature work.

## Context

The repository already stores original requests in `_requirements/`, product
specifications in `_spec/`, and implementation plans in `_plan/`. Shared agent
guidance tells contributors to read relevant specifications, but does not
define a complete spec-first workflow, reusable templates, or a pull-request
gate. The repository has no current `.github/workflows/` workflow.

## Goal

Make Spec-Driven Development the shared, traceable workflow for application
behavior changes. Keep the existing artifact directories and financial-domain
guardrails. Add reusable templates, consistent agent guidance, and a GitHub
Actions check for declared SDD evidence.

## Out of Scope

- Changing rental-underwriting behavior, formulas, assumptions, or persisted
  application data.
- Rewriting or renaming existing requirements, specifications, or plans.
- Inferring behavioral intent from source-code diffs.
- Changing repository branch-protection settings. An administrator must make
  the new check required after it is available.

## Artifact Model

- `_requirements/` records the originating request or user-provided
  requirements.
- `_spec/` contains the authoritative, approved behavior and acceptance
  criteria.
- `_plan/` contains dependency-ordered implementation tasks traced to the
  specification's requirement identifiers.
- New specifications use `_spec/YYYY-MM-DD-<topic>.md`.
- New plans use `_plan/YYYY-MM-DD-<topic>.md`.
- Templates live in `_spec/templates/` and `_plan/templates/`.
- Existing artifacts remain in place and do not need retroactive conversion.

The specification template covers problem and scope, assumptions and
decisions, functional and non-functional requirements, user scenarios,
acceptance criteria, error and data handling, risks, and open questions. The
plan template cites its source specification, maps requirement identifiers to
tasks, orders tasks and dependencies, names affected files, and lists focused
tests and release checks.

## Workflow

1. Read shared repository guidance and inspect relevant existing requirements,
   specifications, plans, code, and tests.
2. For a behavior change, write or update the specification and resolve
   blocking questions before implementation.
3. Get approval for the specification, then create an implementation plan
   traced to its requirement identifiers.
4. Implement in small increments with focused tests. Preserve formulas, units,
   assumptions, and workflow behavior unless the approved specification
   explicitly changes them.
5. Verify the change with the smallest relevant test set, then run broader
   checks when the change crosses application boundaries.
6. Review the diff against the specification and plan. Report exact validation
   commands and results.

Bug fixes that correct behavior already defined by an existing specification
may cite that specification without changing it. When a change needs no new or
updated specification, the pull request must state a reason.

Docs-only, test-only, and refactor-only changes may declare that they do not
change product behavior, but must give a reason. Changes that alter application
behavior require a specification and plan.

## Pull-Request Gate

Add a pull-request template with an SDD section containing:

- A required classification: `Behavior change` or `No behavior change`.
- A specification path and plan path for behavior changes.
- An exemption reason for changes that do not alter product behavior.

Add a GitHub Actions workflow that validates the pull-request declaration.
For behavior changes, it verifies that the referenced files exist under
`_spec/` and `_plan/`. For non-behavior changes, it requires a non-empty
exemption reason. The validator rejects malformed, absolute, or path-traversing
references and reports actionable errors.

The check validates declarations and artifact paths; it cannot determine
whether a change truly affects behavior. Reviewers remain responsible for
checking that classification. Repository administrators must mark the check
required in branch protection to block merges.

## Shared Guidance

Update `AGENTS.md`, `GEMINI.md`, `.github/copilot-instructions.md`, and
`README.md` to point to the canonical artifact locations, templates, approval
sequence, exemption rule, and CI limitation. Keep architecture, financial
constraints, test commands, and existing skill-selection guidance intact.

## Validation

Add focused tests for the validator covering:

- Missing or invalid classification.
- Behavior changes without specification or plan paths.
- Paths outside the allowed artifact directories, including traversal.
- Referenced files that do not exist.
- Non-behavior changes without an exemption reason.
- Valid behavior and non-behavior declarations.

Run the validator tests and the workflow's local validation command. Since this
setup changes repository guidance and CI but not application behavior, do not
run the frontend or backend suites unless implementation changes cross those
boundaries.

## Acceptance Criteria

1. Contributors can distinguish requirements, specifications, and plans using
   one documented repository convention.
2. New behavior changes follow an approved specification and a traced plan.
3. Bug fixes can cite an existing specification or state why specification
   work is unnecessary.
4. All supported agent entry points and the README describe the same process.
5. CI rejects missing or invalid SDD declarations and validates referenced
   artifact paths.
6. CI requires a reason when a pull request declares no product behavior
   change.
7. Validator tests cover valid declarations, missing evidence, malformed
   paths, and exemptions.
8. Existing application behavior and existing specification artifacts remain
   unchanged.
