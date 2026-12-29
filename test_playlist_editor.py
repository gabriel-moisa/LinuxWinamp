"""Playlist entry identity, selection, editing and request input in both layouts."""

import shutil
import unittest
from pathlib import Path
from unittest.mock import patch

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QLineEdit, QMenu

from media import DEMO, basic_info
from state import snapshot, validate
from test_linuxwinamp import WindowCase, wait_for

ALT = Qt.KeyboardModifier.AltModifier
LEFT = Qt.MouseButton.LeftButton
MIDDLE = Qt.MouseButton.MiddleButton


class TestEntryState(unittest.TestCase):
    def test_validate_rejects_stale_invalid_and_unknown_titles(self):
        raw = {
            "queue": [DEMO] * 4,
            "playlists": {"Saved": [DEMO]},
            "entry_titles": {
                "": {
                    "0": [DEMO, "Intro"],
                    "1": ["wrong", "Other"],
                    "2": [DEMO, "  "],
                    "3": [DEMO, "a\nb"],
                    "4": [DEMO, "Past end"],
                    "-1": None,
                    "01": [DEMO, "Invalid"],
                    "9" * 6000: [],
                },
                "Saved": {"0": [DEMO, "Saved version"]},
                "Gone": {"0": [DEMO, "Deleted"]},
            },
            "request_q": True,
            "request_keep": "yes",
        }
        state = validate(raw)
        saved = snapshot(state)
        state["entry_titles"][""]["0"][1] = "Changed"
        self.assertEqual(
            saved["entry_titles"],
            {"": {"0": [DEMO, "Intro"]}, "Saved": {"0": [DEMO, "Saved version"]}},
        )
        self.assertTrue(saved["request_q"])
        self.assertFalse(saved["request_keep"])


