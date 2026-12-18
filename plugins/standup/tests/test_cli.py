import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import _path  # noqa: F401
from digest import cli, sessions

ME = "me@example.com"


class TestCli(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        env = {
            "CLAUDE_CONFIG_DIR": str(self.tmp / "claude"),
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
        }
        for patch in (
            mock.patch.dict(os.environ, env),
            mock.patch.object(sessions, "_TEMP_DIRS", ()),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(os.chdir, os.getcwd())
        self.shop = self.repo("shop")
        os.chdir(self.shop)

    def git(self, cwd, *args, **env):
        subprocess.run(
            ["git", "-C", str(cwd), *args],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env={**os.environ, **env},
        )

    def repo(self, name, email=ME):
        path = self.tmp / name
        path.mkdir()
        self.git(path, "init")
        self.git(path, "config", "user.name", "Me")
        if email:
            self.git(path, "config", "user.email", email)
        return path

    def commit(self, repo, subject, email=ME, days_ago=0):
        date = (datetime.now() - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%S")
        self.git(
            repo,
            *("commit", "--allow-empty", "-m", subject),
            GIT_AUTHOR_EMAIL=email,
            GIT_COMMITTER_EMAIL=email,
            GIT_AUTHOR_DATE=date,
        )

    def session(self, cwd, *prompts):
        folder = self.tmp / "claude" / "projects" / Path(cwd).name
        folder.mkdir(parents=True)
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        lines = [
            {"type": "user", "cwd": str(cwd), "timestamp": now, "message": {"content": p}}
            for p in prompts
        ]
        text = "\n".join(json.dumps(line) for line in lines)
        (folder / "s.jsonl").write_text(text, encoding="utf-8")

    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(list(args)), 0)
        return out.getvalue()

    def test_nothing_found(self):
        self.assertIn("No commits or sessions found.", self.run_cli())

    def test_own_commits_in_the_period(self):
        self.commit(self.shop, "Old", days_ago=30)
        self.commit(self.shop, "Add cart")
        self.commit(self.shop, "Not mine", email="other@example.com")
        out = self.run_cli()
        self.assertIn("## shop\n\nCommits (1):\n- Add cart\n", out)
        self.assertIn("Commits (2)", self.run_cli("--author", "Other@example.com"))

    def test_commits_on_other_branches_and_worktrees_count_once(self):
        self.commit(self.shop, "Base")
        self.git(self.shop, "worktree", "add", "-b", "feature", str(self.tmp / "wt"))
        self.commit(self.tmp / "wt", "On feature")
        self.session(self.tmp / "wt", "Build it")
        out = self.run_cli()
        self.assertIn("Commits (2):", out)
        self.assertEqual(out.count("## "), 1)
        self.assertIn("asked: Build it", out)

    def test_other_projects_unless_here(self):
        blog = self.repo("blog")
        self.commit(blog, "New post")
        self.session(blog, "Write a post")
        self.assertIn("## blog\n\nCommits (1):\n- New post\n", self.run_cli())
        self.assertNotIn("blog", self.run_cli("--here"))

    def test_folder_without_git(self):
        notes = self.tmp / "notes"
        notes.mkdir()
        self.session(notes, "Compare databases")
        self.assertIn("## notes\n\nClaude sessions (1):", self.run_cli())

    def test_home_folder_is_not_a_project(self):
        home = self.tmp / "me"
        home.mkdir()
        self.session(home, "Set up SSH")
        with mock.patch.dict(os.environ, {"HOME": str(home), "USERPROFILE": str(home)}):
            self.assertIn("## Home folder (no project)\n", self.run_cli())

    def test_uncommitted_changes(self):
        self.commit(self.shop, "Add cart")
        (self.shop / "new.txt").write_text("x")
        self.assertIn("Uncommitted right now: 1 changed file(s) on ", self.run_cli())

    def test_missing_email_is_noted(self):
        os.chdir(self.repo("anon", email=""))
        self.assertIn("anon: no commits read, because git user.email is not set", self.run_cli())

    def test_long_sessions_are_shortened(self):
        self.session(self.shop, *(f"prompt {i}" for i in range(9)), "x" * 500)
        out = self.run_cli()
        self.assertIn("(4 more)", out)
        self.assertNotIn("prompt 4", out)
        self.assertNotIn("x" * 201, out)

    def test_bad_period(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            cli.main(["soon"])
        self.assertIn("unknown period 'soon'", err.getvalue())


if __name__ == "__main__":
    unittest.main()
