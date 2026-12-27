"""Standard JSON Schema validation plus the editor's deny-by-default semantics."""

import re
from pathlib import Path

from jsonschema import Draft202012Validator

from .files import Json, object_value, read_object
from .policy_generation import strings

FORBIDDEN_ELEMENTS = {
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
}
FORBIDDEN_ATTRIBUTES = re.compile(r"(?:id|style|srcdoc|on[a-z]+|data-.+)", re.I)


def reject_remote_references(value: Json) -> None:
    if isinstance(value, dict):
        reference = value.get("$ref")
        if reference is not None and (
            not isinstance(reference, str) or not reference.startswith("#")
        ):
            raise ValueError("Only local JSON Schema references are permitted")
        for item in value.values():
            reject_remote_references(item)
    elif isinstance(value, list):
        for item in value:
            reject_remote_references(item)


def validate_policy(root: Path) -> None:
    schema = read_object(root / "policy/editor-policy.schema.json")
    policy = read_object(root / "policy/editor-policy.json")
    reject_remote_references(schema)
    Draft202012Validator.check_schema(schema)
    errors = sorted(
        Draft202012Validator(schema).iter_errors(policy), key=lambda error: str(error.path)
    )
    if errors:
        raise ValueError("\n".join(error.message for error in errors))
    elements = object_value(policy.get("elements"))
    for name, definition in elements.items():
        if name in FORBIDDEN_ELEMENTS:
            raise ValueError(f"Forbidden policy element: {name}")
        for attribute in strings(object_value(definition).get("attributes")):
            if FORBIDDEN_ATTRIBUTES.fullmatch(attribute):
                raise ValueError(f"Forbidden policy attribute: {name}.{attribute}")
    if any(
        FORBIDDEN_ATTRIBUTES.fullmatch(attribute)
        for attribute in strings(policy.get("globalAttributes"))
    ):
        raise ValueError("Forbidden global policy attribute")
    tokens = [
        token
        for values in object_value(policy.get("classTokens")).values()
        for token in strings(values)
    ]
    if len(tokens) != len(set(tokens)):
        raise ValueError("Duplicate policy class token")
    urls, media = object_value(policy.get("urls")), object_value(policy.get("media"))
    if "javascript" in strings(urls.get("linkSchemes")) or "data" in strings(media.get("schemes")):
        raise ValueError("Executable or inline media schemes forbidden")
    if urls.get("allowedLinkHosts") or media.get("allowedHosts"):
        raise ValueError("Product host lists must remain empty; deployment settings own overrides")
