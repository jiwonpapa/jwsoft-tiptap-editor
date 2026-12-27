"""Lockfile-derived runtime identities shared by notices, copying and audits."""

from pathlib import Path

from .files import Object, object_value, read_object, string_value


def npm_runtime(root: Path) -> list[tuple[str, Object]]:
    lock = object_value(read_object(root / "package-lock.json").get("packages"))
    return [
        (name.removeprefix("node_modules/"), object_value(raw))
        for name, raw in lock.items()
        if name.startswith("node_modules/") and object_value(raw).get("dev") is not True
    ]


def composer_runtime(root: Path) -> list[Object]:
    values = read_object(root / "composer.lock").get("packages")
    if not isinstance(values, list):
        raise ValueError("Missing Composer runtime packages")
    return [object_value(value) for value in values]


def notice_table(packages: list[Object]) -> str:
    lines = []
    for package in sorted(packages, key=lambda item: string_value(item.get("name"))):
        license_value = package.get("license", "NOASSERTION")
        license_text = (
            " OR ".join(string_value(item) for item in license_value)
            if isinstance(license_value, list)
            else string_value(license_value)
        )
        lines.append(
            f"| `{string_value(package.get('name'))}@{string_value(package.get('version'))}` "
            f"| `{license_text}` |"
        )
    return "\n".join(lines)
