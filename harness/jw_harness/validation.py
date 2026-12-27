"""Pure local product validation; no network calls or deployment."""

import sys
from pathlib import Path

from .contracts import validate_contracts
from .documentation import validate_docs
from .files import ROOT
from .install_source import validate_install_source
from .policy_validation import validate_policy
from .product_manifest import validate_manifest


def validate(root: Path, name: str) -> None:
    validators = {
        "manifest": validate_manifest,
        "policy": validate_policy,
        "docs": validate_docs,
        "contracts": validate_contracts,
        "github-source": validate_install_source,
    }
    if name not in validators:
        raise ValueError(f"Unknown validation: {name}")
    validators[name](root)
    print(f"[jwsoft] {name} validation passed")


if __name__ == "__main__":
    validate(ROOT, sys.argv[1])
