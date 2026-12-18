import json
import os
import tempfile
import unittest
from datetime import datetime, timezone
from unittest import mock

import _path  # noqa: F401
from hud import config as config_mod
from hud import data as data_mod
from hud import render as render_mod
from hud import transcript
from hud.colors import strip_ansi

NOW = 1_700_000_000.0


def stamp(offset=0):
    when = datetime.fromtimestamp(NOW + offset, timezone.utc)
    return when.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def use(use_id, name, offset=0, **args):
    block = {"type": "tool_use", "id": use_id, "name": name, "input": args}
    return {"type": "assistant", "timestamp": stamp(offset), "message": {"content": [block]}}


def result(use_id, offset=0, error=False, **extra):
    block = {"type": "tool_result", "tool_use_id": use_id, "is_error": error}
    return {
        "type": "user",
        "timestamp": stamp(offset),
        "message": {"content": [block]},
        "toolUseResult": extra,
    }


def prompt(text="next"):
    return {"type": "user", "timestamp": stamp(), "message": {"content": text}}


def notice(task_id, offset=0):
    text = f"<task-notification><task-id>{task_id}</task-id></task-notification>"
    return {
        "type": "queue-operation",
        "operation": "enqueue",
        "timestamp": stamp(offset),
        "content": text,
    }


class TranscriptCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, "session.jsonl")

    def write(self, *entries):
        with open(self.path, "w", encoding="utf-8") as f:
            for entry in entries:
                f.write((entry if isinstance(entry, str) else json.dumps(entry)) + "\n")

    def line(self, segment, *entries, **override):
        self.write(*entries)
        config = config_mod._deep_merge(config_mod.DEFAULTS, {"segments": [segment], **override})
        data = data_mod.parse({"transcript_path": self.path})
        with mock.patch.object(render_mod.time, "time", return_value=NOW), mock.patch.object(
            render_mod, "_columns", return_value=0
        ):
            return strip_ansi(render_mod.render(data, config, config_mod.resolve_theme(config)))


class TestTools(TranscriptCase):
    def test_running_and_finished(self):
        line = self.line(
            "tools",
            use("a", "Read", file_path="/x/one.py"),
            result("a"),
            use("b", "Read", file_path="/x/two.py"),
            result("b", error=True),
            use("c", "Edit", file_path="/x/auth.py"),
        )
        self.assertEqual(line, "◐ Edit: auth.py | ✓ Read ×2")

    def test_new_prompt_resets_the_turn(self):
        entries = [use("a", "Read"), result("a"), use("b", "Bash", command="sleep 9"), prompt()]
        self.assertEqual(self.line("tools", *entries), "")

    def test_notification_and_meta_do_not_reset_the_turn(self):
        note = prompt("<task-notification></task-notification>")
        meta = {**prompt(), "isMeta": True}
        line = self.line("tools", use("a", "Read"), result("a"), note, meta)
        self.assertEqual(line, "✓ Read ×1")

    def test_options(self):
        entries = [use("a", "Read"), result("a"), use("b", "mcp__db__query"), use("c", "Poll")]
        self.assertEqual(self.line("tools", *entries, tools={"maxDone": 0}), "◐ query")

    def test_long_command_is_cut_and_escapes_are_stripped(self):
        line = self.line("tools", use("a", "Bash", command="echo \x1b[31m" + "x" * 80))
        self.assertNotIn("\x1b", line)
        self.assertTrue(line.endswith("…"))

    def test_subagent_and_replayed_entries_ignored(self):
        side = {**use("a", "Read"), "isSidechain": True}
        replay = {**use("b", "Read"), "type": "api-request-blob"}
        self.assertEqual(self.line("tools", side, replay), "")


