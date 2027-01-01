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
from duet import cli, runner

ID = "01a2d062-580c"

# Stands in for the Codex CLI: records how it was called, then does what the test planned.
FAKE = """#!{python}
import json, os, subprocess, sys
from pathlib import Path
plan = json.loads(Path({plan!r}).read_text())
seen = {{"args": sys.argv[1:], "prompt": sys.stdin.buffer.read().decode("utf-8")}}
Path({seen!r}).write_text(json.dumps(seen))
for name, text in plan["files"].items():
    Path(name).parent.mkdir(parents=True, exist_ok=True)
    Path(name).write_text(text)
for name in plan["delete"]:
    os.remove(name)
if plan["run"]:
    subprocess.run(plan["run"], check=True, stdout=subprocess.DEVNULL)
for event in plan["events"]:
    print(event if isinstance(event, str) else json.dumps(event))
print(plan["stderr"], file=sys.stderr)
sys.exit(plan["exit"])
"""

START = {"type": "thread.started", "thread_id": ID}
DONE = {"type": "turn.completed"}


def says(text):
    return {"type": "item.completed", "item": {"type": "agent_message", "text": text}}


class TestCli(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.codex = self.tmp / "codex"
        self.seen = self.tmp / "seen.json"
        plan = self.tmp / "plan.json"
        self.codex.write_text(
            FAKE.format(python=sys.executable, plan=str(plan), seen=str(self.seen))
        )
        self.codex.chmod(0o755)
        for patch in (
            mock.patch.dict(os.environ, {"CODEX_HOME": str(self.tmp / "home")}),
            mock.patch("shutil.which", lambda _: str(self.codex)),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.repo)
        self.plan()

    def plan(self, *events, files=None, delete=(), run=(), stderr="", code=0):
        plan = {
            "events": events or (START, says("All good"), DONE),
            "files": files or {},
            "delete": list(delete),
            "run": list(run),
            "stderr": stderr,
            "exit": code,
        }
        (self.tmp / "plan.json").write_text(json.dumps(plan))

    def git(self, *args):
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run(["git", *identity, *args], check=True, stdout=subprocess.DEVNULL)

    def commit(self, **files):
        self.git("init", "-q")
        for name, text in files.items():
            Path(name).write_text(text)
        self.git("add", ".")
        self.git("commit", "-q", "--allow-empty", "-m", "start")

    def run_cli(self, *args, prompt="Do it"):
        out, err = io.StringIO(), io.StringIO()
        stdin = io.TextIOWrapper(io.BytesIO(prompt.encode("utf-8")), encoding="utf-8")
        with mock.patch("sys.stdin", stdin), contextlib.redirect_stdout(out):
            with contextlib.redirect_stderr(err):
                try:
                    code = cli.main(list(args))
                except SystemExit as e:
                    code = e.code
        return code, out.getvalue(), err.getvalue()

    def call(self):
        return json.loads(self.seen.read_text())

    def test_ask(self):
        self.plan(START, says("Looking"), "{broken", "[]", says("It is the cache"), DONE)
        code, out, err = self.run_cli("ask", prompt="Why? é\n")
        self.assertEqual((code, out, err), (0, f"Session: {ID}\n\nIt is the cache\n", ""))
        self.assertTrue(self.call()["prompt"].endswith("Claude's message:\n\nWhy? é\n"))
        self.assertIn("Need from Claude", self.call()["prompt"])
        self.assertIn("read-only", self.call()["args"])
        self.assertIn("--ignore-rules", self.call()["args"])

    def test_follow_up_is_sent_as_it_is(self):
        self.run_cli("ask", "--resume", ID, prompt="And now?")
        self.assertEqual(self.call()["prompt"], "And now?")
        args = self.call()["args"]
        self.assertEqual(args[-2:], ["resume", ID])
        self.assertEqual(args[args.index("--cd") + 1], str(self.repo))  # not where it started

    def test_work_lists_only_what_changed(self):
        self.commit(a="1", b="1", c="1", d="1")
        Path("a").write_text("user edit")
        Path("b").write_text("user edit")
        Path("mine").write_text("user file")
        self.plan(files={"b": "codex edit!", "c": "22", "new dir/é": "x"}, delete=["d"])
        code, out, _ = self.run_cli("work")
        self.assertEqual(code, 0)
        listed = out.split(f"Changed in {self.repo}:\n")[1].splitlines()
        self.assertEqual(
            listed, ["- b (modified)", "- c (modified)", "- d (deleted)", "- new dir/é (new)"]
        )
        self.assertIn("workspace-write", self.call()["args"])

    def test_work_notices_lost_edits(self):
        self.commit(a="1")
        Path("a").write_text("user edit")
        Path("mine").write_text("user file")
        self.plan(files={"a": "1"}, delete=["mine"])
        out = self.run_cli("work")[1]
        self.assertIn("- a (back to the last commit)\n- mine (removed)\n", out)

    def test_work_without_changes(self):
        self.commit()
        self.assertIn("No files changed.", self.run_cli("work")[1])

    def test_work_reports_commits(self):
        self.commit(a="1")
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        self.plan(files={"a": "2"}, run=["git", *identity, "commit", "-qam", "sneaky"])
        out = self.run_cli("work")[1]
        self.assertIn("The current commit changed from", out)
        self.assertNotIn("No files changed", out)

    def test_work_needs_a_repository(self):
        code, _, err = self.run_cli("work")
        self.assertEqual(code, 2)
        self.assertIn("needs a git repository", err)
        self.assertFalse(self.seen.exists())

    def test_lists_only_new_images(self):
        folder = self.tmp / "home" / "generated_images" / ID
        folder.mkdir(parents=True)
        (folder / "old.png").write_text("x")
        self.plan(files={str(folder / "new.png"): "x"})
        out = self.run_cli("ask", "--resume", ID)[1]
        self.assertIn(f"Generated images:\n- {folder / 'new.png'}\n", out)
        self.assertNotIn("old.png", out)

    def test_saves_images_without_replacing_files(self):
        folder = self.tmp / "home" / "generated_images" / ID
        Path("art").mkdir()
        Path("art/codex-1.png").write_text("mine")
        self.plan(files={str(folder / "a.png"): "a", str(folder / "b.webp"): "b"})
        out = self.run_cli("ask", "--save-images", "art")[1]
        paths = [os.path.join("art", n) for n in ("codex-2.png", "codex-1.webp")]
        self.assertIn(f"Generated images:\n- {paths[0]}\n- {paths[1]}\n", out)
        self.assertEqual(Path("art/codex-1.png").read_text(), "mine")
        self.assertEqual(Path(paths[1]).read_text(), "b")

    def test_only_images_are_listed(self):
        folder = self.tmp / "home" / "generated_images" / ID
        folder.mkdir(parents=True)
        (folder / "link.png").symlink_to(self.codex)
        self.plan(files={str(folder / "notes.txt"): "x"})
        self.assertNotIn("Generated images", self.run_cli("ask", "--save-images", "art")[1])

    def test_image_that_cannot_be_copied(self):
        folder = self.tmp / "home" / "generated_images" / ID
        self.plan(files={str(folder / "a.png"): "a"})
        with mock.patch("shutil.copyfileobj", side_effect=OSError("disk full")):
            _, out, err = self.run_cli("ask", "--save-images", "art")
        self.assertIn(f"- {folder / 'a.png'}\n", out)
        self.assertIn("disk full", err)
        self.assertEqual(os.listdir("art"), [])

    def test_saving_images_creates_no_folder_outside(self):
        folder = self.tmp / "home" / "generated_images" / ID
        self.plan(files={str(folder / "a.png"): "a"})
        self.run_cli("ask", "--save-images", "../new/../repo/art")
        self.assertFalse((self.tmp / "new").exists())
        self.assertTrue(Path("art/codex-1.png").exists())

    def test_folder_replaced_during_the_run(self):
        folder = self.tmp / "home" / "generated_images" / ID
        (self.tmp / "outside").mkdir()
        link = ["ln", "-s", str(self.tmp / "outside"), "art"]
        self.plan(files={str(folder / "a.png"): "a"}, run=link)
        self.assertIn("no longer inside", self.run_cli("ask", "--save-images", "art")[2])
        self.assertEqual(os.listdir(self.tmp / "outside"), [])

    def test_saves_images_only_inside_the_current_folder(self):
        Path("link").symlink_to(self.tmp)
        for folder in ("..", str(self.tmp), "link", "../repo-2"):
            self.assertIn("inside the current", self.run_cli("ask", "--save-images", folder)[2])
        self.assertFalse(self.seen.exists())

    def test_failure_shows_the_reason_and_the_changes(self):
        self.commit(a="1")
        failed = {"type": "turn.failed", "error": {"message": "Usage limit reached"}}
        self.plan(START, failed, files={"a": "half"}, stderr="noise", code=1)
        code, out, err = self.run_cli("work")
        self.assertEqual(code, 1)
        self.assertIn("- a (modified)", out)
        self.assertEqual(err, "\nCodex failed: Usage limit reached\n")

    def test_failure_before_the_start(self):
        self.plan("", stderr="Error: Not logged in.", code=1)
        code, out, err = self.run_cli("ask")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("Not logged in", err)

    def test_unfinished_turn_is_a_failure(self):
        self.plan(START, says("Starting"))
        code, _, err = self.run_cli("ask")
        self.assertEqual(code, 1)
        self.assertIn("Codex failed", err)

    def test_solved_problems_are_not_failures(self):
        self.plan(START, {"type": "error", "message": "Reconnecting"}, says("ok"), DONE)
        self.assertEqual(self.run_cli("ask")[::2], (0, ""))

    def test_codex_missing(self):
        with mock.patch("shutil.which", lambda _: None):
            code, _, err = self.run_cli("ask")
        self.assertEqual(code, 127)
        self.assertIn("not installed", err)

    def test_bad_input(self):
        self.assertIn("on stdin", self.run_cli("ask", prompt=" \n")[2])
        self.assertIn("no image at", self.run_cli("ask", "--image", "nope.png")[2])
        self.assertIn("--resume", self.run_cli("ask", "--resume=--last")[2])
        self.assertFalse(self.seen.exists())


class TestCommand(unittest.TestCase):
    def test_an_option_separates_images_from_resume(self):
        args = runner.command("codex", False, "/repo", ["/a.png", "/b.png"], resume=ID, model="m")
        images = [i for i, a in enumerate(args) if a.startswith("--image=")]
        self.assertEqual(len(images), 2)
        self.assertEqual(args[images[-1] + 1], "--sandbox")
        self.assertEqual(args[-4:], ["--model", "m", "resume", ID])


if __name__ == "__main__":
    unittest.main()
