"""Copy exact runtime license bytes into a confined packaging stage."""

import argparse
import re
import shutil
from pathlib import Path

from .files import (
    ROOT,
    Json,
    Object,
    hash_file,
    object_value,
    read_object,
    repository_file,
    string_value,
    write_object,
)
from .license_inventory import composer_runtime, npm_runtime
from .license_source import fallback_hash, packaged_license_directory


def license_sources(root: Path, name: str, metadata: Object) -> list[tuple[Path, str, str | None]]:
    directory = (root / "node_modules" / name).resolve(strict=True)
    if not directory.is_relative_to((root / "node_modules").resolve()):
        raise ValueError("Runtime package path escapes node_modules")
    sources: list[tuple[Path, str, str | None]] = [
        (path, path.name, None)
        for path in sorted(directory.iterdir())
        if path.is_file() and re.match(r"(?:licen[cs]e|copying|notice)", path.name, re.I)
    ]
    if sources:
        return sources
    policy = read_object(root / "policy/runtime-license-sources.json")
    if policy.get("schemaVersion") != 1:
        raise ValueError("Invalid runtime license source schema")
    fallbacks = object_value(policy.get("packages"))
    fallback = object_value(fallbacks.get(name))
    source = repository_file(root, string_value(fallback.get("file")))
    if not source.is_relative_to((root / "licenses/sources").resolve()):
        raise ValueError("Runtime license fallback escapes approved sources")
    destination = string_value(fallback.get("destination"))
    entry: Object = {
        "file": str(packaged_license_directory(name) / destination),
        "upstream": fallback.get("upstream"),
    }
    fallback_hash(root, fallbacks, {"name": name, **metadata}, entry)
    return [(source, destination, string_value(fallback.get("upstream")))]


def copy_runtime_licenses(root: Path, stage: Path) -> None:
    stage = stage.resolve()
    build = (root / ".build").resolve()
    if stage == build or not stage.is_relative_to(build):
        raise ValueError("License stage must be inside .build")
    packages: list[Json] = []
    for name, metadata in npm_runtime(root):
        destination = stage / packaged_license_directory(name)
        if not destination.resolve().is_relative_to(stage):
            raise ValueError("License destination escapes stage")
        destination.mkdir(parents=True, exist_ok=True)
        files: list[Json] = []
        for source, filename, upstream in license_sources(root, name, metadata):
            target = destination / filename
            if target.parent != destination or target.is_symlink():
                raise ValueError("Invalid runtime license destination")
            shutil.copyfile(source, target)
            item: Object = {"file": str(target.relative_to(stage)), "sha256": hash_file(target)}
            if upstream:
                item["upstream"] = upstream
            files.append(item)
        packages.append(
            {
                "name": name,
                "version": metadata.get("version"),
                "license": metadata.get("license"),
                "files": files,
            }
        )
    packages.sort(key=lambda item: string_value(object_value(item).get("name")))
    composer: list[Json] = sorted(
        [
            {key: package.get(key) for key in ("name", "version", "license")}
            for package in composer_runtime(root)
        ],
        key=lambda item: string_value(object_value(item).get("name")),
    )
    write_object(stage / "licenses/npm-manifest.json", {"schemaVersion": 1, "packages": packages})
    write_object(
        stage / "licenses/composer-manifest.json", {"schemaVersion": 1, "packages": composer}
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    copy_runtime_licenses(ROOT, parser.parse_args().stage)
