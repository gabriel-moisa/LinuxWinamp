"""Profile data and library workflows shared by regular and Classic windows."""

import os
import subprocess
import time
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import patch

from PyQt6.QtCore import QPoint, QRect, Qt, QTimer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QCheckBox, QDialogButtonBox, QMenu, QMessageBox, QSpinBox

from columns import FIELDS
from dialogs import PlayerDialog
from library import inspect_streams
from listening import Listening
from media import DEMO
from state import defaults, snapshot, validate
from test_linuxwinamp import WindowCase, wait_for


class TestLibraryState(unittest.TestCase):
    def test_statistics_validate_and_snapshot_by_value(self):
        state = validate(
            {
                "statistics": {
                    DEMO: {"plays": 2, "last_played": 1700000000, "added": 0, "updated": True},
                    "bad": {"last_played": 10**50, "plays": 2.5, "unexpected": 3},
                    "invalid": [3],
                    "": {"plays": 2},
                },
                "count_seconds": -1,
                "count_percent": 125,
            }
        )
        self.assertEqual(state["count_seconds"], 1)
        self.assertEqual(state["count_percent"], 100)
        saved = snapshot(state)
        state["statistics"][DEMO]["plays"] += 1
        self.assertEqual(saved["statistics"], {DEMO: {"plays": 2, "last_played": 1700000000}})
        self.assertEqual(validate({"history": [DEMO]})["statistics"], {})

    def test_ratings_require_a_valid_source_and_whole_stars(self):
        self.assertEqual(validate({"history": [DEMO], "favorites": [DEMO]})["ratings"], {})
        self.assertEqual(validate({"ratings": []})["ratings"], {})
        raw = {
            "ratings": {
                DEMO: 1,
                "second": 5,
                "": 4,
                "a\0b": 2,
                "zero": 0,
                "six": 6,
                "float": 2.0,
                "bool": True,
                "string": "4",
            }
        }
        state = validate(raw)
        saved = snapshot(state)
        state["ratings"].clear()
        self.assertEqual(saved["ratings"], {DEMO: 1, "second": 5})


class TestLibraryImport(WindowCase):
    def test_import_only_keeps_queue_selection_position_and_pause(self):
        w = self.w
        w.queue[:] = [DEMO, DEMO]
        w.start(1)
        wait_for(lambda: w.engine.position > 0.1)
        w.toggle()
        QTest.qWait(250)
        w.select_rows([0])
        before = (w.index, w.engine.current, w.engine.position, w.serial)
        folder = self.root / "music"
        folder.mkdir()
        song = folder / "test.mp3"
        song.write_bytes(Path(DEMO).read_bytes())
        (folder / "other.txt").write_text("skip")
        with patch.object(w, "exec_menu") as show:
            w.add_menu()
        menu = show.call_args.args[0]
        submenu = next(a.menu() for a in menu.actions() if a.text() == "Add to library")
        with patch("linuxwinamp.QFileDialog.getExistingDirectory", return_value=str(folder)):
            submenu.actions()[1].trigger()
            wait_for(lambda: not w.workers)
        with patch(
            "linuxwinamp.QFileDialog.getOpenFileNames", return_value=([str(song), DEMO], "")
        ):
            submenu.actions()[0].trigger()
            wait_for(lambda: not w.workers)
        self.assertEqual(w.view, "Queue")
        self.assertEqual(w.queue, [DEMO, DEMO])
        self.assertEqual(w.selected(), [0])
        self.assertEqual((w.index, w.engine.current, w.engine.position, w.serial), before)
        self.assertEqual(w.engine.state, "Paused")
        self.assertEqual(w.s["library"], [DEMO, str(song)])
        self.assertIn("added", w.s["statistics"][str(song)])
        self.assertEqual(self.reopen().s["library"], [DEMO, str(song)])

    def test_import_only_cannot_start_playback_or_replace_a_named_list(self):
        w = self.w
        w.name_playlist("Other", [DEMO])
        src = str(self.root / "unit.flac")
        Path(src).write_bytes(Path(DEMO).read_bytes())
        w.add([src, src], True, replace=True, playlist="Other", library_only=True)
        wait_for(lambda: not w.workers)
        self.assertEqual(w.queue, [DEMO])
        self.assertEqual(w.collection(), [DEMO])
        self.assertEqual(w.s["library"], [DEMO, src])
        self.assertEqual(w.engine.state, "Stopped")


