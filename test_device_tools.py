import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from device_tools import burn, run, sync
from test_album_playback import write_track


class DeviceTools(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.a = self.home / "a"
        self.b = self.home / "b"
        self.a.mkdir()
        self.b.mkdir()

    def test_merge_previews_and_never_replaces(self):
        (self.a / "a.mp3").write_bytes(b"a")
        (self.b / "b.mp3").write_bytes(b"b")
        for folder in (self.a, self.b):
            (folder / "conflict.mp3").write_text(folder.name)
        sync(self.a, self.b, False)
        self.assertFalse((self.a / "b.mp3").exists())
        sync(self.a, self.b, True)
        self.assertEqual((self.a / "b.mp3").read_bytes(), b"b")
        self.assertEqual((self.b / "a.mp3").read_bytes(), b"a")
        self.assertEqual((self.b / "conflict.mp3").read_text(), "b")

    def test_transfer_converts_and_cd_preview_has_no_burn(self):
        src = self.a / "test.wav"
        write_track(src, 0, 40000, 8000)
        run(["transfer", str(src), "--output", str(self.b), "--apply"])
        self.assertEqual((self.b / "test.flac").read_bytes()[:4], b"fLaC")
        with patch("device_tools.subprocess.run", wraps=__import__("subprocess").run) as execute:
            burn("/dev/sr0", [src], False)
            self.assertEqual([x.args[0][0] for x in execute.call_args_list], ["ffmpeg"])
