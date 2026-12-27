"""Deterministic Composer bundle metadata; unchanged content keeps its timestamp."""

import argparse
import os
from datetime import UTC, datetime
from pathlib import Path

from .files import Json, Object, hash_file, object_value, read_object, write_object


def bundle_metadata(stage: Path) -> Object:
    composer = read_object(stage / "composer.json")
    lock = read_object(stage / "composer.lock")
    raw = lock.get("packages", [])
    if not isinstance(raw, list):
        raise ValueError("Invalid Composer lock packages")
    packages: list[Json] = []
    for item in raw:
        package = object_value(item)
        dist = object_value(package.get("dist", {}))
        source = object_value(package.get("source", {}))
        packages.append(
            {
                "name": package["name"],
                "version": package["version"],
                "reference": dist.get("reference") or source.get("reference"),
            }
        )
    return {
        "schema_version": "1.0",
        "generator": "jwsoft-tiptap-editor harness.jw_harness.vendor_manifest",
        "target": "plugin:jwsoft-tiptap-editor",
        "composer_json_sha256": hash_file(stage / "composer.json"),
        "composer_lock_sha256": hash_file(stage / "composer.lock"),
        "zip_sha256": hash_file(stage / "vendor-bundle.zip"),
        "zip_size": (stage / "vendor-bundle.zip").stat().st_size,
        "package_count": len(packages),
        "php_requirement": object_value(composer.get("require", {})).get("php"),
        "g7_version": ">=7.0.9",
        "packages": packages,
    }


def generate_manifest(stage: Path, previous: Path | None, epoch: int) -> Object:
    metadata = bundle_metadata(stage)
    generated_at = (
        datetime.fromtimestamp(epoch, UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    )
    if previous is not None and previous.exists():
        old = read_object(previous)
        timestamp = old.pop("generated_at", None)
        if isinstance(timestamp, str) and old == metadata:
            # Invalid historical timestamps must never be propagated.
            datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            generated_at = timestamp
    manifest = {
        "schema_version": metadata.pop("schema_version"),
        "generated_at": generated_at,
        **metadata,
    }
    write_object(stage / "vendor-bundle.json", manifest)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("previous", type=Path, nargs="?")
    args = parser.parse_args()
    generate_manifest(
        args.stage.resolve(), args.previous, int(os.environ.get("SOURCE_DATE_EPOCH", "315532800"))
    )
