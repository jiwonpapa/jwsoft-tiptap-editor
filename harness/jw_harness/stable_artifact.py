"""Fresh evidence consumers; execution receipts remain mandatory."""

import re
from dataclasses import replace
from pathlib import Path

from .files import Object, string_value
from .integration import INTEGRATION_TESTS
from .observation_validation import child, number, require
from .receipt import validate_artifact_execution
from .stable_browser import validate_browser_artifact
from .stable_context import StableContext
from .stable_lifecycle import validate_deployment, validate_lifecycle

RECEIPTS = {
    "test-results/harness/audit.json",
    "test-results/deploy/staging.json",
    "test-results/deploy/production.json",
    "test-results/parity/unit.json",
    "test-results/parity/corpus.json",
    "test-results/parity/integration.json",
    "test-results/parity/lifecycle/evidence.json",
    "test-results/parity/github-lifecycle/evidence.json",
}


def current_package(context: StableContext) -> str:
    relative = "test-results/release/reproducibility.json"
    digest = string_value(context.read(relative).get("artifactSha256"))
    require(bool(re.fullmatch(r"[0-9a-f]{64}", digest)), "Reproducible package checksum missing")
    validate_stable_artifact(replace(context, artifact_sha256=digest), relative)
    return digest


def validate_checks(context: StableContext, relative: str) -> None:
    checks = context.read("test-results/parity/checks.json")
    require(
        checks.get("status") == "pass" and checks.get("sourceFingerprint") == context.fingerprint,
        "Check evidence has stale source inputs",
    )
    require(
        child(checks, "artifacts").get(relative) == context.digest(relative),
        "Check result digest mismatch",
    )


def validate_integration(context: StableContext, data: Object) -> None:
    require(data.get("sourceFingerprint") == context.fingerprint, "Integration source inputs stale")
    checks = data.get("checks")
    if not isinstance(checks, list):
        raise ValueError("Integration coverage missing")
    require(
        len(checks) == len(INTEGRATION_TESTS)
        and all(
            any(
                isinstance(item, dict)
                and item.get("file") == file
                and item.get("status") == "pass"
                and item.get("sha256") == context.digest(file)
                for item in checks
            )
            for file in INTEGRATION_TESTS
        ),
        "Integration coverage or test digest mismatch",
    )


def validate_reproducibility(context: StableContext, data: Object) -> None:
    require(
        data.get("version") == context.version
        and data.get("sourceFingerprint") == context.fingerprint
        and number(data.get("builds")) >= 2,
        "Reproducibility source/version stale",
    )
    require(
        bool(context.runtime_sha256) and data.get("runtimeSha256") == context.runtime_sha256,
        "Reproducible runtime bundle stale",
    )
    require(
        data.get("imageEditorRuntimeSha256") == context.digest("dist/js/image-editor.iife.js"),
        "Reproducible image editor runtime bundle stale",
    )
    context.package_matches(data.get("artifactSha256"))
    require(
        context.digest(string_value(data.get("artifact"))) == context.artifact_sha256,
        "Reproducible archive digest mismatch",
    )


def validate_stable_artifact(context: StableContext, relative: str) -> Object:
    data = context.read(relative)
    if relative.endswith("/unit.json"):
        require(
            data.get("success") is True
            and number(data.get("numTotalTests")) > 0
            and number(data.get("numPassedTests")) == number(data.get("numTotalTests")),
            "Unit result did not pass",
        )
    else:
        require(data.get("status") == "pass", "Evidence did not pass")
    validate_payload(context, relative, data)
    if relative in RECEIPTS or relative.startswith("test-results/parity/browser/"):
        validate_artifact_execution(context.root, relative, context.fingerprint)
    return data


def validate_payload(context: StableContext, relative: str, data: Object) -> None:
    if relative in ("test-results/parity/unit.json", "test-results/parity/corpus.json"):
        validate_checks(context, relative)
    elif relative == "test-results/parity/integration.json":
        validate_integration(context, data)
    elif relative.startswith("test-results/parity/browser/"):
        validate_browser_artifact(context, relative, data)
    elif relative in (
        "test-results/parity/lifecycle/evidence.json",
        "test-results/parity/github-lifecycle/evidence.json",
    ):
        validate_lifecycle(context, data, github="github-lifecycle" in relative)
    else:
        validate_release_artifact(context, relative, data)


def validate_release_artifact(context: StableContext, relative: str, data: Object) -> None:
    if relative == "test-results/release/reproducibility.json":
        validate_reproducibility(context, data)
    elif relative == "test-results/release/license.json":
        require(
            data.get("artifactChecked") is True
            and data.get("sourceFingerprint") == context.fingerprint,
            "Artifact license check missing or stale",
        )
        context.package_matches(data.get("artifactSha256"))
    elif relative == "test-results/harness/audit.json":
        require(
            data.get("sourceFingerprint") == context.fingerprint, "Dependency audit stale inputs"
        )
    elif relative == "test-results/parity/supply-chain.json":
        context.package_matches(data.get("artifactSha256"))
        require(
            number(data.get("runtimeCdnReferences")) == 0
            and data.get("reproducibleChecksumVerified") is True,
            "Supply-chain checks incomplete",
        )
    elif relative.startswith("test-results/deploy/"):
        validate_deployment(context, data, Path(relative).stem)
    else:
        raise ValueError(f"No freshness validator for {relative}")
