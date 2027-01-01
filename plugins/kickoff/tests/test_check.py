import contextlib
import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _path  # noqa: F401
from scaffold import check, cli

README = "# shop\n\n" + "How to set it up and run it. " * 10

PACKAGE = '{"dependencies": {"a": "1"}}'


class TestCheck(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name).resolve() / "shop"
        self.project.mkdir()
        self.init(self.project)
        self.add("README.md", README)
        self.add(".gitignore", "node_modules/\n.env\n")

    def init(self, folder):
        subprocess.run(["git", "init", "-q", str(folder)], check=True)

    def add(self, name, text="x"):
        path = self.project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def check(self, folder=None):
        return check.run(folder or self.project)

    def test_clean_project(self):
        self.add("package.json", PACKAGE)
        self.add("package-lock.json", "{}")
        self.add("node_modules/a/package.json", "{}")
        self.add(".env")
        self.add(".env.example")
        self.assertEqual(self.check(), ([], []))

    def test_generated_folder_is_reported_once(self):
        self.add("api/.venv/a.py")
        self.add("api/.venv/lib/b.py")
        problems, _ = self.check()
        self.assertEqual(problems, ["api/.venv/ is generated and is not ignored by git."])

    def test_secrets(self):
        for name in (".env.local", "certs/server.key", ".env.sample", "src/key.py"):
            self.add(name)
        problems, _ = self.check()
        self.assertEqual(len(problems), 2)
        self.assertIn(".env.local may hold secrets", problems[0])
        self.assertIn("certs/server.key may hold secrets", problems[1])

    def test_shared_env_files_are_only_a_warning(self):
        self.add(".env.development")
        self.add(".env.development.local")
        problems, warnings = self.check()
        self.assertEqual(len(problems), 1)
        self.assertIn(".env.development.local may hold secrets", problems[0])
        self.assertEqual(len(warnings), 1)
        self.assertIn("Git would commit .env.development.", warnings[0])

    def test_ignored_env_without_example(self):
        self.add(".env")
        self.assertEqual(
            self.check(),
            ([], ["There is a .env in the project folder, but no .env.example that explains it."]),
        )

    def test_nested_repository(self):
        self.add("web/index.html")
        self.init(self.project / "web")
        problems, _ = self.check()
        self.assertEqual(problems, ["web/ is its own git repository. Remove its .git folder."])

    def test_lockfiles(self):
        self.add("package.json", PACKAGE)
        self.assertEqual(self.check()[1], ["package.json has no lockfile that git would commit."])
        self.add("package-lock.json")
        self.add("yarn.lock")
        self.assertIn("more than one lockfile", self.check()[0][0])

    def test_no_lockfile_needed_without_dependencies(self):
        self.add("package.json", "{}")
        self.assertEqual(self.check(), ([], []))

    def test_ignored_lockfile_counts_as_missing(self):
        self.add(".gitignore", "uv.lock\n")
        self.add("pyproject.toml")
        self.add("uv.lock")
        self.assertIn("pyproject.toml has no lockfile", self.check()[1][0])

    def test_workspace_shares_a_lockfile(self):
        self.add("package.json", PACKAGE)
        self.add("pnpm-lock.yaml")
        self.add("apps/web/package.json", PACKAGE)
        self.add("apps/web/README.md", README)
        self.assertEqual(self.check(), ([], []))
        self.assertEqual(self.check(self.project / "apps" / "web"), ([], []))

    def test_readme_and_gitignore(self):
        (self.project / ".gitignore").unlink()
        self.add("README.md", "This project was bootstrapped with Create App. TODO")
        problems, warnings = self.check()
        self.assertEqual(problems, ["There is no .gitignore."])
        self.assertIn("very short", warnings[0])
        self.assertIn('"bootstrapped with"', warnings[1])
        (self.project / "README.md").unlink()
        self.assertIn("There is no README.", self.check()[0])

    def test_a_todo_app_is_not_template_text(self):
        self.add("README.md", README + "A todo app. Todo lists for teams.")
        self.assertEqual(self.check(), ([], []))

    def test_large_file(self):
        self.add("data.bin", "12345")
        with mock.patch.object(check, "_LARGE", 4), mock.patch.object(check, "_README_MIN", 0):
            self.assertIn("data.bin is larger than 5 MB.", self.check()[1])

    def test_without_git(self):
        self.add("node_modules/a/package.json", "{}")
        with mock.patch.object(check.git, "files", return_value=None):
            problems, warnings = self.check()
        self.assertEqual(problems, [])
        self.assertEqual(len(warnings), 1)
        self.assertIn("Not a git repository", warnings[0])

    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(list(args))
        return code, out.getvalue()

    def test_cli(self):
        code, out = self.run_cli("check", str(self.project))
        self.assertEqual((code, out), (0, f"Checked {self.project}\nNo problems found.\n"))
        self.add("server.pem")
        code, out = self.run_cli("check", str(self.project))
        self.assertEqual(code, 1)
        self.assertIn("\nFix:\n- server.pem may hold secrets", out)

    def test_cli_missing_folder(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            cli.main(["check", str(self.project / "nope")])
        self.assertIn("no folder called", err.getvalue())


if __name__ == "__main__":
    unittest.main()
