"""Isolated Actions-only status reporter; no tested-code execution or PAT fallback."""

import base64
import os
import re
from dataclasses import dataclass, field

from .manual_evidence import Evidence, instant, verify_evidence
from .manual_http import REPOSITORY, Client, Object, obj, rows, text
from .manual_runs import completed_job, endpoint, latest_validation, open_pull, run_identity

SOURCES = (
    "package-lock.json",
    "composer.lock",
    "harness/requirements-dev.txt",
    "dist/js/plugin.iife.js",
    "dist/js/image-editor.iife.js",
    "harness/contracts/browser-execution.json",
)


@dataclass(frozen=True)
class Context:
    sha: str
    run_id: int
    attempt: int
    branch: str
    token: str = field(repr=False)


def context() -> Context:
    sha = os.environ.get("GITHUB_SHA", "")
    branch = os.environ.get("GITHUB_REF_NAME", "")
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "")
    token = os.environ.get("GITHUB_TOKEN", "")
    if (
        os.environ.get("GITHUB_ACTIONS") != "true"
        or os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
        or os.environ.get("GITHUB_REPOSITORY") != REPOSITORY
        or os.environ.get("GITHUB_WORKFLOW_SHA") != sha
        or not re.fullmatch(r"[0-9a-f]{40}", sha)
        or not re.fullmatch(r"[1-9][0-9]*", run_id)
        or not re.fullmatch(r"[1-9][0-9]*", attempt)
        or not token
        or os.environ.get("GITHUB_REF") != f"refs/heads/{branch}"
    ):
        raise ValueError("Reporter requires the exact repository's trusted branch dispatch")
    return Context(sha, int(run_id), int(attempt), branch, token)


def source_files(client: Client, sha: str) -> dict[str, bytes]:
    tree = obj(client.call(endpoint(f"git/trees/{sha}?recursive=1")))
    if tree.get("truncated") is not False:
        raise ValueError("Target Git tree is incomplete")
    entries = {text(obj(raw).get("path")): obj(raw) for raw in rows(tree.get("tree"))}
    source = {}
    for name in SOURCES:
        entry = entries[name]
        if entry.get("type") != "blob" or entry.get("mode") not in ("100644", "100755"):
            raise ValueError("Expected a regular target-tree source file")
        blob = obj(client.call(endpoint(f"git/blobs/{text(entry.get('sha'))}")))
        if blob.get("encoding") != "base64":
            raise ValueError("Unsupported source blob encoding")
        source[name] = base64.b64decode(text(blob.get("content")))
    return source


def execution_evidence(client: Client, data: Object, job: Object, sha: str) -> None:
    response = obj(client.call(endpoint(f"actions/runs/{data['id']}/artifacts?per_page=100")))
    artifacts = rows(response.get("artifacts"))
    if response.get("total_count") != len(artifacts):
        raise ValueError("Artifact listing is incomplete")
    name = f"verification-evidence-{data['id']}-{data['run_attempt']}"
    found = [obj(raw) for raw in artifacts if obj(raw).get("name") == name]
    if len(found) != 1 or found[0].get("expired") is not False:
        raise ValueError("Unique unexpired evidence from this run attempt is required")
    artifact = found[0]
    if obj(artifact.get("workflow_run")).get("head_sha") != sha:
        raise ValueError("Evidence artifact belongs to another commit")
    identifier = artifact.get("id")
    if type(identifier) is not int:
        raise ValueError("Invalid evidence artifact identity")
    verify_evidence(
        Evidence(client.artifact(identifier)),
        sha,
        instant(job.get("started_at")),
        instant(job.get("completed_at")),
        source_files(client, sha),
    )


def post(client: Client, ctx: Context, state: str, run_id: int) -> None:
    url = f"https://github.com/{REPOSITORY}/actions/runs/{run_id}"
    result = obj(
        client.call(
            endpoint(f"statuses/{ctx.sha}"),
            {
                "state": state,
                "context": "validate",
                "target_url": url,
                "description": f"Manual full validation {state}; execution {run_id}",
            },
        )
    )
    if (
        result.get("state") != state
        or result.get("context") != "validate"
        or result.get("target_url") != url
        or obj(result.get("creator")).get("login") != "github-actions[bot]"
    ):
        raise ValueError("Status identity differs from the expected GitHub Actions App")


def report(client: Client, ctx: Context, validation_id: str) -> None:
    current = obj(client.call(endpoint(f"actions/runs/{ctx.run_id}")))
    run_identity(current, ctx.sha, ctx.branch)
    if current.get("status") != "in_progress" or current.get("run_attempt") != ctx.attempt:
        raise ValueError("Reporter is not the current running attempt")
    if not open_pull(client, ctx.sha, ctx.branch):
        if ctx.branch == "main":
            return
        raise ValueError("An exact-SHA same-repository PR targeting main is required")
    if not validation_id:
        post(client, ctx, "pending", ctx.run_id)
        return
    if not re.fullmatch(r"[1-9][0-9]*", validation_id) or int(validation_id) == ctx.run_id:
        raise ValueError("Supply a different completed validation run ID")
    data = obj(client.call(endpoint(f"actions/runs/{validation_id}")))
    run_identity(data, ctx.sha, ctx.branch)
    latest_validation(client, data, ctx.run_id)
    job = completed_job(client, data)
    execution_evidence(client, data, job, ctx.sha)
    # Re-read the target PR immediately before writing; changed heads must fail closed.
    if not open_pull(client, ctx.sha, ctx.branch):
        raise ValueError("PR head changed while evidence was being verified")
    post(client, ctx, "success", int(validation_id))


def main() -> None:
    ctx = context()
    report(Client(ctx.token), ctx, os.environ.get("VALIDATION_RUN_ID", ""))


if __name__ == "__main__":
    main()
