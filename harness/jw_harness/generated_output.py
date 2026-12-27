"""Python owns generation and verification; Prettier remains a native formatter."""

import tempfile
from pathlib import Path

from .process import run


def formatted(root: Path, source: str, parser: str) -> str:
    with tempfile.TemporaryDirectory(prefix="jw-codegen-") as directory:
        target = Path(directory) / "source"
        target.write_text(source)
        run(
            [str(root / "node_modules/.bin/prettier"), "--write", "--parser", parser, str(target)],
            root,
            capture=True,
        )
        return target.read_text()


def emit(root: Path, outputs: dict[str, str], *, check: bool) -> None:
    stale = []
    for relative, source in outputs.items():
        target = root / relative
        if check:
            if not target.is_file() or target.read_text() != source:
                stale.append(relative)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(source)
    if stale:
        raise ValueError(f"Generated outputs stale: {', '.join(stale)}")
