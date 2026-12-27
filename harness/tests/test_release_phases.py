"""Ported fixed 57/60/61/62 partition, version and deployment ordering cases."""

import unittest

from harness.jw_harness.contracts import records
from harness.jw_harness.files import ROOT, read_object
from harness.jw_harness.release_phases import partition_release_rows, validate_production_version


class ReleasePhaseTests(unittest.TestCase):
    def test_exact_partitions(self) -> None:
        rows = records(read_object(ROOT / "harness/contracts/stable-readiness.json"), "items")
        self.assertEqual(len(rows), 62)
        for phase, count in (
            ("candidate", 57),
            ("predeploy", 60),
            ("production", 61),
            ("final", 62),
        ):
            required, deferred = partition_release_rows(rows, phase)
            self.assertEqual(len(required), count)
            self.assertEqual(len(required) + len(deferred), 62)
            ids = {row["id"] for row in required}
            self.assertIn("surfaces.public-board", ids)
            self.assertIn("security.server-endpoints", ids)
            self.assertEqual(len({row["id"] for row in required + deferred}), 62)
        for value, phase in ((rows, "skip-browser"), ([], "predeploy")):
            with self.assertRaises(ValueError):
                partition_release_rows(value, phase)

    def test_production_versions(self) -> None:
        for version in ("0.1.0", "0.1.0-rc.1"):
            validate_production_version(version)
        for version in ("0.1.0-alpha.21", "0.1.0-beta.1", "", "0.1.0-rc.1-extra"):
            with self.assertRaises(ValueError):
                validate_production_version(version)

    def test_apply_and_evidence_precede_remote_mutation(self) -> None:
        shell = (ROOT / "scripts/deploy.sh").read_text()
        self.assertLess(
            shell.index('[ "$action" = "--apply" ]'),
            shell.index("-m harness.jw_harness deploy-transaction"),
        )
        entry = (ROOT / "harness/jw_harness/deploy_entry.py").read_text()
        self.assertLess(
            entry.index("require_deployment(root, environment, archive)"),
            entry.index("remote = Remote("),
        )
