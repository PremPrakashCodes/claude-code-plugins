import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _path  # noqa: F401
from hud import config as config_mod
from hud import manage


class ManageCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        env = mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.home)})
        env.start()
        self.addCleanup(env.stop)
        self.config = config_mod.config_path()
        self.config.parent.mkdir(parents=True)
        self.settings = self.home / "settings.json"

    def run_step(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            manage.main(list(args))
        return out.getvalue()

    def fails(self, *args):
        with self.assertRaises(SystemExit) as caught:
            self.run_step(*args)
        return str(caught.exception)

    def saved(self):
        return json.loads(self.config.read_text(encoding="utf-8"))


class TestWire(ManageCase):
    def setUp(self):
        super().setUp()
        self.command = f'"{sys.executable}" -c "print(1)" status-line'
        self.installed(self.command)

    def installed(self, command):
        self.config.with_name("command.txt").write_text(command + "\n", encoding="utf-8")

    def write_settings(self, data):
        self.settings.write_text(json.dumps(data), encoding="utf-8")

    def status_line(self):
        return json.loads(self.settings.read_text(encoding="utf-8"))["statusLine"]

    def test_writes_the_installed_command(self):
        self.run_step("wire")
        expected = {"type": "command", "command": self.command, "refreshInterval": 60}
        self.assertEqual(self.status_line(), expected)

    def test_never_writes_an_empty_command(self):
        self.write_settings({"statusLine": {"command": "old status-line"}})
        for command in ("", None):
            if command is None:
                self.config.with_name("command.txt").unlink()
            else:
                self.installed(command)
            self.assertIn("not installed", self.fails("wire"))
            self.assertEqual(self.status_line(), {"command": "old status-line"})

    def test_refuses_a_command_that_does_not_work(self):
        for command in (f'"{sys.executable}" -c "pass"', f'"{self.home}/gone/status-line"'):
            self.installed(command)
            self.assertIn("nothing changed", self.fails("wire"))
        self.assertFalse(self.settings.exists())

    def test_replaces_another_status_line_only_when_told(self):
        self.write_settings({"statusLine": {"command": "other", "padding": 2}, "model": "opus"})
        self.assertIn("--replace", self.fails("wire"))
        self.run_step("wire", "--replace")
        self.assertEqual(self.status_line()["command"], self.command)
        self.assertEqual(self.status_line()["padding"], 2)
        self.assertEqual(json.loads(self.settings.read_text(encoding="utf-8"))["model"], "opus")
        previous = self.config.with_name("previous-statusline.txt")
        self.assertEqual(previous.read_text(encoding="utf-8"), "other\n")
        self.assertEqual(len(list(self.home.glob("settings.json.bak.*"))), 1)

    def test_leaves_invalid_settings_alone(self):
        self.settings.write_text("{ nope", encoding="utf-8")
        self.assertIn("not valid JSON", self.fails("wire"))
        self.assertEqual(self.settings.read_text(encoding="utf-8"), "{ nope")

    def test_statusline_options(self):
        self.assertIn("setup", self.fails("statusline", "refreshInterval=5"))
        self.run_step("wire")
        self.run_step("statusline", "refreshInterval=5", "hideVimModeIndicator=true")
        self.assertEqual(self.status_line()["refreshInterval"], 5)
        self.assertIs(self.status_line()["hideVimModeIndicator"], True)
        self.assertEqual(self.status_line()["command"], self.command)
        for option in ("command=x", "padding=true", "padding=-1", "refreshInterval"):
            self.fails("statusline", option)


class TestOptions(ManageCase):
    def test_set_keeps_other_keys(self):
        self.config.write_text('{"mine": 1, "usage": {"labels": {"5h": "now"}}}', encoding="utf-8")
        self.run_step("set", "usage.labels.7d=7", "context.barWidth=12", "git.showDirty=false")
        self.assertEqual(
            self.saved(),
            {
                "mine": 1,
                "usage": {"labels": {"5h": "now", "7d": "7"}},
                "context": {"barWidth": 12},
                "git": {"showDirty": False},
            },
        )

    def test_set_lists_and_colors(self):
        self.run_step("set", "segments=model, newline,git", 'git.wrap=["(", ")"]')
        self.run_step("set", "colors.project=#ff8800", "colors.7d=208", "separator= · ")
        saved = self.saved()
        self.assertEqual(saved["segments"], ["model", "newline", "git"])
        self.assertEqual(saved["git"]["wrap"], ["(", ")"])
        self.assertEqual(saved["colors"], {"project": "#ff8800", "7d": 208})
        self.assertEqual(saved["separator"], " · ")

    def test_set_refuses_what_the_hud_would_ignore(self):
        for option in (
            "nope=1",
            "context.nope=1",
            "theme=neon",
            "segments=model,weather",
            "git.show=maybe",
            "context.barWidth=wide",
            "context=percent",
            "theme",
            "colors.projct=red",
            "colors.project=orangee",
            "colors.project=red+nope",
            "colors.project=256",
            "colors.project=",
        ):
            with self.subTest(option):
                self.assertTrue(self.fails("set", option))
        self.assertFalse(self.config.exists())

    def test_unset(self):
        self.run_step("set", "theme=nord", "usage.labels.7d=weekly")
        self.run_step("unset", "usage.labels.7d", "git.show")
        self.assertEqual(self.saved(), {"theme": "nord"})
        self.assertIn("unknown", self.fails("unset", "nope"))

    def test_invalid_config_is_left_alone(self):
        self.config.write_text("{ nope", encoding="utf-8")
        for args in (("set", "theme=nord"), ("preset", "full"), ("preview",)):
            self.assertIn("not valid JSON", self.fails(*args))
        self.assertEqual(self.config.read_text(encoding="utf-8"), "{ nope")

    def test_config_that_is_not_utf8_is_left_alone(self):
        self.config.write_bytes(b'{"cost": {"label": "\xa3"}}')
        self.assertIn("left alone", self.fails("set", "theme=nord"))

    def test_git_can_be_added_to_the_minimal_preset(self):
        self.run_step("preset", "minimal")
        self.assertNotIn("git", self.saved())

    def test_presets_show_git_that_an_older_minimal_preset_hid(self):
        self.config.write_text('{"git": {"show": false}}', encoding="utf-8")
        self.run_step("preset", "essential")
        self.assertNotIn("git", self.saved())

    def test_switching_presets_resets_only_their_options(self):
        self.run_step("set", "theme=nord", "git.showDirty=false")
        self.run_step("preset", "full")
        self.run_step("preset", "essential")
        expected = {"theme": "nord", "git": {"showDirty": False}}
        self.assertEqual(self.saved(), {**expected, **config_mod.PRESETS["essential"]})

    def test_preset_if_missing_keeps_an_existing_config(self):
        self.run_step("preset", "minimal", "--if-missing")
        self.run_step("preset", "full", "--if-missing")
        self.assertEqual(self.saved(), config_mod.PRESETS["minimal"])

    def test_preview_does_not_save(self):
        self.assertIn("weekly", self.run_step("preview", "usage.labels.7d=weekly"))
        self.assertFalse(self.config.exists())


@unittest.skipIf(os.name == "nt", "needs Bash")
class TestScript(ManageCase):
    def test_each_step_works_in_its_own_shell(self):
        script = Path(__file__).resolve().parent.parent / "scripts" / "hud.sh"
        for step in (["set", "context.label=used"], ["preview"]):
            done = subprocess.run(
                ["bash", str(script), *step], stdout=subprocess.PIPE, check=True, timeout=60
            )
        self.assertIn("used", done.stdout.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
