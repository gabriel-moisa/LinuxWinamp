"""Named requests and Library actions use the same live queue as Jump to track."""

import shutil
from unittest.mock import patch

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QMenu, QMessageBox

from media import DEMO
from request_dialog import show_requests
from smart import PRESETS
from test_linuxwinamp import WindowCase, wait_for


def action(menu, title):
    return next(a for a in menu.actions() if a.text() == title)


class TestSavedRequests(WindowCase):
    def setUp(self):
        super().setUp()
        self.a, self.b, self.c = (str(self.root / f"{name}.mp3") for name in "abc")
        for path in (self.a, self.b, self.c):
            shutil.copyfile(DEMO, path)
        self.w.queue[:] = [DEMO, self.a, self.b, self.a]
        self.w.refresh()

    def save(self, dialog, name):
        with patch("request_dialog.QInputDialog.getText", return_value=(name, True)):
            dialog.save.click()

    def test_save_favorite_load_startup_and_delete_without_changing_live_order(self):
        w = self.w
        original = w.queue.copy()
        w.toggle_requests([3, 2, 1])
        dialog = show_requests(w)
        self.assertFalse(dialog.load.isEnabled())
        self.save(dialog, "Morning")
        dialog.down.click()
        self.save(dialog, "  Seară & friends  ")
        dialog.favorite.click()
        self.assertEqual(dialog.saved.itemData(0), "Seară & friends")
        self.assertEqual(dialog.saved.currentData(), "Seară & friends")
        dialog.startup.setCurrentIndex(1)
        dialog.clear.click()
        self.assertFalse(dialog.save.isEnabled())
        dialog.saved.setCurrentIndex(1)
        dialog.load.click()
        self.assertEqual(w.requests.pending, [3, 2, 1])
        self.assertEqual(w.queue, original)
        dialog.accept()
        w = self.reopen()
        self.assertEqual(w.requests.pending, [2, 3, 1])
        self.assertEqual(w.engine.state, "Stopped")
        dialog = show_requests(w)
        self.assertTrue(dialog.favorite.isChecked())
        with patch(
            "request_dialog.QMessageBox.question", return_value=QMessageBox.StandardButton.No
        ):
            dialog.delete.click()
            self.assertEqual(dialog.saved.count(), 2)
        with patch(
            "request_dialog.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes
        ):
            dialog.delete.click()
        self.assertEqual(w.requests.pending, [2, 3, 1])
        self.assertEqual(w.s["request_favorites"], [])
        self.assertEqual(w.s["startup_requests"], "")
        self.assertEqual(dialog.startup.currentData(), "")
        self.assertEqual(dialog.saved.currentData(), "Morning")
        dialog.accept()
        w = self.reopen()
        self.assertEqual(w.requests.pending, [])
        self.assertEqual(list(w.s["request_lists"]), ["Morning"])

    def test_invalid_name_or_unconfirmed_replacement_keeps_snapshot_and_playback(self):
        w = self.w
        w.play()
        wait_for(lambda: w.engine.position > 0)
        deck = w.engine.current
        w.toggle_requests([3, 1])
        dialog = show_requests(w)
        self.save(dialog, "  ")
        self.assertEqual(dialog.message.text(), w.t("Invalid name"))
        self.save(dialog, "Road")
        dialog.remove.click()
        with patch(
            "request_dialog.QMessageBox.question", return_value=QMessageBox.StandardButton.No
        ):
            self.save(dialog, "road")
        dialog.load.click()
        self.assertEqual(w.requests.pending, [3, 1])
        dialog.clear.click()
        w.toggle_requests([2])
        with patch(
            "request_dialog.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes
        ):
            self.save(dialog, "ROAD")
        self.assertEqual(w.s["request_lists"], {"Road": [[self.b, 0, 1]]})
        self.assertIs(w.engine.current, deck)
        self.assertEqual(w.engine.state, "Playing")
        dialog.accept()

    def test_list_shortcuts_leave_both_dropdowns_alone(self):
        w = self.w
        w.toggle_requests([3, 1, 2])
        dialog = show_requests(w)
        self.save(dialog, w.t("Off"))
        self.assertNotEqual(dialog.startup.itemText(0), dialog.startup.itemText(1))
        self.assertEqual(dialog.startup.itemData(1), w.t("Off"))
        for combo in (dialog.saved, dialog.startup):
            combo.setFocus()
            wait_for(combo.hasFocus)
            QTest.keyClick(combo, Qt.Key.Key_Delete)
            QTest.keyClick(combo, Qt.Key.Key_Down, Qt.KeyboardModifier.AltModifier)
            self.assertEqual(w.requests.pending, [3, 1, 2])
            combo.hidePopup()
        dialog.list.setFocus()
        wait_for(dialog.list.hasFocus)
        QTest.keyClick(dialog.list, Qt.Key.Key_Down, Qt.KeyboardModifier.AltModifier)
        self.assertEqual(w.requests.pending, [1, 3, 2])
        dialog.reject()

    def test_partial_and_fully_unresolvable_load(self):
        w = self.w
        w.toggle_requests([1])
        w.s["request_lists"] = {
            "All stale": [[self.a, 0, 1], [self.c, 0, 1]],
            "One match": [[self.a, 0, 1], [self.b, 0, 1]],
        }
        dialog = show_requests(w)
        dialog.load.click()
        self.assertEqual(w.requests.pending, [1])
        self.assertIn("2", dialog.message.text())
        dialog.saved.setCurrentIndex(1)
        dialog.load.click()
        self.assertEqual(w.requests.pending, [2])
        self.assertIn("1", dialog.message.text())
        dialog.accept()

    def test_missing_repair_updates_pending_and_saved_copies_during_playback(self):
        w = self.w
        old = str(self.root / "missing.mp3")
        w.queue[:] = [DEMO, old, self.a, old]
        w.play()
        wait_for(lambda: w.engine.position > 0)
        deck = w.engine.current
        w.toggle_requests([3, 1, 2])
        dialog = show_requests(w)
        self.save(dialog, "Repair")
        wait_for(dialog.locate.isEnabled)
        item = dialog.model.index(0)
        self.assertIn(w.t("Missing"), item.data())
        self.assertIn(old, item.data(Qt.ItemDataRole.ToolTipRole))
        with patch("linuxwinamp.QFileDialog.getOpenFileName", return_value=(self.a, "")):
            dialog.locate.click()
        self.assertFalse(dialog.locate.isEnabled())
        self.assertNotIn(w.t("Missing"), dialog.model.index(0).data())
        dialog.clear.click()
        dialog.load.click()
        self.assertEqual(w.requests.pending, [3, 1, 2])
        self.assertEqual(w.queue, [DEMO, self.a, self.a, self.a])
        self.assertIs(w.engine.current, deck)
        dialog.accept()

    def test_library_selection_inserts_first_last_or_now_then_resumes(self):
        w = self.w
        w.play()
        wait_for(lambda: w.engine.position > 0)
        deck = w.engine.current
        w.s["library"] = [self.c, self.b, self.a]
        w.switch("Library")
        w.select_rows([0, 2])
        w.toggle_requests([2])
        menu = QMenu(w)
        w.fill(menu, w.playlist_tools(w.selected()))
        items = action(menu, "Requests").menu()
        action(items, "Request first").trigger()
        self.assertEqual(w.requests.pending, [4, 1, 2])
        self.assertEqual(w.selected(), [0, 2])
        action(items, "Request last").trigger()
        self.assertEqual(w.requests.pending, [2, 4, 1])
        self.assertIs(w.engine.current, deck)
        self.assertEqual(w.index, 0)
        action(items, "Play requests now").trigger()
        self.assertEqual(w.index, 4)
        self.assertEqual(w.requests.pending, [1, 2])
        self.assertEqual(w.queue, [DEMO, self.a, self.b, self.a, self.c])
        self.assertEqual(w.view, "Library")
        self.assertEqual(w.selected(), [0, 2])
        action(items, "Manage requests").trigger()
        self.assertEqual(w.request_dialog.model.rows, [1, 2])
        w.request_dialog.accept()
        for i in [1, 2, 3]:
            w.step(1)
            self.assertEqual(w.index, i)

    def test_smart_view_uses_display_order_captured_at_menu_open(self):
        w = self.w
        w.s["smart_views"]["Played"] = PRESETS["Most played"]
        w.s["library"] = [self.a, self.b, self.c]
        w.s["statistics"] = {self.a: {"plays": 1}, self.c: {"plays": 3}}
        w.switch("Library")
        picker = w.library_bar.picker
        picker.use(("saved", "Played"))
        self.assertEqual(w.visible, [2, 0])
        menu = QMenu(w)
        w.fill(menu, picker.menu_entries())
        items = action(menu, "Request results").menu()
        w.s["library"].reverse()
        w.refresh()
        action(items, "Request last").trigger()
        self.assertEqual(w.requests.pending, [4, 1])
        self.assertEqual(w.queue[-1], self.c)
        self.assertEqual(w.view, "Library")
        self.assertEqual(picker.key, ("saved", "Played"))

    def test_requesting_only_encore_reuses_the_second_live_copy(self):
        w = self.w
        w.s["playlists"]["Copies"] = [self.a, self.a]
        w.s["entry_titles"]["Copies"] = {"0": [self.a, "Intro"], "1": [self.a, "Encore"]}
        w.s["entry_titles"][""] = {"1": [self.a, "Intro"], "3": [self.a, "Encore"]}
        w.s["playlist"] = "Copies"
        w.switch("Playlists")
        menu = QMenu(w)
        w.fill(menu, w.playlist_tools([1]))
        action(action(menu, "Requests").menu(), "Request first").trigger()
        self.assertEqual(w.requests.pending, [3])
        self.assertEqual(w.entry_override(3, queue=True), "Encore")

    def test_empty_queue_repeated_saved_playlist_with_titles(self):
        w = self.w
        w.queue.clear()
        w.s["playlists"]["Copies"] = [self.a, self.c, self.a]
        w.s["entry_titles"]["Copies"] = {"2": [self.a, "Encore"]}
        w.s["playlist"] = "Copies"
        w.switch("Playlists")
        menu = QMenu(w)
        w.fill(menu, w.playlist_tools([0, 1, 2]))
        request = action(action(menu, "Requests").menu(), "Request last")
        request.trigger()
        request.trigger()
        self.assertEqual(w.queue, [self.a, self.c, self.a])
        self.assertEqual(w.requests.pending, [0, 1, 2])
        self.assertEqual(w.entry_override(2, queue=True), "Encore")
        self.assertEqual(w.engine.state, "Stopped")
        self.assertEqual(w.view, "Playlists")