class TestPlaylistEditor(WindowCase):
    def edit(self, index, title, src=None, *, queue=False, accepted=True):
        w = self.w

        def enter(dialog, layout):
            edits = {field.accessibleName(): field for field in dialog.findChildren(QLineEdit)}
            edits[w.t("Display title")].setText(title)
            if src is not None:
                edits[w.t("Path or URL")].setText(src)
            return accepted

        with patch.object(w, "accept_dialog", side_effect=enter):
            w.edit_entry(index, queue=queue)

    def test_live_title_is_local_to_one_duplicate_and_survives_restart(self):
        w = self.w
        w.queue[:] = [DEMO] * 3
        w.start(1)
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        tags = w.info().copy()
        self.edit(1, "Muzică pentru seară")
        self.assertEqual(w.info(), tags)
        self.assertEqual(w.now_info()["title"], "Muzică pentru seară")
        self.assertEqual(w.table.model().index(1, 1).data(), "Muzică pentru seară")
        self.assertEqual(w.table.model().index(0, 1).data(), tags["title"])
        self.assertIs(w.engine.current, deck)
        w.search.setText("muzica pentru")
        self.assertEqual(w.visible, [1])
        self.assertEqual(w.visible_seconds, tags["length"])
        w.search.clear()
        w.reorder([1, 0, 2])
        w.remove([2])
        self.assertEqual(w.index, 0)
        self.assertIs(w.engine.current, deck)
        w.name_playlist("One", w.queue)
        self.edit(0, "Saved title")
        w.name_playlist("Two", rename=True)
        w.save()
        w = self.reopen()
        self.assertEqual(w.entry_override(0, queue=True), "Muzică pentru seară")
        w.select_playlist("Two")
        self.assertEqual(w.entry_override(0), "Saved title")
        self.assertEqual(w.entry_override(1), "")
        w.delete_playlist("Two")
        self.assertEqual(list(w.s["entry_titles"]), [""])
        w.switch("Queue")
        self.edit(0, "")
        self.assertEqual(w.now_info()["title"], tags["title"])
        self.assertFalse(w.s["entry_titles"])

    def test_multiline_title_gets_same_normalization_as_playlist_exports(self):
        w = self.w
        self.edit(0, " First line\nSecond line ")
        self.assertEqual(w.now_info()["title"], "First line Second line")
        self.assertEqual(self.reopen().entry_override(0, queue=True), "First line Second line")

    def test_reveal_cold_hidden_classic_editor_keeps_result_visible_after_paint(self):
        w = self.w
        w.queue[:] = [DEMO] * 1000
        w.s.update(skin_panels=["eq"], skin_shaded=["playlist"])
        w.refresh()
        w.set_skin(self.classic_skin())
        editor = w.desk.panels["playlist"]
        self.assertFalse(editor.isVisible())
        w.reveal_queue_row(856)
        QTest.qWait(80)
        self.assertTrue(editor.isVisible())
        self.assertFalse(editor.shaded)
        self.assertEqual(list(editor.selection), [856])
        self.assertTrue(editor.top <= 856 < editor.top + editor.rows)
        self.assertEqual(w.index, 0)
        self.assertIsNone(w.engine.current)

    def test_classic_sort_scrolls_to_selection_instead_of_distant_playing_row(self):
        w = self.w
        w.queue[:] = [DEMO] * 1000
        w.set_entry_titles("", {str(i): [DEMO, f"Row {1000 - i:04d}"] for i in range(1000)})
        w.refresh()
        w.set_skin(self.classic_skin())
        editor = w.desk.panels["playlist"]
        editor.select([502])
        w.sort_entries("title", queue=True)
        QTest.qWait(70)
        self.assertEqual(w.index, 999)
        self.assertEqual(list(editor.selection), [497])
        self.assertTrue(editor.top <= 497 < editor.top + editor.rows)

    def test_badges_visible_when_title_column_hidden(self):
        w = self.w
        w.toggle_requests([0])
        for column in ("artist", "rating", "length", "plays", "bitrate"):
            w.s.update(columns=[column], hide_empty_columns=False)
            w.refresh()
            model = w.table.model()
            self.assertTrue(model.index(0, model.primary).data().startswith("[1]  "), column)

    def test_change_one_saved_path_then_play_selected_results(self):
        w = self.w
        w.queue[:] = [DEMO, DEMO]
        w.start(1)
        deck = w.engine.current
        w.name_playlist("Mix", w.queue)
        target = self.root / "Music" / "sunrise.mp3"
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(DEMO, target)
        self.edit(1, "Sunrise", "sunrise.mp3")
        self.assertEqual(w.collection(), [DEMO, str(target)])
        self.assertEqual(w.queue, [DEMO, DEMO])
        self.assertIs(w.engine.current, deck)
        self.assertEqual(target.read_bytes(), Path(DEMO).read_bytes())
        w.search.setText("sunrise")
        w.play_playlist()
        self.assertEqual(w.queue, [str(target)])
        self.assertEqual(w.entry_override(0, queue=True), "Sunrise")
        self.assertEqual(w.entry_override(1), "Sunrise")
        self.edit(0, "Override", DEMO, queue=True)
        self.assertEqual(w.engine.state, "Stopped")
        self.assertEqual(w.queue, [DEMO])
        self.assertEqual(w.entry_override(1), "Sunrise")
        self.assertEqual(w.entry_override(0, queue=True), "Override")

    def test_cancellation_invalid_and_stale_dialog_never_change_rows(self):
        w = self.w
        self.edit(0, "Ignored", "unused", accepted=False)
        with patch.object(w, "error") as error:
            for src in ("", "https://", "ftp://example.invalid/path"):
                self.edit(0, "Bad", src)
            self.assertEqual(error.call_count, 3)

        def change(dialog, layout):
            dialog.findChildren(QLineEdit)[0].setText("New")
            w.queue.append(DEMO)
            return True

        with (
            patch.object(w, "accept_dialog", side_effect=change),
            patch.object(w, "show_notice") as notice,
        ):
            w.edit_entry(0)
            notice.assert_called_once_with(w.t("List changed. Try again."))
        self.assertEqual(w.queue, [DEMO, DEMO])
        self.assertFalse(w.s["entry_titles"])

    def test_title_and_request_remap_on_insert_reorder_delete_and_reset(self):
        w = self.w
        w.queue[:] = [DEMO] * 3
        w.refresh()
        self.edit(2, "Third")
        w.toggle_requests([2])
        w.name_playlist("Saved", [DEMO, DEMO])
        self.edit(0, "Insert")
        w.enqueue([0], True)
        self.assertEqual(w.entry_override(1, queue=True), "Insert")
        self.assertEqual(w.entry_override(3, queue=True), "Third")
        self.assertEqual(w.requests.pending, [3])
        w.remove([2], queue=True)
        w.reorder([2, 1, 0], queue=True)
        self.assertEqual(w.entry_override(0, queue=True), "Third")
        self.assertEqual(w.requests.pending, [0])
        w.play_rows([DEMO], 0)
        self.assertFalse(w.requests.pending)
        self.assertEqual(w.entry_override(0, queue=True), "")
        self.assertEqual(w.entry_override(0), "Insert")

    def test_filtered_sort_preserves_hidden_slots_selection_and_focus(self):
        w = self.w
        paths = ["/c/mix/b.mp3", "/skip/hide.mp3", "/a/mix/a.mp3", "/b/mix/a.mp3"]
        for src, title in zip(paths, ["A", "Hidden", "Z", "Șapte"], strict=True):
            w.lookup[src] = {**basic_info(src), "title": title}
        w.name_playlist("Mix", paths)
        self.edit(2, "Șapte")
        w.search.setText("mix")
        w.focus_list(2)
        w.select_rows([0])
        w.sort_entries("name")
        self.assertEqual(w.collection(), [paths[i] for i in [2, 1, 3, 0]])
        self.assertEqual(w.selected(), [2, 3])
        self.assertEqual(w.table.currentIndex().row(), 1)
        self.assertEqual(w.entry_override(0), "Șapte")
        w.sort_entries("title")
        self.assertEqual(w.collection(), paths)
        self.assertEqual(w.entry_override(2), "Șapte")
        self.assertEqual(w.selected(), [0, 3])
        w.reorder_visible([3, 0, 2], set(w.selected()))
        w.sort_entries("path")
        self.assertEqual(w.collection(), [paths[i] for i in [2, 1, 3, 0]])
        self.assertEqual(w.selected(), [2, 3])
        self.assertEqual(w.table.currentIndex().row(), 1)

    def test_classic_sort_preserves_audible_duplicate_and_reverse_selection(self):
        w = self.w
        w.queue[:] = [DEMO] * 4
        w.start(2)
        deck = w.engine.current
        w.set_skin(self.classic_skin())
        editor = w.desk.panels["playlist"]
        w.name_playlist("Other", [DEMO] * 2)
        w.focus_list(1)
        for i, title in enumerate(("Z", "A", "A", "B")):
            self.edit(i, title, queue=True)
        editor.select([1, 2], anchor=2, lead=1)
        w.toggle_requests([3, 1])
        w.sort_entries("title", queue=True)
        self.assertEqual(w.index, 1)
        self.assertIs(w.engine.current, deck)
        self.assertEqual(list(editor.selection), [0, 1])
        self.assertEqual((editor.anchor, editor.lead), (1, 0))
        self.assertEqual(w.requests.pending, [2, 0])
        self.assertEqual(w.selected(), [1])
        self.assertEqual(w.entry_titles(), {})
        self.assertEqual([w.entry_override(i, queue=True) for i in range(4)], ["A", "A", "B", "Z"])
        self.assertTrue(editor.row_text(0, DEMO, w.info())[0].startswith("[2]  1. "))
        self.assertFalse(editor.row_text(1, DEMO, w.info())[0].startswith("["))

    def test_regular_alt_middle_q_and_jump_in_filtered_duplicate_queue(self):
        w = self.w
        w.queue[:] = [DEMO, "/other.wav", DEMO, DEMO]
        w.refresh()
        w.search.setText(Path(DEMO).name)
        w.focus_list(0)
        table = w.table
        point = table.visualRect(table.row_index(2)).center()
        QTest.mouseClick(table.viewport(), LEFT, ALT, point)
        self.assertEqual(w.requests.pending, [3])
        self.assertTrue(table.model().index(2, 1).data().startswith("[1]  "))
        self.assertEqual(w.selected(), [0])
        w.s.update(request_q=True, request_middle=True)
        QTest.mouseClick(table.viewport(), MIDDLE, pos=point)
        self.assertFalse(w.requests.pending)
        w.focus_list(1)
        QTest.keyClick(table, Qt.Key.Key_Q)
        self.assertEqual(w.requests.pending, [2])
        self.assertEqual(w.selected(), [2])
        QTest.keyClick(
            table,
            Qt.Key.Key_J,
            Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier,
        )
        wait_for(lambda: w.jump_dialog is not None)
        dialog = w.jump_dialog
        dialog.query.setText("#4")
        dialog.reveal.click()
        self.assertEqual(w.index, 0)
        self.assertEqual(w.search.text(), "")
        self.assertEqual(w.selected(), [3])
        self.assertIsNone(w.engine.current)

    def test_classic_clicks_and_q_leave_library_alone(self):
        w = self.w
        w.queue[:] = [DEMO] * 6
        w.refresh()
        w.set_skin(self.classic_skin())
        w.switch("Library")
        editor = w.desk.panels["playlist"]
        editor.select([1, 2])
        QTest.qWait(50)
        pos = QPoint(55, 28 + 14 * 3) * editor.scale
        QTest.mouseClick(editor, LEFT, ALT, pos)
        self.assertEqual(w.requests.pending, [3])
        self.assertEqual(list(editor.selection), [1, 2])
        w.s.update(request_q=True, request_middle=True)
        QTest.mouseClick(editor, MIDDLE, pos=pos)
        self.assertEqual(w.requests.pending, [])
        QTest.keyClick(editor, Qt.Key.Key_Q)
        self.assertEqual(w.requests.pending, [1, 2])
        self.assertEqual(w.view, "Library")
        self.assertEqual(list(editor.selection), [1, 2])
        self.assertEqual(w.index, 0)

    def test_shared_menu_items_quick_play_next_keeps_its_own_action(self):
        w = self.w
        w.queue[:] = [DEMO, "/test.mp3", DEMO]
        w.s.update(request_q=True)
        w.refresh()
        w.focus_list(2)
        for classic in (False, True):
            with patch.object(w, "menu") as capture:
                if classic:
                    w.set_skin(self.classic_skin())
                    w.desk.panels["playlist"].row_menu(2)
                else:
                    w.context_menu(w.table.visualRect(w.table.row_index(2)).center())
                menu = QMenu(w)
                w.fill(menu, capture.call_args.args[0])
            actions = {a.text().split("\t")[0]: a for a in menu.actions()}
            self.assertTrue(
                {
                    "Edit entry",
                    "Requests",
                    "Request",
                    "Refresh metadata",
                    "Review duplicates",
                    "Review missing files",
                    "Sort by",
                }
                <= actions.keys()
            )
            self.assertEqual(len(actions["Sort by"].menu().actions()), 3)
            actions["Play next"].trigger()
            self.assertFalse(w.requests.pending)
            self.assertEqual(w.queue[1], DEMO)
            w.reorder([0, 2, 1], queue=True)
