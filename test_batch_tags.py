"""Batch metadata previews and per-file transactions on disposable silent audio."""

import errno
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PyQt6.QtGui import QImage

import batch_tags
import tag_editor
from media import metadata, mutagen


class TestBatchTags(unittest.TestCase):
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
                "anullsrc=r=8000:cl=mono",
                "-t",
                "0.1",
                "-f",
                "flac",
                "pipe:1",
            ]
        )

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)

    def track(self, name):
        path = self.root / (name + ".flac")
        path.write_bytes(self.silence)
        audio = mutagen.File(path)
        audio["title"] = name
        audio["genre"] = "Jazz"
        audio["artist"] = ["One", "Two"]
        audio["custom"] = "untouched"
        audio.save()
        return path

    def png(self):
        image = QImage(8, 8, QImage.Format.Format_RGB32)
        image.fill(0xFF336699)
        path = self.root / "front.png"
        self.assertTrue(image.save(str(path)))
        return path.read_bytes()

    def test_only_selected_fields_change_and_repeated_entries_write_once(self):
        first, second = self.track("Moară"), self.track("春")
        alias = self.root / "alias.flac"
        alias.symlink_to(first)
        progress = []
        rows = batch_tags.preview(
            [alias, second, first, str(first)], progress=lambda *pair: progress.append(pair)
        )
        self.assertEqual(progress[-1], (3, 3))
        self.assertEqual([row.src for row in rows], [str(alias), str(second)])
        self.assertEqual(rows[0].aliases, (str(first),))
        self.assertEqual([row.values["title"] for row in rows], ["Moară", "春"])
        self.assertEqual(rows[0].format, "FLAC")
        self.assertEqual(rows[0].original, tag_editor.signature(first))
        changes = {"genre": "", "album": "Pământ"}
        self.assertEqual(batch_tags.changed_fields(rows[0], changes), changes)
        with patch.object(tag_editor, "write_tags", wraps=tag_editor.write_tags) as write:
            results = batch_tags.apply(rows, changes)
        self.assertEqual(write.call_count, 2)
        self.assertTrue(alias.is_symlink())
        self.assertEqual(results[0].aliases, (str(first),))
        for path, result in zip([first, second], results, strict=True):
            self.assertEqual(result.status, "saved")
            self.assertEqual(result.info["album"], "Pământ")
            self.assertEqual(result.info["title"], path.stem)
            audio = mutagen.File(path)
            self.assertNotIn("genre", audio)
            self.assertEqual(audio["artist"], ["One", "Two"])
            self.assertEqual(audio["custom"], ["untouched"])

    def test_untagged_title_and_noop_leave_original_bytes_and_signature_alone(self):
        path = self.root / "No title.flac"
        path.write_bytes(self.silence)
        row = batch_tags.preview([path])[0]
        self.assertEqual(row.values["title"], "")
        self.assertEqual(batch_tags.changed_fields(row, {"title": ""}), {})
        self.assertFalse(row.has_cover)
        self.assertFalse(batch_tags.cover_changed(row, b""))
        with patch.object(tag_editor, "write_tags") as write:
            result = batch_tags.apply([row], {"title": ""}, b"")[0]
        write.assert_not_called()
        self.assertEqual(result.status, "unchanged")
        self.assertEqual(tag_editor.signature(path), row.original)

    def test_front_art_replacement_noop_preservation_and_removal(self):
        path = self.track("Cântec")
        art = self.png()
        row = batch_tags.preview([path])[0]
        self.assertTrue(batch_tags.cover_changed(row, art))
        result = batch_tags.apply([row], {"album": "Cover"}, art)[0]
        self.assertEqual(result.status, "saved")
        self.assertEqual(tag_editor.read_front(path), art)
        row = batch_tags.preview([path])[0]
        self.assertTrue(row.has_cover)
        self.assertFalse(batch_tags.cover_changed(row, art))
        self.assertEqual(batch_tags.apply([row], {}, art)[0].status, "unchanged")
        self.assertEqual(batch_tags.apply([row], {"genre": "Pop"})[0].status, "saved")
        self.assertEqual(tag_editor.read_front(path), art)
        row = batch_tags.preview([path])[0]
        self.assertTrue(batch_tags.cover_changed(row, b""))
        self.assertEqual(batch_tags.apply([row], {}, b"")[0].status, "saved")
        self.assertFalse(tag_editor.read_front(path))
        self.assertEqual(metadata(str(path))["genre"], "Pop")

    def test_plan_and_apply_use_the_same_per_file_changes(self):
        first, second = self.track("First"), self.track("Second")
        art = self.png()
        tag_editor.write_tags(first, {"genre": "Pop"}, tag_editor.signature(first), art)
        rows = batch_tags.preview([first, second, "https://example.test/radio"])
        changes = {"genre": "Pop", "album": ""}
        with patch.object(batch_tags, "sha256", wraps=batch_tags.sha256) as digest:
            plan = batch_tags.planned_changes(rows, changes, art)
            digest.assert_called_once_with(art)
        self.assertEqual(plan, [({}, False), ({"genre": "Pop"}, True), ({}, False)])
        with patch.object(tag_editor, "write_tags", wraps=tag_editor.write_tags) as write:
            results = batch_tags.apply(rows, changes, art)
        write.assert_called_once_with(second, {"genre": "Pop"}, rows[1].original, art)
        self.assertEqual([r.status for r in results], ["unchanged", "saved", "failed"])

    def test_invalid_update_leaves_existing_artwork_and_tags_intact(self):
        path = self.track("Original")
        tag_editor.write_tags(path, {}, tag_editor.signature(path), self.png())
        rows = batch_tags.preview([path])
        before = path.read_bytes()
        for fields, artwork in [({"artist": "New"}, b"broken image"), ({"genre": None}, b"")]:
            with self.subTest(fields=fields):
                result = batch_tags.apply(rows, fields, artwork)[0]
                self.assertEqual(result.status, "failed")
                self.assertEqual(result.error, "Invalid tag value")
                self.assertEqual(path.read_bytes(), before)

    def test_changed_during_preview_or_retargeted_alias_requires_new_preview(self):
        first, second = self.track("First"), self.track("Second")

        def external_edit(path):
            replacement = path.with_name("replacement.flac")
            replacement.write_bytes(path.read_bytes())
            replacement.replace(path)
            return b""

        with patch.object(tag_editor, "read_front", side_effect=external_edit):
            self.assertEqual(batch_tags.preview([first])[0].error, "File changed")
        alias = self.root / "link.flac"
        alias.symlink_to(first)
        rows = batch_tags.preview([first, alias])
        alias.unlink()
        alias.symlink_to(second)
        results = batch_tags.apply(rows, {"genre": ""})
        self.assertEqual(results[0].error, "File changed")
        self.assertEqual([metadata(str(p))["genre"] for p in (first, second)], ["Jazz", "Jazz"])
        retry = batch_tags.preview(batch_tags.failed_sources(results))
        self.assertEqual([r.values["title"] for r in retry], ["First", "Second"])

    def test_conflict_retry_refreshes_only_failed_files(self):
        first, second = self.track("First"), self.track("Second")
        rows = batch_tags.preview([first, second])
        other = mutagen.File(second)
        other["album"] = "Another writer"
        other.save()
        external = second.read_bytes()
        changes = {"genre": "Soul"}
        results = batch_tags.apply(rows, changes)
        self.assertEqual([r.status for r in results], ["saved", "failed"])
        self.assertEqual(results[1].error, "File changed")
        self.assertEqual(second.read_bytes(), external)
        retry = batch_tags.failed_sources(results)
        self.assertEqual(retry, [str(second)])
        before = tag_editor.signature(first)
        fresh = batch_tags.preview(retry)
        self.assertEqual(fresh[0].values["album"], "Another writer")
        self.assertEqual(batch_tags.apply(fresh, changes)[0].status, "saved")
        self.assertEqual(tag_editor.signature(first), before)
        self.assertEqual(metadata(str(second))["album"], "Another writer")

    def test_read_only_hard_links_streams_and_missing_files_are_reported(self):
        locked, linked = self.track("Locked"), self.track("Linked")
        locked.chmod(0o444)
        link = self.root / "second.flac"
        link.hardlink_to(linked)
        bad = self.root / "bad.flac"
        bad.write_bytes(b"not audio")
        stream = "https://example.test/stream.mp3"
        rows = batch_tags.preview(
            [stream, locked, linked, link, bad, self.root / "missing.mp3", stream, self.root]
        )
        self.assertEqual(
            [row.error for row in rows],
            [
                "Streams",
                "Read-only file",
                "Hard-linked file",
                "Could not read tags",
                "File not found",
                "Unsupported format",
            ],
        )
        with patch.object(tag_editor, "write_tags") as write:
            results = batch_tags.apply(rows, {"genre": "Rock"})
        write.assert_not_called()
        self.assertEqual([r.error for r in results], [s.error for s in rows])
        self.assertIn(str(link), batch_tags.failed_sources(results))
        self.assertTrue(link.samefile(linked))

    def test_cancel_between_files_preserves_results_and_skips_pending_rows(self):
        sources = [self.track(name) for name in ("A", "B", "C")]
        progress = []
        partial = batch_tags.preview(
            sources, cancelled=lambda: bool(progress), progress=lambda *pair: progress.append(pair)
        )
        self.assertEqual(len(partial), 1)
        progress.clear()
        rows = batch_tags.preview(sources)
        results = batch_tags.apply(
            rows,
            {"genre": "Soul"},
            cancelled=lambda: bool(progress),
            progress=lambda *pair: progress.append(pair),
        )
        self.assertEqual(progress, [(1, 3)])
        self.assertEqual([r.status for r in results], ["saved", "cancelled", "cancelled"])
        self.assertFalse(batch_tags.failed_sources(results))
        self.assertEqual([metadata(str(p))["genre"] for p in sources], ["Soul", "Jazz", "Jazz"])

    def test_no_disk_space_preserves_file_and_continues_with_next(self):
        first, second = self.track("A"), self.track("B")
        rows = batch_tags.preview([first, second])
        before = first.read_bytes()
        original = tag_editor.write_tags

        def write(path, *args):
            if path == first:
                with patch("tag_editor.shutil.copy2", side_effect=OSError(errno.ENOSPC, "full")):
                    return original(path, *args)
            return original(path, *args)

        with patch.object(tag_editor, "write_tags", side_effect=write):
            results = batch_tags.apply(rows, {"album": "New"})
        self.assertEqual(results[0].error, "Not enough free space")
        self.assertEqual(first.read_bytes(), before)
        self.assertEqual(results[1].status, "saved")
        self.assertFalse(list(self.root.glob(".linuxwinamp-*")))
