import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _path  # noqa: F401
from notifier import events

PLUGIN = Path(__file__).resolve().parent.parent
OFF = {"CLAUDE_PLUGIN_OPTION_DESKTOP": "false", "CLAUDE_PLUGIN_OPTION_SOUND": "false"}


class TestCli(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name) / "data"

    def run_hook(self, stdin, **options):
        env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE_PLUGIN_")}
        env.update(OFF, CLAUDE_PLUGIN_DATA=str(self.data), **options)
        result = subprocess.run(
            [sys.executable, str(PLUGIN / "src" / "notify.py")],
            input=stdin.encode(),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            env=env,
        )
        self.assertEqual(result.returncode, 0)
        return result.stdout.decode()

    def test_bad_input_is_silent(self):
        for stdin in ("", "{not json", "[1]", "[" * 50000):
            self.assertEqual(self.run_hook(stdin), "")

    def test_turn_start_is_recorded(self):
        self.run_hook(json.dumps({"hook_event_name": "UserPromptSubmit", "session_id": "abc"}))
        self.assertTrue((self.data / "turns" / "abc").exists())

    def test_failure_is_logged_without_the_secret(self):
        out = self.run_hook(
            json.dumps({"hook_event_name": "Stop"}),
            CLAUDE_PLUGIN_OPTION_SLACK_WEBHOOK="http://secret",
        )
        log = (self.data / "notify.log").read_text(encoding="utf-8")
        self.assertEqual(out, "")
        self.assertIn("slack: ", log)
        self.assertNotIn("secret", log)

    def test_test_command_reports_every_channel(self):
        out = self.run_hook(
            json.dumps({"hook_event_name": "UserPromptExpansion"}),
            CLAUDE_PLUGIN_OPTION_NTFY_URL="nope",
        )
        context = json.loads(out)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("- desktop: off", context)
        self.assertIn("- phone: failed, the ntfy URL must look like", context)

    def test_setup_reports_settings_without_secrets_or_alerts(self):
        out = self.run_hook(
            json.dumps({"hook_event_name": "UserPromptExpansion", "command_name": "notify:setup"}),
            CLAUDE_PLUGIN_OPTION_SLACK_WEBHOOK="http://hush",
            CLAUDE_PLUGIN_OPTION_TELEGRAM_TOKEN="hush",
        )
        context = json.loads(out)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("- slack: on", context)
        self.assertIn("- teams: off", context)
        self.assertIn("- telegram_chat_id: not set", context)
        self.assertIn("Looking up Telegram chats failed: the bot token must look like", context)
        self.assertNotIn("hush", context)
        self.assertFalse((self.data / "notify.log").exists())  # nothing was sent


class TestManifests(unittest.TestCase):
    def test_options_match_the_code(self):
        from notifier.config import Config

        manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text("utf-8"))
        options = manifest["userConfig"]
        self.assertEqual(set(options), set(Config.__dataclass_fields__))
        for key, option in options.items():
            self.assertEqual(option.get("default", ""), getattr(Config(), key), key)

    def test_every_hooked_event_is_handled(self):
        hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text("utf-8"))["hooks"]
        turns = events.Turns("")
        for name in ("Stop", "StopFailure", "Notification"):
            self.assertIn(name, hooks)
            self.assertIsNotNone(events.to_alert({"hook_event_name": name}, turns, 30))


if __name__ == "__main__":
    unittest.main()
