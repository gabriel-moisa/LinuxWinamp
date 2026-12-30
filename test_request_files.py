"""Pending requests should report only confirmed losses, without blocking Qt."""

from threading import Event, current_thread, main_thread
from unittest.mock import patch

from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QDialog

import playlist_review
from request_files import RequestFiles
from test_linuxwinamp import WindowCase, wait_for
from watched import folder


class TestRequestFiles(WindowCase):
    def setUp(self):
        super().setUp()
        self.dialog = QDialog(self.w)
        self.changes = []
        self.files = RequestFiles(self.dialog, self.w, self.changed)
        self.dialog.open()

    def changed(self):
        self.assertIs(current_thread(), main_thread())
        self.changes.append(self.files.missing.copy())

    def test_duplicates_streams_links_and_unavailable_volumes(self):
        lost = str(self.root / "lost.mp3")
        link = self.root / "dangling.mp3"
        link.symlink_to(lost)
        volume = self.root / "media"
        unplugged = volume / "disk"
        unplugged.mkdir(parents=True)
        replaced = self.root / "replaced"
        replaced.mkdir()
        path, identity = folder(replaced)
        self.w.s["watched_folders"][path] = dict(identity, dev=identity["dev"] + 1)
        unknown = [
            str(link),
            str(self.root / "offline" / "track.mp3"),
            str(unplugged / "track.mp3"),
            str(replaced / "track.mp3"),
        ]
        remote = ["https://radio.example/live", "//server/music/track.mp3"]
        shared = self.files.missing
        with (
            patch("playlist_review.VOLUME_DIRS", (str(volume),)),
            patch("playlist_review.missing", wraps=playlist_review.missing) as probe,
        ):
            self.files.refresh([*unknown, *remote, lost, lost])
            wait_for(lambda: bool(self.changes))
            self.assertEqual(self.changes, [{lost}])
            self.assertEqual(shared, {lost})
            self.assertCountEqual([c.args[0] for c in probe.call_args_list], [str(link), lost])
        self.files.refresh(remote)
        self.assertEqual(shared, set())
        self.assertFalse(self.files.timer.isActive())
        self.assertIsNone(self.files.job)

    def test_external_removal_and_return_notify_once_per_change(self):
        song = self.root / "request.mp3"
        song.touch()
        self.files.timer.setInterval(45)
        self.files.refresh([str(song)])
        wait_for(self.files.timer.isActive)
        song.unlink()
        wait_for(lambda: str(song) in self.files.missing)
        QTest.qWait(120)
        song.touch()
        wait_for(lambda: not self.files.missing)
        self.assertEqual(self.changes, [{str(song)}, set()])
        self.dialog.accept()
        self.assertFalse(self.files.timer.isActive())

    def test_missing_becomes_unknown_when_the_watched_volume_changes(self):
        album = self.root / "album"
        album.mkdir()
        path, identity = folder(album)
        roots = self.w.s["watched_folders"]
        roots[path] = identity
        lost = str(album / "song.mp3")
        self.files.timer.setInterval(45)
        self.files.refresh([lost])
        wait_for(lambda: lost in self.files.missing)
        roots[path] = dict(identity, ino=identity["ino"] + 1)
        wait_for(lambda: not self.files.missing)
        self.assertEqual(self.changes, [{lost}, set()])

    def test_relinked_path_discards_old_result_and_scans_off_thread(self):
        old, new = (str(self.root / name) for name in ("old.mp3", "new.mp3"))
        started, release = Event(), Event()
        threads = []
        original = playlist_review.candidates

        def delayed(rows, kind, roots, cancelled):
            threads.append(current_thread())
            result = original(rows, kind, roots, cancelled)
            if old in rows:
                started.set()
                release.wait(2)
            return result

        with patch("playlist_review.candidates", delayed):
            self.files.refresh([old])
            try:
                wait_for(started.is_set)
                self.files.refresh([new, new])
                self.files.refresh([new])
            finally:
                release.set()
            wait_for(lambda: bool(self.changes))
        self.assertEqual(self.changes, [{new}])
        self.assertEqual(len(threads), 2)
        self.assertNotIn(main_thread(), threads)

    def test_dialog_destruction_cancels_pending_result_without_waiting(self):
        started, release = Event(), Event()
        interrupted = []

        def delayed(rows, kind, roots, cancelled):
            started.set()
            release.wait(2)
            interrupted.append(cancelled())
            return {0: None}

        with patch("playlist_review.candidates", delayed):
            self.files.refresh([str(self.root / "gone.mp3")])
            try:
                wait_for(started.is_set)
                self.dialog.deleteLater()
                wait_for(lambda: self.files.closed)
            finally:
                release.set()
            wait_for(lambda: not self.w.workers)
        self.assertEqual(interrupted, [True])
        self.assertEqual(self.changes, [])

    def test_shutdown_stops_polling_and_discards_worker_result(self):
        self.files.refresh([str(self.root / "gone.mp3")])
        self.assertIn(self.files.job, self.w.workers)
        self.w.shutdown()
        wait_for(lambda: not self.w.workers)
        self.dialog.reject()
        self.assertFalse(self.files.timer.isActive())
        self.assertEqual(self.changes, [])
