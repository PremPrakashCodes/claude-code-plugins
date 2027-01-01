import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Stand-ins, so that no test needs the network.
UV_FAILS = '[ "$1" = venv ] && mkdir -p "$2/bin" && exit 0\nexit 1\n'
UV_WORKS = """
if [ "$1" = venv ]; then mkdir -p "$2/bin"; exit 0; fi
printf '#!/bin/sh\\necho new\\n' >"$VIRTUAL_ENV/bin/status-line"
chmod +x "$VIRTUAL_ENV/bin/status-line"
"""
PYTHON_WITHOUT_VENV = f"""
case "$2" in "import venv" | venv) exit 1 ;; esac
exec "{sys.executable}" "$@"
"""


@unittest.skipIf(os.name == "nt", "Windows uses install.ps1")
class TestInstall(unittest.TestCase):
    SCRIPT = ("bash", str(ROOT / "scripts/install.sh"))
    HUD = "bin/status-line"
    UV_WORKS = UV_WORKS

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.hud = self.home / "plugins" / "status-line"
        self.venv = self.hud / ".venv"
        self.env = {
            **os.environ,
            "CLAUDE_CONFIG_DIR": str(self.home),
            "PATH": f"{self.home / 'bin'}:/usr/bin:/bin",
        }
        for name in ("python3", "python"):
            self.program(name, PYTHON_WITHOUT_VENV)

    def program(self, name, script):
        path = self.home / "bin" / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(f"#!/bin/sh\n{script}", encoding="utf-8")
        path.chmod(0o755)

    def old_install(self):
        (self.venv / self.HUD).parent.mkdir(parents=True)
        (self.venv / self.HUD).write_text("old", encoding="utf-8")

    def install(self):
        done = subprocess.run(
            [*self.SCRIPT, str(ROOT)],
            env=self.env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=60,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        return (self.hud / "command.txt").read_text(encoding="utf-8").strip()

    def run_command(self, command):
        done = subprocess.run(
            command, shell=True, env=self.env, input=b"{}", stdout=subprocess.PIPE, timeout=60
        )
        return done.stdout.decode("utf-8").strip()

    def test_replaces_the_old_install(self):
        self.old_install()
        self.program("uv", self.UV_WORKS)
        command = self.install()
        self.assertEqual(command.strip('"'), str(self.venv / self.HUD))
        self.assertEqual(self.run_command(command), "new")
        self.assertFalse(Path(f"{self.venv}.old").exists())

    def test_failure_keeps_the_old_install_and_falls_back(self):
        self.old_install()
        self.program("uv", UV_FAILS)
        command = self.install()
        self.assertIn("statusline.py", command)
        self.assertTrue(self.run_command(command))
        old = (self.venv / self.HUD).read_text(encoding="utf-8")
        self.assertEqual(old, "old")
        self.assertFalse(Path(f"{self.venv}.old").exists())

    def test_fallback_runs_the_newest_version(self):
        self.program("uv", UV_FAILS)
        for version in ("0.9.0", "0.10.0"):
            source = self.home / "plugins/cache/market/status-line" / version / "src"
            source.mkdir(parents=True)
            (source / "statusline.py").write_text(f"print({version!r})", encoding="utf-8")
        self.assertEqual(self.run_command(self.install()), "0.10.0")


@unittest.skipUnless(shutil.which("pwsh") and os.name != "nt", "needs PowerShell and sh")
class TestInstallPowerShell(TestInstall):
    """The logic of install.ps1. CI also runs it on Windows."""

    SCRIPT = (shutil.which("pwsh") or "", "-NoProfile", "-File", str(ROOT / "scripts/install.ps1"))
    HUD = "Scripts/status-line.exe"
    UV_WORKS = """
if [ "$1" = venv ]; then mkdir -p "$2/Scripts"; exit 0; fi
echo "progress goes to stderr" >&2
hud="$(dirname "$4")/status-line.exe"
printf '#!/bin/sh\\necho new\\n' >"$hud"
chmod +x "$hud"
"""

    test_fallback_runs_the_newest_version = None  # it always runs the plugin's own copy


if __name__ == "__main__":
    unittest.main()
