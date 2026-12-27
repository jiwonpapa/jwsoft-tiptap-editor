"""Local gates and a deliberately narrow, manual-only workflow contract."""

import re
import subprocess
from pathlib import Path

from .process import run

HOOK = "jw-editor-local-validation"
COMMAND = "./scripts/local-verify.sh"
EVENTS = ["pre-commit", "pre-push"]
DISPATCH_INPUT = [
    "    inputs:",
    "      validation_run_id:",
    "        description: Completed full validation run ID; leave empty to run validation",
    "        required: false",
    "        type: string",
]


def git(root: Path, *args: str) -> list[str]:
    try:
        return run(["git", *args], root, capture=True).splitlines()
    except subprocess.CalledProcessError as error:
        if error.returncode == 1 and "--get-all" in args:
            return []
        raise


def hook_directory(root: Path) -> Path:
    if git(root, "config", "--get-all", "core.hooksPath"):
        raise ValueError("Existing hooksPath needs explicit chaining; it will not be overwritten")
    common = Path(git(root, "rev-parse", "--git-common-dir")[0])
    return (root / common).resolve() / "hooks"


def hook_content(event: str) -> str:
    return f"#!/bin/sh\nexec ./scripts/local-verify.sh {event}\n"


def install(root: Path) -> None:
    directory = hook_directory(root)
    for event in EVENTS:
        path = directory / event
        if path.is_symlink() or (path.exists() and path.read_text() != hook_content(event)):
            raise ValueError(f"Existing {event} hook must be preserved and explicitly chained")
    directory.mkdir(exist_ok=True)
    for event in EVENTS:
        path = directory / event
        path.write_text(hook_content(event))
        path.chmod(0o700)
    # Retire only this migration's earlier named hook; global hooks remain untouched.
    command = git(root, "config", "--local", "--get-all", f"hook.{HOOK}.command")
    if command == [COMMAND]:
        for key in ("command", "event"):
            if git(root, "config", "--local", "--get-all", f"hook.{HOOK}.{key}"):
                git(root, "config", "--local", "--unset-all", f"hook.{HOOK}.{key}")
    verify(root)


def verify(root: Path) -> None:
    directory = hook_directory(root)
    for event in EVENTS:
        path = directory / event
        if path.is_symlink() or not path.is_file() or path.read_text() != hook_content(event):
            raise ValueError("Local validation hook missing or changed; run make hooks")
        if not path.stat().st_mode & 0o100:
            raise ValueError("Local validation hook is not executable")


def validation_job(text: str) -> str:
    match = re.search(r"(?ms)^  validate:\n.*?(?=^  [a-zA-Z_][a-zA-Z0-9_-]*:\n|\Z)", text)
    if not match:
        raise ValueError("Required validate job must remain")
    return match[0].rstrip()


def reporting_boundary(text: str) -> None:
    reporter = text.split("  report_validate:\n", 1)[1].split("\n  validate:\n", 1)[0]
    permissions = (
        "    permissions:\n      contents: read\n      actions: read\n      statuses: write\n"
    )
    if permissions not in reporter or text.count("statuses: write") != 1:
        raise ValueError("Only the isolated reporter may write commit status")
    required = (
        "persist-credentials: false",
        "ref: ${{ github.workflow_sha }}",
        "sparse-checkout-cone-mode: false",
        "python3 -I -c",
        'runpy.run_module("harness.jw_harness.manual_status"',
        "GITHUB_TOKEN: ${{ github.token }}",
        "needs: report_validate",
        "inputs.validation_run_id == ''",
        "name: verification-evidence-${{ github.run_id }}-${{ github.run_attempt }}",
    )
    if any(item not in text for item in required):
        raise ValueError("Manual status isolation or same-attempt evidence binding is missing")
    if any(item in reporter for item in ("npm ", "composer ", "make ", "pull_request_target")):
        raise ValueError("The write-enabled reporter must not execute product tests")
    if "permissions:" in validation_job(text) or "GITHUB_TOKEN:" in validation_job(text):
        raise ValueError("Validation execution must remain read-only")


def workflows(root: Path) -> None:
    directory = root / ".github/workflows"
    if {p.name for p in directory.iterdir()} != {"ci.yml", "release.yml"}:
        raise ValueError("Unreviewed workflow file")
    for name in ("ci.yml", "release.yml"):
        text = (directory / name).read_text()
        lines = text.splitlines()
        if lines[2:4] != ["on:", "  workflow_dispatch:"]:
            raise ValueError("Only canonical workflow_dispatch is allowed")
        event_end = next(
            (i for i in range(3, len(lines)) if lines[i] and not lines[i][0].isspace()), len(lines)
        )
        event_lines = [line for line in lines[2:event_end] if line.strip()]
        if event_lines not in (
            ["on:", "  workflow_dispatch:"],
            ["on:", "  workflow_dispatch:", *DISPATCH_INPUT],
        ):
            raise ValueError("Additional workflow event or dispatch configuration forbidden")
        for index, line in enumerate(lines):
            key = line.strip().split(":", 1)[0].strip("\"'")
            if key == "on" and index != 2:
                raise ValueError("Duplicate workflow event declaration")
            if key in {
                "push",
                "pull_request",
                "pull_request_target",
                "schedule",
                "workflow_run",
                "repository_dispatch",
                "workflow_call",
            }:
                raise ValueError("Automatic or indirect workflow event forbidden")
        validation_job(text)
        if "  report_validate:\n" in text:
            reporting_boundary(text)
    if validation_job((directory / "ci.yml").read_text()) != validation_job(
        (directory / "release.yml").read_text()
    ):
        raise ValueError("Manual validate jobs must execute identical checks")


def verify_tree(root: Path, event: str) -> None:
    if event not in ("local", *EVENTS):
        raise ValueError("Unknown validation event")
    git(root, "diff", "--quiet")
    if git(root, "ls-files", "--others", "--exclude-standard"):
        raise ValueError("Stage reviewed source before validation; untracked files remain")
    if event == "pre-push":
        git(root, "diff", "--cached", "--quiet", "HEAD")


def main() -> None:
    import sys

    root = Path.cwd()
    if sys.argv[1:] == ["install"]:
        install(root)
    elif sys.argv[1:2] == ["verify"] and len(sys.argv) in (2, 3):
        verify(root)
        workflows(root)
        if len(sys.argv) == 3:
            verify_tree(root, sys.argv[2])
    else:
        raise ValueError("Expected install or verify")


if __name__ == "__main__":
    main()
