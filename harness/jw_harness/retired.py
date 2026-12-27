"""Retired self-attestation entrypoints always refuse to stamp evidence."""

from pathlib import Path


def record_check_evidence(_root: Path) -> None:
    raise ValueError("Retired: check evidence requires make check execution; no restamping")


def main() -> None:
    raise ValueError(
        "Retired: manual inputs cannot create pass evidence; use tracked execution harnesses"
    )


if __name__ == "__main__":
    main()
