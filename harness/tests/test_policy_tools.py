"""Policy denial rules and deterministic generator normal/refusal regressions."""

import copy
import shutil
import tempfile
import unittest
from pathlib import Path

from harness.jw_harness.files import ROOT, Json, Object, object_value, read_object
from harness.jw_harness.policy_generation import generate_policy
from harness.jw_harness.policy_validation import validate_policy
from harness.tests.test_product_validation import write


class PolicyToolsTests(unittest.TestCase):
    def fixture(self, root: Path) -> Object:
        for name in (
            "policy/editor-policy.schema.json",
            "policy/editor-policy.json",
            "policy/token-css.template.txt",
            "resources/js/generated/editorPolicy.ts",
            "resources/generated/dompurify-config.json",
            "resources/extensions/html-content.json",
            "src/Generated/EditorPolicy.php",
        ):
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        return read_object(root / "policy/editor-policy.json")

    def test_schema_and_semantic_denials(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original = self.fixture(root)
            validate_policy(root)
            mutations: list[Object] = []
            for name in (
                "script",
                "style",
                "iframe",
                "object",
                "embed",
                "svg",
                "math",
                "form",
                "input",
                "button",
            ):
                policy = copy.deepcopy(original)
                object_value(policy["elements"])[name] = {"attributes": []}
                mutations.append(policy)
            for name in ("id", "style", "srcdoc", "onclick", "data-executable"):
                policy = copy.deepcopy(original)
                object_value(object_value(policy["elements"])["p"])["attributes"] = [name]
                mutations.append(policy)
            scalar_cases: tuple[tuple[str, Json], ...] = (
                ("policyVersion", 1),
                ("globalAttributes", ["style"]),
                ("unapproved", True),
            )
            for name, value in scalar_cases:
                mutations.append({**original, name: value})
            nested_cases: tuple[tuple[str, str, Json], ...] = (
                ("urls", "linkSchemes", ["javascript"]),
                ("media", "schemes", ["data"]),
                ("urls", "allowedLinkHosts", ["example.com"]),
                ("media", "allowedHosts", ["example.com"]),
            )
            for category, key, value in nested_cases:
                policy = copy.deepcopy(original)
                object_value(policy[category])[key] = value
                mutations.append(policy)
            for index, policy in enumerate(mutations):
                write(root, "policy/editor-policy.json", policy)
                with self.subTest(index=index), self.assertRaises(ValueError):
                    validate_policy(root)
            write(root, "policy/editor-policy.json", original)
            schema = read_object(root / "policy/editor-policy.schema.json")
            schema["$ref"] = "https://example.com/unapproved-schema"
            write(root, "policy/editor-policy.schema.json", schema)
            with self.assertRaisesRegex(ValueError, "local JSON Schema"):
                validate_policy(root)

    def test_generator_accepts_current_bytes_and_refuses_stale_output(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.fixture(root)
            (root / "node_modules").symlink_to(ROOT / "node_modules", target_is_directory=True)
            generate_policy(root, check=True)
            target = root / "resources/js/generated/editorPolicy.ts"
            original = target.read_bytes()
            target.write_text("stale")
            with self.assertRaisesRegex(ValueError, "stale"):
                generate_policy(root, check=True)
            generate_policy(root)
            self.assertEqual(target.read_bytes(), original)
