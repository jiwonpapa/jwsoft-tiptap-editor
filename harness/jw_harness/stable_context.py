"""Immutable evidence context and contained file access."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .files import Json, Object, hash_file, read_object, repository_file
from .observation_validation import require


@dataclass(frozen=True)
class StableContext:
    root: Path
    version: str
    fingerprint: str
    runtime_sha256: str | None
    artifact_sha256: str | None = None

    def read(self, relative: str) -> Object:
        return read_object(repository_file(self.root, relative))

    def digest(self, relative: str) -> str:
        return hash_file(repository_file(self.root, relative))

    def package_matches(self, checksum: Json) -> None:
        require(
            bool(self.artifact_sha256) and checksum == self.artifact_sha256,
            "Evidence does not match a current reproducible package",
        )


def timestamp(value: Json) -> float:
    if not isinstance(value, str):
        raise ValueError("Observation time missing")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Observation time has no timezone")
    return parsed.timestamp()
