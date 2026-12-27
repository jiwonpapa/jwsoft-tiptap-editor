"""Replay legacy normal/refusal inputs through Python without a Node harness.

The fixture contains synthetic bytes captured before each legacy validator call.
It is regression data only and cannot serve as execution or release evidence.
"""

import base64
import tempfile
import unittest
from pathlib import Path

from harness.jw_harness.files import ROOT, Object, object_value, read_object, string_value
from harness.jw_harness.observation_validation import (
    validate_document_appearance,
    validate_functional_audit,
    validate_mobile_layout,
)
from harness.jw_harness.stable_artifact import current_package, validate_stable_artifact
from harness.jw_harness.stable_context import StableContext


def context(root: Path, data: Object) -> StableContext:
    runtime = data.get("runtimeSha256")
    artifact = data.get("artifactSha256")
    return StableContext(
        root,
        string_value(data.get("version")),
        string_value(data.get("fingerprint")),
        runtime if isinstance(runtime, str) else None,
        artifact if isinstance(artifact, str) else None,
    )


def replay(root: Path, case: Object) -> object:
    args = case.get("args")
    if not isinstance(args, list) or not args:
        raise ValueError("Invalid regression arguments")
    data = object_value(args[0])
    name = case.get("name")
    validators = {
        "validateDocumentAppearance": validate_document_appearance,
        "validateFunctionalAudit": validate_functional_audit,
        "validateMobileLayout": validate_mobile_layout,
    }
    if name in validators:
        validators[string_value(name)](data)
        return None
    if name == "currentPackage":
        return current_package(context(root, data))
    if name == "validateStableArtifact":
        return validate_stable_artifact(context(root, data), string_value(args[1]))
    raise ValueError("Unknown legacy regression function")


def restore_fixture(root: Path, case: Object) -> None:
    files = case.get("files")
    if not isinstance(files, list):
        raise ValueError("Invalid regression fixture files")
    for raw in files:
        entry = object_value(raw)
        relative = string_value(entry.get("path"))
        target = root / relative
        if not target.resolve().is_relative_to(root.resolve()):
            raise ValueError("Regression fixture path escapes root")
        target.parent.mkdir(parents=True, exist_ok=True)
        if "symlink" in entry:
            target.symlink_to(string_value(entry["symlink"]))
        else:
            target.write_bytes(base64.b64decode(string_value(entry.get("base64")), validate=True))


class StableMigrationTests(unittest.TestCase):
    def test_legacy_node_python_equivalence(self) -> None:
        fixture = read_object(ROOT / "harness/fixtures/stable-legacy-cases.json")
        self.assertEqual(fixture.get("schemaVersion"), 1)
        cases = fixture.get("cases")
        self.assertIsInstance(cases, list)
        if not isinstance(cases, list):
            raise ValueError("Missing legacy regression cases")
        self.assertGreaterEqual(len(cases), 40)
        for index, raw in enumerate(cases):
            case = object_value(raw)
            with self.subTest(index=index, validator=case.get("name")):
                with tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    restore_fixture(root, case)
                    if case.get("accepted") is True:
                        result = replay(root, case)
                        if "result" in case:
                            self.assertEqual(result, case["result"])
                    else:
                        with self.assertRaises((ValueError, OSError, RuntimeError)):
                            replay(root, case)
