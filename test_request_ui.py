"""Jump to File and one-off requests address playlist occurrences, including duplicates."""

from unittest.mock import patch

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QCheckBox

from media import DEMO
from request_dialog import show_requests
from test_linuxwinamp import WindowCase, wait_for


class TestRequestUI(WindowCase):
    def setUp(self):
        super().setUp()
        w = self.w
        one = "https://example.test/one"
        w.queue[:] = [DEMO, one, "https://example.test/other", one]
        w.lookup.update_stations({one: "Twin Station"})
        w.index = 0
        w.refresh()

    def jump(self):
        w = self.w
        w.set_skin(self.classic_skin())
        w.jump()
        dialog = w.jump_dialog
        wait_for(dialog.query.hasFocus)
        dialog.query.setText("twin")
        self.assertEqual(dialog.model.indices, [1, 3])
        return dialog

    def test_show_in_playlist_reveals_exact_duplicate_without_playing(self):
        w = self.w
        dialog = self.jump()
        editor = w.desk.panels["playlist"]
        if editor.isVisible():
            w.desk.toggle("playlist")
        QTest.keyClick(dialog.query, Qt.Key.Key_Down)
        with patch.object(w, "start") as play:
            dialog.reveal.click()
            play.assert_not_called()
        self.assertIsNone(w.jump_dialog)
        self.assertTrue(editor.isVisible())
        self.assertEqual(list(editor.selection), [3])
        self.assertEqual(w.index, 0)

    def test_jump_searches_override_only_on_its_own_occurrence(self):
        w = self.w
        w.s["entry_titles"][""] = {"3": [w.queue[3], "Seară în oraș"]}
        dialog = self.jump()
        dialog.query.setText("seara oras")
        self.assertEqual(dialog.model.indices, [3])
        self.assertIn("Seară în oraș", dialog.model.index(0).data())
        dialog.query.setText("twin")
        self.assertEqual(dialog.model.indices, [1, 3])
        self.assertNotIn("Seară în oraș", dialog.model.index(0).data())
        dialog.reject()

    def test_jump_clicks_and_badges_follow_occurrences(self):
        w = self.w
        w.s["lang"] = "ro"
        dialog = self.jump()
        width = dialog.width()
        view = dialog.results
        second = view.visualRect(dialog.model.index(1)).center()
        original = w.queue.copy()
        with patch.object(w, "start") as play:
            QTest.mouseClick(view.viewport(), Qt.MouseButton.MiddleButton, pos=second)
            self.assertEqual(w.requests.pending, [])
            QTest.mouseClick(
                view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.AltModifier, second
            )
            self.assertEqual(w.requests.pending, [3])
            self.assertTrue(dialog.model.index(1).data().startswith("[1]  4."))
            self.assertFalse(dialog.model.index(0).data().startswith("["))
            self.assertEqual(dialog.request.text(), w.t("Remove request"))
            self.assertLessEqual(dialog.minimumSizeHint().width(), width)
            dialog.request.click()
            self.assertEqual(w.requests.pending, [])
            w.s["request_middle"] = True
            QTest.mouseClick(view.viewport(), Qt.MouseButton.MiddleButton, pos=second)
            self.assertEqual(w.requests.pending, [3])
            play.assert_not_called()
        self.assertEqual(w.queue, original)
        dialog.reject()

    def test_q_types_in_search_and_plays_next_in_results_by_default(self):
        w = self.w
        dialog = self.jump()
        QTest.keyClicks(dialog.query, "q")
        self.assertEqual(dialog.query.text(), "twinq")
        self.assertFalse(dialog.request.isEnabled())
        self.assertFalse(dialog.reveal.isEnabled())
        dialog.query.setText("#3")
        dialog.results.setFocus()
        original = w.queue.copy()
        with patch.object(w, "start") as play:
            QTest.keyClick(dialog.results, Qt.Key.Key_Q)
            play.assert_not_called()
        self.assertIsNone(w.jump_dialog)
        self.assertEqual(w.queue, [original[i] for i in (0, 2, 1, 3)])
        self.assertEqual(w.requests.pending, [])

    def test_request_preferences_and_q_toggle_from_jump(self):
        w = self.w
        dialog = self.jump()
        dialog.manage.click()
        manager = w.request_dialog
        self.assertIs(manager.parentWidget(), dialog)
        self.assertIs(show_requests(w), manager)
        self.assertFalse(manager.clear.isEnabled())
        with patch.object(w, "dirty") as dirty:
            for key in ("request_q", "request_middle", "request_keep"):
                check = manager.findChild(QCheckBox, key)
                self.assertFalse(check.isChecked())
                check.click()
                self.assertTrue(w.s[key])
            self.assertEqual(dirty.call_count, 3)
        manager.accept()
        self.assertIsNone(w.request_dialog)
        original = w.queue.copy()
        dialog.results.setCurrentIndex(dialog.model.index(1))
        dialog.results.setFocus()
        for expected in ([3], []):
            QTest.keyClick(dialog.results, Qt.Key.Key_Q)
            self.assertEqual(w.requests.pending, expected)
            self.assertEqual(w.queue, original)
            self.assertIs(w.jump_dialog, dialog)
        dialog.reject()

    def test_manager_reorders_removes_and_clears_while_playing(self):
        w = self.w
        w.play()
        wait_for(lambda: w.engine.position > 0)
        deck = w.engine.current
        original = w.queue.copy()
        dialog = self.jump()
        w.toggle_requests([3, 2, 1])
        manager = show_requests(w)
        self.assertFalse(manager.up.isEnabled())
        self.assertTrue(manager.model.index(0).data().startswith("[1]  4."))
        manager.down.click()
        self.assertEqual(w.requests.pending, [2, 3, 1])
        self.assertEqual(manager.list.currentIndex().row(), 1)
        self.assertTrue(dialog.model.index(1).data().startswith("[2]  4."))
        manager.remove.click()
        self.assertEqual(w.requests.pending, [2, 1])
        self.assertFalse(dialog.model.index(1).data().startswith("["))
        manager.up.click()
        self.assertEqual(w.requests.pending, [1, 2])
        self.assertTrue(dialog.model.index(0).data().startswith("[1]  2."))
        manager.clear.click()
        self.assertEqual(w.requests.pending, [])
        self.assertEqual(manager.model.rowCount(), 0)
        self.assertFalse(manager.remove.isEnabled())
        self.assertEqual(w.queue, original)
        self.assertIs(w.engine.current, deck)
        self.assertEqual(w.engine.state, "Playing")
        manager.accept()
        dialog.reject()

    def test_manager_keeps_selection_when_first_request_is_consumed(self):
        w = self.w
        w.toggle_requests([1, 2, 3])
        manager = show_requests(w)
        manager.list.setCurrentIndex(manager.model.index(2))
        w.requests.remove([1])
        w.requests_changed()
        self.assertEqual(manager.list.currentIndex().row(), 1)
        self.assertTrue(manager.list.currentIndex().data().startswith("[2]  4."))
        wait_for(manager.list.hasFocus)
        QTest.keyClick(manager.list, Qt.Key.Key_Delete)
        self.assertEqual(w.requests.pending, [2])
        manager.reject()

    def test_jump_rejects_stale_request_and_reveal(self):
        w = self.w
        dialog = self.jump()
        dialog.results.setCurrentIndex(dialog.model.index(1))
        w.queue.pop()
        dialog.request.click()
        self.assertFalse(w.requests.pending)
        self.assertEqual(dialog.model.indices, [1])
        w.queue[1] = DEMO
        with patch.object(w, "reveal_queue_row") as reveal:
            dialog.reveal.click()
            reveal.assert_not_called()
        self.assertIs(w.jump_dialog, dialog)
        dialog.reject()
