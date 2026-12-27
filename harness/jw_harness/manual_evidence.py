"""Read-only verification of downloaded execution evidence in the reporting job."""

import hashlib
import io
import json
import re
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import PurePosixPath

from .manual_http import Object, obj, rows, text

OBSERVATIONS = (
    "instance-lifecycle.json",
    "editor-ime.json",
    "editor-indentation.json",
    "editor-image-layout.json",
    "editor-image-editing-chromium-desktop.json",
    "editor-image-editing-chromium-mobile.json",
    "editor-document-appearance-chromium-desktop.json",
    "editor-document-appearance-chromium-mobile.json",
)


def instant(value: object) -> datetime:
    parsed = datetime.fromisoformat(text(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Evidence timestamps require a timezone")
    return parsed


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def safe_path(value: object) -> str:
    name = text(value)
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name or str(path) != name:
        raise ValueError("Evidence path escapes its archive")
    return name


class Evidence:
    def __init__(self, payload: bytes) -> None:
        self.files: dict[str, bytes] = {}
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            entries = [entry for entry in archive.infolist() if not entry.is_dir()]
            if len(entries) > 2000 or sum(entry.file_size for entry in entries) > 128 * 1024 * 1024:
                raise ValueError("Evidence archive exceeds its safe size limit")
            for entry in entries:
                name = safe_path(entry.filename)
                if (
                    name in self.files
                    or entry.flag_bits & 1
                    or (entry.external_attr >> 16) & 0o170000 == 0o120000
                ):
                    raise ValueError("Duplicate, encrypted or symbolic evidence entry")
                self.files[name] = archive.read(entry)

    def read(self, name: object) -> bytes:
        return self.files[safe_path(name)]

    def data(self, name: object) -> Object:
        return obj(json.loads(self.read(name)))

    def journal(self, path: str, scope: str, start: datetime, end: datetime) -> Object:
        data = self.data(path)
        if (
            data.get("schemaVersion") != 2
            or data.get("status") != "pass"
            or data.get("scope") != scope
        ):
            raise ValueError("A successful execution journal is required")
        if not start <= instant(data.get("startedAt")) <= instant(data.get("finishedAt")) <= end:
            raise ValueError("Execution is not bound to this job's time window")
        if datetime.now(UTC) - instant(data.get("startedAt")) > timedelta(days=1):
            raise ValueError("Execution evidence is older than 24 hours")
        run_id = text(data.get("runId"))
        if not re.fullmatch(r"[0-9a-f]{32}", run_id) or not re.fullmatch(
            r"[0-9a-f]{64}", text(data.get("sourceFingerprint"))
        ):
            raise ValueError("Execution identity is incomplete")
        self.command_evidence(data)
        return data

    def command_evidence(self, data: Object) -> None:
        run_id = text(data.get("runId"))
        commands = rows(data.get("commands"))
        if not commands:
            raise ValueError("No commands were executed")
        for raw in commands:
            command = obj(raw)
            arguments = rows(command.get("argv"))
            if (
                not arguments
                or any(not isinstance(argument, str) for argument in arguments)
                or type(command.get("exitCode")) is not int
                or command.get("exitCode") != 0
            ):
                raise ValueError("Execution contains missing or failed commands")
            log = safe_path(command.get("log"))
            if not log.startswith(f"test-results/executions/{run_id}/") or digest(
                self.read(log)
            ) != command.get("logSha256"):
                raise ValueError("Execution log digest mismatch")
        for name, checksum in obj(data.get("artifacts")).items():
            if digest(self.read(name)) != checksum:
                raise ValueError("Execution artifact digest mismatch")


def named_browser_cases(report: Object) -> dict[str, Object]:
    found: dict[str, Object] = {}
    for raw in rows(report.get("suites", [])):
        suite = obj(raw)
        for raw_spec in rows(suite.get("specs", [])):
            spec = obj(raw_spec)
            for raw_test in rows(spec.get("tests")):
                test = obj(raw_test)
                key = "::".join(
                    (text(spec.get("file")), text(spec.get("title")), text(test.get("projectName")))
                )
                if key in found:
                    raise ValueError("Duplicate browser case")
                found[key] = test
        nested = named_browser_cases(suite)
        if found.keys() & nested.keys():
            raise ValueError("Duplicate nested browser case")
        found.update(nested)
    return found


def browser_contract(report: Object, contract: Object) -> None:
    expected: dict[str, bool] = {}
    for raw in rows(contract.get("cases")):
        case = obj(raw)
        key = "::".join(text(case.get(field)) for field in ("file", "title", "project"))
        if key in expected or type(case.get("required")) is not bool:
            raise ValueError("Invalid browser requirement")
        expected[key] = case["required"] is True
    found = named_browser_cases(report)
    if not expected or found.keys() != expected.keys():
        raise ValueError("Named browser coverage is incomplete")
    passed = skipped = 0
    for key, case in found.items():
        attempts = rows(case.get("results"))
        if len(attempts) != 1:
            raise ValueError("Retried browser results are not accepted")
        state = obj(attempts[0]).get("status")
        if state == "passed" and case.get("status") == "expected":
            passed += 1
        elif state == "skipped" and case.get("status") == "skipped" and not expected[key]:
            skipped += 1
        else:
            raise ValueError("Required browser case failed or was skipped")
    statistics = obj(report.get("stats"))
    if (
        statistics.get("expected") != passed
        or statistics.get("skipped") != skipped
        or statistics.get("unexpected") != 0
        or statistics.get("flaky") != 0
    ):
        raise ValueError("Browser statistics disagree with actual results")


def product_results(
    evidence: Evidence, audit: Object, checks: Object, source: dict[str, bytes]
) -> None:
    for name in ("package-lock.json", "composer.lock", "harness/requirements-dev.txt"):
        if obj(audit.get("inputs")).get(name) != digest(source[name]):
            raise ValueError("Audited dependencies differ from the target tree")
    arguments = [rows(obj(item).get("argv")) for item in rows(audit.get("commands"))]
    if (
        not any(args[:2] == ["npm", "audit"] for args in arguments)
        or not any(args[:2] == ["composer", "audit"] for args in arguments)
        or not any(args[1:] == ["-m", "harness.jw_harness", "audit-python"] for args in arguments)
    ):
        raise ValueError("All dependency audits must actually execute")
    arguments = [rows(obj(item).get("argv")) for item in rows(checks.get("commands"))]
    if ["npm", "run", "check"] not in arguments or [
        "php",
        "tests/php/parity_corpus_test.php",
    ] not in arguments:
        raise ValueError("Full product checks were not executed")
    if not {"test-results/parity/unit.json", "test-results/parity/corpus.json"}.issubset(
        obj(checks.get("artifacts"))
    ):
        raise ValueError("Checks must bind the product result artifacts")
    unit = evidence.data("test-results/parity/unit.json")
    total = unit.get("numTotalTests")
    if (
        unit.get("success") is not True
        or type(total) is not int
        or total <= 0
        or unit.get("numPassedTests") != total
    ):
        raise ValueError("Product unit results did not all pass")
    corpus = evidence.data("test-results/parity/corpus.json")
    for field in ("securityCases", "legacyCases"):
        cases = rows(corpus.get(field))
        if not cases or any(obj(case).get("status") != "pass" for case in cases):
            raise ValueError("Security or legacy corpus failed")


def verify_evidence(
    evidence: Evidence, sha: str, start: datetime, end: datetime, source: dict[str, bytes]
) -> None:
    audit = evidence.journal("test-results/harness/audit.json", "dependency-audit", start, end)
    checks = evidence.journal("test-results/parity/checks.json", "checks", start, end)
    browser = evidence.journal(
        "test-results/harness/browser-ui.json", "isolated-editor-ui", start, end
    )
    if len({text(data.get("sourceFingerprint")) for data in (audit, checks, browser)}) != 1:
        raise ValueError("Evidence belongs to different source trees")
    product_results(evidence, audit, checks, source)
    if browser.get("runtimeSha256") != digest(source["dist/js/plugin.iife.js"]) or browser.get(
        "imageEditorRuntimeSha256"
    ) != digest(source["dist/js/image-editor.iife.js"]):
        raise ValueError("Executed bundles differ from the target tree")
    report_path = text(browser.get("report"))
    if browser.get("reportSha256") != digest(evidence.read(report_path)):
        raise ValueError("Browser report digest mismatch")
    browser_contract(
        evidence.data(report_path),
        obj(json.loads(source["harness/contracts/browser-execution.json"])),
    )
    required = {f"test-results/parity/browser/{name}" for name in OBSERVATIONS}
    if not required.issubset(obj(browser.get("artifacts"))):
        raise ValueError("All editor observations must be produced by this execution")
    for name in required:
        observation = evidence.data(name)
        if (
            observation.get("sourceCommit") != sha
            or observation.get("sourceFingerprint") != browser.get("sourceFingerprint")
            or observation.get("executionRunId") != browser.get("runId")
        ):
            raise ValueError("Browser observation is not from this commit's execution")
