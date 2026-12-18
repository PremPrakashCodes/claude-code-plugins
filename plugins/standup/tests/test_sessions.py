import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import _path  # noqa: F401
from digest import period, sessions

PERIOD = period.Period(datetime(2026, 1, 13), datetime(2026, 1, 15))


def at(day, hour=12):
    moment = datetime(2026, 1, day, hour).astimezone(timezone.utc)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def user(text, day=14, **extra):
    entry = {"type": "user", "cwd": "/work/shop", "gitBranch": "main", "timestamp": at(day)}
    return {**entry, "message": {"role": "user", "content": text}, **extra}


def assistant(text, day=14):
    content = [{"type": "thinking", "thinking": "hmm"}, {"type": "text", "text": text}]
    return {"type": "assistant", "timestamp": at(day), "message": {"content": content}}


class TestSessions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, *entries, name="a"):
        path = self.root / "-work-shop" / f"{name}.jsonl"
        path.parent.mkdir(exist_ok=True)
        lines = [e if isinstance(e, str) else json.dumps(e) for e in entries]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    def read(self, *entries):
        return sessions.read(self.write(*entries), PERIOD, set())

    def test_reads_a_session(self):
        s = self.read(
            user("Fix the\n login"),
            {"type": "ai-title", "aiTitle": "Fix login"},
            assistant("Working"),
            assistant("Fixed it"),
        )
        self.assertEqual((s.title, s.cwd, s.branch), ("Fix login", "/work/shop", "main"))
        self.assertEqual((s.prompts, s.reply), (["Fix the login"], "Fixed it"))

    def test_custom_title_wins(self):
        titles = [
            {"type": "custom-title", "customTitle": "Mine"},
            {"type": "ai-title", "aiTitle": "Other"},
        ]
        self.assertEqual(self.read(user("hi"), *titles).title, "Mine")

    def test_only_the_period_counts(self):
        s = self.read(user("old", 10), assistant("old reply", 10), user("new"), user("later", 16))
        self.assertEqual((s.prompts, s.reply), (["new"], ""))
        self.assertIsNone(self.read(user("old", 10)))

    def test_skips_what_the_user_did_not_type(self):
        self.assertIsNone(
            self.read(
                user("meta", isMeta=True),
                user("summary", isCompactSummary=True),
                user("subagent", isSidechain=True),
                user("done", origin={"kind": "task-notification"}),
                user("<local-command-stdout>ok</local-command-stdout>"),
                user([{"type": "text", "text": "[Request interrupted by user]"}]),
                user("[Image #5]"),
                user([{"type": "tool_result", "content": "text"}]),
            )
        )

    def test_commands_count_only_with_arguments(self):
        def command(name, args):
            return user(f"<command-name>{name}</command-name><command-args>{args}</command-args>")

        s = self.read(
            command("/clear", ""), command("/standup:standup", "week"), command("/plan", "a cart")
        )
        self.assertEqual(s.prompts, ["/plan a cart"])

    def test_bad_lines_are_skipped(self):
        s = self.read('{"type":"user"', '["type":"user"]', {"type": "user"}, user("ok"))
        self.assertEqual(s.prompts, ["ok"])

    def test_temp_folders_are_skipped(self):
        self.assertIsNone(self.read(user("try", cwd=str(self.root))))

    def test_repeated_messages_count_once(self):
        self.write(user("one", uuid="1"), name="a")
        self.write(user("one", uuid="1"), user("two", uuid="2"), name="b")
        found = sessions.collect(self.root, PERIOD)
        self.assertEqual(sorted(p for s in found for p in s.prompts), ["one", "two"])

    def test_known_folders_ignore_the_period(self):
        self.write(user("old", 1))
        self.assertEqual(sessions.known_folders(self.root), {"/work/shop"})

    def test_config_dir(self):
        with mock.patch.dict("os.environ", {"CLAUDE_CONFIG_DIR": "/conf"}):
            self.assertEqual(sessions.projects_dir(), Path("/conf/projects"))

    def test_missing_folder(self):
        self.assertEqual(sessions.collect(self.root / "none", PERIOD), [])


if __name__ == "__main__":
    unittest.main()