class TestBrowser(WindowCase):
    def select(self, field, value):
        bar = self.w.library_bar
        bar.combos[field].setCurrentIndex(bar.choices[field].index(value))

    def fixture(self):
        w = self.w
        rows = [str(self.root / f"{n}.mp3") for n in range(5)]
        w.s["library"] = rows
        w.library_paths = set(rows)
        for n, (genre, artist, album) in enumerate(
            [
                ("Jazz", "B", "Two"),
                ("Jazz", "Á", "First"),
                ("Jazz", "Á", "Second"),
                ("Rock", "A", "First"),
                ("", "", ""),
            ]
        ):
            w.lookup[rows[n]] = dict(
                w.info(), title=f"Track {n}", artist=artist, genre=genre, album=album, length=10 + n
            )
        w.switch("Library")
        return rows

    def test_linked_browser_search_reset_and_hidden_rows(self):
        w = self.w
        tracks = self.fixture()
        bar = w.library_bar
        self.assertTrue(bar.isVisible())
        self.select("genre", "Jazz")
        self.assertEqual(list(w.visible), [0, 1, 2])
        self.assertEqual(bar.choices["artist"], [None, "Á", "B"])
        self.select("artist", "Á")
        self.assertEqual(bar.choices["album"], [None, "First", "Second"])
        self.assertEqual(w.visible_seconds, 23)
        self.select("album", "Second")
        self.assertEqual(w.visible, [2])
        self.assertEqual(w.visible_seconds, 12)
        w.search.setText("Track 1")
        self.assertEqual(w.visible, [])
        self.assertEqual(w.empty.text(), w.t("No results"))
        w.search.clear()
        w.s["lang"] = "ro"
        w.build()
        self.assertEqual(bar.combos["artist"].currentText(), "Á")
        self.assertEqual(bar.combos["genre"].itemText(0), w.t("All genres"))
        with patch.object(w, "confirm_removal") as confirm:
            w.clear_list()
            confirm.assert_called_once_with([2], "Remove results")
        self.select("genre", "Rock")
        self.assertIsNone(bar.values["artist"])
        self.assertIsNone(bar.values["album"])
        self.assertEqual(w.visible, [3])
        w.switch("Queue")
        self.assertFalse(bar.isVisible())
        self.assertEqual(list(w.visible), [0])
        w.switch("Library")
        self.assertEqual(w.visible, [3])
        w.lookup[tracks[3]] = dict(w.info(), genre="Other")
        w.refresh_background()
        self.assertEqual(w.visible, [])
        self.assertEqual(bar.values["genre"], "Rock")
        bar.reset.click()
        self.assertEqual(list(w.visible), list(range(5)))
        self.select("genre", "")
        self.assertEqual(w.visible, [4])

    def test_browser_reuses_earlier_filters_until_rows_change(self):
        w = self.w
        rows = self.fixture()
        bar = w.library_bar
        self.select("kind", "audio")
        with patch.object(bar, "by_kind", wraps=bar.by_kind) as inspect:
            self.select("genre", "Jazz")
            self.select("artist", "Á")
            self.select("album", "Second")
            w.refresh()
            inspect.assert_not_called()
            self.assertEqual(w.visible, [2])
            rows.insert(0, rows.pop())
            w.refresh()
            self.assertEqual(w.visible, [3])
            inspect.assert_called_once()
            self.assertEqual(w.visible_seconds, 12)
            self.select("album", None)
            self.assertEqual(w.visible, [2, 3])
            self.select("artist", None)
            self.assertEqual(w.visible, [1, 2, 3])
            self.select("genre", None)
            self.assertEqual(w.visible, list(range(5)))
        self.select("genre", "Jazz")
        self.select("artist", "B")
        bar.clear()
        self.assertTrue(all(c.currentIndex() == 0 for c in bar.combos.values()))
        self.assertFalse(w.filtered())

    def test_library_minimum_size_keeps_a_whole_track_visible(self):
        w = self.w
        self.fixture()
        w.s["columns"] = ["title", "artist", "album", "rating", "plays", "last_played"]
        w.refresh()
        w.resize(540, 460)
        QTest.qWait(70)
        self.assertGreaterEqual(w.table.viewport().height(), w.table.rowHeight(0))

    def make_mp4(self, name, contents):
        path = self.root / name
        args = [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=500:duration=0.5",
        ]
        if contents != "audio":
            args += [
                "-f",
                "lavfi",
                "-i",
                "testsrc2=size=160x96:rate=25:duration=0.5",
                "-map",
                "0:a",
                "-map",
                "1:v",
            ]
            if contents == "cover":
                args += ["-c:v", "mjpeg", "-frames:v", "1", "-disposition:v", "attached_pic"]
            else:
                args += ["-c:v", "mpeg4"]
        subprocess.run([*args, "-threads", "1", "-c:a", "aac", str(path)], check=True, timeout=10)
        return str(path)

    def test_stream_types_cover_art_and_cached_detection_after_restart(self):
        w = self.w
        audio = self.make_mp4("audio.mp4", "audio")
        cover = self.make_mp4("cover.mp4", "cover")
        video = self.make_mp4("video.mp4", "video")
        url = "https://radio.example/station.mp4"
        with patch("library.inspect_streams", wraps=inspect_streams) as probe:
            w.add([audio, cover, video, url], library_only=True)
            wait_for(lambda: not w.workers)
            w.switch("Library")
            probe.assert_not_called()
            self.select("kind", "audio")
            wait_for(lambda: w.library_bar.scan is None)
            self.assertCountEqual([c.args[0] for c in probe.call_args_list], [audio, cover, video])
            self.assertEqual([w.collection()[i] for i in w.visible], [DEMO, audio, cover])
            self.select("kind", "video")
            self.assertEqual([w.collection()[i] for i in w.visible], [video])
            self.select("kind", "stream")
            self.assertEqual([w.collection()[i] for i in w.visible], [url])
        with patch("library.inspect_streams", return_value="") as probe:
            w = self.reopen()
            wait_for(lambda: w.restorer is None)
            w.switch("Library")
            self.select("kind", "video")
            wait_for(lambda: w.library_bar.scan is None)
            self.assertEqual([w.collection()[i] for i in w.visible], [video])
            probe.assert_not_called()
        Path(video).write_bytes(Path(audio).read_bytes())
        w.add([video], library_only=True)
        wait_for(lambda: not w.workers and w.library_bar.scan is None)
        self.assertEqual(w.visible, [])
        self.select("kind", "audio")
        self.assertIn(video, [w.collection()[i] for i in w.visible])

    def test_type_results_cannot_override_new_tags_or_reset_another_view(self):
        w = self.w
        item = self.root / "unknown.mp4"
        item.touch()
        src = str(item)
        w.s["library"].append(src)
        w.lookup[src] = dict(w.info(), title="Old")
        w.switch("Library")
        started = Event()
        proceed = Event()

        def delayed_probe(path):
            started.set()
            proceed.wait(4)
            return "video"

        with patch("library.inspect_streams", side_effect=delayed_probe):
            self.select("kind", "video")
            try:
                wait_for(started.is_set)
                w.lookup[src] = dict(w.info(), title="New", media_kind="audio")
                w.switch("Queue")
                w.table.selectAll()
                w.search.setText("midnight")
            finally:
                proceed.set()
            wait_for(lambda: w.library_bar.scan is None)
        self.assertEqual(w.view, "Queue")
        self.assertEqual(w.search.text(), "midnight")
        self.assertEqual(w.lookup[src]["media_kind"], "audio")
        w.switch("Library")
        self.assertEqual(w.visible, [])
        self.select("kind", "audio")
        self.assertEqual(len(w.visible), 2)

    def test_browser_and_columns_in_a_classic_library(self):
        w = self.w
        self.fixture()
        w.set_skin(self.classic_skin())
        w.desk.library()
        wait_for(w.library_bar.isVisible)
        self.select("genre", "Jazz")
        self.select("artist", "B")
        self.assertEqual(w.visible, [0])
        self.assertEqual(w.queue, [DEMO])
        w.library_bar.reset.click()
        self.assertEqual(len(w.visible), 5)


