"""Acceptance IDs, evidence artifact paths and corpus contracts."""

import re
from pathlib import Path

from .files import Object, object_value, read_object, string_value

CONTRACTS = ("g7-surfaces", "ckeditor-parity", "stable-readiness")
FIXTURES = ("security-corpus", "legacy-html")


def records(document: Object, key: str) -> list[Object]:
    values = document.get(key)
    if not isinstance(values, list) or not values:
        raise ValueError(f"Empty {key}")
    rows = [object_value(value) for value in values]
    ids = [string_value(row.get("id")) for row in rows]
    if len(set(ids)) != len(ids):
        raise ValueError(f"Duplicate {key} ID")
    return rows


def acceptance_rows(root: Path) -> list[tuple[bool, str]]:
    text = (root / "docs/acceptance/sirsoft-ckeditor5-parity.md").read_text()
    rows = []
    for checked, label in re.findall(r"^- \[([ x])\] (.+)$", text, re.MULTILINE):
        match = re.search(r"<!-- p0:([a-z0-9.-]+) -->$", label)
        if not match:
            raise ValueError(f"P0 evidence ID missing: {label}")
        rows.append((checked == "x", match[1]))
    if len({identifier for _, identifier in rows}) != len(rows):
        raise ValueError("Duplicate P0 evidence ID")
    return rows


def validate_contracts(root: Path) -> None:
    stable_ids: set[str] = set()
    for name in CONTRACTS:
        contract = read_object(root / f"harness/contracts/{name}.json")
        if type(contract.get("schemaVersion")) is not int or contract.get("schemaVersion") != 1:
            raise ValueError("Expected contract schemaVersion 1")
        rows = records(contract, "items")
        for row in rows:
            identifier = string_value(row["id"])
            if not re.fullmatch(r"[a-z0-9]+(?:[.-][a-z0-9]+)*", identifier):
                raise ValueError("Invalid contract ID")
            if name == "stable-readiness":
                stable_ids.add(identifier)
                paths = row.get("artifacts")
                if (
                    not isinstance(paths, list)
                    or not paths
                    or any(
                        not isinstance(path, str) or path.startswith("/") or ".." in path
                        for path in paths
                    )
                ):
                    raise ValueError("Invalid evidence artifact path")
    for checked, identifier in acceptance_rows(root):
        if checked and identifier not in stable_ids:
            raise ValueError(f"Completed P0 coverage missing: {identifier}")
    for name in FIXTURES:
        records(read_object(root / f"harness/fixtures/{name}.json"), "cases")
