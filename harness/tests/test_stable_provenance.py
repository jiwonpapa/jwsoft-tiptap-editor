"""Remaining legacy path containment, restamping and source fingerprint regressions."""

import tempfile
import unittest
from pathlib import Path

from harness.jw_harness.files import repository_file
from harness.jw_harness.process import run
from harness.jw_harness.provenance import source_fingerprint
from harness.jw_harness.retired import record_check_evidence


class StableProvenanceTests(unittest.TestCase):
    def test_paths_reject_traversal_and_external_symlinks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            proof = root / "proof.json"
            proof.write_text("fixture")
            self.assertEqual(repository_file(root, "proof.json"), proof)
            with self.assertRaises((ValueError, OSError)):
                repository_file(root, "../proof.json")
            (root / "outside").symlink_to(root.parent)
            with self.assertRaises((ValueError, OSError)):
                repository_file(root, "outside")

    def test_standalone_recorder_cannot_restamp_existing_pass_results(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "test-results/parity"
            target.mkdir(parents=True)
            (target / "unit.json").write_text(
                '{"success":true,"numTotalTests":1,"numPassedTests":1}'
            )
            (target / "corpus.json").write_text('{"status":"pass"}')
            before = {path.name: path.read_bytes() for path in target.iterdir()}
            with self.assertRaisesRegex(ValueError, "Retired"):
                record_check_evidence(root)
            self.assertEqual(before, {path.name: path.read_bytes() for path in target.iterdir()})

    def test_fingerprint_tracks_deleted_untracked_and_packaged_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run(["git", "init", "--quiet", directory], root)
            source = root / "src/fixture.php"
            source.parent.mkdir()
            source.write_text("original")
            run(["git", "add", "src/fixture.php"], root)
            original = source_fingerprint(root)
            source.unlink()
            self.assertNotEqual(source_fingerprint(root), original)
            source.write_text("original")
            self.assertEqual(source_fingerprint(root), original)
            (root / "src/new.php").write_text("untracked source")
            untracked = source_fingerprint(root)
            self.assertNotEqual(untracked, original)
            (root / "CHANGELOG.md").write_text("packaged text")
            self.assertNotEqual(source_fingerprint(root), untracked)
