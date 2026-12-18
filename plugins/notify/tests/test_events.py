import os
import tempfile
import unittest

import _path  # noqa: F401
from notifier import events

NOW = 1_700_000_000.0


class TestToAlert(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.turns = events.Turns(tmp.name)

    def alert(self, event, now=NOW, min_seconds=30, **fields):
        payload = {"hook_event_name": event, "session_id": "s1", "cwd": "/x/shop", **fields}
        return events.to_alert(payload, self.turns, min_seconds, now)

    def test_quick_turn_is_skipped(self):
        self.assertIsNone(self.alert("UserPromptSubmit"))
        self.assertIsNone(self.alert("Stop", NOW + 29))
        self.assertIsNotNone(self.alert("Stop", NOW + 29, min_seconds=0))

    def test_long_turn(self):
        self.alert("UserPromptSubmit")
        alert = self.alert("Stop", NOW + 135, last_assistant_message="\n## **Done**: `a.py`\nmore")
        self.assertEqual(alert.title, "Claude finished · shop")
        self.assertEqual(alert.body(False), "Worked for 2m 15s")
        self.assertEqual(alert.body(True), "Done: a.py")

    def test_unknown_start_still_alerts(self):
        self.assertEqual(self.alert("Stop").body(True), "Done")
        self.assertIsNotNone(events.to_alert({"hook_event_name": "Stop"}, events.Turns(""), 30))

    def test_paused_for_background_agents(self):
        self.assertIsNone(self.alert("Stop", background_tasks=[{"type": "subagent"}]))
        self.assertIsNone(self.alert("Stop", background_tasks=[{"type": "workflow"}]))
        self.assertIsNotNone(self.alert("Stop", background_tasks=[{"type": "shell"}, None]))

    def test_permission(self):
        alert = self.alert("Notification", message="Claude needs your permission to use Bash")
        self.assertEqual(alert.title, "Claude needs you · shop")
        self.assertEqual(alert.body(False), "Waiting for your answer")
        self.assertIn("Bash", alert.body(True))

    def test_failure(self):
        alert = self.alert("StopFailure", error="rate_limit")
        self.assertEqual(alert.kind, events.FAILED)
        self.assertEqual(alert.body(True), "Error: rate limit")

    def test_other_events_and_odd_input(self):
        self.assertIsNone(self.alert("PreToolUse"))
        self.assertIsNone(events.to_alert({}, self.turns, 30))
        odd = {"cwd": 3, "session_id": ["x"], "last_assistant_message": {}, "background_tasks": 1}
        self.assertEqual(self.alert("Stop", **odd).title, "Claude finished")

    def test_windows_project_name(self):
        self.assertEqual(self.alert("Stop", cwd="C:\\code\\shop\\").project, "shop")

    def test_session_id_cannot_escape_the_data_dir(self):
        self.turns.start("../../evil", NOW)
        self.assertEqual(os.listdir(os.path.join(self.dir, "turns")), ["evil"])

    def test_old_turn_files_are_removed(self):
        self.turns.start("old", NOW)
        path = os.path.join(self.dir, "turns", "old")
        os.utime(path, (NOW - 8 * 86400,) * 2)
        self.turns.start("new", NOW)
        self.assertFalse(os.path.exists(path))

    def test_first_line_is_cut(self):
        line = events.first_line("\x1b" + "x" * 500)
        self.assertEqual(len(line), 160)
        self.assertTrue(line.startswith("x") and line.endswith("…"))


if __name__ == "__main__":
    unittest.main()
