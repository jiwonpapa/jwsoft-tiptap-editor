"""Read GitHub-owned run metadata before any manual validation status write."""

from datetime import UTC, datetime, timedelta

from .manual_evidence import instant
from .manual_http import REPOSITORY, Client, Object, obj, rows, text

WORKFLOWS = {".github/workflows/ci.yml", ".github/workflows/release.yml"}
STEPS = (
    "Enforce deployable version bump",
    "Run make audit",
    "Run make check",
    "Run make build",
    "Run make browser-check",
    "Verify committed GitHub install assets",
    "Run actions/upload-artifact@v4",
)


def endpoint(path: str) -> str:
    return f"repos/{REPOSITORY}/{path}"


def run_identity(data: Object, sha: str, branch: str) -> None:
    if (
        data.get("head_sha") != sha
        or data.get("head_branch") != branch
        or data.get("event") != "workflow_dispatch"
        or obj(data.get("repository")).get("full_name") != REPOSITORY
        or text(data.get("path")).split("@", 1)[0] not in WORKFLOWS
        or type(data.get("run_attempt")) is not int
    ):
        raise ValueError("Validation run must belong to the same repository, SHA and branch")


def open_pull(client: Client, sha: str, branch: str) -> bool:
    pulls = rows(client.call(endpoint(f"commits/{sha}/pulls?per_page=100")))
    for raw in pulls:
        pull = obj(raw)
        head = obj(pull.get("head"))
        if (
            pull.get("state") == "open"
            and head.get("sha") == sha
            and head.get("ref") == branch
            and obj(head.get("repo")).get("full_name") == REPOSITORY
            and obj(pull.get("base")).get("ref") == "main"
        ):
            return True
    return False


def jobs(client: Client, data: Object) -> list[Object]:
    identifier, attempt = data["id"], data["run_attempt"]
    response = obj(
        client.call(endpoint(f"actions/runs/{identifier}/attempts/{attempt}/jobs?per_page=100"))
    )
    result = [obj(raw) for raw in rows(response.get("jobs"))]
    if response.get("total_count") != len(result):
        raise ValueError("Incomplete workflow jobs response")
    return result


def validation_job(client: Client, data: Object) -> Object:
    found = [job for job in jobs(client, data) if job.get("name") == "validate"]
    if len(found) != 1:
        raise ValueError("Exactly one validate job is required")
    return found[0]


def completed_job(client: Client, data: Object) -> Object:
    if data.get("status") != "completed" or data.get("conclusion") != "success":
        raise ValueError("Only a completed successful validation run can report success")
    job = validation_job(client, data)
    if job.get("status") != "completed" or job.get("conclusion") != "success":
        raise ValueError("Actual validate job did not succeed")
    steps = [obj(raw) for raw in rows(job.get("steps"))]
    names = [step.get("name") for step in steps]
    if any(names.count(name) != 1 for name in STEPS) or any(
        step.get("conclusion") != "success" for step in steps if step.get("name") in STEPS
    ):
        raise ValueError("A mandatory validation step was skipped or failed")
    finished = instant(job.get("completed_at"))
    if not datetime.now(UTC) - timedelta(days=1) <= finished <= datetime.now(UTC):
        raise ValueError("Validation result is expired or from the future")
    return job


def latest_validation(client: Client, data: Object, reporting_id: int) -> None:
    response = obj(
        client.call(
            endpoint(
                f"actions/runs?head_sha={data['head_sha']}&event=workflow_dispatch&per_page=100"
            )
        )
    )
    runs = [obj(raw) for raw in rows(response.get("workflow_runs"))]
    if response.get("total_count") != len(runs):
        raise ValueError("Too many runs to establish latest validation safely")
    target_time = instant(data.get("run_started_at"))
    for candidate in runs:
        if candidate.get("id") in (data["id"], reporting_id):
            continue
        if instant(candidate.get("run_started_at")) < target_time:
            continue
        if candidate.get("status") != "completed":
            raise ValueError("A newer workflow is still running")
        # Report-mode runs have validate skipped; newer executed validation supersedes this one.
        if validation_job(client, candidate).get("conclusion") != "skipped":
            raise ValueError("A newer validation run supersedes this result")
