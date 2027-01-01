"""A test case with a temporary home folder, so that no test sees or deletes real files."""

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _path  # noqa: F401


class HomeTestCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve() / "home"
        self.home.mkdir()
        for patch in (
            mock.patch("pathlib.Path.home", return_value=self.home),
            mock.patch.dict(
                "os.environ",
                {
                    "HOME": str(self.home),
                    "USERPROFILE": str(self.home),
                    "XDG_CACHE_HOME": "",
                    "LOCALAPPDATA": "",
                },
            ),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def write(self, name, text="x"):
        path = self.home / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def git(self, folder, *args):
        subprocess.run(["git", "-C", str(self.home / folder), *args], check=True)
