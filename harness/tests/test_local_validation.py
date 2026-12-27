import hashlib
import os
import shlex
import subprocess
import tempfile
import unittest
from pathlib import Path

from harness.jw_harness.local_validation import (
    git as repository_git,
)
from harness.jw_harness.local_validation import (
    hook_directory,
    install,
    verify,
    verify_tree,
    workflows,
)
from harness.jw_harness.process import run


def shared_repository_state(root: Path) -> dict[str, str | None]:
    from harness.jw_harness.files import hash_file

    listing = repository_git(root, "worktree", "list", "--porcelain")
    primary = Path(
        next(line.removeprefix("worktree ") for line in listing if line.startswith("worktree "))
    )
    if repository_git(primary, "rev-parse", "--is-bare-repository", "--is-inside-work-tree") != [
        "false",
        "true",
    ]:
        raise ValueError("Primary checkout must remain a non-bare worktree")
    common = (root / repository_git(root, "rev-parse", "--git-common-dir")[0]).resolve()
    primary_git = Path(repository_git(primary, "rev-parse", "--absolute-git-dir")[0])
    paths = {
        "config": common / "config",
        "primaryHead": primary_git / "HEAD",
        "primaryIndex": primary_git / "index",
        "primaryConfig": primary_git / "config.worktree",
    }
    paths.update(
        {f"hook/{path.name}": path for path in (common / "hooks").iterdir() if path.is_file()}
    )
    result = {name: hash_file(path) if path.is_file() else None for name, path in paths.items()}
    commands = {
        "refs": (root, ("for-each-ref", "--format=%(refname) %(objectname)")),
        "primaryDiff": (primary, ("--no-optional-locks", "diff", "--binary", "HEAD")),
        "primaryStatus": (primary, ("--no-optional-locks", "status", "--porcelain")),
        "globalConfig": (root, ("config", "--list", "--show-scope", "--show-origin")),
    }
    for name, (cwd, arguments) in commands.items():
        lines = repository_git(cwd, *arguments)
        if name == "globalConfig":
            lines = [line for line in lines if line.split("\t", 1)[0] == "global"]
        result[name] = hashlib.sha256("\n".join(lines).encode()).hexdigest()
    return result


