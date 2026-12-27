"""Runtime license allowlists and optional release-archive attribution audit."""

import argparse
import zipfile
from pathlib import Path

from .files import ROOT, Object, hash_file, read_object, string_value, write_object
from .license_inventory import composer_runtime, npm_runtime
from .provenance import source_fingerprint

ALLOWED_NPM = {"MIT", "ISC", "Apache-2.0", "BSD-3-Clause", "CC-BY-4.0", "(MPL-2.0 OR Apache-2.0)"}
LICENSE_ENTRIES = (
    "LICENSE",
    "NOTICE",
    "THIRD_PARTY_NOTICES.md",
    "licenses/npm-manifest.json",
    "licenses/composer-manifest.json",
    "licenses/npm/dompurify/LICENSE",
)


def validate_license_metadata(root: Path) -> tuple[int, int]:
    npm = read_object(root / "package.json")
    plugin, composer = read_object(root / "plugin.json"), read_object(root / "composer.json")
    if npm.get("private") is not True or any(
        item.get("license") != "Apache-2.0" for item in (npm, plugin, composer)
    ):
        raise ValueError("Private npm and Apache-2.0 product metadata required")
    text = (root / "LICENSE").read_text()
    if (
        not all(
            marker in text
            for marker in (
                "Apache License",
                "Version 2.0, January 2004",
                "END OF TERMS AND CONDITIONS",
            )
        )
        or not (root / "NOTICE").exists()
    ):
        raise ValueError("Apache-2.0 LICENSE or product NOTICE missing")
    notices = (root / "THIRD_PARTY_NOTICES.md").read_text()
    runtime = npm_runtime(root)
    php = composer_runtime(root)
    for name, metadata in runtime:
        license_value = metadata.get("license")
        if not isinstance(license_value, str) or license_value not in ALLOWED_NPM:
            raise ValueError(f"Unapproved npm runtime license: {name}")
        if f"`{name}@{string_value(metadata.get('version'))}`" not in notices:
            raise ValueError(f"npm dependency absent from notices: {name}")
        if name.startswith("@tiptap-pro/"):
            raise ValueError(f"Tiptap Pro dependency not approved: {name}")
    for package in php:
        licenses = package.get("license")
        values = licenses if isinstance(licenses, list) else [licenses]
        if any(value != "MIT" for value in values):
            raise ValueError(f"Unapproved Composer runtime license: {package.get('name')}")
        if f"`{package.get('name')}@{package.get('version')}`" not in notices:
            raise ValueError("Composer dependency absent from notices")
    return len(runtime), len(php)


def license_audit(root: Path, *, artifact: bool = False) -> Object:
    npm_count, composer_count = validate_license_metadata(root)
    version = string_value(read_object(root / "package.json").get("version"))
    archive = root / f".build/jwsoft-tiptap-editor-{version}.zip"
    if artifact:
        with zipfile.ZipFile(archive) as package:
            expected = {f"jwsoft-tiptap-editor/{name}" for name in LICENSE_ENTRIES}
            if not expected <= set(package.namelist()):
                raise ValueError("Artifact license entry missing")
    output: Object = {
        "schemaVersion": 1,
        "status": "pass",
        "productLicense": "Apache-2.0",
        "npmRuntimePackages": npm_count,
        "composerRuntimePackages": composer_count,
        "tiptapProPackages": 0,
        "domPurifyLicenseOption": "Apache-2.0",
        "artifactChecked": artifact,
        "sourceFingerprint": source_fingerprint(root),
        "artifactSha256": hash_file(archive) if artifact else None,
    }
    name = "license" if artifact else "license-source"
    write_object(root / f"test-results/release/{name}.json", output)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", action="store_true")
    license_audit(ROOT, artifact=parser.parse_args().artifact)
