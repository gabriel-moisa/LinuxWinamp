import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from music_tools import Lyrics, features, fingerprint, organize, run, scrobble
from test_album_playback import write_track


class TestMusicTools(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_lyrics_and_dual_timestamp(self):
        path = self.root / "sample.lrc"
        path.write_text("[offset:100]\n[00:02.30][00:05.300]Test\n[00:03.00]Next")
        track = Lyrics(path)
        self.assertEqual([track.at(i) for i in [1, 2.3, 4, 5.3]], ["", "Test", "Next", "Test"])

    def test_offline_analysis_and_organization(self):
        src = self.root / "file 1.wav"
        write_track(src, 0, 48000 * 12, 48000)
        copy = self.root / "file 2.wav"
        shutil.copy(src, copy)
        self.assertTrue(fingerprint(src))
        self.assertEqual(fingerprint(src), fingerprint(copy))
        self.assertIsNotNone(features(src)[1])
        new = organize(src, {"artist": "../abc", "album": ".."}, self.root / "out")
        self.assertTrue(Path(new).resolve().is_relative_to(self.root / "out"))
        out = self.root / "queue.m3u8"
        run(["dj", str(src), str(copy), "--output", str(out), "--limit", "1"])
        self.assertEqual(len(out.read_text().splitlines()), 2)

    def test_opt_in_payloads_without_paths(self):
        info = {"artist": "Test", "title": "File", "path": "/private"}
        with (
            patch.dict(
                os.environ,
                LISTENBRAINZ_TOKEN="a",
                LASTFM_API_KEY="b",
                LASTFM_SECRET="c",
                LASTFM_SESSION="d",
            ),
            patch("music_tools.request") as request,
        ):
            for service in ("listenbrainz", "lastfm"):
                scrobble(service, info, 123)
                self.assertNotIn(b"/private", request.call_args.args[1])
