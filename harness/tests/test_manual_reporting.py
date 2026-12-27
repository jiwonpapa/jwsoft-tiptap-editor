"""Fail-closed manual reporting and least-privilege workflow regressions."""

import os
import unittest
from datetime import UTC, datetime
from unittest.mock import Mock, patch

from harness.jw_harness.files import ROOT
from harness.jw_harness.local_validation import reporting_boundary, workflows
from harness.jw_harness.manual_http import REPOSITORY, Client, obj
from harness.jw_harness.manual_runs import STEPS, completed_job, latest_validation, run_identity
from harness.jw_harness.manual_status import Context, context, report

SHA = "a" * 40
CTX = Context(SHA, 200, 1, "codex/test", "test-token")
NOW = datetime.now(UTC).isoformat()


def run_data(identifier: int = 100) -> dict[str, object]:
    return {
        "id": identifier,
        "head_sha": SHA,
        "head_branch": CTX.branch,
        "repository": {"full_name": REPOSITORY},
        "event": "workflow_dispatch",
        "path": ".github/workflows/ci.yml",
        "run_attempt": 1,
        "status": "completed",
        "conclusion": "success",
        "run_started_at": NOW,
    }


def job_data() -> dict[str, object]:
    return {
        "name": "validate",
        "status": "completed",
        "conclusion": "success",
        "started_at": NOW,
        "completed_at": NOW,
        "steps": [{"name": name, "conclusion": "success"} for name in STEPS],
    }


def fake_client() -> Mock:
    client = Mock(spec=Client)
    current = {**run_data(200), "status": "in_progress", "conclusion": None}
    pull = {
        "state": "open",
        "head": {
            "sha": SHA,
            "ref": CTX.branch,
            "repo": {"full_name": REPOSITORY},
        },
        "base": {"ref": "main"},
    }

    def call(path: str, fields: object = None) -> object:
        if "/statuses/" in path:
            return {**obj(fields), "creator": {"login": "github-actions[bot]"}}
        if "/pulls?" in path:
            return [pull]
        if "/attempts/" in path:
            return {"total_count": 1, "jobs": [job_data()]}
        if "/actions/runs?" in path:
            return {"total_count": 2, "workflow_runs": [current, run_data()]}
        if path.endswith("/200"):
            return current
        if path.endswith("/100"):
            return run_data()
        raise AssertionError(path)

    client.call.side_effect = call
    return client


