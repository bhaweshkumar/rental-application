from pathlib import Path

from scripts.sdd_gate import validate_body


def make_repo(root: Path) -> tuple[Path, Path]:
    spec = root / "docs" / "specs" / "sample.md"
    plan = root / "docs" / "plans" / "sample.md"
    spec.parent.mkdir(parents=True)
    plan.parent.mkdir(parents=True)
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
        body("yes", "docs/specs/sample.md", "docs/plans/sample.md", ""),
        tmp_path,
    )

    assert errors == []


def test_rejects_behavior_change_without_spec_or_plan(tmp_path: Path) -> None:
    errors = validate_body(body("yes", "", "", ""), tmp_path)

    assert any("Spec" in error for error in errors)
    assert any("Plan" in error for error in errors)


def test_rejects_missing_artifact(tmp_path: Path) -> None:
    errors = validate_body(
        body("yes", "docs/specs/missing.md", "docs/plans/missing.md", ""),
        tmp_path,
    )

    assert any("does not exist" in error for error in errors)


def test_rejects_paths_outside_artifact_directories(tmp_path: Path) -> None:
    errors = validate_body(
        body("yes", "README.md", "docs/plans/sample.md", ""),
        tmp_path,
    )

    assert any("docs/specs/" in error for error in errors)


def test_rejects_path_traversal(tmp_path: Path) -> None:
    errors = validate_body(
        body("yes", "docs/specs/../README.md", "docs/plans/sample.md", ""),
        tmp_path,
    )

    assert any("invalid" in error.lower() for error in errors)


def test_rejects_absolute_and_backslash_paths(tmp_path: Path) -> None:
    absolute = validate_body(
        body("yes", str(tmp_path / "docs" / "specs" / "sample.md"), "docs/plans/sample.md", ""),
        tmp_path,
    )
    backslash = validate_body(
        body("yes", "docs\\specs\\sample.md", "docs/plans/sample.md", ""),
        tmp_path,
    )

    assert any("invalid" in error.lower() for error in absolute)
    assert any("invalid" in error.lower() for error in backslash)


def test_rejects_artifact_symlink_outside_repository(tmp_path: Path) -> None:
    spec, _ = make_repo(tmp_path)
    outside_spec = tmp_path.parent / "outside-spec.md"
    outside_spec.write_text("# Outside\n")
    spec.unlink()
    spec.symlink_to(outside_spec)

    errors = validate_body(
        body("yes", "docs/specs/sample.md", "docs/plans/sample.md", ""),
        tmp_path,
    )

    assert any("outside the repository" in error for error in errors)


def test_rejects_artifact_symlink_to_wrong_directory(tmp_path: Path) -> None:
    spec, plan = make_repo(tmp_path)
    spec.unlink()
    spec.symlink_to(plan)

    errors = validate_body(
        body("yes", "docs/specs/sample.md", "docs/plans/sample.md", ""),
        tmp_path,
    )

    assert any("docs/specs/" in error for error in errors)


def test_rejects_legacy_artifact_paths(tmp_path: Path) -> None:
    errors = validate_body(
        body("yes", "_spec/sample.md", "_plan/sample.md", ""),
        tmp_path,
    )
    assert any("docs/specs/" in error for error in errors)
    assert any("docs/plans/" in error for error in errors)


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

    assert any("Product behavior change" in error for error in missing)
    assert any("Product behavior change" in error for error in duplicate)


def test_pr_template_contains_required_fields() -> None:
    template = Path(".github/pull_request_template.md").read_text()

    for label in ("Product behavior change", "Spec", "Plan", "Reason"):
        assert f"- {label}:" in template