class TestListening(unittest.TestCase):
    def test_time_and_percentage_boundaries(self):
        for duration, seconds, percent, threshold in (
            (0, 30, 50, 30),
            (10, 30, 50, 5),
            (10, 8, 0, 8),
            (180, 10, 50, 10),
            (6, 30, 100, 6),
        ):
            for delta in (-0.001, 0, 0.001):
                with self.subTest(duration=duration, delta=delta):
                    settings = defaults() | {"count_seconds": seconds, "count_percent": percent}
                    clock = Listening(DEMO, settings)
                    clock.restart(0)
                    t = threshold + delta
                    self.assertEqual(clock.advance(t, t, duration), delta >= 0)
                    if delta >= 0:
                        self.assertFalse(clock.advance(t + 1, t + 1, duration))

    def test_only_progress_between_running_clock_samples_counts(self):
        clock = Listening(DEMO, defaults() | {"count_seconds": 3})
        clock.restart(0)
        self.assertFalse(clock.advance(2, 0, 120))  # startup
        self.assertFalse(clock.advance(3, 1, 120))
        self.assertFalse(clock.advance(12, 1, 120))  # buffering
        clock.restart()
        self.assertFalse(clock.advance(19, 110, 120))  # seek forward
        self.assertFalse(clock.advance(20, 111, 120))
        self.assertEqual(clock.elapsed, 2)
        clock.restart()
        self.assertFalse(clock.advance(350, 1, 120))  # replay a section
        self.assertTrue(clock.advance(351, 2, 120))

    def test_stream_discontinuity_and_reconnect_do_not_create_new_plays(self):
        clock = Listening("https://radio.example/live", defaults() | {"count_seconds": 2})
        self.assertFalse(clock.advance(10, 500, 0))
        self.assertFalse(clock.advance(11, 501, 0))
        self.assertFalse(clock.advance(11.5, 8000, 0))
        self.assertEqual(clock.elapsed, 1)
        clock.restart()
        self.assertFalse(clock.advance(200, 1, 0))
        self.assertTrue(clock.advance(201, 2, 0))
        clock.restart()
        self.assertFalse(clock.advance(250, 1, 0))
        self.assertFalse(clock.advance(252, 3, 0))

    def test_disabled_tracking_is_not_retroactive(self):
        settings = defaults() | {"remember_streams": False}
        clock = Listening("https://radio.example/live", settings)
        settings["remember_streams"] = True
        clock.restart(0)
        self.assertFalse(clock.advance(31, 31, 0))
        local = Listening(DEMO, settings)
        local.restart(0)
        self.assertTrue(local.advance(31, 31, 0))


