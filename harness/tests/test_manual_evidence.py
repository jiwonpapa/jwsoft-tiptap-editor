"""Artifact tampering, target-tree binding and token redirect regression tests."""

import io
import json
import unittest
import zipfile
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from harness.jw_harness.manual_evidence import OBSERVATIONS, Evidence, digest, verify_evidence
from harness.jw_harness.manual_http import Client

SHA = "a" * 40


def payload(files: dict[str, bytes]) -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return stream.getvalue()


def fixture() -> tuple[dict[str, bytes], dict[str, bytes], datetime, datetime]:
    now = datetime.now(UTC)
    files: dict[str, bytes] = {}
    source = {
        name: name.encode()
        for name in (
            "package-lock.json",
            "composer.lock",
            "harness/requirements-dev.txt",
            "dist/js/plugin.iife.js",
            "dist/js/image-editor.iife.js",
        )
    }
    contract = {
        "cases": [{"file": "test.ts", "title": "works", "project": "desktop", "required": True}]
    }
    source["harness/contracts/browser-execution.json"] = json.dumps(contract).encode()
    report = {
        "suites": [
            {
                "specs": [
                    {
                        "file": "test.ts",
                        "title": "works",
                        "tests": [
                            {
                                "projectName": "desktop",
                                "status": "expected",
                                "results": [{"status": "passed"}],
                            }
                        ],
                    }
                ]
            }
        ],
        "stats": {"expected": 1, "skipped": 0, "unexpected": 0, "flaky": 0},
    }
    artifacts = {
        "test-results/parity/unit.json": {"success": True, "numTotalTests": 1, "numPassedTests": 1},
        "test-results/parity/corpus.json": {
            "securityCases": [{"status": "pass"}],
            "legacyCases": [{"status": "pass"}],
        },
        "test-results/executions/" + "c" * 32 + "/playwright.json": report,
    }
    artifacts.update(
        {
            f"test-results/parity/browser/{name}": {
                "sourceCommit": SHA,
                "sourceFingerprint": "b" * 64,
                "executionRunId": "3" * 32,
            }
            for name in OBSERVATIONS
        }
    )
    for name, value in artifacts.items():
        files[name] = json.dumps(value).encode()
    journals(files, source, now, artifacts)
    return files, source, now - timedelta(seconds=1), now + timedelta(seconds=1)


def journals(
    files: dict[str, bytes], source: dict[str, bytes], now: datetime, artifacts: dict[str, object]
) -> None:
    plans = (
        (
            "test-results/harness/audit.json",
            "dependency-audit",
            [
                ["npm", "audit"],
                ["composer", "audit"],
                ["python", "-m", "harness.jw_harness", "audit-python"],
            ],
        ),
        (
            "test-results/parity/checks.json",
            "checks",
            [["npm", "run", "check"], ["php", "tests/php/parity_corpus_test.php"]],
        ),
        ("test-results/harness/browser-ui.json", "isolated-editor-ui", [["npm", "run", "build"]]),
    )
    for index, (name, scope, plan) in enumerate(plans):
        run_id = str(index + 1) * 32
        commands = []
        for count, argv in enumerate(plan):
            log = f"test-results/executions/{run_id}/{count}.log"
            files[log] = b"actual test output"
            commands.append(
                {"argv": argv, "exitCode": 0, "log": log, "logSha256": digest(files[log])}
            )
        report_path = next(path for path in files if path.endswith("/playwright.json"))
        data = {
            "schemaVersion": 2,
            "status": "pass",
            "scope": scope,
            "runId": run_id,
            "startedAt": now.isoformat(),
            "finishedAt": now.isoformat(),
            "sourceFingerprint": "b" * 64,
            "commands": commands,
            "artifacts": {path: digest(files[path]) for path in artifacts},
            "inputs": {path: digest(value) for path, value in source.items()},
            "runtimeSha256": digest(source["dist/js/plugin.iife.js"]),
            "imageEditorRuntimeSha256": digest(source["dist/js/image-editor.iife.js"]),
            "report": report_path,
            "reportSha256": digest(files[report_path]),
        }
        files[name] = json.dumps(data).encode()


class ManualEvidenceTests(unittest.TestCase):
    def test_matching_successful_execution_evidence(self) -> None:
        files, source, start, end = fixture()
        verify_evidence(Evidence(payload(files)), SHA, start, end, source)

    def test_tampered_logs_and_artifacts_are_rejected(self) -> None:
        for suffix in (".log", "unit.json", "corpus.json", "playwright.json"):
            files, source, start, end = fixture()
            path = next(name for name in files if name.endswith(suffix))
            files[path] += b"tampering"
            with self.subTest(suffix=suffix), self.assertRaises((ValueError, json.JSONDecodeError)):
                verify_evidence(Evidence(payload(files)), SHA, start, end, source)

    def test_other_dependency_or_runtime_tree_is_rejected(self) -> None:
        for path in (
            "package-lock.json",
            "composer.lock",
            "dist/js/plugin.iife.js",
            "dist/js/image-editor.iife.js",
        ):
            files, source, start, end = fixture()
            source[path] = b"other tree"
            with self.subTest(path=path), self.assertRaises(ValueError):
                verify_evidence(Evidence(payload(files)), SHA, start, end, source)

    def test_failed_stale_different_fingerprint_or_nonexecuted_journal_is_rejected(self) -> None:
        for field, value in (
            ("status", "failed"),
            ("startedAt", "2000-01-01T00:00:00Z"),
            ("sourceFingerprint", "e" * 64),
            ("commands", []),
        ):
            files, source, start, end = fixture()
            path = "test-results/harness/audit.json"
            data = json.loads(files[path])
            data[field] = value
            files[path] = json.dumps(data).encode()
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify_evidence(Evidence(payload(files)), SHA, start, end, source)

    def test_archive_escape_and_symlink_are_rejected(self) -> None:
        for path in ("../escape", "/absolute", "folder/../../escape", "folder\\escape"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                Evidence(payload({path: b"bad"}))
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            entry = zipfile.ZipInfo("link")
            entry.external_attr = 0o120777 << 16
            archive.writestr(entry, "target")
        with self.assertRaises(ValueError):
            Evidence(stream.getvalue())

    def test_download_never_forwards_token_to_storage(self) -> None:
        with patch("harness.jw_harness.manual_http.fetch") as fetch:
            fetch.side_effect = [
                (302, {"location": "https://safe.blob.core.windows.net/file?sig=test"}, b""),
                (200, {}, b"zip"),
            ]
            self.assertEqual(Client("secret").artifact(1), b"zip")
            self.assertIn("Authorization", fetch.call_args_list[0].args[2])
            self.assertNotIn("Authorization", fetch.call_args_list[1].args[2])

    def test_unapproved_download_redirect_is_rejected(self) -> None:
        for url in (
            "http://safe.blob.core.windows.net/x",
            "https://evil.example/x",
            "https://safe.blob.core.windows.net.evil.example/x",
            "https://user@safe.blob.core.windows.net/x",
        ):
            with patch(
                "harness.jw_harness.manual_http.fetch", return_value=(302, {"location": url}, b"")
            ) as fetch:
                with self.subTest(url=url), self.assertRaises(ValueError):
                    Client("secret").artifact(1)
                self.assertEqual(fetch.call_count, 1)


if __name__ == "__main__":
    unittest.main()
