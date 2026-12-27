"""Check bundled dependencies, archive scope and reproducible package identity."""

import re
import zipfile
from pathlib import Path

from .files import (
    ROOT,
    Json,
    Object,
    hash_file,
    object_value,
    read_object,
    string_value,
    write_object,
)
from .observation_validation import number

IMAGE_DEPENDENCIES = {
    "filerobot-image-editor": "5.0.0",
    "react": "18.3.1",
    "react-dom": "18.3.1",
    "react-filerobot-image-editor": "4.9.1",
    "react-konva": "18.2.16",
    "styled-components": "5.3.11",
}
RUNTIME_FILES = (
    "dist/js/plugin.iife.js",
    "dist/js/image-editor.iife.js",
    "resources/extensions/html-editor.json",
    "resources/extensions/html-content.json",
    "plugin.php",
    "plugin.json",
)
REMOTE_PATTERNS = (
    r"""<script[^>]+src=["']https?://""",
    r"""<link[^>]+href=["']https?://""",
    r"""(?:import|require)\s*\(?["']https?://""",
)
REQUIRED_ENTRIES = (
    "plugin.json",
    "LICENSE",
    "THIRD_PARTY_NOTICES.md",
    "config/settings/defaults.json",
    "dist/js/plugin.iife.js",
    "dist/js/image-editor.iife.js",
    "licenses/npm-manifest.json",
    "licenses/composer-manifest.json",
    "licenses/npm/dompurify/LICENSE",
    "licenses/npm/filerobot-image-editor/LICENSE",
    "licenses/npm/react/LICENSE",
    "vendor-bundle.zip",
    "vendor-bundle.json",
)
FORBIDDEN = re.compile(
    r"(^|/)(?:\.env(?:\.|$)|node_modules|tests|harness|deploy|vendor)(?:/|$)|\.test\.[^/]+$"
)


def validate_runtime(root: Path, package: Object) -> None:
    for file in RUNTIME_FILES:
        text = (root / file).read_text()
        if any(re.search(pattern, text, re.I) for pattern in REMOTE_PATTERNS):
            raise ValueError(f"Runtime CDN reference found: {file}")
    lock = object_value(read_object(root / "package-lock.json").get("packages"))
    dependencies = object_value(package.get("dependencies"))
    for name, version in IMAGE_DEPENDENCIES.items():
        if dependencies.get(name) != version:
            raise ValueError(f"Image editor dependency not pinned: {name}")
        locations = [
            location
            for location, metadata in lock.items()
            if (location == f"node_modules/{name}" or location.endswith(f"/node_modules/{name}"))
            and object_value(metadata).get("version") == version
        ]
        if len(locations) != 1:
            raise ValueError(f"Image editor dependency duplicated or stale: {name}")


def supply_chain(root: Path) -> Object:
    package = read_object(root / "package.json")
    version = string_value(package.get("version"))
    archive = root / f".build/jwsoft-tiptap-editor-{version}.zip"
    validate_runtime(root, package)
    expected: list[Json] = [f"jwsoft-tiptap-editor/{name}" for name in REQUIRED_ENTRIES]
    with zipfile.ZipFile(archive) as bundle:
        listing = bundle.namelist()
        if not set(expected) <= set(listing) or any(FORBIDDEN.search(name) for name in listing):
            raise ValueError("Required package entry missing or forbidden path present")
    checksum = hash_file(archive)
    reproducibility = read_object(root / "test-results/release/reproducibility.json")
    if (
        reproducibility.get("status") != "pass"
        or reproducibility.get("version") != version
        or number(reproducibility.get("builds")) < 2
        or reproducibility.get("artifactSha256") != checksum
    ):
        raise ValueError("Artifact does not match reproducibility evidence")
    output: Object = {
        "schemaVersion": 1,
        "status": "pass",
        "artifact": str(archive.relative_to(root)),
        "artifactSha256": checksum,
        "reproducibleChecksumVerified": True,
        "runtimeCdnReferences": 0,
        "bundledImageEditorDependencies": {**IMAGE_DEPENDENCIES},
        "npmLock": "package-lock.json",
        "composerLock": "composer.lock",
        "requiredEntries": expected,
    }
    write_object(root / "test-results/parity/supply-chain.json", output)
    return output


if __name__ == "__main__":
    supply_chain(ROOT)
