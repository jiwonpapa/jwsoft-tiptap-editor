"""Compare two actual package builds at the same source epoch."""

import os
from pathlib import Path

from .files import ROOT, Object, hash_file, read_object, string_value, write_object
from .process import run
from .provenance import source_fingerprint


def reproducible_package(root: Path) -> Object:
    version = string_value(read_object(root / "package.json")["version"])
    archive = root / f".build/jwsoft-tiptap-editor-{version}.zip"
    epoch = run(["git", "log", "-1", "--format=%ct"], root, capture=True)
    environment = {**os.environ, "SOURCE_DATE_EPOCH": epoch}
    checksums: list[str] = []
    for _ in range(2):
        run(["make", "package"], root, environment=environment)
        checksums.append(hash_file(archive))
    if len(set(checksums)) != 1:
        raise ValueError("Package builds are not reproducible")
    output: Object = {
        "schemaVersion": 1,
        "status": "pass",
        "version": version,
        "sourceFingerprint": source_fingerprint(root),
        "runtimeSha256": hash_file(root / "dist/js/plugin.iife.js"),
        "imageEditorRuntimeSha256": hash_file(root / "dist/js/image-editor.iife.js"),
        "sourceDateEpoch": int(epoch),
        "builds": len(checksums),
        "artifact": str(archive.relative_to(root)),
        "artifactSha256": checksums[0],
    }
    write_object(root / "test-results/release/reproducibility.json", output)
    return output


if __name__ == "__main__":
    reproducible_package(ROOT)
