"""Source-only audit must not erase independently verified archive evidence."""

import tempfile
import unittest
import zipfile
from pathlib import Path

from harness.jw_harness.files import ROOT, read_object
from harness.jw_harness.license_audit import LICENSE_ENTRIES, license_audit
from harness.jw_harness.process import run
from harness.tests.test_product_validation import write


def fixture(root: Path) -> None:
    for name in ("package", "plugin", "composer"):
        write(root, f"{name}.json", {"version": "1.0.0", "license": "Apache-2.0", "private": True})
    write(root, "package-lock.json", {"packages": {}})
    write(root, "composer.lock", {"packages": []})
    (root / "LICENSE").write_text((ROOT / "LICENSE").read_text())
    (root / "NOTICE").write_text("Synthetic test NOTICE")
    (root / "THIRD_PARTY_NOTICES.md").write_text("")
    artifact = root / ".build/jwsoft-tiptap-editor-1.0.0.zip"
    artifact.parent.mkdir()
    with zipfile.ZipFile(artifact, "w") as archive:
        for name in LICENSE_ENTRIES:
            archive.writestr(f"jwsoft-tiptap-editor/{name}", "Synthetic attribution fixture")
    run(["git", "init", "-q", str(root)], root)


class LicenseEvidenceTests(unittest.TestCase):
    def test_source_and_archive_write_separate_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture(root)
            license_audit(root, artifact=True)
            target = root / "test-results/release/license.json"
            original = target.read_bytes()
            license_audit(root)
            self.assertEqual(target.read_bytes(), original)
            source = read_object(root / "test-results/release/license-source.json")
            self.assertIs(source["artifactChecked"], False)
            self.assertIs(read_object(target)["artifactChecked"], True)

    def test_license_identity_and_missing_attribution_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture(root)
            write(root, "package.json", {"version": "1.0.0", "license": "MIT", "private": True})
            with self.assertRaises(ValueError):
                license_audit(root)
            write(
                root, "package.json", {"version": "1.0.0", "license": "Apache-2.0", "private": True}
            )
            for name, license_value, notice in (
                ("example", "GPL-3.0", "`example@1`"),
                ("example", "MIT", ""),
                ("@tiptap-pro/example", "MIT", "`@tiptap-pro/example@1`"),
            ):
                write(
                    root,
                    "package-lock.json",
                    {
                        "packages": {
                            f"node_modules/{name}": {"version": "1", "license": license_value}
                        }
                    },
                )
                (root / "THIRD_PARTY_NOTICES.md").write_text(notice)
                with self.subTest(name=name, license=license_value), self.assertRaises(ValueError):
                    license_audit(root)
