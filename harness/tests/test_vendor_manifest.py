"""Ported Node manifest idempotency and input-refusal regression."""

import tempfile
import unittest
from pathlib import Path

from harness.jw_harness.vendor_manifest import generate_manifest
from harness.tests.test_product_validation import write


class VendorManifestTests(unittest.TestCase):
    def test_same_content_keeps_time_changed_lock_changes_time(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            stage = Path(directory)
            write(stage, "composer.json", {"require": {"php": "^8.2"}})
            write(
                stage,
                "composer.lock",
                {"packages": [{"name": "example/runtime", "version": "1.0.0"}]},
            )
            (stage / "vendor-bundle.zip").write_bytes(b"bundle")
            target = stage / "vendor-bundle.json"
            first = generate_manifest(stage, target, 1_700_000_000)
            unchanged = generate_manifest(stage, target, 1_800_000_000)
            self.assertEqual(first, unchanged)
            write(
                stage,
                "composer.lock",
                {"packages": [{"name": "example/runtime", "version": "1.0.1"}]},
            )
            changed = generate_manifest(stage, target, 1_900_000_000)
            self.assertEqual(changed["generated_at"], "2030-03-17T17:46:40.000Z")
            self.assertNotEqual(first["generated_at"], changed["generated_at"])
            (stage / "vendor-bundle.zip").unlink()
            with self.assertRaises(FileNotFoundError):
                generate_manifest(stage, target, 1_900_000_000)
