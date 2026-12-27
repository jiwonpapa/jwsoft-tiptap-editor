"""Fixed release phases; deferred evidence never counts as a pass."""

import re

from .files import Object, string_value

DEPLOYMENTS = {"deploy.staging", "deploy.production-checksum"}
ONLINE = {"lifecycle.install-sources", "lifecycle.github-update", "lifecycle.uninstall"}
DEFERRED = {
    "candidate": DEPLOYMENTS | ONLINE,
    "predeploy": DEPLOYMENTS,
    "production": {"deploy.production-checksum"},
    "final": set(),
}


def partition_release_rows(rows: list[Object], phase: str) -> tuple[list[Object], list[Object]]:
    if phase not in DEFERRED:
        raise ValueError(f"Unknown release phase: {phase}")
    ids = {string_value(row.get("id")) for row in rows}
    if not DEFERRED[phase] <= ids:
        raise ValueError("Missing phase requirement")
    required = [row for row in rows if row["id"] not in DEFERRED[phase]]
    deferred = [row for row in rows if row["id"] in DEFERRED[phase]]
    return required, deferred


def validate_production_version(version: str) -> None:
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:-rc\.\d+)?", version):
        raise ValueError(
            "Production requires a final or release-candidate version, never alpha/beta"
        )
