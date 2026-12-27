"""Gate decisions under fixed 62 requirements; artifact authenticity is tested separately."""

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from harness.jw_harness.files import ROOT
from harness.jw_harness.readiness import run_readiness


class ReadinessTests(unittest.TestCase):
    def test_normal_refusal_and_dirty_states(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative in (
                "docs/acceptance/sirsoft-ckeditor5-parity.md",
                "harness/contracts/stable-readiness.json",
                "package.json",
            ):
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / relative, target)
            bundle = root / "dist/js/plugin.iife.js"
            bundle.parent.mkdir(parents=True)
            bundle.write_bytes(b"synthetic test runtime")
            with (
                patch("harness.jw_harness.readiness.source_fingerprint", return_value="f" * 64),
                patch("harness.jw_harness.readiness.current_package", return_value="a" * 64),
                patch("harness.jw_harness.readiness.validate_stable_artifact") as validate,
                patch("harness.jw_harness.readiness.run", return_value="") as git,
            ):
                for phase, count in (
                    ("candidate", 57),
                    ("predeploy", 60),
                    ("production", 61),
                    ("final", 62),
                ):
                    result = run_readiness(root, phase)
                    self.assertEqual(result["status"], "pass")
                    self.assertEqual(result["verifiedCount"], count)
                    self.assertEqual(result["deferredCount"], 62 - count)
                    self.assertEqual(result["remainingCount"], 0)
                git.return_value = " M tracked.php"
                self.assertEqual(run_readiness(root)["status"], "blocked")
                git.return_value = ""
                validate.side_effect = ValueError("evidence is stale")
                failed = run_readiness(root)
                self.assertEqual(failed["status"], "blocked")
                self.assertEqual(failed["remainingCount"], 62)
                self.assertEqual(failed["verifiedCount"], 0)
                validate.side_effect = None
                acceptance = root / "docs/acceptance/sirsoft-ckeditor5-parity.md"
                acceptance.write_text(acceptance.read_text().replace("- [x]", "- [ ]", 1))
                self.assertEqual(run_readiness(root)["remainingCount"], 1)