class TestPlayHistory(WindowCase):
    def test_statistics_columns_on_a_short_screen_keep_the_buttons_visible(self):
        area = QRect(0, 0, 640, 430)
        w = self.w
        measurements = []

        def inspect():
            dialog = self.app.activeModalWidget()
            try:
                fields = dialog.form
                buttons = dialog.findChild(QDialogButtonBox)
                last = fields.findChild(QCheckBox, "updated")
                fields.reveal_field(None, last)
                pos = last.mapTo(fields.viewport(), QPoint())
                measurements.extend(
                    [
                        dialog.height() < area.height(),
                        dialog.rect().contains(buttons.geometry()),
                        not fields.isAncestorOf(buttons),
                        fields.verticalScrollBar().maximum() > 0,
                        fields.viewport().rect().contains(QRect(pos, last.size())),
                    ]
                )
            finally:
                dialog.reject()

        with patch.object(PlayerDialog, "work_area", return_value=area):
            QTimer.singleShot(100, inspect)
            w.choose_columns()
        self.assertEqual(measurements, [True] * 5)

    def test_library_removal_drops_dates_but_keeps_rating_and_play_count(self):
        w = self.w
        w.switch("Library")
        w.update_library_date(DEMO, 20, added=True)
        w.rate([DEMO], 3)
        w.count_play(DEMO)
        w.remove([0])
        self.assertEqual(w.s["library"], [])
        self.assertEqual(w.s["ratings"][DEMO], 3)
        self.assertEqual(set(w.s["statistics"][DEMO]), {"plays", "last_played"})

    def test_local_import_reimport_tag_edits_and_unknown_dates(self):
        w = self.w
        path = self.root / "song.mp3"
        path.write_bytes(Path(DEMO).read_bytes())
        src = str(path)
        with patch("player.time", return_value=1750000000):
            w.add([src, DEMO])
            wait_for(lambda: not w.workers)
        records = w.s["statistics"]
        self.assertEqual(records[src], {"added": 1750000000, "updated": 1750000000})
        self.assertNotIn("added", records[DEMO])
        with patch("player.time", return_value=1750000001):
            w.add([src])
            wait_for(lambda: not w.workers)
        self.assertEqual(records[src]["updated"], 1750000001)
        with patch("linuxwinamp.time", return_value=1750000002):
            w.tags_saved(src, w.info(src))
        self.assertEqual(records[src], {"added": 1750000000, "updated": 1750000002})
        self.assertEqual(self.reopen().s["statistics"], records)

    def test_pause_resume_seek_and_duplicate_starts(self):
        w = self.w
        w.s.update(count_seconds=1, count_percent=0)
        w.queue[:] = [DEMO, DEMO]
        w.start(0)
        wait_for(lambda: w.s["history"] == [DEMO])
        w.engine.seek(12)
        wait_for(lambda: not w.engine.seek_pending)
        w.toggle()
        QTest.qWait(1200)
        self.assertNotIn(DEMO, w.s["statistics"])
        w.toggle()
        wait_for(lambda: w.s["statistics"].get(DEMO, {}).get("plays") == 1)
        w.engine.seek(1)
        QTest.qWait(1200)
        self.assertEqual(w.s["statistics"][DEMO]["plays"], 1)
        w.start(1)
        w.hide()
        wait_for(lambda: w.s["statistics"][DEMO]["plays"] == 2)
        self.assertEqual(w.s["history"], [DEMO])
        w.engine.stop()
        w.engine.progress.emit(600, 600)
        self.assertEqual(self.reopen().s["statistics"][DEMO]["plays"], 2)

    def test_both_decks_can_qualify_during_a_crossfade(self):
        path = self.root / "second.mp3"
        path.write_bytes(Path(DEMO).read_bytes())
        w = self.w
        w.s.update(count_seconds=1, count_percent=0)
        w.queue[:] = [DEMO, str(path)]
        w.start(0)
        wait_for(lambda: w.engine.position > 0.25)
        w.start(1, fade=2)
        wait_for(lambda: w.engine.position > 0.1)
        w.toggle()
        QTest.qWait(1100)
        self.assertFalse(w.s["statistics"])
        w.toggle()
        wait_for(lambda: len(w.s["statistics"]) == 2)
        self.assertIsNotNone(w.engine.outgoing)
        self.assertEqual([w.s["statistics"][src]["plays"] for src in w.queue], [1, 1])

    def test_statistics_survive_history_clear_and_date_uses_local_time(self):
        w = self.w
        w.rate([DEMO], 5)
        w.s["history"].append(DEMO)
        w.s["columns"] = ["title", "plays", "last_played"]
        with patch("player.time", return_value=1700000000):
            w.count_play(DEMO)
        w.switch("History")
        with patch("linuxwinamp.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes):
            w.clear_list()
        self.assertEqual(w.s["history"], [])
        w = self.reopen()
        w.switch("Library")
        model = w.table.model()
        self.assertEqual(model.index(0, FIELDS.index("plays")).data(), "1")
        index = model.index(0, FIELDS.index("last_played"))
        try:
            for zone, expected in (("UTC0", "2023-11-14 22:13"), ("EET-2", "2023-11-15 00:13")):
                with patch.dict(os.environ, TZ=zone):
                    time.tzset()
                    self.assertEqual(index.data(), expected)
        finally:
            time.tzset()
        with patch("linuxwinamp.QMessageBox.question", return_value=QMessageBox.StandardButton.No):
            w.confirm_reset_statistics()
        self.assertEqual(w.s["statistics"][DEMO]["plays"], 1)
        with patch("linuxwinamp.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes):
            w.confirm_reset_statistics()
        self.assertEqual(w.s["statistics"], {})
        self.assertEqual(w.s["ratings"], {DEMO: 5})

    def test_privacy_controls_ignore_disabled_playback(self):
        w = self.w

        def disable(dialog, layout):
            for name in ("remember_files", "remember_streams"):
                dialog.findChild(QCheckBox, name).click()
            seconds = dialog.findChild(QSpinBox, "count_seconds")
            self.assertFalse(seconds.isEnabled())
            seconds.setValue(1)
            dialog.findChild(QSpinBox, "count_percent").setValue(0)
            return True

        with patch.object(w, "accept_dialog", side_effect=disable):
            w.preferences()
        w.play()
        wait_for(lambda: w.engine.position > 1.1)
        w = self.reopen()
        self.assertEqual(w.s["count_seconds"], 1)
        self.assertFalse(w.s["remember_files"] or w.s["remember_streams"])
        self.assertFalse(w.s["history"] or w.s["statistics"])
        w.option("remember_files", True)
        w.play()
        wait_for(lambda: w.s["history"] == [DEMO])
        w.option("remember_files", False)
        w.option("remember_files", True)
        wait_for(lambda: w.engine.position > 1.1)
        self.assertFalse(w.s["statistics"])

    def test_relocation_asks_before_merging_counts(self):
        w = self.w
        old = str(self.root / "missing.mp3")
        w.queue[:] = [old]
        w.s["statistics"] = {
            old: {"added": 10, "last_played": 20, "plays": 3},
            DEMO: {"added": 12, "last_played": 15, "plays": 2},
        }
        with patch.object(w, "confirm_merge_plays", return_value=False):
            w.relocate(old, DEMO)
        self.assertEqual(w.queue, [old])
        with patch.object(w, "confirm_merge_plays", return_value=True):
            w.relocate(old, DEMO)
        self.assertEqual(w.s["statistics"], {DEMO: {"added": 10, "last_played": 20, "plays": 5}})


class TestRatings(WindowCase):
    def test_enter_on_a_column_checkbox_commits_instead_of_resetting_the_form(self):
        w = self.w
        defaults = []

        def select_stars():
            dialog = self.app.activeModalWidget()
            try:
                box = dialog.findChild(QDialogButtonBox)
                defaults.extend(btn.text() for btn in box.buttons() if btn.isDefault())
                checkbox = dialog.findChild(QCheckBox, "rating")
                checkbox.setFocus()
                QTest.keyClick(checkbox, Qt.Key.Key_Space)
                QTest.keyClick(checkbox, Qt.Key.Key_Return)
            finally:
                if dialog.isVisible():
                    dialog.reject()

        QTimer.singleShot(60, select_stars)
        w.choose_columns()
        self.assertEqual(defaults, [w.t("Save")])
        self.assertIn("rating", w.s["columns"])

    def test_enter_cannot_save_an_empty_column_set_and_escape_keeps_the_old_list(self):
        w = self.w
        previous = w.s["columns"].copy()
        observed = []

        def clear():
            dialog = self.app.activeModalWidget()
            try:
                for field in FIELDS:
                    dialog.findChild(QCheckBox, field).setChecked(False)
                checkbox = dialog.findChild(QCheckBox, "hide_empty_columns")
                checkbox.setFocus()
                QTest.keyClick(checkbox, Qt.Key.Key_Enter)
                observed.append(dialog.isVisible())
                QTest.keyClick(checkbox, Qt.Key.Key_Escape)
            finally:
                if dialog.isVisible():
                    dialog.reject()

        QTimer.singleShot(60, clear)
        w.choose_columns()
        self.assertEqual(observed, [True])
        self.assertEqual(w.s["columns"], previous)

    def test_ratings_persist_separately_from_tags_and_favorites(self):
        track = self.root / "my own copy.mp3"
        original = Path(DEMO).read_bytes()
        track.write_bytes(original)
        src = str(track)
        w = self.w
        w.add([src], replace=True)
        wait_for(lambda: not w.workers)
        w.favorite(DEMO)
        for value in (1, 3, 5):
            w.rate([src], value)
            self.assertEqual(w.s["ratings"], {src: value})
        w = self.reopen()
        self.assertEqual(w.s["ratings"], {src: 5})
        self.assertEqual(w.s["favorites"], [DEMO])
        w.rate([src], 0)
        self.assertEqual(self.reopen().s["ratings"], {})
        self.assertEqual(track.read_bytes(), original)
        self.assertEqual(self.w.s["favorites"], [DEMO])

    def test_stars_follow_selected_occurrences_and_playback_when_sorting(self):
        w = self.w
        other = "https://radio.example/second"
        w.queue[:] = [DEMO, other, DEMO]
        w.s["columns"] = ["title", "rating"]
        w.refresh()
        col = FIELDS.index("rating")
        self.assertTrue(w.table.isColumnHidden(col))
        w.start(2)
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        w.select_rows([2])
        w.rate([DEMO], 3)
        self.assertEqual(w.selected(), [2])
        self.assertFalse(w.table.isColumnHidden(col))
        model = w.table.model()
        self.assertEqual([model.index(i, col).data() for i in range(3)], ["★★★", "—", "★★★"])
        self.assertIn("3/5", model.index(0, col).data(Qt.ItemDataRole.AccessibleTextRole))
        self.assertEqual(model.index(1, col).data(Qt.ItemDataRole.ToolTipRole), "Unrated")
        w.sort(col)
        self.assertEqual(w.queue, [other, DEMO, DEMO])
        self.assertEqual((w.index, w.selected()), (2, [2]))
        w.sort(col)
        self.assertEqual(w.queue, [DEMO, DEMO, other])
        self.assertEqual((w.index, w.selected()), (1, [1]))
        self.assertIs(w.engine.current, deck)
        w.name_playlist("Test", [DEMO, other])
        self.assertEqual(model.index(0, col).data(), "★★★")
        w.switch("Library")
        self.assertEqual(model.index(0, col).data(), "★★★")
        w.rate([DEMO], 0)
        self.assertTrue(w.table.isColumnHidden(col))
        self.assertEqual(w.engine.state, "Playing")

    def test_rating_commands_use_the_captured_tracks_in_both_editors(self):
        w = self.w
        other = "https://radio.example/second"
        w.queue[:] = [DEMO, other, DEMO]
        w.refresh()
        w.rate([other], 1)
        w.table.selectAll()
        with patch.object(w, "exec_menu") as show:
            w.row_menu()
        menu = show.call_args.args[0]
        rating = next(action.menu() for action in menu.actions() if action.text() == "Rating")
        self.assertFalse(any(action.isChecked() for action in rating.actions()))
        w.switch("Library")
        rating.popup(w.mapToGlobal(w.rect().center()))
        QTest.mouseClick(
            rating,
            Qt.MouseButton.LeftButton,
            pos=rating.actionGeometry(rating.actions()[4]).center(),
        )
        self.assertEqual(w.s["ratings"], {DEMO: 4, other: 4})
        w.set_skin(self.classic_skin())
        panel = w.desk.panels["playlist"]
        with patch.object(w, "exec_menu") as show:
            panel.row_menu(0, keyboard=True)
        menu = show.call_args.args[0]
        rating = next(action.menu() for action in menu.actions() if action.text() == "Rating")
        self.assertTrue(rating.actions()[4].isChecked())
        rating.popup(w.mapToGlobal(w.rect().center()))
        QTest.keyClick(rating, Qt.Key.Key_0)
        wait_for(lambda: DEMO not in w.s["ratings"])
        self.assertEqual(w.s["ratings"], {other: 4})
        self.assertEqual(w.s["favorites"], [])

    def test_rating_only_columns_handle_a_lazy_station_and_a_language_change(self):
        w = self.w
        src = "https://radio.example/listen"
        w.s["columns"] = ["rating"]
        w.s["station_names"][src] = "Station"
        w.name_playlist("Radio", [src])
        col = FIELDS.index("rating")
        self.assertEqual(w.table.anchor, 1)
        w.rate([src], 2)
        self.assertEqual(w.table.anchor, col)
        self.assertEqual(w.table.model().index(0, col).data(), "★★")
        w.s.update(lang="ro", hide_empty_columns=False)
        w.build()
        menu = QMenu()
        w.add_rating_menu(menu, [src])
        self.assertEqual(menu.actions()[0].text(), w.t("Rating"))
        w.rate([src], 0)
        self.assertEqual(
            w.table.model().index(0, col).data(Qt.ItemDataRole.ToolTipRole), w.t("Unrated")
        )
        self.assertNotIn(src, w.lookup.data)

    def test_relocation_keeps_rating_and_allows_cancellation_of_a_conflict(self):
        w = self.w
        old = str(self.root / "missing.mp3")
        w.queue[:] = [old, old]
        w.rate([old], 4)
        w.rate([DEMO], 2)
        with patch.object(w, "choose_rating", return_value=None):
            w.relocate(old, DEMO)
        self.assertEqual(w.queue, [old, old])
        self.assertEqual(w.s["ratings"], {old: 4, DEMO: 2})
        with patch.object(w, "choose_rating", return_value=4):
            w.relocate(old, DEMO)
        self.assertEqual(w.queue, [DEMO, DEMO])
        self.assertEqual(w.s["ratings"], {DEMO: 4})
        w.rate([DEMO], 0)
        w.rate([old], 1)
        w.queue[:] = [old]
        w.relocate(old, DEMO)
        self.assertEqual(self.reopen().s["ratings"], {DEMO: 1})

    def test_conflict_dialog_offers_both_ratings_and_defaults_to_cancel(self):
        w = self.w
        defaults = []
        for result in (None, 1, 5):

            def choose(result=result):
                dialog = self.app.activeModalWidget()
                defaults.append(dialog.standardButton(dialog.defaultButton()))
                if result is None:
                    QTest.keyClick(dialog, Qt.Key.Key_Escape)
                    return
                button = next((b for b in dialog.buttons() if f"{result}/5" in b.text()), None)
                if button:
                    button.click()
                else:
                    dialog.reject()

            QTimer.singleShot(50, choose)
            self.assertEqual(w.choose_rating(1, 5), result)
        self.assertEqual(defaults, [QMessageBox.StandardButton.Cancel] * 3)

    def test_rating_sort_preserves_hidden_rows_and_keeps_stations_lazy(self):
        w = self.w
        urls = [f"https://radio.example/{i}" for i in range(6000)]
        w.s["station_names"].update({src: f"Station {i}" for i, src in enumerate(urls)})
        w.s["station_names"][urls[1]] = "Match A"
        w.s["station_names"][urls[-2]] = "Match B"
        w.s["columns"] = ["title", "rating"]
        w.name_playlist("Stations", urls)
        w.rate([urls[1]], 5)
        w.search.setText("Match")
        wait_for(lambda: len(w.visible) == 2)
        w.sort(FIELDS.index("rating"))
        expected = urls.copy()
        expected[1], expected[-2] = expected[-2], expected[1]
        self.assertEqual(w.collection(), expected)
        self.assertTrue(set(urls).isdisjoint(w.lookup.data))
        with self.assertRaises(ValueError):
            w.rate([urls[1]], True)
        self.assertEqual(w.s["ratings"], {urls[1]: 5})
