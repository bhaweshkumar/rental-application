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
    directory_parts = PurePosixPath(directory).parts
    if (
        path.is_absolute()
        or ".." in path.parts
        or len(path.parts) <= len(directory_parts)
        or path.parts[:len(directory_parts)] != directory_parts
        or path.suffix.lower() != ".md"
    ):
        return [f"{label} path is invalid; use a Markdown file under {directory}/."]

    checkout = root.resolve()
    target = (root / Path(*path.parts)).resolve()
    try:
        target.relative_to(checkout)
    except ValueError:
        return [f"{label} path resolves outside the repository."]
    try:
        target.relative_to(checkout / directory)
    except ValueError:
        return [f"{label} path must resolve under {directory}/."]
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

    errors.extend(_validate_artifact(spec, "docs/specs", "Spec", root))
    errors.extend(_validate_artifact(plan, "docs/plans", "Plan", root))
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
