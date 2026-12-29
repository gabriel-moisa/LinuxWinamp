"""Acceptance tests for live views, typed comparisons and the rule editor."""

import unittest
from copy import deepcopy
from datetime import date
from pathlib import Path
from unittest.mock import patch

from PyQt6.QtCore import QRect, Qt, QTimer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QMessageBox

from columns import FIELDS
from languages import LANGS
from media import DEMO
from player import TrackIndex
from smart import PRESETS, argument, evaluate, group, rule, valid_view, view
from smart_dialog import SmartEditor
from state import defaults, snapshot, validate
from test_linuxwinamp import WindowCase, wait_for

NOW = 1776000000
DAY = 86400


class SmartRules(unittest.TestCase):
    def setUp(self):
        self.rows = ["/one.mp3", "/two.mp3", "/three.mp3", "/four.mp3"]
        self.lookup = TrackIndex({})
        for i, src in enumerate(self.rows):
            self.lookup[src] = {
                "title": ['A "quoted" title', "Two", "Three", "Four"][i],
                "artist": ["Léa", "Kim", "Kim", ""][i],
                "album": ["Moon", "Moon", "Sun", ""][i],
                "length": [260, 270.88, 3600, 0][i],
                "genre": "",
                "date": ["2024-06", "2021", "unknown", ""][i],
                "tracknumber": ["9/12", "10/12", "", ""][i],
                "fmt": "MP3",
                "bitrate": 256,
            }
        a, b, c, _ = self.rows
        self.s = defaults()
        self.s.update(
            ratings={a: 3, b: 4, c: 5},
            statistics={
                a: {"plays": 10, "last_played": NOW - 30 * DAY, "added": NOW - 90 * DAY},
                b: {"plays": 9, "last_played": NOW - 31 * DAY, "added": NOW - DAY},
                c: {"added": NOW},
            },
        )

    def hits(self, spec, now=NOW, order=None):
        self.assertTrue(valid_view(spec))
        return evaluate(spec, self.rows, range(4), self.lookup, self.s, now, order)

    def check(self, field, op, value, expected):
        self.assertEqual(self.hits(view(group(rule(field, op, value)))), expected)

    def test_presets_empty_and_populated(self):
        for name, result in {
            "Unrated": [3],
            "Most played": [0, 1],
            "Recently added": [2, 1],
            "Never played": [2, 3],
            "Recently played": [0],
            "Liked but overlooked": [2, 1],
        }.items():
            with self.subTest(name=name):
                spec = PRESETS[name]
                self.assertEqual(self.hits(spec), result)
                self.assertEqual(evaluate(spec, [], [], self.lookup, self.s, NOW), [])
        self.assertEqual(self.hits(PRESETS["Most played"], order=("plays", False)), [1, 0])

    def test_and_or_negated_groups_and_rules(self):
        artists = group(rule("artist", "eq", "Lea"), rule("artist", "eq", "KIM"), mode="any")
        moon = group(rule("album", "eq", "Moon"))
        self.assertEqual(self.hits(view(artists, moon)), [0, 1])
        moon["negate"] = True
        self.assertEqual(self.hits(view(artists, moon)), [2])
        self.assertEqual(self.hits(view(artists, moon, mode="any")), [0, 1, 2, 3])
        artists["rules"][0]["negate"] = True
        self.assertEqual(self.hits(view(artists)), [1, 2, 3])
        self.assertEqual(self.hits(view(artists, dict(artists, negate=True))), [])

    def test_numeric_fields_and_duration(self):
        self.check("plays", "lt", "10", [1, 2, 3])
        self.check("plays", "ge", "9", [0, 1])
        self.check("length", "gt", "4:30", [2])
        self.check("length", "eq", "04:30", [1])
        self.check("length", "eq", "270", [1])
        self.check("length", "eq", "1:00:00", [2])
        self.check("year", "gt", "2022", [0])
        self.check("tracknumber", "le", "9", [0])
        self.check("tracknumber", "empty", "", [2, 3])
        self.check("bitrate", "eq", "256", [0, 1, 2, 3])
        self.check("rating", "ge", "4", [1, 2])

    def test_dates_are_local_and_include_the_exact_cutoff(self):
        self.check("last_played", "older", "30", [1])
        self.check("last_played", "within", "30", [0])
        self.check("last_played", "empty", "", [2, 3])
        self.check("added", "eq", date.fromtimestamp(NOW).isoformat(), [2])
        self.check("added", "lt", date.fromtimestamp(NOW).isoformat(), [0, 1])
        self.check("added", "gt", date.fromtimestamp(NOW - DAY).isoformat(), [2])
        spec = PRESETS["Liked but overlooked"]
        self.s["statistics"][self.rows[2]].update(plays=1, last_played=NOW)
        self.assertEqual(self.hits(spec), [1])
        self.assertEqual(self.hits(spec, NOW + 30 * DAY), [1])
        self.assertEqual(self.hits(spec, NOW + 30 * DAY + 1), [1, 2])

    def test_text_is_literal_case_and_accent_insensitive(self):
        self.check("title", "contains", '"quoted"', [0])
        self.check("artist", "prefix", "LE", [0])
        self.check("album", "suffix", "OOn", [0, 1])
        self.check("album", "empty", "", [3])
        self.check("genre", "empty", "", [0, 1, 2, 3])
        self.check("path", "suffix", "TWO.MP3", [1])
        self.check("title", "contains", ".*", [])
        self.check("artist", "contains", "' OR 1 = 1", [])

    def test_reject_invalid_values_and_types(self):
        for args in [
            ("length", "eq", "2:60"),
            ("length", "eq", "2:00:90"),
            ("length", "ge", "1:60:10"),
            ("length", "ge", "1:2"),
            ("plays", "eq", "-2"),
            ("plays", "eq", "9.0"),
            ("plays", "eq", "9e2"),
            ("last_played", "eq", "2024-02-31"),
            ("added", "within", "0"),
            ("rating", "ge", "6"),
            ("title", "prefix", " "),
            ("title", "empty", "abc"),
            ("artist", "gt", "0"),
            ("unexpected", "eq", "0"),
            ("year", "eq", []),
            ([], "eq", "0"),
            ("plays", [], "0"),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                argument(*args)

    def test_malformed_views_do_not_widen_predicates_or_break_old_profiles(self):
        self.assertEqual(validate({"library": []})["smart_views"], {})
        valid = deepcopy(PRESETS["Liked but overlooked"])
        bad = deepcopy(valid)
        bad["groups"][1]["rules"][0]["op"] = "sql"
        raw = {
            "One": valid,
            "ONE": valid,
            "": valid,
            "bad": bad,
            "null": None,
            "unknown": dict(valid, media=["audio"]),
            "wrong": dict(valid, groups=[None]),
            "invalid": dict(valid, groups=[group()]),
            "limit": view(group(*[rule()] * 13)),
            "wrong flag": dict(valid, descending=1),
            "type": dict(valid, groups=[dict(group(rule()), mode={})]),
        }
        state = validate({"smart_views": raw})
        self.assertEqual(state["smart_views"], {"One": valid})
        frozen = snapshot(state)
        valid["groups"][0]["rules"][0]["value"] = "1"
        self.assertEqual(frozen["smart_views"]["One"], PRESETS["Liked but overlooked"])


class SmartWindows(WindowCase):
    def edit(self, name, *, copy=False, existing=False, change=None):
        def prompt():
            dialog = self.app.activeModalWidget()
            try:
                self.assertIsInstance(dialog, SmartEditor)
                dialog.name.setText(name)
                if change:
                    change(dialog)
                dialog.save.click()
                self.assertFalse(dialog.isVisible())
            finally:
                if dialog.isVisible():
                    dialog.reject()

        QTimer.singleShot(40, prompt)
        self.w.library_bar.picker.edit(existing=existing, copy=copy)

    def test_create_edit_rename_order_and_delete_preserve_other_views(self):
        w = self.w
        w.switch("Library")
        picker = w.library_bar.picker
        self.edit("Stars")
        self.assertEqual(picker.key, ("saved", "Stars"))
        self.assertEqual(w.visible, [])
        self.assertFalse(picker.play.isEnabled())
        w.rate([DEMO], 4)
        self.assertEqual(w.visible, [0])
        self.assertTrue(picker.play.isEnabled())
        self.edit("More", existing=True, change=lambda d: d.groups[0].rows[0].value.setText("5"))
        self.assertEqual(w.visible, [])
        self.assertNotIn("Stars", w.s["smart_views"])
        self.edit("Any rating", copy=True, change=lambda d: d.groups[0].rows[0].value.setText("0"))
        self.edit("Four")
        picker.use(("saved", "Any rating"))
        picker.move(1)
        self.assertEqual(list(w.s["smart_views"]), ["More", "Four", "Any rating"])
        self.assertEqual(picker.combo.currentText(), "Any rating")
        w = self.reopen()
        w.switch("Library")
        picker = w.library_bar.picker
        self.assertIsNone(picker.key)
        self.assertEqual(list(w.s["smart_views"]), ["More", "Four", "Any rating"])
        for name, value in (("More", "5"), ("Four", "4"), ("Any rating", "0")):
            picker.combo.activated.emit(picker.keys.index(("saved", name)))
            self.assertEqual(picker.definition()["groups"][0]["rules"][0]["value"], value)
            self.assertEqual(w.visible, [] if name == "More" else [0])
        with patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.No):
            picker.delete()
        self.assertEqual(len(w.s["smart_views"]), 3)
        with patch.object(QMessageBox, "exec", return_value=QMessageBox.StandardButton.Yes):
            picker.delete()
        self.assertEqual(list(w.s["smart_views"]), ["More", "Four"])
        self.assertIsNone(picker.key)
        self.assertEqual(w.s["ratings"][DEMO], 4)
        self.assertEqual(self.reopen().s["smart_views"]["More"], view(group(rule(value="5"))))

    def test_liked_but_overlooked_snapshot_and_live_queue(self):
        w = self.w
        w.s.update(count_seconds=1, count_percent=0)
        songs = [self.root / f"{n}.mp3" for n in range(3)]
        for path in songs:
            path.write_bytes(Path(DEMO).read_bytes())
        four, five, unrated = paths = [str(path) for path in songs]
        w.add(paths, library_only=True)
        wait_for(lambda: not w.workers)
        station = "https://radio.example/test.mp3"
        w.s["library"].append(station)
        w.library_paths.add(station)
        for src, rating in ((DEMO, 3), (four, 4), (five, 5), (station, 5)):
            w.rate([src], rating)
        self.assertNotIn(unrated, w.s["ratings"])
        w.s["statistics"][four].update(plays=1, last_played=NOW - 31 * DAY)
        w.switch("Library")
        picker = w.library_bar.picker
        with patch("library.time", return_value=NOW), patch("player.time", return_value=NOW):
            picker.use(("preset", "Liked but overlooked"))
            self.assertFalse(w.library_bar.combos["kind"].isEnabled())
            self.assertTrue(picker.timer.isActive())
            self.assertEqual([w.collection()[i] for i in w.visible], [five, four])
            with patch.object(
                w, "prompt_playlist", side_effect=lambda rows: w.name_playlist("Snapshot", rows)
            ):
                w.save_results()
            self.assertEqual(w.view, "Playlists")
            w.switch("Library")
            picker.play.click()
            wait_for(lambda: w.s["statistics"][five].get("plays") == 1)
            wait_for(lambda: len(w.visible) == 1)
            self.assertEqual(w.src, five)
            self.assertEqual(w.collection()[w.visible[0]], four)
            self.assertEqual(w.s["playlists"]["Snapshot"], [five, four])
            self.assertEqual(w.queue, [five, four])
            w.engine.stop()
        with patch("library.time", return_value=NOW + 31 * DAY):
            picker.timer.timeout.emit()
            self.assertEqual([w.collection()[i] for i in w.visible], [four, five])
            self.assertEqual(w.queue, [five, four])
            w.library_bar.clear()
            self.assertFalse(picker.timer.isActive())
            self.assertTrue(w.library_bar.combos["kind"].isEnabled())
            self.assertEqual(len(w.visible), 5)
        w = self.reopen()
        wait_for(lambda: w.restorer is None)
        self.assertEqual(w.s["playlists"]["Snapshot"], [five, four])
        self.assertEqual(w.queue, [five, four])
        w.switch("Library")
        with patch("library.time", return_value=NOW + 31 * DAY):
            w.library_bar.picker.use(("preset", "Liked but overlooked"))
            self.assertEqual([w.collection()[i] for i in w.visible], [four, five])

    def test_dynamic_sort_and_play_a_filtered_snapshot_in_classic(self):
        w = self.w
        w.set_skin(self.classic_skin())
        w.desk.library()
        w.switch("Library")
        picker = w.library_bar.picker
        wait_for(picker.isVisible)
        other = "https://radio.example/no-download"
        rows = [DEMO, other]
        w.s["library"] = rows.copy()
        w.library_paths = set(rows)
        w.s["statistics"] = {DEMO: {"plays": 1}, other: {"plays": 3}}
        picker.use(("preset", "Most played"))
        self.assertEqual(w.visible, [1, 0])
        w.select_rows([0])
        w.sort(FIELDS.index("plays"))
        self.assertEqual(w.visible, [0, 1])
        self.assertEqual(w.selected(), [0])
        self.assertEqual(w.collection(), rows)
        w.sort(FIELDS.index("plays"))
        self.assertEqual(w.visible, [1, 0])
        self.assertEqual(w.collection(), rows)
        w.search.setText("Midnight")
        self.assertEqual(w.visible, [0])
        with patch.object(w, "start") as play:
            w.play_selection(0)
            play.assert_called_once_with(0)
        self.assertEqual(w.queue, [DEMO])
        w.search.clear()
        with patch.object(w, "start") as play:
            w.play_selection(0)
            play.assert_called_once_with(1)
        self.assertEqual(w.queue, rows[::-1])
        w.reset_statistics()
        self.assertEqual(w.visible, [])
        with patch.object(w, "confirm_removal") as confirm:
            w.clear_list()
            confirm.assert_called_once_with([], "Remove results")
        w.library_bar.reset.click()
        self.assertEqual(w.collection(), rows)
        self.assertEqual(list(w.visible), [0, 1])

    def test_enter_in_the_name_field_saves_after_restoring_a_draft(self):
        w = self.w
        w.switch("Library")
        dialog = SmartEditor(w, "", view(group(rule())))
        dialog.show()
        dialog.fit_fields()
        QTest.qWait(30)
        dialog.name.setText("Night")
        dialog.name.setCursorPosition(5)
        dialog.hide()
        dialog.restore_from_tray()
        QTest.qWait(30)
        self.assertTrue(dialog.save.isDefault())
        self.assertFalse(dialog.cancel.isDefault())
        QTest.keyClicks(dialog.name, " watch")
        QTest.keyClick(dialog.name, Qt.Key.Key_Return)
        self.assertEqual(dialog.result(), dialog.DialogCode.Accepted)
        self.assertEqual(dialog.result_view, ("Night watch", view(group(rule()))))
        dialog.deleteLater()

    def test_editor_group_changes_validation_cancel_and_keyboard(self):
        w = self.w
        w.switch("Library")
        self.edit("Used")
        previous = deepcopy(w.s["smart_views"])
        dialog = SmartEditor(w, "", view(group(rule())))
        dialog.show()
        dialog.fit_fields()
        QTest.qWait(20)
        dialog.name.setText("used")
        dialog.save.click()
        self.assertEqual(dialog.error.text(), w.t("Name already used"))
        dialog.name.setText("New")
        part = dialog.groups[0]
        part.rows[0].value.setText("9")
        dialog.save.click()
        self.assertIn(w.t("Invalid value"), dialog.error.text())
        part.rows[0].value.setText("5")
        part.add.click()
        row = part.rows[1]
        row.field.setCurrentIndex(row.field.findData("artist"))
        row.op.setCurrentIndex(row.op.findData("empty"))
        self.assertFalse(row.value.isEnabled())
        self.assertEqual(row.read(), rule("artist", "empty", ""))
        row.negate.click()
        part.mode.setCurrentIndex(1)
        dialog.add.click()
        dialog.groups[1].negate.click()
        dialog.mode.setCurrentIndex(1)
        dialog.add.click()
        dialog.groups[-1].remove.click()
        self.assertEqual(len(dialog.groups), 2)
        part.add.click()
        part.rows[-1].remove.click()
        self.assertEqual(len(part.rows), 2)
        QTest.keyClick(row.negate, Qt.Key.Key_Escape)
        self.assertFalse(dialog.isVisible())
        self.assertEqual(w.s["smart_views"], previous)
        dialog.deleteLater()

    def test_removal_aborts_if_a_qualifying_play_changes_the_live_result(self):
        w = self.w
        w.switch("Library")
        w.library_bar.picker.use(("preset", "Never played"))
        self.assertEqual(w.visible, [0])

        def finish_play(*args):
            w.count_play(DEMO)
            w.refresh_background()
            return QMessageBox.StandardButton.Yes

        with patch.object(QMessageBox, "question", side_effect=finish_play):
            w.clear_list()
        self.assertEqual(w.collection(), [DEMO])
        self.assertEqual(w.visible, [])
        self.assertEqual(w.notice_text, w.t("List changed. Try again."))

    def test_editor_saves_exact_groups_operator_negation_and_scope(self):
        w = self.w
        w.switch("Library")

        def customize(dialog):
            group_one = dialog.groups[0]
            row = group_one.rows[0]
            row.field.setCurrentIndex(row.field.findData("artist"))
            row.op.setCurrentIndex(row.op.findData("prefix"))
            row.value.setText("Léa")
            group_one.add.click()
            row = group_one.rows[1]
            row.field.setCurrentIndex(row.field.findData("artist"))
            row.op.setCurrentIndex(row.op.findData("eq"))
            row.value.setText("Kim")
            row.negate.click()
            group_one.mode.setCurrentIndex(1)
            dialog.add.click()
            dialog.groups[1].negate.click()
            dialog.media.setCurrentIndex(dialog.media.findData("audio"))
            dialog.sort.setCurrentIndex(dialog.sort.findData("plays"))
            dialog.desc.click()

        self.edit("Mixed", change=customize)
        expected = view(
            group(rule("artist", "prefix", "Léa"), rule("artist", "eq", "Kim", True), mode="any"),
            group(rule(), negate=True),
            media="audio",
            sort="plays",
            descending=True,
        )
        self.assertEqual(w.s["smart_views"]["Mixed"], expected)
        self.assertEqual(self.reopen().s["smart_views"]["Mixed"], expected)

    def test_editor_translation_and_small_screen_do_not_hide_buttons(self):
        w = self.w
        w.switch("Library")
        picker = w.library_bar.picker
        picker.use(("preset", "Liked but overlooked"))
        for code in LANGS:
            w.s["lang"] = code
            w.translate_controls()
            self.assertEqual(picker.combo.currentText(), w.t("Liked but overlooked"))
            dialog = SmartEditor(w, "Test", picker.definition())
            with patch.object(dialog, "work_area", return_value=QRect(0, 0, 600, 400)):
                dialog.show()
                dialog.fit_fields()
                QTest.qWait(12)
                self.assertLessEqual(dialog.height(), 328)
                self.assertLessEqual(dialog.width(), 576)
                self.assertGreater(dialog.form.verticalScrollBar().maximum(), 0)
                for btn in (dialog.save, dialog.cancel):
                    self.assertTrue(dialog.rect().contains(btn.mapTo(dialog, btn.rect().center())))
                self.assertEqual(dialog.groups[0].rows[0].field.currentText(), w.t("Rating"))
                dialog.save.click()
            self.assertEqual(dialog.result_view, ("Test", PRESETS["Liked but overlooked"]))
            dialog.deleteLater()
