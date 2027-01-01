import os
import plistlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _path  # noqa: F401
from notifier import channels, macos
from notifier.config import Config
from notifier.events import DONE, Alert


class TestMacos(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_DATA": tmp.name})
        env.start()
        self.addCleanup(env.stop)
        self.calls = []

    def run_without_opening(self, args):
        self.calls.append(args)
        if args[0] != "open":
            channels._run(args)

    @unittest.skipUnless(sys.platform == "darwin", "builds a macOS app")
    def test_app_is_built_once_with_our_icon(self):
        macos.send("Title", "Body", self.run_without_opening)
        macos.send("Title", "Body", self.run_without_opening)
        programs = [args[0] for args in self.calls]
        self.assertEqual(programs, ["osacompile", "codesign", "open", "open"])
        setup = ["NOTIFY_SETUP=1" in args for args in self.calls if args[0] == "open"]
        self.assertEqual(setup, [True, False])  # explained only once
        app = Path(self.calls[-1][-1])
        info = plistlib.loads((app / "Contents" / "Info.plist").read_bytes())
        self.assertNotIn("CFBundleIconName", info)
        icon = app / "Contents" / "Resources" / f"{info['CFBundleIconFile']}.icns"
        self.assertEqual(icon.read_bytes(), macos._ICON.read_bytes())
        channels._run(["codesign", "--verify", "--strict", str(app)])
        self.assertEqual(len(list(app.parent.iterdir())), 1)  # no build leftovers

    def test_failed_first_try_is_explained_later(self):
        def build(app, run):
            run(["osacompile"])
            app.mkdir(parents=True)

        for broken in ("osacompile", "open"):

            def fail(args, broken=broken):
                if args[0] == broken:
                    raise channels.DeliveryError("failed")

            with mock.patch.object(macos, "_build", build):
                with self.assertRaises(channels.DeliveryError):
                    macos.send("Title", "Body", fail)
        with mock.patch.object(macos, "_build", build):
            macos.send("Title", "Body", self.calls.append)
            self.assertIn("NOTIFY_SETUP=1", self.calls[-1])
            macos.send("Title", "Body", self.calls.append)
            self.assertNotIn("NOTIFY_SETUP=1", self.calls[-1])

    @unittest.skipUnless(sys.platform == "darwin", "builds a macOS app")
    def test_update_replaces_the_old_build_quietly(self):
        old = Path(os.environ["CLAUDE_PLUGIN_DATA"]) / "macos" / "old"
        old.mkdir(parents=True)
        macos.send("Title", "Body", self.run_without_opening)
        self.assertFalse(old.exists())
        self.assertNotIn("NOTIFY_SETUP=1", self.calls[-1])

    def test_falls_back_to_script_editor(self):
        alert = Alert(DONE, "shop", "Done")
        with mock.patch.object(channels.sys, "platform", "darwin"), mock.patch.object(
            channels.macos, "send", side_effect=channels.DeliveryError("no osacompile")
        ), mock.patch.object(channels, "_run") as run:
            channels.send_desktop(alert, Config())
        self.assertEqual(run.call_args[0][0][0], "osascript")


if __name__ == "__main__":
    unittest.main()
