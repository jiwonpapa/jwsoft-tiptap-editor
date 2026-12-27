"""All legacy deployment preflight scenarios, now run directly by Python."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from harness.jw_harness.files import ROOT
from harness.jw_harness.process import run


class RemotePreflightTests(unittest.TestCase):
    def expect(
        self, root: Path, environment: str, expected: str, mode: str, error: str | None = None
    ) -> None:
        argv = [
            "bash",
            str(ROOT / "scripts/remote-deploy-preflight.sh"),
            str(root),
            "php",
            environment,
            expected,
            mode,
        ]
        if error is None:
            self.assertIn("remote preflight passed", run(argv, root, capture=True))
        else:
            with self.assertRaises(subprocess.CalledProcessError) as raised:
                run(argv, root, capture=True)
            self.assertIn(error, raised.exception.stderr)
        self.cases += 1

    def test_all_legacy_preflight_scenarios(self) -> None:
        self.cases = 0
        with tempfile.TemporaryDirectory(prefix="jw-preflight-") as directory:
            root = Path(directory)
            for name in (
                "vendor",
                "bootstrap/cache",
                "storage/framework/cache/data",
                "storage/framework/views",
                "storage/logs",
                "plugins",
            ):
                (root / name).mkdir(parents=True, exist_ok=True)
            (root / "artisan").write_text("<?php\n")
            (root / "vendor/autoload.php").write_text("<?php\n")
            environment = root / ".env"
            environment.write_text('APP_ENV="staging"\nAPP_DEBUG=false\n')
            self.environment_cases(root, environment)
            blocked = root / "storage/logs/fixture.log"
            blocked.write_text("fixture\n")
            blocked.chmod(0o444)
            if os.getuid() != 0:
                self.expect(root, "staging", "staging", "update", "쓰기 권한이 없습니다")
            blocked.chmod(0o644)
            views = root / "storage/framework/views"
            views.rmdir()
            self.expect(root, "staging", "staging", "update", "필수 디렉터리가 없습니다")
            views.mkdir()
            shutil.rmtree(root / "plugins")
            self.expect(root, "staging", "staging", "install", "plugins 디렉터리가 없습니다")
            (root / "plugins").mkdir()
            environment.write_text("APP_ENV=staging\n")
            self.expect(root, "staging", "staging", "install", "APP_DEBUG를 판정할 수 없습니다")
        self.assertEqual(self.cases, 20 if os.getuid() != 0 else 19)

    def environment_cases(self, root: Path, environment: Path) -> None:
        self.expect(root, "staging", "staging", "install")
        self.expect(root, "staging", "testing", "install", "APP_ENV 불일치")
        self.expect(root, "staging", "staging", "update", "DEPLOY_MODE=install")
        self.expect(root, "staging", "staging", "invalid", "install 또는 update")
        self.expect(root, "invalid", "staging", "install", "staging 또는 production")
        self.expect(root, "production", "staging", "install", "APP_ENV=production이어야")
        environment.write_text("APP_ENV='production'\nAPP_DEBUG=true\n")
        self.expect(root, "production", "production", "install", "APP_DEBUG=false")
        self.expect(root, "staging", "production", "install", "APP_DEBUG=false")
        environment.write_text("APP_ENV=production\nAPP_DEBUG=false\n")
        self.expect(root, "staging", "staging", "install", "APP_ENV 불일치")
        self.expect(root, "staging", "production", "install")
        self.expect(root, "production", "production", "install")
        environment.write_text("APP_ENV=staging\nAPP_DEBUG=false\n")
        config = root / "bootstrap/cache/config.php"
        config.write_text("<?php return ['app' => ['env' => 'production', 'debug' => true]];\n")
        self.expect(root, "staging", "staging", "install", "APP_ENV 불일치")
        self.expect(root, "production", "production", "install", "APP_DEBUG=false")
        config.unlink()
        pending = root / "plugins/_pending/jwsoft-tiptap-editor"
        pending.mkdir(parents=True)
        self.expect(root, "staging", "staging", "install", "pending 경로가 있어 덮어쓰지")
        pending.rmdir()
        plugin = root / "plugins/jwsoft-tiptap-editor"
        plugin.mkdir()
        (plugin / "plugin.json").write_text("{}\n")
        self.expect(root, "staging", "staging", "install", "DEPLOY_MODE=update")
        self.expect(root, "staging", "staging", "update")
