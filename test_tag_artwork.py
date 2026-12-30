"""Embedded front-cover transactions using temporary, silent audio files."""

import base64
import os
import shutil
import struct
import subprocess
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

from PyQt6.QtCore import QBuffer, QIODevice
from PyQt6.QtGui import QImage

from media import MAX_COVER, TAG_ERRORS, cover, metadata, mutagen
from tag_editor import TagWriter, read_front, signature, validate_artwork, write_tags

# isort: split
from mutagen.flac import Picture
from mutagen.id3 import APIC, TXXX
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4Cover


def image(fmt, color):
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    pixels = QImage(41, 37, QImage.Format.Format_RGB32)
    pixels.fill(color)
    if not pixels.save(buffer, fmt):
        raise AssertionError(fmt)
    return bytes(buffer.data())


def picture(data, kind=4):
    pic = Picture()
    pic.data, pic.type, pic.mime = data, kind, "image/png"
    pic.width, pic.height, pic.depth = 41, 37, 24
    return pic


def encode(data):
    return base64.b64encode(data).decode("ascii")


class TestTagArtwork(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.samples = Path(temp.name)
        cls.png = image("PNG", 0x123456)
        cls.back = image("PNG", 0x456789)
        cls.jpeg = image("JPEG", 0x123456)
        args = [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=44100:cl=stereo:d=0.25",
        ]
        for fmt in ("mp3", "flac", "m4a", "ogg", "opus"):
            args.extend(["-metadata", "title=Țară 🎧", "-metadata", "artist=東京"])
            args.append(str(cls.samples / ("silent." + fmt)))
        subprocess.run(args, check=True)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def sample(self, fmt):
        source = {"m4b": "m4a", "oga": "ogg"}.get(fmt, fmt)
        path = self.root / ("Test 🎧." + fmt)
        shutil.copyfile(self.samples / ("silent." + source), path)
        return path

    def test_roundtrip_all_formats_and_unchanged_sidecar(self):
        sidecar = self.root / "Folder.jpg"
        sidecar.write_bytes(self.jpeg)
        for fmt in ("mp3", "flac", "m4a", "m4b", "ogg", "oga", "opus"):
            with self.subTest(fmt=fmt):
                path = self.sample(fmt)
                self.assertEqual(read_front(path), b"")
                write_tags(path, {}, signature(path), self.png)
                self.assertEqual(read_front(path), self.png)
                self.assertEqual(cover(str(path)), self.png)
                self.assertEqual(metadata(str(path))["title"], "Țară 🎧")
                audio = mutagen.File(path)
                if fmt in ("m4a", "m4b"):
                    self.assertEqual(audio["covr"][0].imageformat, MP4Cover.FORMAT_PNG)
                else:
                    if fmt == "flac":
                        pic = audio.pictures[0]
                    elif fmt == "mp3":
                        pic = audio.tags.getall("APIC")[0]
                    else:
                        pic = Picture(base64.b64decode(audio["metadata_block_picture"][0]))
                    self.assertEqual((pic.type, pic.mime), (3, "image/png"))
                    if fmt != "mp3":
                        self.assertEqual((pic.width, pic.height, pic.depth), (41, 37, 24))
                write_tags(path, {"album": "Muzică"}, signature(path))
                self.assertEqual(read_front(path), self.png)
                write_tags(path, {"title": "Nou 🎧"}, signature(path), artwork=self.jpeg)
                self.assertEqual(read_front(path), self.jpeg)
                self.assertEqual(cover(str(path)), self.jpeg)
                info = metadata(str(path))
                self.assertEqual((info["title"], info["artist"]), ("Nou 🎧", "東京"))
                self.assertEqual(info["album"], "Muzică")
                write_tags(path, {}, signature(path), b"")
                self.assertEqual(read_front(path), b"")
                self.assertEqual(cover(str(path)), self.jpeg)
                self.assertEqual(sidecar.read_bytes(), self.jpeg)

    def test_untagged_file_add_and_noop_remove(self):
        for fmt in ("mp3", "flac", "m4a", "ogg", "opus"):
            with self.subTest(fmt=fmt):
                path = self.sample(fmt)
                mutagen.File(path).delete()
                before = signature(path)
                write_tags(path, {}, before, b"")
                self.assertEqual(signature(path), before)
                write_tags(path, {}, before, self.png)
                self.assertEqual(read_front(path), self.png)

    def test_only_front_is_edited_and_unknown_comments_survive(self):
        for fmt in ("mp3", "flac", "ogg", "opus"):
            with self.subTest(fmt=fmt):
                path = self.sample(fmt)
                audio = mutagen.File(path)
                if fmt == "mp3":
                    audio.tags.add(TXXX(desc="Custom", text=["Cuvânt"]))
                    audio.tags.add(APIC(mime="image/png", type=4, desc="", data=self.back))
                else:
                    audio["CUSTOM"] = ["Cuvânt", "Deux"]
                    if fmt == "flac":
                        audio.add_picture(picture(self.back))
                    else:
                        blocks = ["invalid!", encode(picture(self.back).write())]
                        audio["METADATA_BLOCK_PICTURE"] = blocks
                audio.save()
                self.assertEqual(read_front(path), b"")
                for data in (self.jpeg, self.png, b""):
                    write_tags(path, {"album": "Album"}, signature(path), data)
                    self.assertEqual(read_front(path), data)
                    audio = mutagen.File(path)
                    if fmt == "mp3":
                        self.assertEqual(audio.tags["TXXX:Custom"].text, ["Cuvânt"])
                        self.assertEqual(audio.tags["APIC:"].data, self.back)
                    else:
                        self.assertEqual(audio["CUSTOM"], ["Cuvânt", "Deux"])
                        if fmt == "flac":
                            self.assertEqual(audio.pictures[-1].write(), picture(self.back).write())
                        else:
                            self.assertEqual(audio["metadata_block_picture"][-2:], blocks)

    def test_untyped_mp4_covers_keep_secondary_image_and_format(self):
        path = self.sample("m4a")
        audio = mutagen.File(path)
        audio["covr"] = [MP4Cover(self.jpeg), MP4Cover(self.back, MP4Cover.FORMAT_PNG)]
        audio.save()
        write_tags(path, {}, signature(path), self.png)
        self.assertEqual(mutagen.File(path)["covr"], [self.png, self.back])
        write_tags(path, {}, signature(path), b"")
        remaining = mutagen.File(path)["covr"]
        self.assertEqual(remaining, [self.back])
        self.assertEqual(remaining[0].imageformat, MP4Cover.FORMAT_PNG)

    def test_legacy_comments_migrate_and_clear(self):
        path = self.sample("opus")
        audio = mutagen.File(path)
        audio["COVERART"] = [encode(self.png)]
        audio["COVERARTMIME"] = ["image/png"]
        audio.save()
        self.assertEqual(read_front(path), self.png)
        write_tags(path, {}, signature(path), self.jpeg)
        audio = mutagen.File(path)
        self.assertNotIn("coverart", audio)
        self.assertNotIn("coverartmime", audio)
        self.assertEqual(read_front(path), self.jpeg)
        write_tags(path, {}, signature(path), b"")
        self.assertNotIn("metadata_block_picture", mutagen.File(path))

    def test_multiple_legacy_images_survive_repeated_edits(self):
        path = self.sample("ogg")
        audio = mutagen.File(path)
        audio["COVERART"] = [encode(self.png), encode(self.back)]
        audio["COVERARTMIME"] = ["image/png", "image/png"]
        audio.save()
        for data in (self.jpeg, self.png, b""):
            write_tags(path, {}, signature(path), data)
            audio = mutagen.File(path)
            self.assertEqual(audio["coverart"], [encode(self.back)])
            self.assertEqual(audio["coverartmime"], ["image/png"])
            self.assertEqual(read_front(path), data or self.back)

    def test_reject_invalid_oversized_and_truncated_artwork(self):
        path = self.sample("mp3")
        before = signature(path)
        original = path.read_bytes()
        header = self.png[12:16] + struct.pack(">II", 8000, 6001) + self.png[24:29]
        oversized = self.png[:12] + header + struct.pack(">I", zlib.crc32(header)) + self.png[33:]
        self.assertIsNone(validate_artwork(self.jpeg))
        self.assertIsNone(validate_artwork(self.png))
        for data in (
            b"",
            b"GIF89a",
            self.jpeg[:-2],
            self.png[:-1],
            oversized,
            b"\xff\xd8\xffjunk\xff\xd9",
            self.png[:16] + self.png[-12:],
            b"x" * (MAX_COVER + 1),
            bytearray(),
            False,
        ):
            with self.subTest(size=len(data) if data else 0):
                with self.assertRaises(ValueError):
                    validate_artwork(data)
                if data != b"" or not isinstance(data, bytes):
                    with self.assertRaises(ValueError):
                        write_tags(path, {"title": "changed"}, before, data)
                self.assertEqual(path.read_bytes(), original)
        self.assertFalse(list(self.root.glob(".linuxwinamp-*")))

    def test_failed_read_back_copy_and_conflict_leave_original_intact(self):
        path = self.sample("mp3")
        original = path.read_bytes()
        before = signature(path)
        with patch.object(MP3, "save"), self.assertRaises(ValueError):
            write_tags(path, {}, before, self.png)
        save = MP3.save

        def drop_artist(audio):
            del audio.tags["TPE1"]
            save(audio)

        with patch.object(MP3, "save", drop_artist), self.assertRaises(ValueError):
            write_tags(path, {}, before, self.png)
        with patch("tag_editor.shutil.copy2", side_effect=OSError()), self.assertRaises(OSError):
            write_tags(path, {}, before, self.jpeg)
        self.assertEqual(path.read_bytes(), original)
        write_tags(path, {}, before, self.jpeg)
        with self.assertRaises(FileExistsError):
            write_tags(path, {}, before, self.png)
        self.assertEqual(read_front(path), self.jpeg)
        path.write_bytes(b"broken")
        with self.assertRaises(TAG_ERRORS):
            write_tags(path, {}, signature(path), self.png)
        self.assertEqual(path.read_bytes(), b"broken")
        self.assertFalse(list(self.root.glob(".linuxwinamp-*")))

    def test_hardlink_and_permission_guards(self):
        path = self.sample("flac")
        original = path.read_bytes()
        path.chmod(0o444)
        with self.assertRaises(PermissionError):
            write_tags(path, {}, signature(path), self.png)
        path.chmod(0o644)
        with patch("tag_editor.os.access", return_value=False), self.assertRaises(PermissionError):
            write_tags(path, {}, signature(path), self.png)
        other = self.root / "other.flac"
        os.link(path, other)
        with self.assertRaises(PermissionError):
            write_tags(path, {}, signature(path), self.png)
        self.assertTrue(other.samefile(path))
        self.assertEqual(path.read_bytes(), original)

    def test_changed_symlink_during_cover_edit(self):
        path, other = self.sample("mp3"), self.sample("flac")
        alias = self.root / "current.mp3"
        alias.symlink_to(path)
        copy = shutil.copy2

        def redirected(src, dst):
            copy(src, dst)
            alias.unlink()
            alias.symlink_to(other)

        with patch("tag_editor.shutil.copy2", redirected), self.assertRaises(FileExistsError):
            write_tags(alias, {}, signature(alias), self.jpeg)
        self.assertTrue(alias.samefile(other))
        self.assertEqual(read_front(path), b"")
        self.assertEqual(read_front(other), b"")

    def test_tag_writer_combines_changes_and_reports_conflict(self):
        path = self.sample("flac")
        writer = TagWriter(str(path), {"title": "Updated"}, signature(path), artwork=self.png)
        saved, errors = [], []
        writer.saved.connect(lambda _, tags: saved.append(tags["title"]))
        writer.failed.connect(errors.append)
        writer.run()
        writer.run()
        self.assertEqual(saved, ["Updated"])
        self.assertEqual(errors, ["File changed"])
        self.assertEqual(read_front(path), self.png)


if __name__ == "__main__":
    unittest.main()
