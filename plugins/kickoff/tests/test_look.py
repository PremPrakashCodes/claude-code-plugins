import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _path  # noqa: F401
from scaffold import git, look


class TestLook(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()

    def report(self, folder, repository=None, versions=None, managers=()):
        versions = versions or {}
        with mock.patch.object(git, "root", return_value=repository), mock.patch.object(
            look, "_version", side_effect=versions.get
        ), mock.patch.object(look, "_managers", return_value=list(managers)), mock.patch.object(
            look, "_uv_pythons", return_value=[]
        ):
            return "\n".join(look.report(folder))

    def test_missing_folder(self):
        out = self.report(self.tmp / "a" / "shop")
        self.assertIn("It does not exist yet.\nGit: not in a repository", out)

    def test_empty_repository(self):
        (self.tmp / ".git").mkdir()
        self.assertIn(
            "It is empty.\nGit: already a repository", self.report(self.tmp, repository=self.tmp)
        )

    def test_folder_with_files_in_a_repository(self):
        app = self.tmp / "app"
        (app / "src").mkdir(parents=True)
        (app / "package.json").write_text("{}", encoding="utf-8")
        out = self.report(app, repository=self.tmp)
        self.assertIn("Contains: package.json, src/\n", out)
        self.assertIn(f"Git: inside the repository {self.tmp}", out)

    def test_many_files_are_shortened(self):
        for number in range(35):
            (self.tmp / f"{number:02}.txt").touch()
        self.assertIn("29.txt, and 5 more\n", self.report(self.tmp))

    def test_a_file_in_the_way(self):
        (self.tmp / "shop").touch()
        self.assertIn("This is a file, not a folder.", self.report(self.tmp / "shop"))

    def test_tools(self):
        out = self.report(self.tmp, versions={"node": "v24.1.0"}, managers=["nvm"])
        self.assertIn("- node: v24.1.0\nNot found: git, npm", out)
        self.assertIn("Version managers: nvm.", out)

    def test_uv_pythons(self):
        names = (
            "cpython-3.13.1-macos",
            "cpython-3.9.6-macos",
            "cpython-3.13.0-macos",
            "pypy-3.10.1",
        )
        listing = "\n".join(f"{name} /bin/python" for name in names)
        with mock.patch.object(look.shutil, "which", return_value="/bin/uv"), mock.patch.object(
            look.subprocess, "run", return_value=mock.Mock(stdout=listing)
        ):
            self.assertEqual(look._uv_pythons(), ["3.9", "3.13"])

    def test_version(self):
        def version(stdout, code=0):
            result = mock.Mock(stdout=stdout, returncode=code)
            with mock.patch.object(look.shutil, "which", return_value="/bin/x"), mock.patch.object(
                look.subprocess, "run", return_value=result
            ):
                return look._version("go")

        self.assertEqual(version("\nWelcome!\ngo version go1.25\n"), "go version go1.25")
        self.assertEqual(
            version("Unable to locate a Java Runtime", 1), "found, but it does not run"
        )
        with mock.patch.object(look.shutil, "which", return_value=None):
            self.assertIsNone(look._version("go"))


if __name__ == "__main__":
    unittest.main()
