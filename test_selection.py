"""Keyboard range selection in the regular table and the Classic playlist."""

from unittest.mock import patch

from PyQt6.QtCore import QEvent, QPoint, Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from media import DEMO
from test_linuxwinamp import WindowCase

UP = Qt.Key.Key_Up
DOWN = Qt.Key.Key_Down
SHIFT = Qt.KeyboardModifier.ShiftModifier


def press(widget, key, *, repeat=False):
    if repeat:
        event = QKeyEvent(QEvent.Type.KeyPress, key, SHIFT, "", True, 1)
        QApplication.sendEvent(widget, event)
    else:
        QTest.keyClick(widget, key, SHIFT)


class TestTrackSelection(WindowCase):
    def editor(self):
        w = self.w
        w.queue[:] = [DEMO] * 50
        w.refresh()
        w.s.update(skin_scale=125, skin_sizes={"playlist": [455, 233]})
        w.set_skin(self.classic_skin())
        QTest.qWait(60)
        return w.desk.panels["playlist"]

    def click(self, editor, row, modifiers=Qt.KeyboardModifier.NoModifier):
        pos = QPoint(55, 28 + 14 * (row - editor.top)) * editor.scale
        QTest.mouseClick(editor, Qt.MouseButton.LeftButton, modifiers, pos)

    def test_classic_hold_reverse_and_cross_anchor(self):
        editor = self.editor()
        w = self.w
        volume = w.s["volume"]
        original = w.queue.copy()
        with patch.object(w, "start") as play:
            for floating in (False, True):
                if floating:
                    w.desk.detach("playlist")
                    QTest.qWait(65)
                editor.setFocus()
                editor.shift(-50)
                self.click(editor, 3)
                for key, expected in [
                    (DOWN, [3, 4]),
                    (DOWN, [3, 4, 5]),
                    (UP, [3, 4]),
                    (UP, [3]),
                    (UP, [2, 3]),
                    (UP, [1, 2, 3]),
                    (DOWN, [2, 3]),
                ]:
                    press(editor, key)
                    self.assertEqual(list(editor.selection), expected)
                for _ in range(60):
                    press(editor, DOWN, repeat=True)
                self.assertEqual(list(editor.selection), list(range(3, 50)))
                self.assertEqual(editor.top + editor.rows, 50)
                for _ in range(60):
                    press(editor, UP, repeat=True)
                self.assertEqual(editor.top, 0)
                self.assertEqual(list(editor.selection), [0, 1, 2, 3])
                self.assertEqual(w.s["volume"], volume)
                self.assertEqual(w.queue, original)
                self.assertEqual(w.index, 0)
            play.assert_not_called()

    def test_classic_shift_click_and_keyboard_use_same_anchor(self):
        editor = self.editor()
        self.click(editor, 4)
        self.click(editor, 1, SHIFT)
        self.assertEqual(list(editor.selection), [1, 2, 3, 4])
        press(editor, DOWN)
        self.assertEqual(list(editor.selection), [2, 3, 4])
        self.click(editor, 5)
        press(editor, DOWN)
        self.assertEqual(list(editor.selection), [5, 6])
        self.click(editor, 2, SHIFT)
        self.assertEqual(list(editor.selection), [2, 3, 4, 5])
        press(editor, UP)
        self.assertEqual(list(editor.selection), [1, 2, 3, 4, 5])

    def test_classic_starts_from_playing_row_and_handles_stale_entries(self):
        w = self.w
        editor = self.editor()
        w.index = 22
        press(editor, UP)
        self.assertEqual(list(editor.selection), [21, 22])
        self.assertLessEqual(editor.top, 21)
        self.assertLess(21, editor.top + editor.rows)
        w.queue[:] = ["/other/a", "/other/b", "/other/c"]
        w.index = 1
        press(editor, DOWN)
        self.assertEqual(list(editor.selection), [1, 2])
        w.queue.clear()
        w.index = 0
        press(editor, DOWN)
        self.assertFalse(editor.selection)
        w.queue.append(DEMO)
        press(editor, UP)
        self.assertEqual(list(editor.selection), [0])

    def test_regular_table_extends_by_visible_rows_and_reverses(self):
        w = self.w
        w.queue[:] = [f"/sample/{'keep' if i % 2 else 'skip'}-{i}.mp3" for i in range(22)]
        w.refresh()
        w.search.setText("keep")
        w.focus_list(3)
        volume = w.s["volume"]
        self.assertEqual(w.selected(), [7])
        for key, expected in [
            (DOWN, [7, 9]),
            (DOWN, [7, 9, 11]),
            (UP, [7, 9]),
            (UP, [7]),
            (UP, [5, 7]),
        ]:
            press(w.table, key)
            self.assertEqual(w.selected(), expected)
        self.assertEqual(w.s["volume"], volume)
        self.assertEqual(w.index, 0)

    def test_classic_library_and_search_do_not_change_queue_selection(self):
        w = self.w
        editor = self.editor()
        editor.select([2])
        w.s["library"] = [f"/sample/{i}.mp3" for i in range(10)]
        w.desk.library()
        w.switch("Library")
        w.focus_list(3)
        press(w.table, DOWN)
        self.assertEqual(w.selected(), [3, 4])
        self.assertEqual(list(editor.selection), [2])
        w.search.setFocus()
        press(w.search, UP)
        self.assertEqual(list(editor.selection), [2])

    def test_classic_main_window_shortcut_skips_hidden_or_shaded_editor(self):
        w = self.w
        editor = self.editor()
        main = w.desk.panels["main"]
        main.setFocus()
        press(main, DOWN)
        self.assertEqual(list(editor.selection), [0, 1])
        w.desk.shade("playlist")
        press(main, DOWN)
        self.assertEqual(list(editor.selection), [0, 1])
        w.desk.shade("playlist")
        w.desk.toggle("playlist")
        press(main, DOWN)
        self.assertEqual(list(editor.selection), [0, 1])

    def test_delete_uses_only_selected_occurrences(self):
        editor = self.editor()
        w = self.w
        w.queue[:] = [DEMO, "/keep", DEMO, "/remove", DEMO, "/last"]
        self.click(editor, 2)
        press(editor, DOWN)
        QTest.keyClick(editor, Qt.Key.Key_Delete)
        self.assertEqual(w.queue, [DEMO, "/keep", DEMO, "/last"])
        self.assertEqual(w.index, 0)
        self.assertFalse(editor.selection)
