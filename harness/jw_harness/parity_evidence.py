"""Aggregate actual parity artifacts; a clean committed tree is required."""

import platform
import re
from datetime import UTC, datetime
from pathlib import Path

from .contracts import records
from .files import (
    ROOT,
    Json,
    Object,
    object_value,
    read_object,
    repository_file,
    string_value,
    write_object,
)
from .observation_validation import child, require
from .process import run
from .stable_context import timestamp

ARTIFACTS = {
    "browser": "test-results/parity/browser/evidence.json",
    "corpus": "test-results/parity/corpus.json",
    "integration": "test-results/parity/integration.json",
    "lifecycle": "test-results/parity/lifecycle/evidence.json",
    "performance": "test-results/parity/performance.json",
    "supplyChain": "test-results/parity/supply-chain.json",
}


def read_pass(root: Path, relative: str) -> Object:
    data = read_object(repository_file(root, relative))
    require(data.get("status") == "pass", f"Artifact did not pass: {relative}")
    return data


def validate_inputs(data: dict[str, Object], version: str) -> None:
    browser, lifecycle, corpus = data["browser"], data["lifecycle"], data["corpus"]
    require(browser.get("locales") == ["ko", "en"], "Korean/English browser evidence incomplete")
    commit = browser.get("sourceCommit")
    require(
        bool(browser.get("pluginVersion"))
        and isinstance(commit, str)
        and bool(re.fullmatch(r"[0-9a-f]{40}", commit)),
        "Browser evidence provenance incomplete",
    )
    timestamp(browser.get("observedAt"))
    for surface in ("board", "ecommerce", "page"):
        sample = child(child(browser, "surfaces"), surface)
        require(
            bool(sample.get("create"))
            and bool(sample.get("reedit"))
            and bool(sample.get("recordId")),
            f"{surface} create/re-edit evidence incomplete",
        )
    require(
        child(lifecycle, "install").get("tablePresent") is True
        and child(lifecycle, "rollback").get("contentHashesPreserved") is True,
        "Install/rollback lifecycle evidence incomplete",
    )
    require(
        child(lifecycle, "update").get("to") == version
        and child(lifecycle, "restored").get("version") == version,
        "Lifecycle plugin version stale",
    )
    require(
        child(lifecycle, "update").get("artifactSha256")
        == data["supplyChain"].get("artifactSha256"),
        "Lifecycle and supply-chain checksums differ",
    )
    for key in ("securityCases", "legacyCases"):
        cases = corpus.get(key, [])
        require(
            isinstance(cases, list)
            and all(object_value(case).get("status") == "pass" for case in cases),
            f"{key} corpus contains failures",
        )


def artifact_for(identifier: str) -> list[Json]:
    if identifier.startswith("lifecycle."):
        return [ARTIFACTS["lifecycle"]]
    if identifier in {
        "editor.create",
        "editor.reedit",
        "editor.keyboard-a11y",
    } or identifier.startswith(("i18n.", "surfaces.")):
        return [ARTIFACTS["browser"]]
    if identifier == "editor.legacy-html":
        return [ARTIFACTS["corpus"]]
    if identifier.startswith(("security.", "policy.")):
        return [ARTIFACTS["corpus"], ARTIFACTS["integration"]]
    if identifier.startswith("performance."):
        return [ARTIFACTS["performance"], ARTIFACTS["browser"]]
    if identifier.startswith("supply-chain."):
        return [ARTIFACTS["supplyChain"]]
    if identifier.startswith(("image.", "permissions.", "hooks.")):
        return [ARTIFACTS["integration"], ARTIFACTS["lifecycle"]]
    raise ValueError(f"No evidence mapping for contract item: {identifier}")


def generate_parity(root: Path) -> Object:
    data = {name: read_pass(root, relative) for name, relative in ARTIFACTS.items()}
    version = string_value(read_object(root / "package.json").get("version"))
    validate_inputs(data, version)
    contract = read_object(root / "harness/contracts/ckeditor-parity.json")
    commit = run(["git", "rev-parse", "HEAD"], root, capture=True)
    if run(["git", "status", "--porcelain"], root, capture=True):
        raise ValueError("Parity evidence requires a clean committed tree")
    browser = data["browser"]
    system = {"Darwin": "darwin", "Linux": "linux", "Windows": "win32"}.get(
        platform.system(), platform.system().lower()
    )
    arch = {"aarch64": "arm64", "x86_64": "x64", "AMD64": "x64"}.get(
        platform.machine(), platform.machine()
    )
    results: list[Json] = [
        {
            "id": item["id"],
            "gate": item["gate"],
            "requirement": item["requirement"],
            "status": "pass",
            "artifacts": artifact_for(string_value(item["id"])),
        }
        for item in records(contract, "items")
    ]
    output: Object = {
        "schemaVersion": 1,
        "status": "pass",
        "generatedAt": datetime.now(UTC).isoformat(),
        "source": contract.get("source"),
        "g7Version": data["integration"].get("g7Version"),
        "pluginVersion": version,
        "commit": commit,
        "artifactSha256": data["supplyChain"].get("artifactSha256"),
        "evidenceBoundaries": {
            "browser": {
                key: browser.get(key) for key in ("pluginVersion", "sourceCommit", "observedAt")
            },
            "packageLifecycle": {"pluginVersion": version, "sourceCommit": commit},
        },
        "environment": {
            "platform": f"{system}-{arch}",
            "node": run(["node", "--version"], root, capture=True),
            "browser": browser.get("browser"),
        },
        "results": results,
    }
    write_object(root / "test-results/parity/evidence.json", output)
    return output


if __name__ == "__main__":
    generate_parity(ROOT)
