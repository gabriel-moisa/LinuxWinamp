"""Private silent files exercise real encoders, destination races and cancellation."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from time import monotonic, sleep
from unittest.mock import patch

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage

import batch_conversion as batch
from conversion import encoding_args
from media import metadata, mutagen
from tag_editor import read_front, signature, write_tags


class TestBatchConversion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.silence = subprocess.check_output(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "anullsrc=r=44100:cl=stereo",
                "-t",
                "2",
                "-f",
                "flac",
                "pipe:1",
            ]
        )

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / "Music"
        self.src = self.track("input")
        self.env = patch.dict(os.environ, HOME=temp.name)
        self.env.start()
        self.addCleanup(self.env.stop)

    def track(self, name):
        path = self.root / (name + ".flac")
        path.write_bytes(self.silence)
        return path

    def execute(self, rows, hook=None):
        task = batch.BatchConversion(rows)
        if hook:
            task.progress.connect(hook, Qt.ConnectionType.DirectConnection)
        task.start()
        if not task.wait(15000):
            task.cancel()
            task.wait()
            self.fail("Batch did not finish")
        self.assertEqual(len(task.results), len(rows))
        self.assertFalse(list(self.root.rglob(".linuxwinamp-*")))
        return task.results

    def test_validate_only_supported_encoder_choices(self):
        for fmt in batch.FORMATS:
            profile = batch.validate_profile({"format": fmt})
            self.assertIn(profile["quality"], batch.QUALITIES[fmt])
            self.assertEqual(profile["rate"], 0)
            self.assertEqual(profile["channels"], 0)
        for invalid in (
            {},
            None,
            {"format": "rm"},
            {"format": "wav", "quality": 320},
            {"format": "mp3", "rate": 96000},
            {"format": "flac", "quality": True},
            {"format": "opus", "channels": 3},
            {"format": "mp3", "extra": "-y"},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                batch.validate_profile(invalid)

    def test_preview_root_pattern_normalization_and_cancel(self):
        other = self.track("other")
        tags = {"artist": "../A/B", "album": "D\\E?F", "title": "cafe\u0301", "tracknumber": "3/12"}
        seen = []
        rows = batch.preview(
            [self.src, other],
            lookup={str(self.src): tags},
            progress=lambda *pair: seen.append(pair),
            cancelled=lambda: bool(seen),
        )
        self.assertEqual(seen, [(1, 2)])
        target = Path(rows[0].path)
        self.assertEqual(target.relative_to(self.out).parts, ("-A-B", "D-E-F", "03 - café.flac"))
        self.assertFalse(self.out.exists())
        for pattern in (
            "",
            "/tmp/{title}",
            "../{title}",
            "a/../x",
            "a//b",
            "C:/bad",
            "x\\bad",
            "{title.__class__}",
            "{filename!r}",
            "{other}",
            "{title",
            "x\0y",
        ):
            with self.subTest(pattern=pattern), self.assertRaises(ValueError):
                batch.preview([self.src], pattern=pattern)
        with self.assertRaises(ValueError):
            batch.preview([self.src], root=self.src)
        long = batch.preview(
            [self.src], pattern="{title}", lookup={str(self.src): {"title": "春" * 300}}
        )
        self.assertLessEqual(len(Path(long[0].path).name.encode()), 255)

    def test_conflicts_including_dangling_links_do_not_stop_the_queue(self):
        self.out.mkdir()
        (self.out / "first.flac").write_bytes(b"keep")
        (self.out / "link.flac").symlink_to(self.root / "missing")
        paths = [self.track(name) for name in ("first", "link", "third", "THIRD")]
        rows = batch.preview(
            [*paths, "https://example.test/live", self.root / "missing", paths[2]],
            pattern="{filename}",
        )
        self.assertEqual(
            [r.error for r in rows],
            [
                "File already exists",
                "File already exists",
                "",
                "Duplicate destination",
                "Streams",
                "File not found",
                "Duplicate destination",
            ],
        )
        results = self.execute(rows)
        self.assertEqual(
            [r.status for r in results],
            ["skipped", "skipped", "saved", "skipped", "skipped", "failed", "skipped"],
        )
        self.assertTrue((self.out / "link.flac").is_symlink())
        self.assertEqual((self.out / "first.flac").read_bytes(), b"keep")

    def test_source_change_and_redirected_subfolder_require_fresh_preview(self):
        rows = batch.preview([self.src], pattern="Album/{filename}")
        self.out.mkdir()
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        (self.out / "Album").symlink_to(elsewhere)
        self.assertEqual(
            batch.preview([self.src], pattern="Album/{title}")[0].error,
            "Invalid destination folder",
        )
        self.assertEqual(self.execute(rows)[0].error, "Invalid destination folder")
        self.assertFalse(list(elsewhere.iterdir()))
        rows = batch.preview([self.src], pattern="{filename}")
        self.src.write_bytes(b"external edit")
        self.assertEqual(self.execute(rows)[0].error, "File changed")
        self.assertFalse(Path(rows[0].path).exists())

    def test_output_created_during_encoding_is_never_replaced(self):
        rows = batch.preview([self.src], pattern="{filename}")
        destination = Path(rows[0].path)

        def race(index, value):
            if value == 0 and not destination.exists():
                destination.write_bytes(b"someone else's file")

        result = self.execute(rows, race)[0]
        self.assertEqual(result.status, "skipped")
        self.assertEqual(result.error, "File already exists")
        self.assertEqual(destination.read_bytes(), b"someone else's file")

    def test_parent_swapped_during_encode_does_not_redirect_staging(self):
        rows = batch.preview([self.src], pattern="Album/{filename}")
        album = self.out / "Album"
        moved = self.root / "moved"
        outside = self.root / "elsewhere"
        outside.mkdir()

        def move_folder(index, value):
            if value == 0 and not moved.exists():
                album.rename(moved)
                album.symlink_to(outside)

        result = self.execute(rows, move_folder)[0]
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.error, "Invalid destination folder")
        self.assertFalse(list(outside.iterdir()))
        self.assertFalse(list(moved.iterdir()))

    def test_failure_does_not_consume_following_item_or_leave_partial_file(self):
        bad = self.root / "bad.mp3"
        bad.write_bytes(b"invalid")
        rows = batch.preview([bad, self.src], pattern="{filename}")
        failed, saved = self.execute(rows)
        self.assertEqual(failed.status, "failed")
        self.assertTrue(failed.details)
        self.assertFalse(Path(failed.path).exists())
        self.assertEqual(saved.status, "saved")
        with patch.dict(os.environ, PATH=str(self.root)):
            missing = self.execute(batch.preview([self.src], pattern="another"))[0]
        self.assertEqual(missing.error, "FFmpeg not found")

    def test_cancellation_during_encoding_keeps_only_completed_files(self):
        rows = batch.preview(
            [self.src, self.track("second"), self.track("third")], pattern="{filename}"
        )

        def slow(src, *args):
            options = encoding_args(src, *args)
            if Path(src).stem == "second":
                options.insert(options.index("-i"), "-re")
            return options

        with patch.object(batch, "encoding_args", slow):
            task = batch.BatchConversion(rows)
            task.start()
            deadline = monotonic() + 6
            while task.isRunning() and monotonic() < deadline:
                if Path(rows[0].path).exists() and list(self.out.glob(".linuxwinamp-*/audio.flac")):
                    break
                sleep(0.01)
            task.cancel()
            task.wait()
        self.assertEqual([r.status for r in task.results], ["saved", "cancelled", "cancelled"])
        self.assertEqual(list(self.out.iterdir()), [Path(rows[0].path)])

    def test_profiles_are_honored_by_the_real_encoder(self):
        for bitrate, rate, channels in [(96, 32000, 1), (256, 48000, 2)]:
            profile = {"format": "mp3", "quality": bitrate, "rate": rate, "channels": channels}
            result = self.execute(batch.preview([self.src], pattern=str(rate), profile=profile))[0]
            self.assertEqual(result.status, "saved", result)
            audio = json.loads(
                subprocess.check_output(
                    [
                        "ffprobe",
                        "-v",
                        "error",
                        "-select_streams",
                        "a:0",
                        "-show_entries",
                        "stream=codec_name,bit_rate,sample_rate,channels",
                        "-of",
                        "json",
                        result.path,
                    ]
                )
            )["streams"][0]
            self.assertEqual(audio["codec_name"], "mp3")
            self.assertEqual(int(audio["sample_rate"]), rate)
            self.assertEqual(audio["channels"], channels)
            self.assertEqual(int(audio["bit_rate"]), bitrate * 1000)

    def _set_gains(self, source):
        audio = mutagen.File(source)
        audio["replaygain_track_gain"] = "-2.0 dB"
        audio["replaygain_album_gain"] = "-3.0 dB"
        audio["replaygain_track_peak"] = "0.91"
        audio["replaygain_album_peak"] = "0.96"
        audio["replaygain_reference_loudness"] = "89.0 dB"
        audio["r128_track_gain"] = "128"
        audio["r128_album_gain"] = "-128"
        audio.save()
        self.assertEqual(len(metadata(str(source))["replaygain"]), 7)

    def test_single_file_mapping_keeps_music_tags_and_discards_gain(self):
        for fmt, target in (("flac", "opus"), ("opus", "flac")):
            with self.subTest(source=fmt):
                source = self.root / ("tagged." + fmt)
                output = self.root / ("output." + target)
                subprocess.run(
                    ["ffmpeg", *encoding_args(self.src, source)], capture_output=True, check=True
                )
                write_tags(
                    source,
                    {"artist": "Artist", "title": "Cântec", "album": "Record"},
                    signature(source),
                )
                self._set_gains(source)
                subprocess.run(
                    ["ffmpeg", *encoding_args(source, output)], capture_output=True, check=True
                )
                info = metadata(str(output))
                self.assertEqual(info["artist"], "Artist")
                self.assertEqual(info["title"], "Cântec")
                self.assertEqual(info["album"], "Record")
                self.assertEqual(info.get("replaygain"), {})

    def test_unmapped_tags_are_reported_without_inventing_a_title(self):
        audio = mutagen.File(self.src)
        audio["private_field"] = "private data"
        audio.save()
        result = self.execute(batch.preview([self.src]))[0]
        self.assertEqual(result.status, "saved", result)
        self.assertIn("Some tags were not preserved", result.warnings)
        self.assertNotIn("title", mutagen.File(result.path))
        self.assertEqual(mutagen.File(self.src)["private_field"], ["private data"])

    def test_metadata_cover_gain_and_audio_only_for_all_formats(self):
        image = QImage(14, 14, QImage.Format.Format_RGB32)
        image.fill(0xFF226688)
        pic = self.root / "cover.png"
        self.assertTrue(image.save(str(pic)))
        fields = {
            "title": "Moară 春",
            "artist": "Various",
            "albumartist": "Альбом",
            "album": "Album",
            "tracknumber": "03/12",
            "discnumber": "2/3",
            "date": "2007",
            "genre": "Jazz",
        }
        write_tags(self.src, fields, signature(self.src), pic.read_bytes())
        self._set_gains(self.src)
        original = self.src.read_bytes()
        rows = [batch.preview([self.src], profile={"format": fmt})[0] for fmt in batch.FORMATS]
        results = self.execute(rows)
        self.assertEqual(self.src.read_bytes(), original)
        for result in results:
            with self.subTest(path=result.path):
                self.assertEqual(result.status, "saved", result)
                info = metadata(result.path)
                self.assertEqual(info["title"], fields["title"])
                self.assertAlmostEqual(info["length"], 2, delta=0.1)
                self.assertIn("ReplayGain removed", result.warnings)
                self.assertFalse(info.get("replaygain"))
                if result.path.endswith(".wav"):
                    self.assertIn("Front cover not preserved", result.warnings)
                    self.assertIn("Some tags were not preserved", result.warnings)
                else:
                    self.assertEqual(read_front(result.path), pic.read_bytes())
                    self.assertEqual(info["albumartist"], fields["albumartist"])
                    self.assertIn(info["tracknumber"], ["03/12", "3/12"])
                    self.assertEqual(info["discnumber"], "2/3")
