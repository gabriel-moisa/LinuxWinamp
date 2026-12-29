"""Cleanup and tag rescans use isolated state and a silent audio sink."""

import shutil
from pathlib import Path
from threading import Event, current_thread, main_thread
from unittest.mock import patch

from mutagen.easyid3 import EasyID3
from PyQt6.QtCore import QRect, Qt
from PyQt6.QtTest import QTest

import playlist_review
from media import DEMO, TagCache, metadata
from playlist_review import refresh_selected, review
from test_linuxwinamp import WindowCase, wait_for
from watched import folder

STREAM = "https://example.invalid/live"


class TestPlaylistReview(WindowCase):
    def copy(self, name):
        path = self.root / name
        shutil.copyfile(DEMO, path)
        return str(path)

    def done(self):
        wait_for(lambda: not self.w.workers)

    def preview(self, kind, **kwargs):
        dialog = review(self.w, kind, **kwargs)
        self.done()
        self.assertFalse(dialog.closed)
        return dialog

    def test_duplicates_keep_first_protect_playing_occurrence_and_remove_only_checked(self):
        w = self.w
        other = self.copy("real.mp3")
        w.queue[:] = [DEMO, other, DEMO, DEMO, STREAM, STREAM, other]
        w.start(3)
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        dialog = self.preview("duplicates")
        entries = dialog.entries
        self.assertEqual(entries.indices, [2, 3, 5, 6])
        self.assertEqual(entries.checked, {2, 5, 6})
        text = entries.index(1).data()
        self.assertIn("Current track", text)
        self.assertIn("First occurrence #1", text)
        dialog.none.click()
        self.assertFalse(dialog.remove.isEnabled())
        dialog.all.click()
        self.assertIn("stops playback", dialog.status.text())
        dialog.list.setCurrentIndex(entries.index(1))
        QTest.keyClick(dialog.list, Qt.Key.Key_Space)
        dialog.list.setCurrentIndex(entries.index(2))
        QTest.keyClick(dialog.list, Qt.Key.Key_Space)
        dialog.list.setCurrentIndex(entries.index(3))
        QTest.keyClick(dialog.list, Qt.Key.Key_Space)
        self.assertEqual(entries.checked, {2})
        dialog.remove.click()
        self.done()
        self.assertEqual(w.queue, [DEMO, other, DEMO, STREAM, STREAM, other])
        self.assertEqual(w.index, 2)
        self.assertIs(w.engine.current, deck)
        self.assertTrue(Path(other).exists())
        self.assertEqual(w.s["library"], [DEMO])

    def test_duplicate_urls_match_exactly_without_disk_or_network_lookups(self):
        w = self.w
        w.name_playlist("Stations", [STREAM, STREAM + "?alt", STREAM])
        with patch("playlist_review.directory_id") as probe:
            dialog = self.preview("duplicates")
            self.assertEqual(dialog.entries.checked, {2})
            dialog.remove.click()
            self.done()
            probe.assert_not_called()
        self.assertEqual(w.collection(), [STREAM, STREAM + "?alt"])

    def test_explicit_queue_while_viewing_another_list_and_confirmed_current_removal(self):
        w = self.w
        w.queue[:] = [DEMO, DEMO]
        w.start(1)
        w.name_playlist("Other", [STREAM, DEMO, DEMO])
        dialog = self.preview("duplicates", queue=True)
        self.assertFalse(dialog.remove.isEnabled())
        dialog.all.click()
        dialog.remove.click()
        self.done()
        self.assertEqual(w.queue, [DEMO])
        self.assertEqual(w.engine.state, "Stopped")
        self.assertEqual(w.collection(), [STREAM, DEMO, DEMO])
        dialog = self.preview("duplicates")
        self.assertEqual(dialog.entries.checked, {2})
        dialog.remove.click()
        self.done()
        self.assertEqual(w.collection(), [STREAM, DEMO])
        self.assertEqual(w.queue, [DEMO])

    def test_missing_skips_inaccessible_parents_links_unmounted_volumes_and_streams(self):
        w = self.w
        lost = str(self.root / "gone.mp3")
        link = self.root / "link.mp3"
        link.symlink_to(lost)
        disconnected = self.root / "disk"
        disconnected.mkdir()
        directory, identity = folder(disconnected)
        w.s["watched_folders"][directory] = dict(identity, dev=identity["dev"] + 1)
        w.queue[:] = [
            DEMO,
            str(link),
            STREAM,
            str(self.root / "not-mounted" / "track.mp3"),
            str(disconnected / "track.mp3"),
            lost,
            lost,
        ]
        dialog = self.preview("missing")
        self.assertEqual(dialog.entries.indices, [5, 6])
        dialog.remove.click()
        self.done()
        self.assertEqual(len(w.queue), 5)
        self.assertTrue(link.is_symlink())
        self.assertIn(STREAM, w.queue)
        with patch("playlist_review.VOLUME_DIRS", (str(self.root),)):
            self.assertIsNone(playlist_review.directory_id(directory, {}))
            with patch("playlist_review.os.path.ismount", return_value=True):
                self.assertIsNotNone(playlist_review.directory_id(directory, {}))

    def test_preview_fits_narrow_screen_with_translated_warning(self):
        w = self.w
        w.s["lang"] = "ro"
        w.queue[:] = [DEMO, DEMO]
        w.index = 1
        bounds = QRect(0, 0, 400, 400)
        with patch.object(playlist_review.ReviewDialog, "work_area", return_value=bounds):
            dialog = self.preview("duplicates")
        dialog.all.click()
        QTest.qWait(20)
        self.assertLessEqual(dialog.width(), bounds.width())
        self.assertLessEqual(dialog.height(), bounds.height())
        self.assertGreater(dialog.remove.y(), dialog.all.y())
        self.assertIn(w.t("Removing the current track stops playback."), dialog.status.text())
        dialog.reject()

    def test_missing_file_returning_or_changed_directory_aborts_entire_approval(self):
        w = self.w
        directory = self.root / "album"
        directory.mkdir()
        first = directory / "gone.mp3"
        w.queue[:] = [DEMO, str(first), str(directory / "second.mp3")]
        for restore in (True, False):
            dialog = self.preview("missing")
            if restore:
                first.touch()
            else:
                directory.rename(self.root / "old")
                directory.mkdir()
            dialog.remove.click()
            self.done()
            self.assertEqual(w.notice_text, "List changed. Try again.")
            self.assertEqual(len(w.queue), 3)
            first.unlink(missing_ok=True)

    def test_changed_playlist_queue_or_current_track_cannot_reuse_old_approval(self):
        w = self.w
        w.queue[:] = [DEMO] * 4
        dialog = self.preview("duplicates")
        w.index = 3
        dialog.remove.click()
        self.done()
        self.assertEqual(len(w.queue), 4)
        w.name_playlist("First", w.queue)
        dialog = self.preview("duplicates")
        w.name_playlist("Other", w.queue)
        dialog.remove.click()
        self.done()
        self.assertEqual(len(w.collection()), 4)
        self.assertEqual(len(w.s["playlists"]["First"]), 4)
        dialog = self.preview("duplicates")
        w.collection()[-1] = STREAM
        dialog.remove.click()
        self.done()
        self.assertEqual(w.collection(), [DEMO, DEMO, DEMO, STREAM])

    def test_equal_paths_with_changed_occurrence_labels_require_new_approval(self):
        w = self.w
        w.queue[:] = [DEMO, DEMO, DEMO]
        w.set_entry_titles("", {"1": [DEMO, "Intro"], "2": [DEMO, "Encore"]})
        dialog = self.preview("duplicates")
        self.assertIn("Intro", dialog.entries.index(0).data())
        w.reorder([0, 2, 1])
        dialog.remove.click()
        self.done()
        self.assertEqual(w.notice_text, "List changed. Try again.")
        self.assertEqual(w.entry_override(1), "Encore")
        self.assertEqual(w.entry_override(2), "Intro")

    def test_large_review_off_thread_and_cancel_during_rescan(self):
        w = self.w
        w.queue[:] = [DEMO] * 17500
        dialog = self.preview("duplicates")
        self.assertEqual(dialog.entries.rowCount(), 17499)
        self.assertIn("#17500", dialog.entries.index(17498).data())
        original = playlist_review.candidates
        release = Event()
        started = Event()
        threads = []

        def slow(*args):
            threads.append(current_thread())
            started.set()
            release.wait(2)
            return original(*args)

        with patch("playlist_review.candidates", slow):
            try:
                dialog.remove.click()
                wait_for(started.is_set)
                self.assertIsNot(threads[0], main_thread())
                dialog.reject()
            finally:
                release.set()
            self.done()
        self.assertEqual(len(w.queue), 17500)

    def test_refresh_reads_selected_paths_once_bypasses_cache_and_keeps_playback(self):
        w = self.w
        first, second, untouched = (self.copy(f"{i}.mp3") for i in range(3))
        w.queue[:] = [first, second, untouched, first, STREAM]
        for src in (first, second, untouched):
            w.lookup[src] = dict(metadata(src), title="stale", length=1)
        w.start(0)
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        cache = TagCache(w.cache_path)
        try:
            cache.read(second)
            cache.flush()
        finally:
            cache.close()
        tags = EasyID3(second)
        tags["title"] = "Updated title"
        tags.save()
        # Seed a deliberately stale cache entry under the new timestamp and size.
        with patch("media.metadata", return_value=w.lookup[second]):
            cache = TagCache(w.cache_path)
            cache.read(second, force=True)
            cache.flush()
            cache.close()
        original = Path(second).read_bytes()
        before = w.lookup[untouched]
        w.pending_tags.add(second)
        w.name_playlist("Other", [untouched, STREAM])
        with patch("media.metadata", wraps=metadata) as read:
            refresh_selected(w, [0, 1, 3, 4, -1, 5], queue=True)
            self.done()
        self.assertEqual([call.args[0] for call in read.call_args_list], [first, second])
        self.assertEqual(w.lookup[second]["title"], "Updated title")
        self.assertIn("updated title", w.lookup.search[second])
        self.assertGreater(w.lookup.durations[first], 1)
        self.assertGreater(w.lookup.durations[second], 1)
        self.assertNotIn(second, w.pending_tags)
        self.assertIs(w.lookup[untouched], before)
        self.assertEqual(Path(second).read_bytes(), original)
        self.assertIs(w.engine.current, deck)
        self.assertEqual(w.index, 0)
        self.assertEqual(w.queue, [first, second, untouched, first, STREAM])
        self.assertEqual(w.collection(), [untouched, STREAM])
        cache = TagCache(w.cache_path)
        try:
            self.assertEqual(cache.read(second)["title"], "Updated title")
        finally:
            cache.close()

    def test_refresh_does_not_overwrite_newer_edits_or_changed_rows(self):
        w = self.w
        path = self.copy("original.mp3")
        w.name_playlist("My list", [STREAM, path, str(self.root / "missing.mp3")])
        w.lookup[path] = metadata(path)
        for replace in (False, True):
            updated = dict(w.lookup[path], title="Newer")
            job = refresh_selected(w, [1, 2])
            self.assertTrue(job.wait(3000))
            if replace:
                w.collection()[1] = DEMO
            w.lookup[path] = updated
            self.done()
            self.assertIs(w.lookup[path], updated)
        self.assertEqual(w.notice_text, "List changed. Try again.")
