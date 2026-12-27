"""Normal and refusal tests for migrated performance and archive supply-chain gates."""

import tempfile
import unittest
import zipfile
from pathlib import Path

from harness.jw_harness.files import hash_file
from harness.jw_harness.performance_budget import performance_budget
from harness.jw_harness.supply_chain import (
    IMAGE_DEPENDENCIES,
    REQUIRED_ENTRIES,
    RUNTIME_FILES,
    supply_chain,
)
from harness.tests.test_product_validation import write


class ArtifactToolTests(unittest.TestCase):
    def test_performance_observations_and_limits(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("plugin.iife.js", "image-editor.iife.js"):
                target = root / f"dist/js/{name}"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("synthetic local runtime")
            file = "test-results/parity/browser/evidence.json"
            write(
                root,
                file,
                {"performance": {"readyMs": [100, 200, 300, 400, 500], "instances": [1] * 5}},
            )
            result = performance_budget(root)
            self.assertEqual(result["status"], "pass")
            for ready, instances in (
                ([3000] * 5, [1] * 5),
                ([100] * 5, [2] * 5),
                ([100] * 4, [1] * 5),
                ([True] * 5, [1] * 5),
            ):
                write(root, file, {"performance": {"readyMs": ready, "instances": instances}})
                with self.subTest(ready=ready, instances=instances), self.assertRaises(ValueError):
                    performance_budget(root)

    def supply_fixture(self, root: Path, extra: str | None = None) -> Path:
        for file in RUNTIME_FILES:
            target = root / file
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("local fixture")
        write(root, "package.json", {"version": "1.0.0", "dependencies": IMAGE_DEPENDENCIES})
        write(
            root,
            "package-lock.json",
            {
                "packages": {
                    f"node_modules/{name}": {"version": version}
                    for name, version in IMAGE_DEPENDENCIES.items()
                }
            },
        )
        archive = root / ".build/jwsoft-tiptap-editor-1.0.0.zip"
        archive.parent.mkdir(exist_ok=True)
        with zipfile.ZipFile(archive, "w") as bundle:
            for file in REQUIRED_ENTRIES:
                bundle.writestr(f"jwsoft-tiptap-editor/{file}", "synthetic archive fixture")
            if extra:
                bundle.writestr(f"jwsoft-tiptap-editor/{extra}", "forbidden")
        write(
            root,
            "test-results/release/reproducibility.json",
            {
                "status": "pass",
                "version": "1.0.0",
                "builds": 2,
                "artifactSha256": hash_file(archive),
            },
        )
        return archive

    def test_supply_chain_rejects_remote_code_and_stale_checksum(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.supply_fixture(root)
            self.assertEqual(supply_chain(root)["status"], "pass")
            runtime = root / "dist/js/plugin.iife.js"
            runtime.write_text('<script src="https://example.com/remote.js"></script>')
            with self.assertRaisesRegex(ValueError, "CDN"):
                supply_chain(root)
            runtime.write_text("local fixture")
            write(
                root,
                "test-results/release/reproducibility.json",
                {"status": "pass", "version": "1.0.0", "builds": 2, "artifactSha256": "0" * 64},
            )
            with self.assertRaisesRegex(ValueError, "reproducibility"):
                supply_chain(root)

    def test_supply_chain_rejects_development_paths_in_archives(self) -> None:
        for extra in (
            ".env",
            "node_modules/secret.js",
            "tests/test.php",
            "harness/runner.py",
            "vendor/autoload.php",
            "resources/source.test.ts",
        ):
            with self.subTest(extra=extra), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.supply_fixture(root, extra)
                with self.assertRaisesRegex(ValueError, "forbidden path"):
                    supply_chain(root)
