"""Candidate evidence preserves local/online/publication boundaries."""

from pathlib import Path

from .files import ROOT, Object, read_object, string_value, write_object
from .observation_validation import child, require
from .parity_evidence import read_pass
from .process import run
from .readiness import require_readiness

FILES = {
    "parity": "test-results/parity/evidence.json",
    "lifecycle": "test-results/parity/lifecycle/evidence.json",
    "supplyChain": "test-results/parity/supply-chain.json",
    "reproducibility": "test-results/release/reproducibility.json",
    "license": "test-results/release/license.json",
}


def candidate_evidence(root: Path) -> Object:
    data = {name: read_pass(root, relative) for name, relative in FILES.items()}
    version = string_value(read_object(root / "package.json").get("version"))
    parity, lifecycle = data["parity"], data["lifecycle"]
    update, restored, rollback = (
        child(lifecycle, "update"),
        child(lifecycle, "restored"),
        child(lifecycle, "rollback"),
    )
    checksum = data["supplyChain"].get("artifactSha256")
    require(
        parity.get("pluginVersion") == version
        and update.get("to") == version
        and data["reproducibility"].get("version") == version
        and all(
            item.get("artifactSha256") == checksum
            for item in (update, data["reproducibility"], parity)
        )
        and data["license"].get("artifactChecked") is True
        and rollback.get("contentHashesPreserved") is True,
        "Candidate version/checksum/lifecycle evidence differs",
    )
    commit = run(["git", "rev-parse", "HEAD"], root, capture=True)
    require(parity.get("commit") == commit, "Candidate parity commit differs")
    require_readiness(root, "candidate")
    boundaries = child(parity, "evidenceBoundaries")
    browser_version = child(boundaries, "browser").get("pluginVersion")
    lifecycle_version = child(boundaries, "packageLifecycle").get("pluginVersion")
    require(
        bool(browser_version) and lifecycle_version == version,
        "Candidate evidence boundary missing",
    )
    output: Object = {
        "schemaVersion": 1,
        "status": "pass",
        "scopePhase": "candidate",
        "version": version,
        "commit": commit,
        "artifact": data["supplyChain"].get("artifact"),
        "artifactSha256": checksum,
        "packageBuildsCompared": data["reproducibility"].get("builds"),
        "productLicense": data["license"].get("productLicense"),
        "transition": {
            "from": update.get("from"),
            "to": update.get("to"),
            "rollbackEditor": rollback.get("editor"),
            "restoredEditor": restored.get("editor"),
            "contentHashesPreserved": True,
        },
        "scope": {
            "environment": "dedicated-local-g7",
            "browserEvidenceVersion": browser_version,
            "packageLifecycleVersion": lifecycle_version,
            "actualStagingApplied": False,
            "productionApplied": False,
            "publicReleaseCreated": False,
        },
        "artifacts": list(FILES.values()),
    }
    write_object(root / "test-results/release/candidate.json", output)
    return output


if __name__ == "__main__":
    candidate_evidence(ROOT)