class ManualReportingTests(unittest.TestCase):
    def test_same_sha_success_uses_actual_run_url_and_actions_identity(self) -> None:
        client = fake_client()
        with patch("harness.jw_harness.manual_status.execution_evidence") as evidence:
            report(client, CTX, "100")
        evidence.assert_called_once()
        writes = [call for call in client.call.call_args_list if "/statuses/" in call.args[0]]
        self.assertEqual(len(writes), 1)
        self.assertEqual(writes[0].args[1]["state"], "success")
        self.assertTrue(writes[0].args[1]["target_url"].endswith("/100"))

    def test_start_only_pends_and_never_claims_validation(self) -> None:
        client = fake_client()
        report(client, CTX, "")
        self.assertEqual(client.call.call_args.args[1]["state"], "pending")

    def test_unverified_evidence_never_posts_success(self) -> None:
        client = fake_client()
        with patch("harness.jw_harness.manual_status.execution_evidence", side_effect=ValueError):
            with self.assertRaises(ValueError):
                report(client, CTX, "100")
        self.assertFalse(any("/statuses/" in call.args[0] for call in client.call.call_args_list))

    def test_failed_cancelled_and_skipped_validation_are_rejected(self) -> None:
        for state in ("failure", "cancelled", "skipped", "timed_out", None):
            client = fake_client()
            data = {**run_data(), "conclusion": state}
            with self.subTest(state=state), self.assertRaises(ValueError):
                completed_job(client, data)

    def test_missing_or_failed_actual_step_is_rejected(self) -> None:
        for mode in ("missing", "skipped", "failure"):
            job = job_data()
            steps = job["steps"]
            assert isinstance(steps, list)
            if mode == "missing":
                steps.pop()
            else:
                steps[0]["conclusion"] = mode
            client = Mock(spec=Client)
            client.call.return_value = {"total_count": 1, "jobs": [job]}
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                completed_job(client, run_data())

    def test_foreign_sha_branch_repository_and_event_are_rejected(self) -> None:
        for field, value in (
            ("head_sha", "b" * 40),
            ("head_branch", "other"),
            ("repository", {"full_name": "fork/editor"}),
            ("event", "pull_request"),
            ("path", ".github/workflows/foreign.yml"),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                run_identity({**run_data(), field: value}, SHA, CTX.branch)

    def test_old_or_future_execution_is_rejected(self) -> None:
        for timestamp in ("2000-01-01T00:00:00Z", "2099-01-01T00:00:00Z"):
            client = Mock(spec=Client)
            client.call.return_value = {
                "total_count": 1,
                "jobs": [{**job_data(), "completed_at": timestamp}],
            }
            with self.subTest(timestamp=timestamp), self.assertRaises(ValueError):
                completed_job(client, run_data())

    def test_newer_failed_validation_supersedes_success(self) -> None:
        client = Mock(spec=Client)
        client.call.side_effect = [
            {"total_count": 1, "workflow_runs": [run_data(101)]},
            {"total_count": 1, "jobs": [{**job_data(), "conclusion": "failure"}]},
        ]
        with self.assertRaises(ValueError):
            latest_validation(client, run_data(), 200)

    def test_external_or_changed_pr_head_cannot_write_success(self) -> None:
        for matches in ([False], [True, False]):
            client = fake_client()
            with (
                patch("harness.jw_harness.manual_status.open_pull", side_effect=matches),
                patch("harness.jw_harness.manual_status.execution_evidence"),
                self.subTest(matches=matches),
                self.assertRaises(ValueError),
            ):
                report(client, CTX, "100")
            self.assertFalse(
                any("/statuses/" in call.args[0] for call in client.call.call_args_list)
            )

    def test_own_or_arbitrary_result_input_is_rejected(self) -> None:
        for value in ("200", "success", "../100", "0"):
            client = fake_client()
            with self.subTest(value=value), self.assertRaises(ValueError):
                report(client, CTX, value)
            self.assertFalse(
                any("/statuses/" in call.args[0] for call in client.call.call_args_list)
            )

    def test_local_pat_invocation_is_rejected(self) -> None:
        with patch.dict(os.environ, {"GITHUB_TOKEN": "local-pat"}, clear=True):
            with self.assertRaises(ValueError):
                context()

    def test_context_requires_workflow_sha_and_same_repo(self) -> None:
        environment = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_REPOSITORY": REPOSITORY,
            "GITHUB_SHA": SHA,
            "GITHUB_WORKFLOW_SHA": SHA,
            "GITHUB_RUN_ID": "200",
            "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_REF_NAME": CTX.branch,
            "GITHUB_REF": f"refs/heads/{CTX.branch}",
            "GITHUB_TOKEN": "test-token",
        }
        with patch.dict(os.environ, environment, clear=True):
            self.assertEqual(context(), CTX)
            for key, value in (
                ("GITHUB_WORKFLOW_SHA", "b" * 40),
                ("GITHUB_REPOSITORY", "fork/repo"),
            ):
                with patch.dict(os.environ, {key: value}), self.assertRaises(ValueError):
                    context()

    def test_workflows_keep_read_only_execution_and_isolated_reporting(self) -> None:
        workflows(ROOT)
        original = (ROOT / ".github/workflows/ci.yml").read_text()
        for old, new in (
            ("persist-credentials: false", "persist-credentials: true"),
            ("statuses: write", "statuses: read"),
            ("python3 -I -c", "python3 -c"),
            ("  validate:\n", "  validate:\n    permissions:\n      contents: write\n"),
        ):
            with self.subTest(old=old), self.assertRaises(ValueError):
                reporting_boundary(original.replace(old, new))


if __name__ == "__main__":
    unittest.main()