class LocalValidationTests(unittest.TestCase):
    def test_native_hook_runs_and_propagates_rejection(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run(["git", "init", "-q", directory], root)
            script = root / "scripts/local-verify.sh"
            script.parent.mkdir()
            script.write_text("#!/bin/sh\nexit 0\n")
            script.chmod(0o700)
            install(root)
            run(["git", "hook", "run", "pre-commit"], root)
            script.write_text("#!/bin/sh\nexit 7\n")
            with self.assertRaises(subprocess.CalledProcessError):
                run(["git", "hook", "run", "pre-commit"], root)

    def test_missing_hook_is_rejected_and_install_preserves_other_hooks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run(["git", "init", "-q", directory], root)
            with self.assertRaises(ValueError):
                verify(root)
            install(root)
            verify(root)
            (hook_directory(root) / "pre-push").unlink()
            with self.assertRaises(ValueError):
                verify(root)

    def test_installer_preserves_an_existing_hook(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run(["git", "init", "-q", directory], root)
            path = hook_directory(root) / "pre-commit"
            original = "#!/bin/sh\necho preserved\n"
            path.write_text(original)
            with self.assertRaises(ValueError):
                install(root)
            self.assertEqual(path.read_text(), original)

    def test_untracked_and_unstaged_sources_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run(["git", "init", "-q", directory], root)
            source = root / "source.txt"
            source.write_text("reviewed")
            with self.assertRaises(ValueError):
                verify_tree(root, "pre-commit")
            run(["git", "add", "source.txt"], root)
            verify_tree(root, "pre-commit")
            source.write_text("unreviewed")
            with self.assertRaises(subprocess.CalledProcessError):
                verify_tree(root, "pre-commit")

    def test_installer_rejects_symlinks_without_writing(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run(["git", "init", "-q", directory], root)
            original = root / "original"
            original.write_text("preserved")
            (hook_directory(root) / "pre-commit").symlink_to(original)
            with self.assertRaises(ValueError):
                install(root)
            self.assertEqual(original.read_text(), "preserved")

    def test_real_commit_hook_isolates_foreign_repository_indexes(self) -> None:
        from harness.jw_harness.files import ROOT

        shared_before = shared_repository_state(ROOT)
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            outer, inner = base / "outer", base / "inner"
            outer.mkdir()
            inner.mkdir()
            for root in (outer, inner):
                run(["git", "init", "-q", str(root)], root)
            (outer / "outer.txt").write_text("outer source")
            (inner / "inner.txt").write_text("inner source")
            run(["git", "add", "outer.txt"], outer)
            hook = outer / ".git/hooks/pre-commit"
            hook.write_text(
                "#!/usr/bin/env bash\nset -Eeuo pipefail\n"
                f"source {shlex.quote(str(ROOT / 'scripts/lib.sh'))}\n"
                "clear_git_local_environment\n"
                f"git -C {shlex.quote(str(inner))} add inner.txt\n"
            )
            hook.chmod(0o700)
            environment = {
                **os.environ,
                "GIT_DIR": str(outer / ".git"),
                "GIT_WORK_TREE": str(outer),
                "GIT_INDEX_FILE": str(outer / ".git/index"),
            }
            run(
                [
                    "git",
                    "-c",
                    "user.name=Hook Isolation Test",
                    "-c",
                    "user.email=hook-isolation@example.invalid",
                    "commit",
                    "-qm",
                    "fixture",
                ],
                outer,
                environment=environment,
            )
            self.assertEqual(
                run(["git", "ls-tree", "--name-only", "HEAD"], outer, capture=True), "outer.txt"
            )
            self.assertEqual(
                run(["git", "diff", "--cached", "--name-only"], inner, capture=True), "inner.txt"
            )

        self.assertEqual(shared_repository_state(ROOT), shared_before)

    def test_absent_global_configuration_is_a_valid_read_only_state(self) -> None:
        from unittest.mock import patch

        from harness.jw_harness.files import ROOT

        original = shared_repository_state(ROOT)
        with tempfile.TemporaryDirectory() as directory:
            missing = str(Path(directory) / "nonexistent-global.conf")
            with patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": missing, "GIT_CONFIG_NOSYSTEM": "1"}):
                snapshot = shared_repository_state(ROOT)
                self.assertEqual(snapshot["globalConfig"], hashlib.sha256(b"").hexdigest())
                self.assertEqual(snapshot, shared_repository_state(ROOT))
            self.assertFalse(Path(missing).exists())
        self.assertEqual(original, shared_repository_state(ROOT))

    def test_bootstrap_and_npm_install_register_hooks(self) -> None:
        from harness.jw_harness.files import ROOT, object_value, read_object

        scripts = object_value(read_object(ROOT / "package.json")["scripts"])
        self.assertEqual(scripts.get("postinstall"), "make hooks")
        makefile = (ROOT / "Makefile").read_text()
        bootstrap = makefile.split("bootstrap:\n", 1)[1].split("\n.PHONY:", 1)[0]
        self.assertIn("$(MAKE) hooks", bootstrap)

    def test_workflow_events_and_missing_validate_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / ".github/workflows"
            target.mkdir(parents=True)
            original = "name: CI\n\non:\n  workflow_dispatch:\n\njobs:\n  validate:\n"
            for name in ("ci.yml", "release.yml"):
                (target / name).write_text(original)
            workflows(root)
            for event in (
                "push",
                "pull_request",
                "schedule",
                "workflow_run",
                "create",
                "delete",
                "issues",
            ):
                (target / "ci.yml").write_text(original.replace("workflow_dispatch", event))
                with self.assertRaises(ValueError):
                    workflows(root)
            (target / "ci.yml").write_text(original.replace("\njobs:", "\n  create:\n\njobs:"))
            with self.assertRaises(ValueError):
                workflows(root)
            (target / "ci.yml").write_text(original.replace("validate", "removed"))
            with self.assertRaises(ValueError):
                workflows(root)


if __name__ == "__main__":
    unittest.main()
