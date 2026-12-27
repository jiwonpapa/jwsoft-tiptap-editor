"""Validate required documentation and repository-contained Markdown links."""

import re
from pathlib import Path
from urllib.parse import unquote

REQUIRED = (
    "README.md",
    "CONSTITUTION.md",
    "SECURITY.md",
    "CONTRIBUTING.md",
    "docs/01-product-brief.md",
    "docs/02-mvp-scope.md",
    "docs/03-architecture.md",
    "docs/04-security.md",
    "docs/05-compatibility.md",
    "docs/06-installation.md",
    "docs/07-development.md",
    "docs/08-testing.md",
    "docs/09-deployment.md",
    "docs/10-release.md",
    "docs/11-work-breakdown.md",
    "docs/acceptance/sirsoft-ckeditor5-parity.md",
)
EXCLUDED = {
    ".git",
    ".build",
    "coverage",
    "dist",
    "node_modules",
    "playwright-report",
    "test-results",
    "vendor",
    ".venv",
}


def markdown_files(root: Path) -> list[Path]:
    files = []
    for path in root.iterdir():
        if path.name in EXCLUDED or path.is_symlink():
            continue
        if path.is_dir():
            files.extend(markdown_files(path))
        elif path.suffix == ".md":
            files.append(path)
    return files


def validate_docs(root: Path) -> None:
    root = root.resolve()
    for relative in REQUIRED:
        if not (root / relative).is_file():
            raise ValueError(f"Required document missing: {relative}")
    for path in markdown_files(root):
        for raw in re.findall(r"\[[^\]]*\]\(([^)]+)\)", path.read_text()):
            target = raw.strip().removeprefix("<").removesuffix(">").split("#")[0]
            if not target or re.match(r"(?:https?:|mailto:)", target):
                continue
            resolved = (path.parent / unquote(target)).resolve()
            if not resolved.is_relative_to(root) or not resolved.exists():
                raise ValueError(f"Invalid repository link: {path.relative_to(root)}: {target}")
