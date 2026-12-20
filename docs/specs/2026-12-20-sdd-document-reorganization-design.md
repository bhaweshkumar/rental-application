# SDD Document Reorganization

## Status

Design approved on 2026-12-20. Implementation requires a reviewed plan.

## Goal

Consolidate specification-driven development artifacts under `docs/` so
contributors can find current product direction, specifications, plans, and
historical requirements without searching multiple top-level directories.

## Scope

- Move tracked documents from `_requirements/`, `_spec/`, and `_plan/` into
  `docs/requirements/`, `docs/specs/`, and `docs/plans/`, respectively.
- Move the existing `docs/superpowers/specs/` and `docs/superpowers/plans/`
  artifacts into the corresponding document-type folders.
- Move the SDD specification and plan templates with their respective
  document types.
- Add indexes that identify artifacts, their purpose, and their relationships.
  Distinguish current direction from historical records only when supported
  by existing evidence. Do not invent approval or completion status.
- Update repository links, path references, shared agent guidance, the PR
  template, and the SDD validator and its tests to match the new locations.
- Work on the existing `sdd/setup` branch in its isolated worktree.

## Out of Scope

- Rewriting historical requirements, specifications, or plans into a new
  template, except for necessary path and link corrections.
- Changing application behavior, financial formulas, data, source layout, or
  research files except to correct affected path references.
- Inferring that an older feature specification or implementation plan is
  approved, completed, or superseded without evidence.
- Changing repository branch protection.

## Structure and Preservation

`docs/requirements/` holds originating requests and requirements.
`docs/specs/` holds product and process specifications.
`docs/plans/` holds implementation and test plans. Each folder has an index.

The indexes make the North Star product specification and local decision
foundation plan easy to find. They label older requests and plans as historical
records without altering their original content or claiming an unverified
implementation status. Keep original filenames unless a collision requires a
specific, documented resolution. Preserve document content, including
historical decisions and uncertainty; update paths where needed.

## Workflow Integration

The shared agent guide and README describe the new canonical directories and
template paths. Update the PR template and SDD validator to require existing
specification files under `docs/specs/` and plans under `docs/plans/`.
Preserve the existing behavior-change classification and exemption rules.
Update focused validator tests and representative event validation.

Review references in tracked repository content, including documentation,
scripts, tests, and CI configuration. Correct active links and operational
instructions without silently changing the meaning of historical documents.
For historical examples that intentionally show the old layout, make their
historical nature clear rather than presenting them as current guidance.

## Validation

1. Compare the inventory of tracked SDD documents before and after the move.
   Every original document must be accounted for and no content silently
   discarded.
2. Check local Markdown links and references to old directories in affected
   tracked content. Report any intentionally retained historical references.
3. Run focused validator tests, including acceptance of new paths and rejection
   of missing files, traversal, and paths outside the allowed directories.
4. Exercise the validator with representative valid and invalid PR event data.
5. Run the existing frontend suite if application-related tests or code are
   changed. Report the previously observed missing `client` and `mocker`
   fixture errors separately; do not fix unrelated test infrastructure as
   part of this reorganization.

## Acceptance Criteria

1. Tracked SDD documents are discoverable in the three canonical `docs/`
   directories, including former `docs/superpowers/` artifacts.
2. Indexes identify current product direction and historical material without
   unsupported claims.
3. Original artifacts are accounted for and retain their substantive content.
4. Current instructions, templates, PR fields, validator, tests, and affected
   links use the same canonical paths.
5. The SDD gate accepts valid new paths and rejects invalid declarations.
6. No application behavior or financial assumptions change.
