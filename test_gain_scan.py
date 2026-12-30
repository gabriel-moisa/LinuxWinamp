"""ReplayGain integration with synthetic tones and isolated, disposable files."""

import math
import shutil
import struct
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

import gain_scan
from media import metadata, mutagen
from replaygain import comment_gains


def tone(path, level=4096, *, tail=False):
    """Mono 1 kHz at 48 kHz, with an optional final partial block."""
    cycle = struct.pack("<48h", *(round(level * math.sin(i * math.pi / 24)) for i in range(48)))
    with wave.open(str(path), "wb") as stream:
        stream.setparams((1, 2, 48000, 0, "NONE", ""))
        stream.writeframes(cycle * 1000)
        if tail:
            stream.writeframes(struct.pack("<h", 24576))


def encode(path, level=4096, album="Synthetic", artist="Tones", disc=1):
    source = path.with_suffix(".wav")
    tone(source, level)
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(source),
            *(["-c:a", "libvorbis"] if path.suffix == ".oga" else []),
            "-metadata",
            f"album={album}",
            "-metadata",
            f"album_artist={artist}",
            "-metadata",
            f"artist=Artist {disc}",
            "-metadata",
            f"disc={disc}",
            "-metadata",
            "title=Reference tone",
            str(path),
        ],
        timeout=15,
        check=True,
    )
    return path


@unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg required for synthetic tones")
class TestGainScan(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_wave_reference_and_peak_in_partial_block_are_preview_only(self):
        path = self.root / "tail.wav"
        tone(path, tail=True)
        before = path.read_bytes()
        (row,) = gain_scan.scan([path])
        # -18.06 dBFS peak mono sine at 1 kHz measures about -21.07 LUFS.
        self.assertAlmostEqual(row.track_gain, 3.07, delta=0.05)
        self.assertAlmostEqual(row.track_peak, 0.75, places=6)
        self.assertEqual(row.error, "Unsupported format")
        self.assertEqual(gain_scan.save([row])[0].status, "failed")
        self.assertEqual(before, path.read_bytes())

    def test_album_energy_combines_discs_and_skips_unapproved_tracks(self):
        first = encode(self.root / "Disc 1.flac")
        other = encode(self.root / "Other.flac", 2048, artist="Other artist")
        second = encode(self.root / "Disc 2.flac", 8192, disc=2)
        alias = self.root / "same.flac"
        alias.symlink_to(first)
        files = [first, other, second]
        before = [f.read_bytes() for f in files]
        a, b, c = gain_scan.scan([*files, alias, first], album=True)
        self.assertEqual(a.aliases, (str(alias),))
        self.assertEqual([f.read_bytes() for f in files], before)
        self.assertAlmostEqual(a.track_gain, 3.07, delta=0.05)
        self.assertAlmostEqual(c.track_gain, -2.95, delta=0.05)
        self.assertAlmostEqual(a.album_gain, 3.07 - 10 * math.log10(2.5), delta=0.05)
        self.assertEqual(a.album_gain, c.album_gain)
        self.assertAlmostEqual(a.album_peak, 0.25, places=6)
        self.assertEqual(b.track_gain, b.album_gain)
        (result,) = gain_scan.save([a])
        self.assertEqual(result.status, "saved")
        self.assertAlmostEqual(result.info["replaygain"]["replaygain-album-gain"], a.album_gain)
        self.assertEqual(second.read_bytes(), before[-1])
        self.assertEqual(other.read_bytes(), before[1])
        self.assertEqual(metadata(str(alias))["replaygain"], result.info["replaygain"])

    def test_silence_failed_album_read_only_and_missing_inputs(self):
        silent = encode(self.root / "silent.flac", 0)
        readable = encode(self.root / "readable.flac")
        locked = encode(self.root / "read only.mp3", album="Another")
        locked.chmod(0o444)
        missing = self.root / "missing.mp3"
        stream = "https://example.invalid/radio"
        rows = gain_scan.scan([silent, readable, locked, missing, stream], album=True)
        self.assertEqual(
            [r.error for r in rows],
            [
                "No measurable audio",
                "Album incomplete",
                "Read-only file",
                "File not found",
                "Streams",
            ],
        )
        self.assertIsNone(rows[1].album_gain)
        self.assertIsNotNone(rows[2].track_gain)
        self.assertTrue(all(result.status == "failed" for result in gain_scan.save(rows)))

    def test_raw_wrappers_and_track_only_update_preserve_other_metadata(self):
        for fmt in ("flac", "mp3", "m4a", "m4b", "ogg", "oga", "opus"):
            with self.subTest(fmt=fmt):
                path = encode(self.root / ("tag." + fmt))
                before = metadata(str(path))
                (row,) = gain_scan.scan([path], album=True)
                self.assertFalse(row.error)
                (result,) = gain_scan.save([row])
                self.assertEqual(result.status, "saved", result.error)
                tags = comment_gains(mutagen.File(path).tags)
                self.assertEqual(tags, result.info["replaygain"])
                for key in ("title", "album", "artist", "albumartist", "discnumber"):
                    self.assertEqual(before.get(key), result.info.get(key))
                for scope in ("track", "album"):
                    if fmt == "opus":
                        self.assertAlmostEqual(
                            tags[f"r128-{scope}-gain"] + 5, row.track_gain, delta=0.003
                        )
                        self.assertFalse(any(k.startswith("replaygain-") for k in tags))
                    else:
                        self.assertAlmostEqual(tags[f"replaygain-{scope}-gain"], row.track_gain)
                        self.assertAlmostEqual(tags[f"replaygain-{scope}-peak"], row.track_peak)
                (again,) = gain_scan.scan([path])
                self.assertIsNone(again.album_gain)
                self.assertEqual(gain_scan.save([again])[0].status, "unchanged")
                self.assertEqual(comment_gains(mutagen.File(path).tags), tags)

    def test_stale_signature_and_cancelled_copy_leave_files_alone(self):
        first = encode(self.root / "first.flac")
        second = encode(self.root / "second.flac")
        rows = gain_scan.scan([first, second])
        audio = mutagen.File(first)
        audio["title"] = "New edit"
        audio.save()
        before = [f.read_bytes() for f in (first, second)]
        self.assertEqual(gain_scan.save(rows[:1])[0].error, "File changed")
        with patch.object(gain_scan.os, "replace", side_effect=PermissionError):
            self.assertEqual(gain_scan.save(rows[1:])[0].error, "Read-only file")
        calls = iter((False, True))
        self.assertEqual(
            gain_scan.save(rows[1:], cancelled=lambda: next(calls))[0].status, "cancelled"
        )
        self.assertEqual([f.read_bytes() for f in (first, second)], before)
        self.assertFalse(list(self.root.glob(".linuxwinamp-*")))
        calls = iter((False, False, False, True))
        self.assertEqual(gain_scan.scan([first], cancelled=lambda: next(calls)), [])

    def test_custom_reference_and_stale_r128_do_not_override_the_new_gain(self):
        path = encode(self.root / "reference.flac")
        audio = mutagen.File(path)
        audio["replaygain_reference_loudness"] = "85 dB"
        audio["replaygain_album_gain"] = "-1.0 dB"
        audio["r128_track_gain"] = "-512"
        audio["custom_note"] = "untouched"
        audio.save()
        (row,) = gain_scan.scan([path])
        self.assertEqual(gain_scan.save([row])[0].status, "saved")
        audio = mutagen.File(path)
        self.assertEqual(audio["custom_note"], ["untouched"])
        self.assertEqual(audio["replaygain_album_gain"], ["-1.0 dB"])
        tags = comment_gains(audio.tags)
        self.assertNotIn("r128-track-gain", tags)
        self.assertAlmostEqual(tags["replaygain-track-gain"] + 4, row.track_gain)

    def test_links_missing_decoder_and_cancellation_between_commits(self):
        first = encode(self.root / "a.mp3")
        second = encode(self.root / "b.mp3")
        link = self.root / "a-link.mp3"
        link.hardlink_to(first)
        (hard,) = gain_scan.scan([first, link])
        self.assertEqual(hard.error, "Hard-linked file")
        self.assertEqual(gain_scan.save([hard])[0].status, "failed")
        link.unlink()
        with patch.object(shutil, "which", return_value=None):
            self.assertEqual(gain_scan.scan([first])[0].error, "FFmpeg is required")
        rows = gain_scan.scan([first, second])
        before = second.read_bytes()
        done = []
        results = gain_scan.save(
            rows, cancelled=lambda: bool(done), progress=lambda i, n: done.append((i, n))
        )
        self.assertEqual(done, [(1, 2)])
        self.assertEqual([r.status for r in results], ["saved", "cancelled"])
        self.assertEqual(second.read_bytes(), before)
