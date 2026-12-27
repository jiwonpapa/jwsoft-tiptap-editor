"""The same fixed acceptance gates, checked against fresh executed artifacts."""

import argparse
import re
import subprocess
from dataclasses import replace
from pathlib import Path

from .contracts import records
from .files import (
    ROOT,
    Json,
    Object,
    hash_file,
    read_object,
    string_value,
    write_object,
)
from .process import run
from .provenance import source_fingerprint
from .release_phases import partition_release_rows
from .stable_artifact import current_package, validate_stable_artifact
from .stable_context import StableContext

ERRORS = (ValueError, OSError, RuntimeError, subprocess.SubprocessError)


def acceptance(root: Path) -> list[Object]:
    text = (root / "docs/acceptance/sirsoft-ckeditor5-parity.md").read_text()
    rows: list[Object] = []
    for checked, label in re.findall(r"^- \[([ x])\] (.+)$", text, re.MULTILINE):
        tagged = re.fullmatch(r"(.*?)\s+<!-- p0:([a-z0-9.-]+) -->", label)
        if not tagged:
            raise ValueError("P0 requirement missing evidence ID")
        rows.append({"checked": checked == "x", "requirement": tagged[1], "id": tagged[2]})
    if not rows or len({string_value(row["id"]) for row in rows}) != len(rows):
        raise ValueError("Empty or duplicate acceptance requirements")
    return rows


def verify_requirement(
    context: StableContext, row: Object, item: Object, cache: dict[str, str | None]
) -> tuple[Object, bool]:
    reasons: list[Json] = (
        [] if row.get("checked") is True else ["acceptance checklist is not approved"]
    )
    artifacts = item.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise ValueError("Stable coverage artifact missing")
    for raw in artifacts:
        path = string_value(raw)
        if path not in cache:
            try:
                validate_stable_artifact(context, path)
                cache[path] = None
            except ERRORS as error:
                cache[path] = str(error)
        if cache[path]:
            reasons.append(f"{path}: {cache[path]}")
    base: Object = {"id": row["id"], "requirement": row["requirement"]}
    if reasons:
        return {**base, "reasons": reasons}, False
    return {**base, "gate": item["gate"], "artifacts": artifacts}, True


def run_readiness(root: Path, phase: str = "final") -> Object:
    rows = acceptance(root)
    items = records(read_object(root / "harness/contracts/stable-readiness.json"), "items")
    coverage = {string_value(item["id"]): item for item in items}
    if set(coverage) != {string_value(row["id"]) for row in rows}:
        raise ValueError("P0 checklist and coverage contract differ")
    version = string_value(read_object(root / "package.json")["version"])
    bundle = root / "dist/js/plugin.iife.js"
    context = StableContext(
        root, version, source_fingerprint(root), hash_file(bundle) if bundle.is_file() else None
    )
    package_blocker = None
    try:
        context = replace(context, artifact_sha256=current_package(context))
    except ERRORS as error:
        package_blocker = str(error)
    clean = not run(["git", "status", "--porcelain"], root, capture=True)
    blockers: list[Json] = [] if clean else ["Git worktree is not clean"]
    required, deferred = partition_release_rows(rows, phase)
    verified: list[Json] = []
    remaining: list[Json] = []
    cache: dict[str, str | None] = {}
    for row in required:
        result, passed = verify_requirement(context, row, coverage[string_value(row["id"])], cache)
        (verified if passed else remaining).append(result)
    output: Object = {
        "schemaVersion": 3,
        "phase": phase,
        "status": "pass" if not remaining and not blockers else "blocked",
        "pluginVersion": version,
        "sourceFingerprint": context.fingerprint,
        "runtimeSha256": context.runtime_sha256,
        "artifactSha256": context.artifact_sha256,
        "packageBlocker": package_blocker,
        "cleanTree": clean,
        "globalBlockers": blockers,
        "totalCount": len(rows),
        "requiredCount": len(required),
        "deferredCount": len(deferred),
        "deferred": [{"id": row["id"], "requirement": row["requirement"]} for row in deferred],
        "verifiedCount": len(verified),
        "remainingCount": len(remaining),
        "verified": verified,
        "remaining": remaining,
    }
    name = "stable-readiness" if phase == "final" else f"{phase}-readiness"
    write_object(root / f"test-results/release/{name}.json", output)
    print(f"[jwsoft] {phase} readiness: {len(verified)}/{len(required)}, {len(deferred)} deferred")
    return output


def require_readiness(root: Path, phase: str) -> None:
    if run_readiness(root, phase)["status"] != "pass":
        raise ValueError(f"{phase} readiness is blocked; inspect test-results/release")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--phase", choices=("candidate", "predeploy", "production", "final"), default="final"
    )
    args = parser.parse_args()
    require_readiness(ROOT, args.phase)