class TestAgents(TranscriptCase):
    def agent(self, offset=0):
        return use("a", "Agent", offset, subagent_type="Explore", description="Find auth")

    def test_running(self):
        self.assertEqual(self.line("agents", self.agent(-135)), "◐ Explore: Find auth (2m 15s)")

    def test_foreground_finished(self):
        line = self.line("agents", self.agent(-50), result("a", -10, status="completed"))
        self.assertEqual(line, "✓ Explore: Find auth (40s)")

    def test_finished_agent_disappears(self):
        self.assertEqual(self.line("agents", self.agent(-500), result("a", -61)), "")

    def test_background_runs_until_notified(self):
        launch = [
            self.agent(-100),
            result("a", -99, status="async_launched", agentId="t1"),
            prompt(),
        ]
        self.assertEqual(self.line("agents", *launch), "◐ Explore: Find auth (1m 40s)")
        line = self.line("agents", *launch, notice("other", -50), notice("t1", -40))
        self.assertEqual(line, "✓ Explore: Find auth (1m 0s)")

    def test_task_stop_ends_background_agent(self):
        line = self.line(
            "agents",
            self.agent(-100),
            result("a", -99, isAsync=True, agentId="t1"),
            use("s", "TaskStop", -20, task_id="t1"),
            result("s", -20),
        )
        self.assertEqual(line, "✓ Explore: Find auth (1m 20s)")

    def test_interrupted_and_stale_agents_dropped(self):
        self.assertEqual(self.line("agents", self.agent(-5), prompt()), "")
        self.assertEqual(self.line("agents", self.agent(-7 * 3600)), "")


class TestTodos(TranscriptCase):
    def test_todo_write(self):
        todos = [
            {"content": "One", "status": "completed"},
            {"content": "Two", "status": "in_progress"},
            {"content": "Three", "status": "pending"},
        ]
        self.assertEqual(self.line("todos", use("a", "TodoWrite", todos=todos)), "▸ Two (1/3)")

    def test_task_tools(self):
        entries = [
            use("a", "TaskCreate", subject="One"),
            use("b", "TaskCreate", subject="Two"),
            result("a", task={"id": "1"}),
            result("b", task={"id": "2"}),
            use("c", "TaskUpdate", taskId="1", status="completed"),
        ]
        self.assertEqual(self.line("todos", *entries), "▸ Two (1/2)")
        entries.append(use("d", "TaskUpdate", taskId="2", status="deleted"))
        self.assertEqual(self.line("todos", *entries), "✓ todos (1/1)")
        self.assertEqual(self.line("todos", *entries, prompt()), "")

    def test_task_number_comes_from_the_result(self):
        line = self.line(
            "todos",
            use("a", "TaskCreate", subject="Late"),
            result("a", task={"id": "7"}),
            use("b", "TaskUpdate", taskId="7", status="completed"),
        )
        self.assertEqual(line, "✓ todos (1/1)")


class TestRead(TranscriptCase):
    def test_missing_file(self):
        self.assertEqual(transcript.read("/nonexistent.jsonl"), transcript.Activity())
        self.assertEqual(transcript.read(""), transcript.Activity())

    def test_malformed_lines_skipped(self):
        bad = [
            '{"type":"user", "tool_use"',
            '["tool_use"]',
            '{"type":"assistant","message":{"content":[{"type":"tool_use","id":1,"name":[]}]}}',
            '{"type":"user","message":{"content":[null, 3]}}',
            '{"type":"user","message":"x","origin":4}',
        ]
        line = self.line("tools", *bad, use("a", "Read"))
        self.assertEqual(line, "◐ Read")

    def test_only_the_end_of_a_long_file_is_read(self):
        last = use("b", "Edit")
        self.write(use("a", "Read"), last)
        activity = transcript.read(self.path, max_bytes=len(json.dumps(last)) + 10)
        self.assertEqual([t.name for t in activity.running.values()], ["Edit"])

    def test_not_read_unless_a_segment_needs_it(self):
        with mock.patch.object(transcript, "read") as read:
            self.line("model")
        read.assert_not_called()


if __name__ == "__main__":
    unittest.main()
