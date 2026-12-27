# ADR-0020 — Local validation and manual Actions

Status: implemented; protected remote promotion requires verified local gates and exact-SHA validate.

Normal development validation runs locally. `make bootstrap` installs the repository's
repository-local Git pre-commit/pre-push hooks with `make hooks`; existing global hooks remain intact.
Existing hook files or a configured hooksPath are never overwritten. `make local-verify`
runs version policy, dependency audit, checks, build, browser regression and install-asset
checks. Missing hook registration and automatic workflow events fail closed.

Both workflows accept only `workflow_dispatch`. The CI job remains named `validate`;
its checks are retained, not replaced with a fabricated local GitHub status. Release
validation remains read-only and manual. Production publication and deployment keep
their existing explicit approval and evidence gates.

This changes the execution location described by Constitution article 15, not the
quality thresholds. Required status checks and GitHub App bindings are not changed.
Remote main promotion requires separately approved execution of the required check.
No workflow is dispatched by the local hook or this migration.

The already-registered manual `release.yml` also exposes the identical `validate`
job. During transition it can be dispatched with an exact reviewed branch ref even
while default main has no CI dispatch entrypoint. Its tag-only `release` job stays
skipped on a branch. The run head SHA and GitHub Actions App check must match the
PR candidate before protected merge. Thereafter either manual workflow validates
new PR SHAs without any push/PR trigger. This does not authorize a release run.

All 32 generic Node inventory entries were ported to Python or retired as already
non-authoritative entrypoints; only the language-native ESLint AST rule remains.
The migration keeps the original 16 stable-evidence scenarios through 47 captured
normal/refusal inputs plus direct path, restamping and fingerprint regressions.
The first four validator ports were also compared over 46 identical fixtures.
Generated policy outputs retain identical bytes apart from the generator attribution.
Expired size exceptions were removed after responsibility separation, without
increasing limits, extending deadlines, or adding checker exemptions.

Git exports repository-local locators and index variables to hooks. The hook clears
Git's documented local environment variables before starting any test subprocess,
so fixture repositories cannot modify the real index, refs, hooks or local config.
A real nested commit-hook regression checks both repository indexes. The gate also
binds the original HEAD and staged tree and refuses mutations during validation.

## Required status on manually validated PRs

GitHub does not evaluate native `workflow_dispatch` job checks as required PR
checks ([official limitation](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)).
The protected `validate` context and its GitHub Actions App binding remain unchanged.
Use two explicit manual dispatches on the reviewed PR branch:

1. Leave `validation_run_id` empty. The isolated reporter marks the exact current
   PR commit pending, then the read-only `validate` job executes every existing gate.
2. After that run completes successfully, dispatch again on the same branch with
   that run's numeric ID. The reporting-only job checks GitHub-owned run/job/step
   metadata, exact SHA and same-repository PR head, newest validation attempt,
   24-hour freshness, artifact journals/log digests, named browser cases and the
   committed dependency/bundle hashes before reporting success through its own
   `GITHUB_TOKEN`. Its target URL is the actual validation execution.

The write-enabled job sparse-checks out only the standard-library reporter files
from the reviewed workflow SHA, never runs npm/composer/tests, and never passes a
write token into the test job. No local PAT, arbitrary result override, external
PR, failed/cancelled/old execution, protection change or automatic trigger is
accepted. Report-mode dispatches skip validation and the tag-only release gate.
