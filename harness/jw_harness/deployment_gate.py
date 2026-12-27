"""Read-only approval gate before any deployment transaction."""

from pathlib import Path

from .files import hash_file, read_object, string_value
from .provenance import source_fingerprint
from .readiness import require_readiness
from .release_phases import validate_production_version
from .stable_artifact import current_package
from .stable_context import StableContext


def require_deployment(root: Path, environment: str, artifact: Path) -> None:
    if environment not in ("staging", "production"):
        raise ValueError("Expected staging or production deployment")
    version = string_value(read_object(root / "package.json")["version"])
    if environment == "production":
        validate_production_version(version)
    checksum = current_package(
        StableContext(
            root, version, source_fingerprint(root), hash_file(root / "dist/js/plugin.iife.js")
        )
    )
    if hash_file(artifact) != checksum:
        raise ValueError("Deployment artifact differs from tested reproducible ZIP")
    require_readiness(root, "production" if environment == "production" else "predeploy")
