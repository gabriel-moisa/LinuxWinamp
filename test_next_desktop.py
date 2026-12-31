"""One-shot launcher commands and explicit desktop shortcut registration."""

import os
import subprocess
from pathlib import Path
from unittest.mock import Mock, patch

import dbus
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QKeySequenceEdit, QPushButton

import desktop
import file_actions
import global_keys
import keyboard_navigation
from media import DEMO
from skin import MODERN
from state import snapshot, validate
from test_linxamp import WindowCase, wait_for


class TestOneShot(WindowCase):
    def test_explicit_actions_including_unicode_folders_and_dash_paths(self):
        folder = self.root / "Muzică locală"
        folder.mkdir()
        sources = []
        for name in ("-intro.mp3", "02 song.mp3"):
            path = folder / name
            path.write_bytes(Path(DEMO).read_bytes())
            sources.append(str(path))
        w = self.w
        w.queue.clear()
        w.s["enqueue"] = False
        w.open_items([DEMO, DEMO], action="enqueue")
        wait_for(lambda: not w.workers)
        self.assertEqual(w.engine.state, "Stopped")
        w.set_entry_titles("", {"1": [DEMO, "Repeat"]})
        w.requests.set_pending([1])
        w.open_items([str(folder)], action="insert")
        wait_for(lambda: not w.workers)
        self.assertEqual(w.queue, [DEMO, *sources, DEMO])
        self.assertEqual(w.entry_override(3, queue=True), "Repeat")
        self.assertEqual(w.requests.pending, [3])
        self.assertFalse(w.s["enqueue"])
        w.open_items([DEMO], action="enqueue-play")
        wait_for(lambda: not w.workers and w.engine.state == "Playing")
        self.assertEqual(w.index, 4)
        w.s["enqueue"] = True
        w.open_items(sources, action="play")
        wait_for(lambda: not w.workers and w.engine.state == "Playing")
        self.assertEqual(w.queue, sources)
        self.assertTrue(w.s["enqueue"])

    def test_cli_forwarding_and_missing_arguments(self):
        with patch("desktop.connect", return_value=True) as connect:
            self.assertIsNone(desktop.launch_request(["--insert", "--", "-x.mp3"]))
            connect.assert_called_once_with([str(Path.cwd() / "-x.mp3")], "insert")
            with self.assertRaises(ValueError):
                desktop.launch_request(["--enqueue"])
        with patch("desktop.dbus.Interface") as interface:
            desktop.activate_owner(Mock(), [DEMO], action="play")
            self.assertEqual(interface.return_value.OpenItems.call_args.args[:2], ("play", [DEMO]))
            interface.return_value.Activate.assert_not_called()

    def test_file_manager_actions_are_opt_in_and_never_replace_local_changes(self):
        with patch.dict(os.environ, XDG_DATA_HOME=str(self.root / "data")):
            self.assertFalse(file_actions.enabled())
            file_actions.configure(True)
            self.assertTrue(file_actions.enabled())
            with patch.object(Path, "open", side_effect=PermissionError):
                self.assertFalse(file_actions.enabled())
            scripts = file_actions.files()
            self.assertEqual(len(scripts), 9)
            nautilus = next(p for p in scripts if p.name == "Play in LinxAmp")
            self.assertIn('--play -- "$@"', nautilus.read_text())
            self.assertTrue(all(os.access(p, os.X_OK) for p in scripts))
            self.assertFalse((self.root / "mimeapps.list").exists())
            nautilus.write_text("# custom")
            with self.assertRaises(FileExistsError):
                file_actions.configure(True)
            file_actions.configure(False)
            self.assertEqual([p for p in scripts if p.exists()], [nautilus])


