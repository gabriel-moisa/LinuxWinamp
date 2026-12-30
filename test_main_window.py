"""Hide and recover the Classic player without changing the open modules."""

from copy import deepcopy
from unittest.mock import patch

from PyQt6.QtCore import QEvent, QPoint, Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from media import DEMO
from state import layout_defaults
from test_linuxwinamp import WindowCase, wait_for


class TestMainWindow(WindowCase):
    def open(self, shown=("eq", "playlist"), floating=()):
        w = self.w
        w.s.update(
            skin_scale=125,
            skin_panels=list(shown),
            skin_floating=list(floating),
            skin_module_scales={"eq": 167},
            skin_sizes={"playlist": [374, 272]},
        )
        w.set_skin(self.classic_skin())
        QTest.qWait(65)
        return w.desk

    def actions(self, key):
        with patch.object(self.w, "exec_menu") as menu:
            self.w.desk.menu(key, keyboard=True)
        return {a.text(): a for a in menu.call_args.args[0].actions()}

    def test_hotkey_keeps_docked_tools_in_place_and_tray_restores_everything(self):
        w = self.w
        d = self.open()
        main, eq, pl = (d.panels[k] for k in ("main", "eq", "playlist"))
        w.queue[:] = [DEMO] * 30
        w.start(3)
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        pl.select([4, 5])
        positions = [p.mapToGlobal(QPoint()) for p in (main, eq, pl)]
        sizes = [p.size() for p in (main, eq, pl)]
        QTest.keyClick(w, Qt.Key.Key_W, Qt.KeyboardModifier.AltModifier)
        self.assertTrue(d.main_hidden)
        self.assertFalse(main.isVisible())
        self.assertTrue(eq.isVisible() and pl.isVisible())
        self.assertFalse(w.mask().intersects(main.geometry()))
        self.assertTrue(w.mask().contains(eq.geometry().center()))
        self.assertEqual(w.tray_show.text(), w.t("Show player"))
        self.assertFalse(d.timer.isActive())
        self.assertEqual([p.mapToGlobal(QPoint()) for p in (main, eq, pl)], positions)
        self.assertEqual([p.size() for p in (main, eq, pl)], sizes)
        self.assertFalse(self.actions("eq")["Main window\tAlt+W"].isChecked())
        w.tray_show.trigger()
        self.assertTrue(main.isVisible() and eq.isVisible() and pl.isVisible())
        self.assertTrue(self.actions("main")["Main window\tAlt+W"].isChecked())
        self.assertEqual(w.tray_show.text(), w.t("Hide"))
        self.assertEqual(list(pl.selection), [4, 5])
        self.assertIs(w.engine.current, deck)
        self.assertEqual(w.index, 3)

    def test_only_floating_tools_no_invisible_host_and_keyboard_return(self):
        w = self.w
        d = self.open(floating=["eq", "playlist"])
        eq, pl = d.panels["eq"], d.panels["playlist"]
        wait_for(lambda: eq.isVisible() and pl.isVisible())
        d.toggle_main()
        QTest.qWait(50)
        self.assertTrue(d.host_hidden)
        self.assertFalse(w.isVisible())
        self.assertTrue(eq.isVisible() and pl.isVisible())
        QTest.keyClick(eq, Qt.Key.Key_W, Qt.KeyboardModifier.AltModifier)
        wait_for(w.isVisible)
        self.assertFalse(d.main_hidden)
        self.assertTrue(d.panels["main"].isVisible())
        d.toggle_main()
        self.actions("playlist")["Main window\tAlt+W"].trigger()
        self.assertTrue(w.isVisible())
        self.assertFalse(d.main_hidden)
        self.assertEqual(w.s["skin_floating"], ["eq", "playlist"])

    def test_held_shortcut_and_keyboard_menus_target_the_focused_floating_tool(self):
        w = self.w
        d = self.open(floating=["eq", "playlist"])
        pl = d.panels["playlist"]
        alt = Qt.KeyboardModifier.AltModifier
        if w.wayland:
            # Mutter may have given focus to EQ. Map the intended shortcut
            # recipient last before simulating a key on it.
            self.assertTrue(QTest.qWaitForWindowExposed(pl, 1500))
            pl.hide()
            pl.show()
        pl.activateWindow()
        pl.setFocus()
        wait_for(lambda: d.focus_key() == "playlist")
        QTest.keyClick(pl, Qt.Key.Key_W, alt)
        repeat = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_W, alt, "w", True, 1)
        QApplication.sendEvent(pl, repeat)
        self.assertTrue(d.main_hidden)
        pl.activateWindow()
        pl.setFocus()
        wait_for(lambda: d.focus_key() == "playlist")
        for key, modifiers in [
            (Qt.Key.Key_W, alt | Qt.KeyboardModifier.ControlModifier),
            (Qt.Key.Key_F, alt),
        ]:
            with patch.object(w, "exec_menu") as show:
                QTest.keyClick(pl, key, modifiers)
            menu, point = show.call_args.args
            self.assertIs(menu.parent(), pl)
            self.assertEqual(point, d.menu_point("playlist"))
        next(a for a in menu.actions() if a.text() == "Dock").trigger()
        self.assertFalse(pl.isWindow())
        self.assertTrue(d.panels["eq"].isWindow())

    def test_toggle_last_tool_or_switch_to_regular_never_strands_player(self):
        w = self.w
        d = self.open(["eq"], ["eq"])
        d.toggle_main()
        d.toggle("eq")
        self.assertTrue(w.isVisible())
        self.assertTrue(d.panels["main"].isVisible())
        self.assertEqual(w.s["skin_panels"], [])
        with patch.object(w, "minimize") as minimize:
            d.toggle_main()
            minimize.assert_called_once()
        d.toggle("eq")
        d.toggle_main()
        w.set_skin("")
        self.assertIsNone(w.desk)
        self.assertTrue(w.isVisible())
        self.assertTrue(w.table.isVisible())
        self.assertTrue(w.mask().isEmpty())

    def test_drag_cancel_detach_dock_and_zoom_while_main_is_hidden(self):
        w = self.w
        d = self.open(["eq"])
        eq = d.panels["eq"]
        sizes = (d.panels["main"].size(), eq.size())
        d.toggle_main()
        original = deepcopy({k: w.s[k] for k in layout_defaults() if k != "skin_positions"})
        d.begin_move(eq)
        self.assertTrue(eq.isWindow() and eq.isVisible())
        d.finish_move(cancel=True)
        self.assertFalse(eq.isWindow())
        self.assertTrue(eq.isVisible())
        d.detach("eq")
        self.assertTrue(eq.isWindow() and eq.isVisible())
        d.dock("eq")
        self.assertFalse(eq.isWindow())
        self.assertTrue(eq.isVisible())
        self.assertTrue(d.main_hidden)
        self.assertEqual(original, {k: w.s[k] for k in original})
        self.assertEqual(eq.size(), sizes[1])
        d.set_scale("main", 150)
        self.assertEqual(eq.size(), sizes[1])
        d.toggle_main()
        self.assertGreater(d.panels["main"].width(), sizes[0].width())
        self.assertEqual(eq.size(), sizes[1])

    def test_alt_w_from_floating_library_search_and_panel_shortcuts(self):
        w = self.w
        d = self.open(["eq", "playlist", "thinger", "library"], ["library"])
        library = d.panels["library"]
        actions = self.actions("library")
        for key in ("Equalizer\tAlt+G", "Library\tAlt+L", "Queue\tAlt+E", "Thinger"):
            self.assertTrue(actions[key].isChecked())
        self.assertIn("Settings\tCtrl+P", actions)
        self.assertIn("Skins\tCtrl+Alt+W", actions)
        self.assertIn("Dock", actions)
        self.assertIn("Compact mode", actions)
        library.activateWindow()
        w.search.setText("abc")
        w.search.setFocus()
        wait_for(w.search.hasFocus)
        for hidden in [True, False]:
            QTest.keyClick(
                QApplication.focusWidget(), Qt.Key.Key_W, Qt.KeyboardModifier.AltModifier
            )
            QTest.qWait(100)
            self.assertEqual(d.main_hidden, hidden)
            self.assertTrue(library.isVisible())
            self.assertTrue(w.search.hasFocus())
        QTest.keyClick(QApplication.focusWidget(), Qt.Key.Key_V)
        self.assertEqual(w.search.text(), "abcv")

    def test_hidden_player_is_session_only_and_all_tools_survive_group_minimize(self):
        w = self.w
        d = self.open(floating=["eq", "playlist"])
        d.toggle_main()
        with patch.object(w, "has_tray", return_value=True):
            w.minimize()
            self.assertTrue(w.in_tray)
            self.assertFalse(any(p.isVisible() for p in d.panels.values()))
            w.reveal()
        self.assertFalse(w.in_tray)
        self.assertTrue(all(d.panels[k].isVisible() for k in ("main", "eq", "playlist")))
        d.toggle_main()
        w.save()
        w = self.reopen()
        self.assertTrue(w.desk.panels["main"].isVisible())
        self.assertEqual(w.s["skin_module_scales"], {"eq": 167})
        self.assertEqual(w.s["skin_floating"], ["eq", "playlist"])
