"""G7 product identity and installation manifest contracts (ported from Node)."""

import re
from pathlib import Path

from .files import object_value, read_object


def validate_manifest(root: Path) -> None:
    npm = read_object(root / "package.json")
    composer = read_object(root / "composer.json")
    plugin = read_object(root / "plugin.json")
    components = read_object(root / "components.json")
    if not npm["version"] == plugin["version"] == components["version"]:
        raise ValueError("Manifest version mismatch")
    identifier = plugin["identifier"]
    if identifier != "jwsoft-tiptap-editor" or components["identifier"] != identifier:
        raise ValueError("Plugin identifier differs from the fixed contract")
    if not isinstance(identifier, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)+", identifier):
        raise ValueError("Invalid plugin identifier")
    assets = object_value(plugin.get("assets"))
    output = object_value(assets.get("js")).get("output")
    checks = (
        (plugin.get("g7_version") == ">=7.0.9", "Minimum G7 version"),
        (output == "dist/js/plugin.iife.js", "IIFE output"),
        (
            plugin.get("github_url") == "https://github.com/jiwonpapa/jwsoft-tiptap-editor",
            "GitHub URL",
        ),
        (npm.get("private") is True, "npm publication must stay disabled"),
        (all(item.get("license") == "Apache-2.0" for item in (npm, composer, plugin)), "License"),
        (
            object_value(plugin.get("name")) == {"ko": "jw-editor", "en": "jw-editor"},
            "Product name",
        ),
    )
    for valid, label in checks:
        if not valid:
            raise ValueError(f"Manifest contract failed: {label}")
