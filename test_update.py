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

    def test_rollback_keeps_updated_branch(self):
        self.commit()
        self.update()
        installed = self.head()
        self.update("--rollback")
        self.assertEqual(self.head(), self.start)
        self.assertEqual(self.git("rev-parse", "main", folder=self.clone), installed)

    def release_repo(self):
        # Map the public URL to the private fixture. No network in these tests.
        self.env["GIT_ALLOW_PROTOCOL"] = "file"
        official = "https://github.com/gabriel-moisa/LinxAmp.git"
        self.git("remote", "set-url", "origin", official, folder=self.clone)
        self.git("config", f"url.{self.repo.as_uri()}.insteadOf", official, folder=self.clone)
        (self.repo / "packaging/control").write_text("Version: 1.1.0\n")
        self.commit()
        self.git("tag", "-a", "v1.1.0", "-m", "stable")
        return self.git("rev-parse", "HEAD")

    def test_release_stops_at_approved_tag_even_if_main_advanced(self):
        approved = self.release_repo()
        (self.repo / "packaging/control").write_text("Version: 1.2.0\n")
        self.commit()
        self.update("--release", "1.1.0")
        self.assertEqual(self.head(), approved)

    def test_release_rejects_fork_mismatched_tag_dirty_tree_and_other_branch(self):
        self.assertIn("official", self.update("--release", "1.1.0", success=False))
        self.release_repo()
        self.git("tag", "v1.2.0")
        self.assertIn("disagree", self.update("--release", "1.2.0", success=False))
        self.assertIn("Invalid", self.update("--release", "1.1.0-rc", success=False))
        self.git("checkout", "-b", "local", "--track", "origin/main", folder=self.clone)
        self.assertIn("require main", self.update("--release", "1.1.0", success=False))
        self.git("checkout", "main", folder=self.clone)
        (self.clone / "packaging/control").write_text("Version: local\n")
        self.assertIn("Local edits", self.update("--release", "1.1.0", success=False))
        self.assertEqual(self.head(), self.start)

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

    def setup_package(self, *, mismatch=False, arch_release=None):
        package = (
            f"linxamp-{arch_release}-any.pkg.tar.zst" if arch_release else "linxamp_1.1_all.deb"
        )
        script = self.repo / "packaging" / ("arch/build.sh" if arch_release else "build-deb.sh")
        script.parent.mkdir(exist_ok=True)
        script.write_text(
            "#!/bin/sh\nset -eu\nmkdir -p .build/release\ncd .build/release\n"
            f"echo package > {package}\n"
            "echo another > unrelated.deb\n"
            f"sha256sum {'unrelated.deb' if mismatch else package} > {package}.sha256\n"
        )
        script.chmod(0o755)
        self.commit()
        return self.clone / ".build/release" / package

    def test_build_deb_updates_and_rebuilds_an_up_to_date_clone(self):
        package = self.setup_package()
        for _ in range(2):
            output = self.update("--deb")
            self.assertIn(f"sudo apt install '{package}'", output)
            self.assertEqual(self.head(), self.git("rev-parse", "HEAD"))
            self.assertEqual(package.read_text(), "package\n")
            subprocess.run(
                ["sha256sum", "--check", "--status", package.name + ".sha256"],
                cwd=package.parent,
                check=True,
            )
            package.unlink()

    def test_unwritable_release_target_does_not_replace_sources_or_package(self):
        package = self.setup_package()
        package.parent.mkdir(parents=True)
        package.write_text("previous")
        package.with_suffix(".deb.sha256").mkdir()
        self.update("--deb", success=False)
        self.assertEqual(self.head(), self.start)
        self.assertEqual(package.read_text(), "previous")

    def test_arch_update_verifies_package_without_installing_it(self):
        package = self.setup_package(arch_release="1.1-2")
        for _ in range(2):
            output = self.update("--arch")
            self.assertIn(f"sudo pacman -U '{package}'", output)
            self.assertEqual(self.head(), self.git("rev-parse", "HEAD"))
            self.assertEqual(package.read_text(), "package\n")
            subprocess.run(
                ["sha256sum", "--check", "--status", package.name + ".sha256"],
                cwd=package.parent,
                check=True,
            )
            package.unlink()

    def test_arch_update_rejects_stale_version_and_bad_checksum(self):
        for release in ("1.0-1", "1.1-1"):
            package = self.setup_package(arch_release=release, mismatch=release == "1.1-1")
            self.update("--arch", success=False)
            self.assertEqual(self.head(), self.start)
            self.assertFalse(package.exists())

    def test_deb_digest_must_describe_the_package_being_installed(self):
        package = self.setup_package(mismatch=True)
        self.update("--deb", success=False)
        self.assertEqual(self.head(), self.start)
        self.assertFalse(package.exists())

    def test_empty_version_does_not_trace_back_or_change_checkout(self):
        (self.repo / "packaging/control").write_text("Version: \nSection: sound\n")
        self.commit()
        result = self.update(success=False)
        self.assertNotIn("Traceback", result)
        self.assertIn("version", result)
        self.assertEqual(self.head(), self.start)

    def test_local_edit_during_preparation_is_preserved(self):
        control = self.clone / "packaging/control"
        self.script.write_text(f'#!/bin/sh\necho edited > "{control}"\n')
        self.commit()
        self.assertIn("Local edits", self.update(success=False))
        self.assertEqual(self.head(), self.start)
        self.assertEqual(control.read_text(), "edited\n")

    def test_offline_or_missing_upstream_leaves_checkout_usable(self):
        self.commit()
        self.git("remote", "set-url", "origin", str(self.repo / "gone"), folder=self.clone)
        self.update(success=False)
        self.assertEqual(self.head(), self.start)
        self.git("branch", "--unset-upstream", folder=self.clone)
        self.assertIn("No upstream", self.update("--check", success=False))
        self.assertEqual(self.head(), self.start)

    def test_legacy_updater_gets_its_filename_and_checksum_only_in_its_archive(self):
        helper = Path(__file__).parent / "packaging/legacy-update.sh"
        for name in ("linxamp_0.6.0_all.deb", "linxamp-0.6.0-1-any.pkg.tar.zst"):
            for prefix, archived in (
                ("linuxwinamp-update-", False),
                ("linuxwinamp-update-", True),
                ("linxamp-update-", True),
            ):
                with tempfile.TemporaryDirectory(prefix=prefix) as tmp:
                    checkout = Path(tmp)
                    if archived:
                        (checkout / "source.tar").touch()
                    folder = checkout / "package dir"
                    folder.mkdir()
                    package = folder / name
                    package.write_text("verified artifact")
                    subprocess.run(["sh", helper, checkout, folder, name], check=True)
                    old = package.with_name(name.replace("linxamp", "linuxwinamp"))
                    legacy = archived and prefix == "linuxwinamp-update-"
                    self.assertEqual(old.is_file(), legacy)
                    if legacy:
                        self.assertEqual(old.read_bytes(), package.read_bytes())
                        subprocess.run(
                            ["sha256sum", "--check", "--status", old.name + ".sha256"],
                            cwd=folder,
                            check=True,
                        )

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
