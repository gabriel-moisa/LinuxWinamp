"""Station details are a view of one session, with no external requests."""

from unittest.mock import patch

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

import modern_station
from modern_controls import theme_hover
from radio import StreamSession
from skin import MODERN
from test_linxamp import WindowCase, wait_for


class TestModernStation(WindowCase):
    def open(self):
        w = self.w
        w.s.update(skin_scale=125, skin_panels=["library"])
        w.set_skin(MODERN)
        w.engine.timer.stop()
        w.queue[:] = ["https://example.test/live?channel=1&mode=a"]
        session = w.engine.network = StreamSession(w.src)
        session.live = True
        session.status = None
        session.tags.update(station="Example FM", genre="Jazz", bitrate=192)
        w.engine.state = "Playing"
        modern_station.toggle(w)
        dialog = w.station_info
        wait_for(dialog.isVisible)
        return session, dialog

    def test_open_station_window_follows_live_accent_changes(self):
        session, dialog = self.open()
        for theme in ("Good Ol' Winamp", "BubbleGum", ""):
            self.w.set_colors(theme)
            fill, ink = theme_hover(self.w.colors)
            self.assertIn(f"background:{fill}; color:{ink}", dialog.styleSheet())
            self.assertIs(self.w.station_info, dialog)
            self.assertEqual(dialog.url.text(), session.src)
        dialog.close()

    def test_metadata_refresh_copy_and_close(self):
        session, dialog = self.open()
        self.assertEqual(dialog.station.text(), "Example FM")
        self.assertEqual(dialog.url.text(), session.src)
        self.assertEqual(dialog.track.text(), "")
        self.assertIn("Jazz", dialog.details.text())
        self.assertIn("192 kbps", dialog.details.text())
        self.assertEqual(dialog.status.text(), "Playing")
        session.tags["title"] = "Example artist - Example <title>"
        wait_for(lambda: dialog.track.text() == "Example artist — Example <title>")
        self.assertEqual(dialog.track.textFormat(), Qt.TextFormat.PlainText)
        dialog.copy.click()
        self.assertEqual(self.app.clipboard().text(), session.src)
        dialog.grab()
        self.assertLessEqual(dialog.close_btn.geometry().bottom(), 18 * dialog.scale)
        QTest.mouseClick(dialog.close_btn, Qt.MouseButton.LeftButton)
        self.assertIsNone(self.w.station_info)

    def test_reconnect_and_switch_clear_stale_tags(self):
        w = self.w
        session, dialog = self.open()
        session.tags.update(title="Now", artist="Guest")
        dialog.refresh()
        self.assertEqual(dialog.track.text(), "Guest — Now")
        w.s["station_names"][session.src] = "Saved name"
        session.begin()
        dialog.refresh()
        self.assertEqual(dialog.station.text(), "Saved name")
        self.assertEqual(dialog.status.text(), "Connecting")
        self.assertFalse(dialog.track.text() or dialog.details.text())
        session.status = ("Reconnecting", "1/3")
        dialog.refresh()
        self.assertEqual(dialog.status.text(), "Reconnecting 1/3")
        w.queue[0] = "/tmp/local.mp3"
        dialog.refresh()
        self.assertTrue(dialog.copy.isHidden())
        self.assertEqual(dialog.url.text(), "")
        self.assertEqual(dialog.station.text(), "No active stream")
        modern_station.toggle(w)
        self.assertIsNone(w.station_info)

    def test_tray_preserves_dialog_and_pauses_polling(self):
        w = self.w
        session, dialog = self.open()
        self.assertTrue(dialog.timer.isActive())
        with patch.object(w, "has_tray", return_value=True):
            w.minimize()
            self.assertTrue(dialog.in_tray)
            self.assertFalse(dialog.isVisible() or dialog.timer.isActive())
            session.tags.update(title="Changed", artist="New artist")
            w.reveal()
        wait_for(dialog.isVisible)
        self.assertIs(w.station_info, dialog)
        self.assertTrue(dialog.timer.isActive())
        self.assertEqual(dialog.track.text(), "New artist — Changed")
        QTest.keyClick(dialog, Qt.Key.Key_Escape)
        self.assertIsNone(w.station_info)

    def test_empty_player_and_shutdown_never_start_a_stream(self):
        w = self.w
        with patch.object(w.engine, "start") as start:
            modern_station.toggle(w)
            dialog = w.station_info
            self.assertTrue(dialog.copy.isHidden())
            self.assertFalse(dialog.url.text())
            with patch.object(w, "shutting_down", True):
                dialog.refresh()
                self.assertIsNone(w.station_info)
                self.assertFalse(dialog.timer.isActive())
            start.assert_not_called()
