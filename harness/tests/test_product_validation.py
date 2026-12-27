"""Normal and refusal cases retained from the four retired Node validators."""

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from harness.jw_harness.contracts import validate_contracts
from harness.jw_harness.documentation import REQUIRED as DOCUMENTS
from harness.jw_harness.documentation import validate_docs
from harness.jw_harness.files import ROOT, hash_file
from harness.jw_harness.install_source import validate_install_source
from harness.jw_harness.product_manifest import validate_manifest


def write(root: Path, name: str, value: object) -> None:
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(value))


class ManifestTests(unittest.TestCase):
    def test_identity_contracts(self) -> None:
        mutations = (
            ("package.json", "version", "invalid"),
            ("plugin.json", "identifier", "other-plugin"),
            ("components.json", "identifier", "other-plugin"),
            ("plugin.json", "g7_version", ">=7.0.0"),
            ("plugin.json", "assets", {"js": {"output": "other.js"}}),
            ("plugin.json", "github_url", "https://example.com"),
            ("package.json", "private", False),
            ("package.json", "license", "MIT"),
            ("composer.json", "license", "MIT"),
            ("plugin.json", "license", "MIT"),
            ("plugin.json", "name", {"ko": "other", "en": "jw-editor"}),
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            originals = {
                name: json.loads((ROOT / name).read_text())
                for name in (
                    "package.json",
                    "composer.json",
                    "plugin.json",
                    "components.json",
                )
            }
            for name, value in originals.items():
                write(root, name, value)
            validate_manifest(root)
            for name, key, value in mutations:
                with self.subTest(name=name, key=key):
                    changed = {**originals[name], key: value}
                    write(root, name, changed)
                    with self.assertRaises(ValueError):
                        validate_manifest(root)
                    write(root, name, originals[name])


class DocumentationTests(unittest.TestCase):
    def test_required_documents_and_link_boundaries(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in DOCUMENTS:
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("# Documentation\n")
            readme = root / "README.md"
            readme.write_text("[ok](docs/01-product-brief.md#heading) [web](https://example.com)")
            validate_docs(root)
            for link in ("missing.md", "../outside.md", "%2e%2e/outside.md"):
                readme.write_text(f"[bad]({link})")
                with self.subTest(link=link), self.assertRaises(ValueError):
                    validate_docs(root)
            readme.unlink()
            with self.assertRaises(ValueError):
                validate_docs(root)


class ContractTests(unittest.TestCase):
    def fixture(self, root: Path) -> None:
        for name in ("g7-surfaces", "ckeditor-parity", "stable-readiness"):
            write(
                root,
                f"harness/contracts/{name}.json",
                {
                    "schemaVersion": 1,
                    "items": [{"id": "test.case", "artifacts": ["proof.json"]}],
                },
            )
        for name in ("security-corpus", "legacy-html"):
            write(root, f"harness/fixtures/{name}.json", {"cases": [{"id": "one"}]})
        target = root / "docs/acceptance/sirsoft-ckeditor5-parity.md"
        target.parent.mkdir(parents=True)
        target.write_text("- [x] Requirement <!-- p0:test.case -->\n")

    def test_contract_and_fixture_rejections(self) -> None:
        mutations = (
            {"schemaVersion": 2, "items": [{"id": "test.case"}]},
            {"schemaVersion": 1, "items": []},
            {"schemaVersion": 1, "items": [{"id": "bad id"}]},
            {"schemaVersion": 1, "items": [{"id": "a"}, {"id": "a"}]},
            {"schemaVersion": 1, "items": [{"id": "test.case", "artifacts": []}]},
            {"schemaVersion": 1, "items": [{"id": "test.case", "artifacts": ["../bad"]}]},
            {"schemaVersion": 1, "items": [{"id": "test.case", "artifacts": ["/bad"]}]},
            {"schemaVersion": 1, "items": [{"id": "test.case", "artifacts": [42]}]},
            {"schemaVersion": 1, "items": [{"id": "other", "artifacts": ["proof.json"]}]},
        )
        for mutation in mutations:
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.fixture(root)
                validate_contracts(root)
                write(root, "harness/contracts/stable-readiness.json", mutation)
                with self.assertRaises(ValueError):
                    validate_contracts(root)

    def test_acceptance_and_fixture_ids(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.fixture(root)
            target = root / "docs/acceptance/sirsoft-ckeditor5-parity.md"
            original = target.read_text()
            for text in ("- [x] No ID\n", original + original):
                target.write_text(text)
                with self.assertRaises(ValueError):
                    validate_contracts(root)
            target.write_text(original)
            cases: tuple[dict[str, object], ...] = (
                {"cases": []},
                {"cases": [{"id": "a"}, {"id": "a"}]},
            )
            for value in cases:
                write(root, "harness/fixtures/security-corpus.json", value)
                with self.assertRaises(ValueError):
                    validate_contracts(root)


class InstallSourceTests(unittest.TestCase):
    def fixture(self, root: Path) -> dict[str, object]:
        for name in ("dist/js/plugin.iife.js", "dist/js/image-editor.iife.js"):
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("runtime")
        write(root, "composer.json", {})
        packages = [{"name": "vendor/package", "version": "1.0.0", "dist": {"reference": "abc"}}]
        write(root, "composer.lock", {"packages": packages})
        with zipfile.ZipFile(root / "vendor-bundle.zip", "w") as archive:
            archive.writestr("autoload.php", "<?php")
        manifest: dict[str, object] = {
            "composer_json_sha256": hash_file(root / "composer.json"),
            "composer_lock_sha256": hash_file(root / "composer.lock"),
            "zip_sha256": hash_file(root / "vendor-bundle.zip"),
            "zip_size": (root / "vendor-bundle.zip").stat().st_size,
            "packages": [{"name": "vendor/package", "version": "1.0.0", "reference": "abc"}],
        }
        write(root, "vendor-bundle.json", manifest)
        return manifest

    def test_bundle_integrity_and_missing_runtime(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original = self.fixture(root)
            validate_install_source(root)
            for key, value in (
                ("composer_json_sha256", "0" * 64),
                ("composer_lock_sha256", "0" * 64),
                ("zip_sha256", "0" * 64),
                ("zip_size", 0),
                ("packages", []),
            ):
                with self.subTest(key=key):
                    write(root, "vendor-bundle.json", {**original, key: value})
                    with self.assertRaises(ValueError):
                        validate_install_source(root)
            write(root, "vendor-bundle.json", original)
            (root / "dist/js/image-editor.iife.js").unlink()
            with self.assertRaises(ValueError):
                validate_install_source(root)


if __name__ == "__main__":
    unittest.main()
