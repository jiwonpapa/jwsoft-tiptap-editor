"""Generate exact runtime license notices from both lockfiles."""

import argparse
from pathlib import Path

from .files import ROOT, Object
from .generated_output import emit, formatted
from .license_inventory import composer_runtime, notice_table, npm_runtime


def generate_notices(root: Path, *, check: bool = False) -> None:
    packages: list[Object] = [{"name": name, **metadata} for name, metadata in npm_runtime(root)]
    template = (root / "policy/notices.template.txt").read_text()
    source = template.replace("{{NPM_TABLE}}", notice_table(packages)).replace(
        "{{COMPOSER_TABLE}}", notice_table(composer_runtime(root))
    )
    emit(root, {"THIRD_PARTY_NOTICES.md": formatted(root, source, "markdown")}, check=check)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    generate_notices(ROOT, check=parser.parse_args().check)
