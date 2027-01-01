import contextlib
import io
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import _path  # noqa: F401
from scaffold import cli, fresh


class TestFresh(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name).resolve() / "shop"
        (self.project / "src").mkdir(parents=True)
        for name, text in {".gitignore": ".env\n", ".env": "x", "src/a.py": "a"}.items():
            (self.project / name).write_text(text, encoding="utf-8")

    def init(self, folder):
        subprocess.run(["git", "init", "-q", str(folder)], check=True)

    def test_copies_only_what_git_would_commit(self):
        self.init(self.project)
        (self.project / "web").mkdir()
        (self.project / "web" / "index.html").touch()
        self.init(self.project / "web")
        copy = fresh.copy(self.project)
        self.addCleanup(shutil.rmtree, copy.parent)
        self.assertEqual(copy.name, "shop")
        found = sorted(p.relative_to(copy).as_posix() for p in copy.rglob("*") if p.is_file())
        self.assertEqual(found, [".gitignore", "src/a.py"])
        self.assertTrue((self.project / ".env").exists())

    def test_cli(self):
        self.init(self.project)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(["fresh", str(self.project)]), 0)
        copy = Path(out.getvalue().splitlines()[0].partition(" to ")[2])
        self.addCleanup(shutil.rmtree, copy.parent)
        self.assertTrue((copy / "src" / "a.py").is_file())

    def test_needs_git(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            cli.main(["fresh", str(self.project)])
        self.assertIn("not in a git repository", err.getvalue())


if __name__ == "__main__":
    unittest.main()
