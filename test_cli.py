import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ENTRY = Path(__file__).with_name("dotfilebento.py")

class CliTest(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.base = Path(sandbox.name)
        self.home = self.base / "home"
        self.home.mkdir()
        self.config = self.home / ".zshrc"
        self.config.write_text("export EDITOR=vim\n", encoding="utf-8")
        self.out = self.base / "bundle"

    def cli(self, *args):
        return subprocess.run([sys.executable, str(ENTRY), *args, "--source", str(self.home)], capture_output=True, text=True)

    def test_preview_never_writes_and_reports_missing(self):
        process = self.cli("plan")
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual(json.loads(process.stdout)["files"][0]["status"], "ready")
        self.assertEqual(json.loads(process.stdout)["files"][1]["status"], "missing")
        self.assertFalse(self.out.exists())

    def test_export_writes_only_approved_files_and_wont_overwrite(self):
        (self.home / ".env").write_text("secret", encoding="utf-8")
        process = self.cli("export", "--out", str(self.out))
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual(list(self.out.iterdir()), [self.out / ".zshrc"])
        (self.out / ".zshrc").write_text("keep", encoding="utf-8")
        self.assertEqual(self.cli("export", "--out", str(self.out)).returncode, 2)
        self.assertEqual((self.out / ".zshrc").read_text(encoding="utf-8"), "keep")

    def test_secrets_block_without_leaking(self):
        self.config.write_text("export API_KEY='fixture-secret'\n", encoding="utf-8")
        process = self.cli("export", "--out", str(self.out))
        self.assertEqual(process.returncode, 2)
        self.assertNotIn("fixture-secret", process.stdout + process.stderr)
        self.assertFalse(self.out.exists())

    def test_symlinks_block(self):
        self.config.unlink()
        try:
            self.config.symlink_to(self.base / "absent")
        except OSError:
            self.skipTest("symlinks unavailable")
        process = self.cli("export", "--out", str(self.out))
        self.assertEqual(process.returncode, 2)
        self.assertFalse(self.out.exists())

    def test_never_create_profile_directory(self):
        self.assertEqual(self.cli("export", "--out", str(self.home / ".config")).returncode, 2)
        self.assertFalse((self.home / ".config").exists())

    def test_drift_reports_states_without_values(self):
        baseline = self.base / "baseline"
        baseline.mkdir()
        (baseline / ".zshrc").write_text("export EDITOR=nano\n", encoding="utf-8")
        config = baseline / ".config"
        config.mkdir()
        (config / "starship.toml").write_text("format = 'fixture'\n", encoding="utf-8")
        result = self.cli("drift", "--against", str(baseline))
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual([x["status"] for x in data["files"]], ["changed", "missing_local", "missing_both", "missing_both"])
        for fragment in ("nano", "fixture", "sha256", "bytes"):
            self.assertNotIn(fragment, result.stdout)
        result = self.cli("drift", "--against", str(self.home), "--file", ".zshrc")
        self.assertEqual(json.loads(result.stdout)["files"][0]["status"], "same")

    def test_drift_blocks_secret_and_does_not_create_export(self):
        baseline = self.base / "baseline"
        baseline.mkdir()
        (baseline / ".zshrc").write_text("API_KEY='do-not-report'\n", encoding="utf-8")
        result = self.cli("drift", "--against", str(baseline))
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["files"][0]["status"], "blocked")
        self.assertNotIn("do-not-report", result.stdout + result.stderr)
        self.assertFalse(self.out.exists())

if __name__ == "__main__":
    unittest.main()
