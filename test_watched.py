"""Watch management, complete scans, safe review and startup preferences."""

import json
import os
import shutil
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import patch

from mutagen.easyid3 import EasyID3
from PyQt6.QtCore import QRect, Qt, QTimer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QFileDialog, QMessageBox

from languages import LANGS
from media import DEMO
from state import snapshot, validate
from test_linuxwinamp import WindowCase, wait_for
from watch_dialog import WatchDialog
from watched import INDEX, FolderScan, folder, observations


class WatchedSettings(unittest.TestCase):
    def test_validate_roots_without_accessing_saved_paths(self):
        record = {"dev": 1, "ino": 20, "token": "b" * 32}
        backup = {
            "watched_folders": {
                "/volume/music": record,
                "/volume/duplicate": record,
                "/volume/file": dict(record, ino=-20),
                "/volume/type": dict(record, dev=True),
                "/volume/wrong": [],
                "stream": record,
                "//server/mount": record,
                "/a/..": record,
                "/broken": dict(record, token=False),
                "/etc": dict(record, token="abc"),
            },
            "watch_minutes": 10000,
            "watch_startup": "true",
        }
        state = validate(backup)
        self.assertEqual(state["watched_folders"], {"/volume/music": record})
        self.assertEqual(state["watch_minutes"], 1440)
        self.assertFalse(state["watch_startup"])
        frozen = snapshot(state)
        record["dev"] = 9
        self.assertEqual(frozen["watched_folders"]["/volume/music"]["dev"], 1)
        self.assertEqual(validate({"watch_minutes": -1})["watch_minutes"], 0)
        self.assertEqual(validate({"queue": [DEMO]})["watched_folders"], {})


