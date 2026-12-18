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
from history import cli

OLD, NEW = "aaaaaaaa-1111", "bbbbbbbb-2222"


class TestCli(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        env = {"CLAUDE_CONFIG_DIR": str(self.tmp / "claude"), "CLAUDE_CODE_SESSION_ID": ""}
        for patch in (mock.patch.dict(os.environ, env), mock.patch.object(cli, "_TEMP_DIRS", ())):
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(os.chdir, os.getcwd())
        self.shop, self.blog = self.tmp / "shop", self.tmp / "blog"
        self.shop.mkdir()
        self.blog.mkdir()
        os.chdir(self.shop)

    def session(self, sid, cwd, *turns, title="", days_ago=0):
        """Each turn is a prompt and a reply; a dict is written as it is."""
        at = datetime.now(timezone.utc) - timedelta(days=days_ago)
        stamp = at.strftime("%Y-%m-%dT%H:%M:%SZ")
        base = {"cwd": str(cwd), "timestamp": stamp}
        lines = [{"type": "ai-title", "aiTitle": title}]
        for turn in turns:
            if isinstance(turn, dict):
                lines.append({**base, "type": "user", **turn})
                continue
            prompt, reply = turn
            lines.append({**base, "type": "user", "message": {"content": prompt}})
            content = [{"type": "text", "text": reply}]
            if reply:
                lines.append({**base, "type": "assistant", "message": {"content": content}})
        path = self.tmp / "claude" / "projects" / Path(cwd).name / f"{sid}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(map(json.dumps, lines)) + "\n{broken\n", encoding="utf-8")

    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(list(args)), 0)
        return out.getvalue()

    def fails(self, *args):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            cli.main(list(args))
        return err.getvalue()

    def test_finds_an_answer(self):
        self.session(OLD, self.shop, ("hi", "hello"), ("Why logout?", "Token expired"), title="Bug")
        out = self.run_cli("token")
        self.assertIn(f"## aaaaaaaa:2 | {datetime.now():%d %b %Y} | shop | Bug\n", out)
        self.assertIn("Asked: Why logout?\nReply: Token expired\n", out)
        self.assertIn(f"Resume: cd {self.shop} && claude --resume {OLD}", out)

    def test_other_projects_are_only_counted(self):
        self.session(OLD, self.blog, ("secret token", "ok"))
        out = self.run_cli("token")
        self.assertIn("No matches.\nOther projects have 1 matches (--all).", out)
        self.assertNotIn("secret", out)
        self.assertIn("secret token", self.run_cli("token", "--all"))

    def test_subfolders_belong_to_the_repository(self):
        subprocess.run(["git", "init", "-q", str(self.shop)], check=True)
        (self.shop / "api").mkdir()
        self.session(OLD, self.shop / "api", ("token", "ok"))
        self.assertIn("1 matches", self.run_cli("token"))

    def test_current_session_is_skipped(self):
        self.session(OLD, self.shop, ("token", "ok"))
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_SESSION_ID": OLD}):
            self.assertIn("No matches.", self.run_cli("token"))

    def test_days(self):
        self.session(OLD, self.shop, ("token old", "ok"), days_ago=10)
        self.session(NEW, self.shop, ("token new", "ok"))
        out = self.run_cli("token", "--days", "3")
        self.assertIn("token new", out)
        self.assertNotIn("token old", out)

    def test_skips_what_the_user_did_not_type(self):
        def user(text, **extra):
            return {"message": {"content": text}, **extra}

        self.session(
            OLD,
            self.shop,
            user("token", isMeta=True),
            user("token", isSidechain=True),
            user("token", origin={"kind": "task-notification"}),
            user("<local-command-stdout>token</local-command-stdout>"),
            user("<command-name>/token</command-name>"),
            (
                "<command-name>/recall:find</command-name><command-args>token</command-args>",
                "token",
            ),
        )
        self.assertIn("No matches.", self.run_cli("token"))

    def test_repeated_messages_count_once(self):
        same = {"message": {"content": "token"}, "uuid": "1"}
        self.session(OLD, self.shop, same)
        self.session(NEW, self.shop, same)
        self.assertIn("1 matches", self.run_cli("token"))

    def test_show(self):
        self.session(OLD, self.shop, ("Why?", "Because\n\n  code"), ("And now?", "Later"))
        out = self.run_cli("--show", "aaaaaaaa:1")
        self.assertIn("## Asked\n\nWhy?\n\n## Reply\n\nBecause\n\n  code\n", out)
        self.assertIn("## Asked next\n\n- aaaaaaaa:2 And now?", out)

    def test_show_several(self):
        self.session(OLD, self.shop, ("One?", "First"), ("Two?", "Second"))
        out = self.run_cli("--show", "aaaaaaaa:1", "aaaaaaaa:2")
        self.assertIn("First", out)
        self.assertIn("\n---\n", out)
        self.assertIn("Second", out)

    def test_show_keeps_the_end_of_a_long_reply(self):
        self.session(OLD, self.shop, ("Why?", "x" * 20000 + " the end"))
        out = self.run_cli("--show", "aaaaaaaa:1")
        self.assertIn("the end", out)
        self.assertLess(len(out), 13000)

    def test_bad_input(self):
        self.session(OLD, self.shop, ("Why?", "Because"))
        for reference in ("aaaaaaaa:9", "aaaaaaaa", "cccccccc:1", "*:1", "../../x:1"):
            self.assertIn("no result called", self.fails("--show", reference))
        self.assertIn("at least one word", self.fails())
        self.assertIn("--days", self.fails("token", "--days", "0"))

    def test_no_history(self):
        self.assertIn("Searched 0 past sessions in this project.\nNo matches.", self.run_cli("x"))


if __name__ == "__main__":
    unittest.main()