class TestDesktopKeys(WindowCase):
    def test_validation_opt_in_and_binding_conflicts(self):
        w = self.w
        self.assertFalse(global_keys.bindings(w.s))
        state = validate(
            {
                "global_keys": True,
                "bindings": {
                    "next": "Ctrl+Alt+N",
                    "previous": "Alt+Ctrl+N",
                    "stop": "S",
                    "mute": "F11",
                    "show": "F7",
                    "unknown": "F8",
                },
            }
        )
        self.assertEqual(state["bindings"], {"next": "Ctrl+Alt+N", "show": "F7"})
        self.assertEqual(global_keys.bindings(state)["next"], ("next", 12, "n", "CTRL+ALT+n"))
        state["global_keys"] = False
        state["media_keys"] = True
        self.assertTrue(all(key.startswith("media_") for key in global_keys.bindings(state)))
        snapshot(state)["bindings"].clear()
        self.assertEqual(state["bindings"]["show"], "F7")

    def test_shortcut_editor_catches_duplicates_before_save(self):
        def interact(dlg, layout):
            button = QPushButton(dlg)
            button.setObjectName("primary")
            fields = dlg.findChildren(QKeySequenceEdit)
            for field in fields[:2]:
                field.setKeySequence(global_keys.QKeySequence("Ctrl+Alt+9"))
            self.assertFalse(button.isEnabled())
            fields[1].clear()
            self.assertTrue(button.isEnabled())
            return False

        with patch.object(self.w, "accept_dialog", side_effect=interact):
            self.w.global_keys.edit()
        self.assertEqual(self.w.s["bindings"], {})

    def test_portal_accept_activation_cancel_and_dispose(self):
        w = self.w
        bus = Mock()
        bus.get_unique_name.return_value = ":1.75"
        action, failed = Mock(), Mock()
        with (
            patch("global_keys.dbus.SessionBus", return_value=bus),
            patch("global_keys.dbus.Interface") as api,
        ):
            p = global_keys.Portal(w, action, failed)
            p.bind({"toggle": ("toggle", 4, "F9", "CTRL+F9")})
            response = bus.add_signal_receiver.call_args.args[0]
            response(0, {"session_handle": "/session/test"})
            api.return_value.BindShortcuts.assert_called_once()
            reply = bus.add_signal_receiver.call_args.args[0]
            reply(0, {"shortcuts": [("toggle", {"trigger_description": "Ctrl + F9"})]})
            p.activated("/session/other", "toggle", 0, {})
            action.assert_not_called()
            p.activated("/session/test", "toggle", 0, {})
            action.assert_called_once_with("toggle")
            p.close()
            p.activated("/session/test", "toggle", 0, {})
            action.assert_called_once()
            p = global_keys.Portal(w, action, failed)
            p.bind({})
            bus.add_signal_receiver.call_args.args[0](1, {})
            failed.assert_called_once()
            self.assertTrue(p.closed)

    def test_hidden_x11_registration_delivery_conflict_and_release(self):
        if not os.getenv("LINXAMP_PRIVATE_X11") or QApplication.platformName() != "xcb":
            # Never reserve a key on the desktop running the test suite.
            with (
                patch("global_keys.X11", side_effect=OSError("unavailable")),
                patch("global_keys.Portal", side_effect=dbus.DBusException("unavailable")),
            ):
                self.w.s.update(bindings={"mute": "Ctrl+Alt+F9"}, global_keys=True)
                self.w.global_keys.apply()
                self.assertIn("unavailable", self.w.global_keys.problem)
            return
        w = self.w
        w.hide()
        w.s.update(bindings={"mute": "Ctrl+Alt+9"}, global_keys=True)
        w.global_keys.apply()
        self.assertFalse(w.global_keys.problem)
        received = []
        second = global_keys.X11(w, received.append)
        self.addCleanup(second.close)
        other = global_keys.bindings(w.s)
        other["next"] = ("next", *global_keys.parse("Ctrl+Alt+8"))
        self.assertEqual(second.bind(other), ["CTRL+ALT+9"])
        subprocess.run(["xdotool", "key", "ctrl+alt+8"], check=True)
        wait_for(lambda: received == ["next"])
        before = w.s["mute"]
        subprocess.run(["xdotool", "key", "ctrl+alt+9"], check=True)
        wait_for(lambda: w.s["mute"] != before)
        self.assertFalse(w.isVisible())
        w.global_keys.close()
        self.assertEqual(second.bind(global_keys.bindings(w.s)), [])
        second.close()

    def test_tab_activation_eq_gain_and_localized_names(self):
        w = self.w
        w.s.update(skin_panels=["eq", "playlist"], lang="ro", eq=[0] * 11)
        w.set_skin(MODERN)
        self.app.processEvents()
        main, eq = w.desk.panels["main"], w.desk.panels["eq"]
        main.grab()
        eq.grab()
        main.setFocus()
        QTest.keyClick(main, Qt.Key.Key_Tab)
        self.assertIn(main.key_control, main.controls)
        keyboard_navigation.focus(main, "Stop")
        self.assertIn("Oprește", main.accessibleName())
        keyboard_navigation.focus(eq, "320 Hz")
        QTest.keyClick(eq, Qt.Key.Key_Up, Qt.KeyboardModifier.ShiftModifier)
        self.assertAlmostEqual(w.s["eq"][eq.gain_index("320 Hz")], 0.1)
        self.assertIn("0.1", eq.accessibleDescription())
        QTest.keyClick(eq, Qt.Key.Key_Escape)
        self.assertIsNone(eq.key_control)

    def test_cycle_skips_hidden_windows(self):
        w = self.w
        w.s.update(skin_panels=["eq", "playlist"], skin_floating=["eq", "playlist"])
        w.set_skin(MODERN)
        self.app.processEvents()
        eq, pl = w.desk.panels["eq"], w.desk.panels["playlist"]
        pl.hide()
        with patch.object(eq, "activateWindow") as activate:
            QTest.keyClick(w, Qt.Key.Key_Tab, Qt.KeyboardModifier.ControlModifier)
            activate.assert_called_once()
        with patch.object(w, "activateWindow") as activate:
            self.assertTrue(keyboard_navigation.cycle_windows(w, eq, -1))
            activate.assert_called_once()
