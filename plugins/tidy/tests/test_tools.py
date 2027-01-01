import subprocess
import unittest
from unittest import mock

from _home import HomeTestCase
from storage import tools


class TestTools(HomeTestCase):
    def docker(self, **run):
        with mock.patch("shutil.which", return_value="docker"):
            with mock.patch("subprocess.run", **run) as called:
                lines = tools.docker()
        self.assertEqual(called.call_args[0][0][1:3], ["system", "df"])  # only reads
        return lines

    def test_docker(self):
        done = subprocess.CompletedProcess([], 0, "Images: 9GB, unused 7GB (77%)\n")
        self.assertEqual(self.docker(return_value=done), ["Images: 9GB, unused 7GB (77%)"])

    def test_docker_not_running(self):
        failed = subprocess.CompletedProcess([], 1, "")
        for run in ({"return_value": failed}, {"side_effect": subprocess.TimeoutExpired("", 1)}):
            self.assertIn("did not answer", self.docker(**run)[0])

    def test_docker_not_installed(self):
        with mock.patch("shutil.which", return_value=None):
            self.assertEqual(tools.docker(), [])

    def test_folders_that_exist(self):
        self.assertEqual(tools.folders(), [])
        self.write(".cache/uv/a")
        self.assertEqual([tool[0] for tool in tools.folders()], ["uv cache"])


if __name__ == "__main__":
    unittest.main()
