"""Check committed GitHub-install assets against Composer lock and bundle hashes."""

import zipfile
from pathlib import Path

from .files import hash_file, object_value, read_object

REQUIRED = (
    "dist/js/plugin.iife.js",
    "dist/js/image-editor.iife.js",
    "vendor-bundle.zip",
    "vendor-bundle.json",
    "composer.json",
    "composer.lock",
)


def validate_install_source(root: Path) -> None:
    for relative in REQUIRED:
        path = root / relative
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Missing GitHub install source: {relative}")
    manifest = read_object(root / "vendor-bundle.json")
    lock = read_object(root / "composer.lock")
    raw_packages = lock.get("packages", [])
    if not isinstance(raw_packages, list):
        raise ValueError("Invalid Composer packages")
    packages = []
    for raw in raw_packages:
        package = object_value(raw)
        dist = object_value(package.get("dist", {}))
        source = object_value(package.get("source", {}))
        packages.append(
            {
                "name": package["name"],
                "version": package["version"],
                "reference": dist.get("reference") or source.get("reference"),
            }
        )
    for key, relative in (
        ("composer_json_sha256", "composer.json"),
        ("composer_lock_sha256", "composer.lock"),
        ("zip_sha256", "vendor-bundle.zip"),
    ):
        if manifest.get(key) != hash_file(root / relative):
            raise ValueError(f"Vendor bundle checksum mismatch: {relative}")
    if manifest.get("zip_size") != (root / "vendor-bundle.zip").stat().st_size:
        raise ValueError("Vendor bundle size mismatch")
    if manifest.get("packages") != packages:
        raise ValueError("Vendor bundle package inventory mismatch")
    with zipfile.ZipFile(root / "vendor-bundle.zip") as archive:
        if archive.testzip() is not None:
            raise ValueError("Vendor bundle CRC mismatch")
