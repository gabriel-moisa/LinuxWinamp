"""Upgrade an isolated profile without touching media locations or changing defaults."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import launcher
import profiles
import skin
from skin_manager import identity, managed
from state import StateStore, config_path, defaults


class ProfileUpgrade(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = self.home = Path(temp.name)
        self.config = home / "Config Ș"
        self.data = home / "Player Data"
        self.enterContext(
            patch.dict(
                os.environ,
                HOME=temp.name,
                XDG_CONFIG_HOME=str(self.config),
                XDG_DATA_HOME=str(self.data),
            )
        )

    def test_paths_backups_duplicates_and_managed_skin_identity(self):
        old = self.config / "linuxwinamp"
        old.mkdir(parents=True)
        (old / "metadata.sqlite3").write_bytes(b"metadata")
        (self.config / "unda").symlink_to(old.name)
        archive = self.data / "linuxwinamp/skins/Favorite.wsz"
        archive.parent.mkdir(parents=True)
        archive.write_bytes(b"skin")
        (archive.parent / "order.txt").write_text("Classic.wsz")
        self.assertEqual(config_path(), old / "state.json")
        self.assertEqual(skin.directory(), archive.parent)
        original = defaults()
        original.update(
            queue=["/music/one", "/music/two", "/music/one"],
            index=2,
            playlists={"Mix": ["/music/two", "/music/two"]},
            skin=str(archive),
            skin_folder=str(archive.parent),
            skin_scale=135,
            skin_copies={str(archive): [*identity(archive), "Classic.wsz"]},
            association_prompt_seen=True,
        )
        store = StateStore(config_path())
        store.write(original)
        store.write(dict(original, volume=87))
        profiles.migrate()
        profiles.migrate()
        current = self.config / "linxamp"
        self.assertEqual(config_path(), current / "state.json")
        self.assertTrue(old.samefile(current))
        self.assertTrue((self.config / "unda").samefile(current))
        self.assertEqual((current / "metadata.sqlite3").read_bytes(), b"metadata")
        self.assertTrue((current / "state.json.bak").is_file())
        saved = StateStore(config_path()).load()
        for key in ("queue", "index", "playlists", "skin_scale", "association_prompt_seen"):
            self.assertEqual(saved[key], original[key])
        self.assertEqual(saved["volume"], 87)
        target = self.data / "linxamp/skins/Favorite.wsz"
        self.assertTrue(target.samefile(archive))
        self.assertEqual(saved["skin"], str(target))
        self.assertEqual(skin.installed_groups(saved), ([target], []))
        self.assertTrue(managed(saved, target))
        target.write_bytes(b"external replacement")
        self.assertFalse(managed(saved, target))

    def test_existing_new_and_old_folders_are_never_combined(self):
        for name in ("linxamp", "linuxwinamp"):
            directory = self.config / name
            directory.mkdir(parents=True)
            (directory / "state.json").write_text(name)
        (self.config / "unda").symlink_to("linuxwinamp")
        profiles.migrate()
        self.assertEqual(config_path().read_text(), "linxamp")
        self.assertEqual((self.config / "unda/state.json").read_text(), "linuxwinamp")
        self.assertFalse((self.config / "linuxwinamp").is_symlink())

    def test_symlink_to_external_store_and_dangling_new_link(self):
        external = self.home / "external"
        external.mkdir()
        self.config.mkdir()
        (self.config / "linuxwinamp").symlink_to(external)
        self.data.mkdir()
        (self.data / "linxamp").symlink_to("absent")
        (self.data / "linuxwinamp/skins").mkdir(parents=True)
        profiles.migrate()
        self.assertTrue(config_path().parent.samefile(external))
        self.assertEqual((self.config / "linuxwinamp").readlink(), external)
        self.assertEqual((self.data / "linxamp").readlink(), Path("absent"))
        self.assertEqual(skin.directory(), self.data / "linuxwinamp/skins")

    def test_rename_rolls_back_without_link_support(self):
        old = self.config / "unda/state.json"
        old.parent.mkdir(parents=True)
        old.write_text("unchanged")
        with patch.object(Path, "symlink_to", side_effect=OSError):
            profiles.migrate()
        self.assertEqual(config_path(), old)
        self.assertEqual(old.read_text(), "unchanged")
        profiles.migrate()
        self.assertTrue(old.samefile(config_path()))
        self.assertEqual(config_path(), self.config / "linxamp/state.json")

    def test_preview_migrates_separately_and_status_never_writes(self):
        old = self.config / profiles.OLD_PREVIEW / "linuxwinamp/state.json"
        old.parent.mkdir(parents=True)
        old.write_text("preview")
        regular = self.config / "linuxwinamp"
        regular.mkdir()
        script = Path(__file__).with_name("linuxwinamp.py")
        for args in (["--version"], ["--preview", "--status"]):
            result = subprocess.check_output([sys.executable, "-BS", script, *args], text=True)
            self.assertIn("LinxAmp", result)
            self.assertFalse((self.config / profiles.PREVIEW).exists())
        with patch.multiple(
            launcher, PREVIEW=False, APP_TITLE=launcher.APP_TITLE, BUS_NAME=launcher.BUS_NAME
        ):
            launcher.use_preview()
            self.assertEqual(config_path(), old)
            profiles.migrate()
            self.assertEqual(config_path(), self.config / profiles.PREVIEW / "linxamp/state.json")
            self.assertEqual(config_path().read_text(), "preview")
            self.assertTrue(old.samefile(config_path()))
            self.assertFalse(regular.is_symlink())
            self.assertFalse((self.config / "linxamp").exists())
