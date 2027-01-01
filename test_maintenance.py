import os
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import maintenance


class TestProfile(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(
            patch.dict(
                os.environ,
                XDG_CONFIG_HOME=str(self.root / "cfg"),
                XDG_DATA_HOME=str(self.root / "data"),
            )
        )
        config, data = maintenance.roots().values()
        config.mkdir(parents=True)
        data.mkdir(parents=True)
        self.state = config / "state.json"
        self.state.write_text('{"volume": 41}')
        self.file = data / "Șablon"
        self.file.write_bytes(b"abc")
        self.target = self.root / "backup.zip"

    def test_roundtrip(self):
        maintenance.backup(self.target)
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o600)
        self.file.unlink()
        self.state.write_text('{"volume": 17}')
        old = maintenance.restore(self.target)
        self.assertEqual(self.file.read_bytes(), b"abc")
        self.assertIn("41", self.state.read_text())
        self.assertIn("17", (old[0] / "state.json").read_text())

    def test_traversal_is_rejected_before_switch(self):
        maintenance.backup(self.target)
        with zipfile.ZipFile(self.target, "a") as archive:
            archive.writestr("XDG_CONFIG_HOME/../../escape", "bad")
        with self.assertRaises(ValueError):
            maintenance.restore(self.target)
        self.assertTrue(self.state.exists())
        self.assertFalse((self.root / "cfg/escape").exists())
