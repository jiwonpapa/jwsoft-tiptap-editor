#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(git rev-parse --show-toplevel)"
source ./scripts/lib.sh
clear_git_local_environment
validation_head="$(git rev-parse HEAD)"
validation_index="$(git write-tree)"
python3 -m harness.jw_harness.local_validation verify "${1:-local}"
make governance-check
make version-check
make audit
make check
make build
make browser-check
git diff --exit-code -- dist/js/plugin.iife.js dist/js/image-editor.iife.js
npm run validate:github-source
python3 -m harness.jw_harness.local_validation verify "${1:-local}"
[ "$(git rev-parse HEAD)" = "$validation_head" ] || fail "검사 중 HEAD가 변경되었습니다."
[ "$(git write-tree)" = "$validation_index" ] || fail "검사 중 스테이징 트리가 변경되었습니다."
