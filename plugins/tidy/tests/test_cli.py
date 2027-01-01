import contextlib
import io
import os
import sys
import time
import unittest
from unittest import mock

from _home import HomeTestCase
from storage import cli, rules, scan, tools


class TestCli(HomeTestCase):
    def setUp(self):
        super().setUp()
        for patch in (
            mock.patch.object(cli, "_SMALL", 1),
            mock.patch.object(tools, "docker", return_value=[]),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def project(self, name, days):
        """A project that last changed some days ago, with packages installed today."""
        file = self.write(f"{name}/package.json")
        self.write(f"{name}/node_modules/a/index.js", "x" * 5000)
        then = time.time() - days * 86400 - 60
        os.utime(file, (then, then))
        return self.home / name / "node_modules"

    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main([str(a) for a in args])
        return code, out.getvalue()

    def test_scan_lists_idle_projects_and_deletes_nothing(self):
        old, new = self.project("old", 90), self.project("new", 2)
        code, out = self.run_cli("scan")
        self.assertEqual(code, 0)
        self.assertIn(f"{old}\n", out)
        self.assertIn("last changed 90 days ago", out)
        self.assertNotIn(str(new), out)
        self.assertIn("1 in projects changed since then", out)
        self.assertTrue(old.exists() and new.exists())
        self.assertIn(str(new), self.run_cli("scan", "--idle", 0)[1])

    def test_scan_one_folder(self):
        one, two = self.project("a/one", 90), self.project("b/two", 90)
        out = self.run_cli("scan", self.home / "a")[1]
        self.assertIn(str(one), out)
        self.assertNotIn(str(two), out)

    def test_scan_one_group(self):
        old = self.project("old", 90)
        self.write(".cargo/registry/cache/a.crate")
        for only, title in (("caches", "Developer"), ("projects", "Projects"), ("tools", "Only")):
            out = self.run_cli("scan", "--only", only)[1]
            self.assertEqual(out.count("## "), 1)
            self.assertIn(f"## {title}", out)
            self.assertEqual(str(old) in out, only == "projects")

    def test_small_ones_are_counted(self):
        old = self.project("old", 90)
        with mock.patch.object(cli, "_SMALL", 10**9):
            out = self.run_cli("scan")[1]
        self.assertNotIn(str(old), out)
        self.assertIn("1 under 1.0 GB not listed", out)

    def test_clean_deletes_only_what_is_named(self):
        old, new = self.project("old", 90), self.project("new", 2)
        code, out = self.run_cli("clean", old, old)
        self.assertEqual(code, 0)
        self.assertEqual(out.count("- Deleted"), 1)
        self.assertFalse(old.exists())
        self.assertTrue((self.home / "old" / "package.json").exists())
        self.assertTrue(new.exists())

    def test_clean_deletes_nothing_if_one_is_refused(self):
        old = self.project("old", 90)
        letter = self.write("Documents/letter.txt")
        code, out = self.run_cli("clean", old, letter.parent)
        self.assertEqual(code, 1)
        self.assertIn("Nothing was deleted", out)
        self.assertTrue(old.exists() and letter.exists())

    @unittest.skipIf(os.name == "nt", "links need extra rights on Windows")
    def test_clean_does_not_follow_links(self):
        old = self.project("old", 90)
        letter = self.write("Documents/letter.txt")
        (old / "docs").symlink_to(letter.parent)
        self.assertEqual(self.run_cli("clean", old)[0], 0)
        self.assertFalse(old.exists())
        self.assertTrue(letter.exists())

    def test_clean_reports_what_is_left(self):
        old = self.project("old", 90)
        with mock.patch("shutil.rmtree"):
            code, out = self.run_cli("clean", old)
        self.assertEqual(code, 1)
        self.assertIn("Not fully deleted", out)
        self.assertIn("Deleted about 0 B", out)

    @unittest.skipIf(os.name == "nt", "no app caches or Trash there")
    def test_app_cache_only_while_the_app_is_closed(self):
        app = rules.apps()[0].path
        self.write(app.relative_to(self.home) / "a")
        with mock.patch.object(rules, "running", return_value=True):
            self.assertIn("close it first", self.run_cli("scan", "--only", "apps")[1])
            code, out = self.run_cli("clean", app)
        self.assertEqual(code, 1)
        self.assertIn("Close these apps first", out)
        self.assertTrue(app.exists())
        with mock.patch.object(rules, "running", return_value=False):
            self.assertEqual(self.run_cli("clean", app)[0], 0)
        self.assertFalse(app.exists())

    @unittest.skipIf(os.name == "nt", "no app caches or Trash there")
    def test_trash_is_emptied_but_kept(self):
        trash = rules.trash().path
        letter = self.write("Documents/letter.txt")
        files = trash if sys.platform == "darwin" else trash / "files"
        self.write(files.relative_to(self.home) / "folder" / "secret-name.txt")
        self.write(files.relative_to(self.home) / "b.txt")
        (files / "link").symlink_to(letter.parent)
        out = self.run_cli("scan", "--only", "trash")[1]
        self.assertIn("3 items", out)
        self.assertNotIn("secret-name", out)
        self.assertEqual(self.run_cli("clean", files / "folder")[0], 1)  # all or nothing
        self.assertEqual(self.run_cli("clean", trash)[0], 0)
        self.assertEqual(os.listdir(str(trash)), [])
        self.assertIn("Empty", self.run_cli("scan", "--only", "trash")[1])
        self.assertTrue(letter.exists())
        self.write(files.relative_to(self.home) / "c.txt")
        with mock.patch("os.listdir", side_effect=PermissionError):
            self.assertIn("No permission", self.run_cli("scan", "--only", "trash")[1])
        with mock.patch("os.scandir", side_effect=PermissionError):
            self.assertEqual(self.run_cli("clean", trash)[0], 1)

    def test_keep(self):
        old, new = self.project("old", 90), self.project("new", 2)
        self.assertEqual(self.run_cli("keep", old.parent)[0], 0)
        self.assertEqual(self.run_cli("clean", old, new)[0], 1)
        self.assertTrue(old.exists() and new.exists())
        out = self.run_cli("scan", "--only", "projects")[1]
        self.assertIn(f"- {old.parent}\n", out)
        self.assertNotIn(str(old), out)
        self.assertIn(str(old.parent), self.run_cli("keep")[1])
        self.assertEqual(self.run_cli("keep", "--remove", old.parent)[0], 0)
        self.assertEqual(self.run_cli("keep", old / "a")[0], 0)  # something inside
        self.assertEqual(self.run_cli("clean", old)[0], 1)
        self.assertEqual(self.run_cli("keep", "--remove", old / "a")[0], 0)
        self.assertEqual(self.run_cli("clean", old)[0], 0)

    def test_keep_refuses_a_wrong_path(self):
        old = self.project("old", 90)
        for path in (self.home / "missing", self.home / "OLD"):
            self.assertEqual(self.run_cli("keep", old, path)[0], 1)
        self.assertEqual(self.run_cli("keep", "--remove", old)[0], 1)
        self.assertIn("Nothing is on the list", self.run_cli("keep")[1])

    def test_unreadable_keep_list_stops_everything(self):
        old = self.project("old", 90)
        (self.home / ".config" / "tidy" / "keep.txt").mkdir(parents=True)
        for args in (["clean", old], ["scan"], ["keep", old]):
            with contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(self.run_cli(*args)[0], 1)
            self.assertIn("Stopped", err.getvalue())
        self.assertTrue(old.exists())

    def test_history(self):
        self.assertIn("Nothing was deleted yet", self.run_cli("history")[1])
        old = self.project("old", 90)
        self.run_cli("clean", old)
        self.assertIn(f"| deleted | {old}", self.run_cli("history")[1])

    def test_wrong_arguments(self):
        for args in ([], ["clean"], ["scan", "missing-folder"], ["scan", "--idle", "-1"]):
            with self.subTest(args), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    self.run_cli(*args)


class TestSize(HomeTestCase):
    def test_files_linked_from_elsewhere_free_nothing(self):
        inside = self.write("a/one", "x" * 100_000)
        full = scan.size(self.home / "a")
        self.assertGreaterEqual(full, 100_000)
        os.link(str(inside), str(self.home / "a" / "two"))
        self.assertEqual(scan.size(self.home / "a"), full)
        os.link(str(inside), str(self.home / "outside"))
        self.assertEqual(scan.size(self.home / "a"), 0)


if __name__ == "__main__":
    unittest.main()
