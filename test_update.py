"""Exercise the checkout updater using isolated local Git repositories."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import install_deps


class TestUpdate(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name)
        self.env = {"HOME": temp.name, "PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1"}
        self.repo = home / "upstream"
        self.repo.mkdir()
        self.clone = home / "Muzică locală"
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@localhost")
        shutil.copy2(Path(__file__).with_name("update.py"), self.repo)
        (self.repo / "packaging").mkdir()
        (self.repo / "packaging/control").write_text("Version: 1.0\n")
        (self.repo / ".gitignore").write_text("*.m3u8\n")
        self.script = self.repo / "install.sh"
        self.script.write_text('#!/bin/sh\ntest "$1" = --check-core\n')
        self.script.chmod(0o755)
        self.commit()
        self.git("clone", ".", str(self.clone))
        self.start = self.head()
        self.playlist = self.clone / "RADIO.m3u8"
        self.playlist.write_text("personal")
        (self.repo / "packaging/control").write_text("Version: 1.1\n")

    def git(self, *args, folder=None):
        return subprocess.check_output(
            ["git", *args], cwd=folder or self.repo, env=self.env, text=True, stderr=subprocess.PIPE
        ).strip()

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-m", "test update")

    def head(self):
        return self.git("rev-parse", "HEAD", folder=self.clone)

    def update(self, *args, success=True):
        result = subprocess.run(
            [self.clone / "update.py", *args],
            env=self.env,
            cwd=self.clone.parent,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        self.assertEqual(self.playlist.read_text(), "personal")
        return result.stdout + result.stderr

    def test_check_new_update_and_noop(self):
        self.commit()
        self.assertIn("1.1", self.update("--check"))
        self.assertEqual(self.head(), self.start)
        self.update()
        self.assertEqual(self.head(), self.git("rev-parse", "HEAD"))
        self.assertIn("Already up to date", self.update())

    def test_modified_files_and_local_commits(self):
        self.commit()
        control = self.clone / "packaging/control"
        control.write_text("Version: local\n")
        self.assertIn("Local edits", self.update(success=False))
        self.git("add", ".", folder=self.clone)
        self.assertIn("Local edits", self.update(success=False))
        self.git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@localhost",
            "commit",
            "-m",
            "local",
            folder=self.clone,
        )
        local = self.head()
        self.assertIn("divergent", self.update(success=False))
        self.assertEqual(self.head(), local)
        self.assertEqual(control.read_text(), "Version: local\n")

    def test_ignored_playlist_collision(self):
        (self.repo / self.playlist.name).write_text("upstream")
        self.git("add", "-f", self.playlist.name)
        self.commit()
        self.update(success=False)
        self.assertEqual(self.head(), self.start)

    def test_failed_runtime_probe_or_package_build(self):
        self.script.write_text("#!/bin/sh\nexit 1\n")
        shutil.copy2(self.script, self.repo / "packaging/build-deb.sh")
        self.commit()
        self.update("--check")
        self.update(success=False)
        self.update("--deb", success=False)
        self.assertEqual(self.head(), self.start)

    def test_core_probe_never_installs_dependencies(self):
        for missing, expected in (({"indicator"}, 0), ({"qt"}, 1)):
            with (
                patch("sys.argv", ["install_deps.py", "--check-core"]),
                patch("install_deps.inspect", return_value=missing),
                patch("install_deps.manager", return_value="apt-get"),
                patch("install_deps.subprocess.run") as run,
            ):
                self.assertEqual(install_deps.main(), expected)
                run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