class WatchedFolders(WindowCase):
    def setUp(self):
        super().setUp()
        self.music = self.root / "music"
        self.music.mkdir()
        self.index = self.w.cache_path.with_name(INDEX)

    def track(self, name):
        path = self.music / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(DEMO, path)
        return str(path)

    def add(self, path=None):
        self.assertTrue(self.w.watcher.configure(None, str(path or self.music)))

    def scan(self, approved=(), expected="Scan complete"):
        watch = self.w.watcher
        self.assertTrue(watch.request(approved))
        wait_for(lambda: not watch.busy, 5000)
        self.assertEqual(watch.status, expected, watch.detail)
        return watch

    def test_nested_roots_files_links_and_no_activation(self):
        w = self.w
        outer = self.track("one.mp3")
        inner = self.track("jazz/two.MP3")
        link = self.music / "alias"
        link.symlink_to(self.music / "jazz", target_is_directory=True)
        (self.music / "loop").symlink_to(self.music, target_is_directory=True)
        (self.music / "shortcut.mp3").symlink_to(inner)
        (self.music / "stations.m3u").write_text("https://example.invalid/no-fetch.mp3\n")
        os.mkfifo(self.music / "pipe.mp3")
        self.add()
        self.add(link)
        self.assertFalse(w.watcher.configure(None, str(self.music / "jazz")))
        w.name_playlist("Favorites copy", [DEMO, DEMO])
        w.start(0)
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        w.table.selectRow(0)
        first = w.engine.position
        with patch("watched.time", return_value=200):
            self.scan()
        self.assertEqual(w.s["library"], [DEMO, outer, inner])
        self.assertEqual(w.library_paths, set(w.s["library"]))
        self.assertEqual(w.s["statistics"][inner], {"added": 200, "updated": 200})
        self.assertEqual(w.view, "Playlists")
        self.assertEqual(w.selected(), [0])
        self.assertEqual(w.queue, [DEMO])
        self.assertEqual(w.s["playlists"]["Favorites copy"], [DEMO, DEMO])
        self.assertIs(w.engine.current, deck)
        self.assertGreaterEqual(w.engine.position, first)
        self.assertEqual(list(observations(self.index)), [outer, inner])
        with patch("watched.time", return_value=400):
            self.scan()
        self.assertEqual(w.s["statistics"][inner]["updated"], 200)
        other = self.root / "other"
        other.mkdir()
        self.assertTrue(w.watcher.configure(str(self.music / "jazz"), str(other)))
        self.scan()
        self.assertEqual(w.s["library"], [DEMO, outer, inner])
        self.assertEqual(w.s["statistics"][inner]["updated"], 200)
        self.assertTrue(w.watcher.configure(str(self.music), None))
        self.assertTrue(w.watcher.configure(str(other), None))
        self.assertFalse(self.index.exists())
        self.assertEqual(w.s["library"], [DEMO, outer, inner])
        self.assertFalse(w.watcher.request())

    def test_added_changed_and_removed_in_one_scan_preserve_other_collections(self):
        w = self.w
        keep = self.track("first.mp3")
        missing = self.track("gone.mp3")
        self.add()
        with patch("watched.time", return_value=100):
            self.scan()
        w.name_playlist("Saved", [missing, keep])
        w.queue.append(missing)
        w.favorite(missing)
        w.rate([missing], 5)
        w.count_play(missing)
        w.start(0)
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        new = self.track("new.mp3")
        before = os.stat(keep)
        tags = EasyID3(keep)
        tags["title"] = "Changed title"
        tags.save()
        os.utime(keep, ns=(before.st_atime_ns, before.st_mtime_ns))
        Path(missing).unlink()
        with patch("watched.time", return_value=200):
            watch = self.scan()
        self.assertEqual(w.s["library"], [DEMO, keep, missing, new])
        self.assertEqual(w.lookup[keep]["title"], "Changed title")
        self.assertEqual(w.s["statistics"][keep], {"added": 100, "updated": 200})
        self.assertEqual(w.s["statistics"][new], {"added": 200, "updated": 200})
        self.assertEqual(watch.missing, [missing])
        self.assertTrue(w.lookup[missing]["missing"])
        self.assertIs(w.engine.current, deck)
        self.assertFalse(watch.request([keep]))
        self.scan()
        self.assertEqual(watch.missing, [missing])
        self.scan([missing])
        self.assertEqual(watch.missing, [])
        self.assertEqual(w.s["library"], [DEMO, keep, new])
        self.assertNotIn(missing, w.library_paths)
        self.assertEqual(w.queue, [DEMO, missing])
        self.assertEqual(w.s["playlists"]["Saved"], [missing, keep])
        self.assertEqual(w.s["favorites"], [missing])
        self.assertEqual(w.s["ratings"][missing], 5)
        self.assertEqual(w.s["statistics"][missing]["plays"], 1)
        self.assertNotIn("added", w.s["statistics"][missing])
        self.assertNotIn(missing, observations(self.index))
        self.assertIs(w.engine.current, deck)
        self.assertTrue(Path(keep).exists())

    def test_reappearing_item_aborts_the_whole_approval(self):
        w = self.w
        a = self.track("first.mp3")
        b = self.track("second.mp3")
        self.add()
        self.scan()
        for src in (a, b):
            Path(src).unlink()
        watch = self.scan()
        self.assertEqual(watch.missing, [a, b])
        self.track("second.mp3")
        self.scan([a, b], expected="List changed. Try again.")
        self.assertEqual(watch.missing, [a])
        self.assertEqual(w.s["library"], [DEMO, a, b])
        self.assertFalse(w.lookup[b].get("missing"))
        self.assertTrue(Path(b).is_file())
        self.assertFalse(watch.request([b]))
        self.scan([a])
        self.assertEqual(w.s["library"], [DEMO, b])

    def test_startup_is_opt_in_and_pending_review_survives_restart(self):
        w = self.w
        self.add()
        first = self.track("first.mp3")
        self.scan()
        second = self.track("second.mp3")
        w = self.reopen()
        wait_for(lambda: w.restorer is None)
        self.assertFalse(w.watcher.busy)
        self.assertFalse(w.watcher.interval.isActive())
        self.assertNotIn(second, w.library_paths)
        w.watcher.preferences(True, 2)
        Path(first).unlink()
        w = self.reopen()
        wait_for(lambda: w.watcher.status == "Scan complete")
        self.assertTrue(w.watcher.interval.isActive())
        self.assertEqual(w.watcher.interval.interval(), 120000)
        self.assertIn(second, w.library_paths)
        self.assertEqual(w.watcher.missing, [first])
        w = self.reopen()
        wait_for(lambda: w.watcher.status == "Scan complete")
        self.assertEqual(w.watcher.missing, [first])
        w.watcher.preferences(False, 0)
        self.assertFalse(w.watcher.interval.isActive())
        self.scan([first])
        self.assertEqual(w.s["library"], [DEMO, second])

    def test_unavailable_volume_changed_mount_and_broken_cache_never_offer_removal(self):
        w = self.w
        self.add()
        first = self.track("first.mp3")
        self.scan()
        before = self.index.read_bytes()
        unplugged = self.root / "unplugged"
        self.music.rename(unplugged)
        watch = self.scan(expected="Scan incomplete")
        self.assertIn(str(self.music), watch.detail)
        self.assertEqual(watch.missing, [])
        self.music.mkdir()
        self.track("different.mp3")
        self.scan(expected="Scan incomplete")
        self.assertEqual(w.s["library"], [DEMO, first])
        self.assertEqual(self.index.read_bytes(), before)
        self.music.rename(self.root / "replacement")
        unplugged.rename(self.music)
        self.scan()
        Path(first).unlink()
        self.index.write_text('{"version":1,"count":1}\n{"broken":null}\n')
        self.scan()
        self.assertEqual(w.s["library"], [DEMO, first])
        self.assertEqual(watch.missing, [])
        self.assertFalse(watch.request([first]))

    def test_unplug_mid_scan_rejects_all_roots_including_new_files(self):
        w = self.w
        self.add()
        old = self.track("saved.mp3")
        other = self.root / "photos"
        other.mkdir()
        self.add(other)
        self.scan()
        before = self.index.read_bytes()
        fresh = self.track("new.mp3")
        original = FolderScan.prepare_index

        def unplug(job):
            original(job)
            other.rename(self.root / "offline")

        with patch.object(FolderScan, "prepare_index", unplug):
            self.scan(expected="Scan incomplete")
        self.assertEqual(w.s["library"], [DEMO, old])
        self.assertNotIn(fresh, w.lookup)
        self.assertEqual(w.watcher.missing, [])
        self.assertEqual(self.index.read_bytes(), before)
        self.assertEqual(list(self.index.parent.glob(".watch-*")), [])
        (self.root / "offline").rename(other)
        self.scan()
        self.assertIn(fresh, w.library_paths)

    def test_permission_error_stale_tree_and_replaced_parent(self):
        w = self.w
        self.add()
        item = self.track("quiet/one.mp3")
        self.scan()
        Path(item).unlink()
        first = self.index.read_bytes()
        denied = self.music / "quiet"
        real_scan = os.scandir

        def unreadable(path):
            if path == str(denied):
                raise PermissionError("Blocked subtree")
            return real_scan(path)

        with patch("watched.os.scandir", side_effect=unreadable):
            self.scan(expected="Scan incomplete")
        self.assertEqual(w.watcher.missing, [])
        self.assertEqual(self.index.read_bytes(), first)
        if os.geteuid() != 0:
            denied.chmod(0)
            try:
                self.scan(expected="Scan incomplete")
                self.assertEqual(w.watcher.missing, [])
            finally:
                denied.chmod(0o700)
        denied.rmdir()
        where = self.root / "elsewhere"
        where.mkdir()
        denied.symlink_to(where, target_is_directory=True)
        self.scan()
        self.assertEqual(w.watcher.missing, [])
        self.assertEqual(w.s["library"], [DEMO, item])

    def test_cancel_interval_coalescing_and_shutdown_wait_for_worker(self):
        w = self.w
        self.add()
        self.track("one.mp3")
        started = Event()
        runs = []

        def slow(job, path, key, cache):
            runs.append(path)
            started.set()
            while not job.isInterruptionRequested():
                job.msleep(2)
            job.check()

        with patch.object(FolderScan, "observe", slow):
            w.watcher.preferences(False, 1)
            w.watcher.interval.timeout.emit()
            wait_for(started.is_set)
            first = w.watcher.worker
            w.watcher.interval.timeout.emit()
            w.watcher.interval.timeout.emit()
            self.assertIs(w.watcher.worker, first)
            self.assertEqual(len(runs), 1)
            w.watcher.cancel()
            wait_for(lambda: not w.watcher.busy)
            self.assertEqual(w.watcher.status, "Scan cancelled")
            self.assertEqual(w.s["library"], [DEMO])
            started.clear()
            w.watcher.interval.timeout.emit()
            wait_for(started.is_set)
            final = w.watcher.worker
            w.watcher.shutdown()
            self.assertFalse(final.isRunning())
            self.assertFalse(w.watcher.interval.isActive())
            self.assertIsNone(w.watcher.worker)
        self.assertEqual(len(runs), 2)
        self.assertFalse(self.index.exists())

    def test_result_discarded_on_simultaneous_library_edit(self):
        w = self.w
        self.add()
        self.track("one.mp3")
        started, go = Event(), Event()
        original = FolderScan.prepare_index

        def pause(job):
            original(job)
            started.set()
            go.wait(3)

        with patch.object(FolderScan, "prepare_index", pause):
            w.watcher.request()
            try:
                wait_for(started.is_set)
                w.switch("Library")
                w.remove([0])
            finally:
                go.set()
            wait_for(lambda: not w.watcher.busy)
        self.assertEqual(w.watcher.status, "List changed. Try again.")
        self.assertFalse(self.index.exists())
        self.assertEqual(w.s["library"], [])
        self.assertEqual(w.queue, [DEMO])

    def test_watch_dialog_add_edit_startup_rescan_and_selected_removal(self):
        w = self.w
        a = self.track("one.mp3")
        b = self.track("two.mp3")
        d = WatchDialog(w)
        d.show()
        d.fit_fields()
        QTest.qWait(20)
        self.assertFalse(d.scan.isEnabled())
        self.assertFalse(d.forget.isEnabled())
        self.assertFalse(d.startup.isChecked())
        self.assertEqual(d.minutes.value(), 0)
        other = self.root / "empty"
        other.mkdir()
        with patch.object(
            QFileDialog,
            "getExistingDirectory",
            side_effect=[str(other), str(self.music), str(self.music), ""],
        ):
            d.add.click()
            self.assertEqual(d.current(), str(other))
            d.edit.click()
            self.assertEqual(d.current(), str(self.music))
            d.add.click()
            self.assertEqual(d.status.text(), w.t("Folder already watched"))
            d.add.click()
            self.assertEqual(len(w.watcher.roots), 1)
        d.startup.click()
        d.minutes.setValue(15)
        self.assertTrue(w.s["watch_startup"])
        self.assertEqual(w.s["watch_minutes"], 15)
        self.assertEqual(w.watcher.interval.interval(), 900000)
        d.scan.click()
        self.assertTrue(d.cancel.isVisible())
        self.assertFalse(d.scan.isVisible())
        wait_for(lambda: not w.watcher.busy)
        self.assertTrue(d.scan.isVisible())
        self.assertFalse(d.cancel.isVisible())
        self.assertIn(b, w.library_paths)
        for src in (a, b):
            Path(src).unlink()
        d.scan.click()
        wait_for(lambda: not w.watcher.busy)
        self.assertTrue(d.review.isVisible())
        self.assertEqual(d.paths.model().stringList(), [a, b])
        self.assertFalse(d.forget.isEnabled())
        d.select_all.click()
        self.assertTrue(d.forget.isEnabled())
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
            d.forget.click()
        self.assertEqual(w.s["library"], [DEMO, a, b])
        d.paths.clearSelection()
        d.paths.setCurrentIndex(d.paths.model().index(1))
        self.assertEqual(d.paths.model().index(1).data(Qt.ItemDataRole.ToolTipRole), b)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            d.forget.click()
        wait_for(lambda: not w.watcher.busy)
        self.assertEqual(w.s["library"], [DEMO, a])
        self.assertEqual(d.paths.model().stringList(), [a])
        d.remove.click()
        self.assertEqual(w.watcher.roots, {})
        self.assertFalse(d.review.isVisible())
        self.assertEqual(w.s["library"], [DEMO, a])
        d.close_button.click()
        d.deleteLater()

    def test_dialog_in_classic_and_short_screen_translations(self):
        w = self.w
        w.set_skin(self.classic_skin())
        w.desk.library()
        w.switch("Library")
        self.add()
        song = self.track("music.mp3")
        self.scan()
        Path(song).unlink()
        self.scan()
        inspected = []

        def inspect():
            d = self.app.activeModalWidget()
            try:
                inspected.append((isinstance(d, WatchDialog), d.review.isVisible(), d.current()))
            finally:
                d.reject()

        QTimer.singleShot(60, inspect)
        w.watch_folders()
        self.assertEqual(inspected, [(True, True, str(self.music))])
        for code in LANGS:
            w.s["lang"] = code
            w.translate_controls()
            d = WatchDialog(w)
            with patch.object(d, "work_area", return_value=QRect(0, 0, 640, 420)):
                d.show()
                d.fit_fields()
                QTest.qWait(12)
                self.assertLessEqual(d.width(), 616)
                self.assertLessEqual(d.height(), 348)
                self.assertTrue(d.review.isVisible())
                self.assertEqual(d.scan.text(), w.t("Rescan now"))
                self.assertIn(w.t("Missing") + " 1", d.status.text())
                self.assertGreater(d.form.verticalScrollBar().maximum(), 0)
                for btn in (d.scan, d.close_button):
                    self.assertTrue(btn.isVisible())
                    self.assertTrue(d.rect().contains(btn.mapTo(d, btn.rect().center())))
                d.close_button.click()
            d.deleteLater()

    def test_startup_waits_for_import_and_cancelled_deferred_request_does_not_run(self):
        w = self.w
        self.add()
        song = self.track("music.mp3")
        w.workers.append(None)
        try:
            self.assertTrue(w.watcher.request())
            self.assertIsNone(w.watcher.worker)
            self.assertTrue(w.watcher.deferred.isActive())
            self.assertFalse(w.watcher.request())
            w.watcher.cancel()
            self.assertFalse(w.watcher.busy)
            self.assertNotIn(song, w.library_paths)
            w.watcher.request()
        finally:
            w.workers.remove(None)
        wait_for(lambda: not w.watcher.busy)
        self.assertIn(song, w.library_paths)

    def test_fresh_recheck_after_approval_blocks_drive_loss(self):
        w = self.w
        self.add()
        song = self.track("silent.mp3")
        self.scan()
        Path(song).unlink()
        self.scan()
        self.assertEqual(w.watcher.missing, [song])
        self.music.rename(self.root / "unplugged")
        self.scan([song], expected="Scan incomplete")
        self.assertEqual(w.watcher.missing, [])
        self.assertEqual(w.s["library"], [DEMO, song])
        self.assertFalse(w.watcher.request([song]))

    def test_manifest_ignores_entries_outside_the_watched_root_or_without_provenance(self):
        w = self.w
        self.add()
        identity = w.watcher.roots[str(self.music)]
        self.assertEqual(identity["ino"], folder(self.music)[1]["ino"])
        records = [DEMO, str(self.root / "wrong.mp3"), str(self.music / "new.mp3"), "//invalid.mp3"]
        w.s["library"] = records.copy()
        w.library_paths = set(records)
        self.index.parent.mkdir(exist_ok=True)
        entries = {
            records[1]: [identity["token"], 0, 0, 0, 0, 0],
            records[2]: ["not a known root", 0, 0, 0, 0, 0],
            records[3]: [identity["token"], 0, 0, 0, 0, 0],
        }
        self.index.write_text('{"version":1,"count":3}\n' + json.dumps(entries))
        self.assertEqual(observations(self.index), entries)
        self.scan()
        self.assertEqual(w.watcher.missing, [])
        self.assertEqual(w.s["library"], records)

    def test_watched_new_song_enters_smart_view_once_after_restart(self):
        w = self.w
        self.add()
        self.scan()
        w.watcher.preferences(True, 0)
        new = str(self.music / "new.mp3")
        w.rate([new], 4)
        w.s["playlists"]["Snapshot"] = [DEMO]
        w.save()
        self.track("new.mp3")
        w = self.reopen()
        w.switch("Library")
        w.library_bar.picker.use(("preset", "Liked but overlooked"))
        wait_for(lambda: w.watcher.status == "Scan complete")
        self.assertEqual([w.collection()[i] for i in w.visible], [new])
        self.scan()
        self.assertEqual([w.collection()[i] for i in w.visible], [new])
        w.count_play(new)
        wait_for(lambda: not w.visible)
        self.assertEqual(w.s["playlists"]["Snapshot"], [DEMO])
        self.assertEqual(w.queue, [DEMO])

    def test_play_count_and_rating_arriving_during_scan_are_preserved(self):
        w = self.w
        self.add()
        fresh = self.track("new.mp3")
        staged, complete = Event(), Event()
        original = FolderScan.prepare_index

        def pause(job):
            original(job)
            staged.set()
            complete.wait(4)

        with patch.object(FolderScan, "prepare_index", pause):
            self.assertTrue(w.watcher.request())
            try:
                wait_for(staged.is_set)
                w.rate([fresh], 4)
                w.count_play(fresh)
            finally:
                complete.set()
            wait_for(lambda: not w.watcher.busy)
        self.assertEqual(w.watcher.status, "Scan complete")
        self.assertEqual(w.s["ratings"][fresh], 4)
        self.assertEqual(w.s["statistics"][fresh]["plays"], 1)
        self.assertIn("added", w.s["statistics"][fresh])
        self.assertIn("updated", w.s["statistics"][fresh])
        self.assertEqual(w.lookup.durations[fresh], w.lookup[fresh]["length"])
        w.switch("Library")
        w.search.setText("new.mp3")
        self.assertEqual(w.visible, [1])

    def test_truncated_index_cannot_supply_a_partial_missing_list(self):
        self.add()
        song = self.track("one.mp3")
        self.scan()
        lines = self.index.read_text().splitlines()
        self.assertEqual(json.loads(lines[0]), {"version": 1, "count": 1})
        self.index.write_text('{"version":1,"count":2}\n' + lines[1] + "\n")
        Path(song).unlink()
        self.assertEqual(observations(self.index), {})
        self.scan()
        self.assertFalse(self.w.watcher.missing)
        self.assertIn(song, self.w.library_paths)

    def test_incomplete_scan_ignores_a_replaced_or_unwritable_index(self):
        self.add()
        song = self.track("one.mp3")
        self.index.mkdir(parents=True)
        self.scan(expected="Scan incomplete")
        self.assertNotIn(song, self.w.library_paths)
        self.assertNotIn(song, self.w.lookup)
        self.assertEqual(list(self.index.parent.glob(".watch-*")), [])
        self.index.rmdir()
        self.scan()
        self.assertIn(song, self.w.library_paths)
