"""Package lifecycle and staging-to-production evidence binding."""

from .files import Object
from .observation_validation import child, require
from .release_phases import validate_production_version
from .stable_context import StableContext, timestamp


def validate_lifecycle(context: StableContext, data: Object, *, github: bool) -> None:
    update, restored = child(data, "update"), child(data, "restored")
    require(
        update.get("to") == context.version and restored.get("version") == context.version,
        "Lifecycle version is stale",
    )
    if not github:
        context.package_matches(update.get("artifactSha256"))
        require(
            child(data, "rollback").get("contentHashesPreserved") is True
            and data.get("conflictActivationBlocked") is True,
            "Lifecycle rollback or conflict proof missing",
        )
        return
    install, uninstall = child(data, "install"), child(data, "uninstall")
    require(install.get("version") == context.version, "GitHub lifecycle version is stale")
    context.package_matches(data.get("artifactSha256"))
    require(
        install.get("zipArtifactSha256") == context.artifact_sha256
        and uninstall.get("deleteData") is False
        and all(
            uninstall.get(key) is True
            for key in ("pluginRecordRemoved", "tablesPreserved", "contentHashesPreserved")
        )
        and child(data, "rollback").get("contentHashesPreserved") is True,
        "GitHub install/uninstall preservation proof incomplete",
    )


def validate_deployment(context: StableContext, data: Object, environment: str) -> None:
    require(
        data.get("environment") == environment and data.get("pluginVersion") == context.version,
        "Deploy role/version mismatch",
    )
    context.package_matches(child(data, "artifact").get("sha256"))
    if environment != "production":
        return
    validate_production_version(context.version)
    staging = context.read("test-results/deploy/staging.json")
    same_target = data.get("targetFingerprint") == staging.get("targetFingerprint")
    require(
        staging.get("status") == "pass"
        and staging.get("environment") == "staging"
        and staging.get("pluginVersion") == context.version
        and child(staging, "artifact").get("sha256") == context.artifact_sha256
        and data.get("sameAsStaging") is True
        and data.get("stagingEvidenceSha256") == context.digest("test-results/deploy/staging.json")
        and timestamp(data.get("appliedAt")) > timestamp(staging.get("appliedAt"))
        and (
            not same_target
            or (
                data.get("sameTargetAsStaging") is True
                and data.get("sameTargetPromotionApproved") is True
            )
        ),
        "Production is not bound to approved staging artifact",
    )
