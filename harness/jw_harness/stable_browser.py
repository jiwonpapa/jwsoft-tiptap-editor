"""Version, runtime, screenshots and measured browser freshness."""

import re
from pathlib import Path

from .browser import UI_OBSERVATIONS
from .files import Json, Object
from .observation_validation import (
    child,
    require,
    validate_document_appearance,
    validate_functional_audit,
    validate_mobile_layout,
)
from .stable_context import StableContext, timestamp


def validate_screenshots(context: StableContext, value: Json) -> int:
    if isinstance(value, list):
        return sum(validate_screenshots(context, item) for item in value)
    if not isinstance(value, dict):
        return 0
    file = value.get("file")
    if file:
        require(isinstance(file, str), "Invalid screenshot path")
        if not isinstance(file, str):
            raise ValueError("Invalid screenshot path")
        require(value.get("sha256") == context.digest(file), "Browser screenshot digest mismatch")
        return 1
    return sum(validate_screenshots(context, item) for item in value.values())


def validate_browser_artifact(context: StableContext, relative: str, data: Object) -> None:
    require(data.get("pluginVersion") == context.version, "Browser plugin version is stale")
    commit = data.get("sourceCommit")
    require(
        isinstance(commit, str) and bool(re.fullmatch(r"[0-9a-f]{40}", commit)),
        "Browser source commit missing",
    )
    timestamp(data.get("observedAt"))
    name = Path(relative).name
    if name.startswith("editor-document-appearance-"):
        validate_document_appearance(data)
    if name == "functional-audit.json":
        require(
            data.get("sourceFingerprint") == context.fingerprint
            and data.get("runtimeSha256") == context.runtime_sha256,
            "Functional audit source or runtime is stale",
        )
        validate_functional_audit(data)
    if name in UI_OBSERVATIONS or name == "evidence.json":
        require(
            bool(context.runtime_sha256) and data.get("runtimeSha256") == context.runtime_sha256,
            "Browser runtime bundle missing or stale",
        )
        if name.startswith("editor-image-editing-"):
            require(
                data.get("imageEditorRuntimeSha256")
                == context.digest("dist/js/image-editor.iife.js"),
                "Image editor runtime bundle missing or stale",
            )
    else:
        context.package_matches(data.get("pluginPackageSha256"))
    if name == "evidence.json":
        validate_mobile_layout(child(data, "responsive"))
    count = validate_screenshots(context, data.get("screenshots"))
    if name not in UI_OBSERVATIONS:
        require(count > 0, "G7 browser screenshots missing")
