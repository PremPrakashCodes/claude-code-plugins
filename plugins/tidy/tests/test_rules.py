import os
import subprocess
import unittest
from unittest import mock

from _home import HomeTestCase
from storage import rules, scan


class TestRules(HomeTestCase):
    def allowed(self, name):
        return rules.identify(self.home / name) is not None

    def test_build_folder_beside_its_project_file(self):
        self.write("shop/package.json")
        self.write("shop/node_modules/a/index.js")
        item = rules.identify(self.home / "shop" / "node_modules")
        self.assertEqual(item.project, self.home / "shop")
        self.assertTrue(item.restore)

    def test_same_name_without_project_file(self):
        for name in ("target", "build", "node_modules", "venv"):
            self.write(f"plans/{name}/notes.txt")
            self.assertFalse(self.allowed(f"plans/{name}"), name)

    def test_never_anything_else(self):
        self.write("shop/package.json")
        self.write("shop/src/a.js")
        self.write("shop/dist/a.js")
        self.write("Documents/letter.txt")
        for name in ("", "shop", "shop/src", "shop/dist", "shop/package.json", "Documents", "no"):
            self.assertFalse(self.allowed(name), name)

    def test_virtual_environment_needs_its_marker(self):
        self.write("api/requirements.txt")
        self.write("api/venv/notes.txt")
        self.assertFalse(self.allowed("api/venv"))
        self.write("api/venv/pyvenv.cfg")
        self.assertTrue(self.allowed("api/venv"))

    def test_installed_programs(self):
        for folder in (".editor/extensions/a", "Library/a", "A.app/b", "x/node_modules/a"):
            self.write(f"{folder}/package.json")
            self.write(f"{folder}/node_modules/b/index.js")
            self.assertFalse(self.allowed(f"{folder}/node_modules"), folder)
        self.write("tools/pyvenv.cfg")
        self.write("tools/lib/package.json")
        self.write("tools/lib/node_modules/b/index.js")
        self.assertFalse(self.allowed("tools/lib/node_modules"))

    def gradle(self, ignored=True):
        """A project in git with a build folder."""
        self.write("app/build.gradle")
        self.write("app/.gitignore", "build/\n" if ignored else "")
        self.write("app/build/out.jar")
        self.git("app", "init", "-q")

    def test_git_must_ignore_all_of_it(self):
        self.gradle()
        self.assertTrue(self.allowed("app/build"))
        with mock.patch("subprocess.run", side_effect=OSError):
            self.assertFalse(self.allowed("app/build"))
        self.git("app", "add", "-f", "build/out.jar")
        self.assertFalse(self.allowed("app/build"))

    def test_new_files_that_git_does_not_ignore(self):
        self.gradle(ignored=False)
        self.assertFalse(self.allowed("app/build"))

    def test_tracked_under_another_case(self):
        self.gradle()
        self.write("app/other.txt")
        self.git("app", "add", "-f", "build/out.jar")
        listed = subprocess.run(
            ["git", "-C", str(self.home / "app"), "ls-files", "-s", "build"],
            stdout=subprocess.PIPE,
            encoding="utf-8",
            check=True,
        ).stdout.split()
        self.git("app", "rm", "-q", "--cached", "build/out.jar")
        self.git(
            "app", "update-index", "--add", "--cacheinfo", "100644", listed[1], "Build/out.jar"
        )
        self.assertFalse(self.allowed("app/build"))

    def test_git_variables_do_not_mislead(self):
        self.gradle()
        self.git("app", "add", "-f", "build/out.jar")
        self.write("other/a")
        self.git("other", "init", "-q")
        with mock.patch.dict("os.environ", {"GIT_DIR": str(self.home / "other" / ".git")}):
            self.assertFalse(self.allowed("app/build"))

    def test_common_names_need_git(self):
        self.write("app/build.gradle")
        self.write("app/build/deploy.sh")
        self.assertFalse(self.allowed("app/build"))
        self.write("lib/Cargo.toml")
        self.write("lib/target/a")
        self.assertFalse(self.allowed("lib/target"))
        self.write("lib/target/CACHEDIR.TAG")
        self.assertTrue(self.allowed("lib/target"))
        self.write("shop/package.json")
        self.write("shop/node_modules/a")
        self.assertTrue(self.allowed("shop/node_modules"))
        (self.home / "shop" / ".hg").mkdir()
        self.assertFalse(self.allowed("shop/node_modules"))

    def test_repository_inside(self):
        self.write("api/requirements.txt")
        self.write("api/.venv/pyvenv.cfg")
        self.write("api/.venv/src/dep/a.py")
        self.assertTrue(self.allowed("api/.venv"))
        self.git("api/.venv/src/dep", "init", "-q")
        self.assertFalse(self.allowed("api/.venv"))
        self.assertEqual(list(scan.artifacts(self.home)), [])
        # A worktree has a file called .git instead. Swift's own downloads are fine.
        self.write("ios/Package.swift")
        self.write("ios/.build/checkouts/dep/.git/HEAD")
        self.assertTrue(self.allowed("ios/.build"))
        self.write("ios/.build/mine/.git")
        self.assertFalse(self.allowed("ios/.build"))

    def test_database_inside(self):
        self.gradle()
        self.write("app/build/h2db/db.mv.db")
        self.assertFalse(self.allowed("app/build"))

    def test_home_folder_is_no_project(self):
        self.write("settings.gradle")
        self.write(".gradle/gradle.properties", "password")
        self.assertFalse(self.allowed(".gradle"))

    def test_repository_of_the_home_folder(self):
        self.write("shop/package.json")
        self.write("shop/node_modules/a")
        self.write(".gitignore", "node_modules/\n")
        self.git("", "init", "-q")
        item = rules.identify(self.home / "shop" / "node_modules")
        self.assertEqual(item.project, self.home / "shop")

    def test_spelling(self):
        self.write("Library/a/package.json")
        self.write("Library/a/node_modules/b")
        self.write("shop/package.json")
        self.write("shop/node_modules/b")
        self.assertFalse(self.allowed("library/a/node_modules"))
        self.assertFalse(self.allowed("SHOP/node_modules"))

    @unittest.skipIf(os.name == "nt", "links need extra rights on Windows")
    def test_links(self):
        self.write("shop/package.json")
        self.write("shared/index.js")
        (self.home / "shop" / "node_modules").symlink_to(self.home / "shared")
        self.assertFalse(self.allowed("shop/node_modules"))
        # A link on the way there doesn't hide where the folder really is.
        self.write(".editor/a/package.json")
        self.write(".editor/a/node_modules/index.js")
        (self.home / "plain").symlink_to(self.home / ".editor" / "a")
        self.assertFalse(self.allowed("plain/node_modules"))

    def test_running(self):
        item = rules.Item(self.home, "App", "", processes=("app",))
        for code, expected in ((0, True), (1, False), (3, True)):
            with mock.patch("subprocess.run", return_value=mock.Mock(returncode=code)):
                self.assertEqual(rules.running(item), expected)
        with mock.patch("subprocess.run", side_effect=OSError):
            self.assertTrue(rules.running(item))

    def test_other_app_caches(self):
        root = rules.apps()[0].path.parent if rules.apps() else self.home / "Caches"
        self.write((root / "JetBrains" / "history").relative_to(self.home))
        self.assertIsNone(rules.identify(root / "JetBrains"))
        self.assertIsNone(rules.identify(root))

    def test_caches(self):
        cargo = ".cargo/registry"
        self.write(f"{cargo}/cache/a.crate")
        self.write(f"{cargo}/index/a")
        self.assertTrue(self.allowed(f"{cargo}/cache"))
        self.assertFalse(self.allowed(f"{cargo}/src"))  # does not exist
        for name in (cargo, f"{cargo}/index", f"{cargo}/cache/a.crate"):
            self.assertFalse(self.allowed(name), name)


if __name__ == "__main__":
    unittest.main()
