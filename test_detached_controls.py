"""Detached Modern controls keep the player scale, focus and frame edges."""

from unittest.mock import patch

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtTest import QTest

import modern_station
import modern_tools
import modern_vis
from skin import MODERN
from test_linuxwinamp import WindowCase


class TestDetachedControls(WindowCase):
    def open_player(self, panels=()):
        self.w.s.update(skin_scale=130, skin_panels=list(panels), modern_visual=True)
        self.w.set_skin(MODERN)
        self.app.processEvents()
        return self.w.desk.panels["main"]

    def test_reattach_button_tracks_zoom_and_only_docks_on_release_inside(self):
        main = self.open_player()
        modern_vis.detach(main)
        window = main.visual_window
        button = window.dock_button
        self.app.processEvents()
        self.assertAlmostEqual(button.width(), 116 * main.scale, delta=1)
        for theme in ("", "Good Ol' Winamp"):
            self.w.set_colors(theme)
            button.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, False)
            idle = button.grab().toImage()
            button.setAttribute(Qt.WidgetAttribute.WA_UnderMouse)
            hover = button.grab().toImage()
            self.assertNotEqual(idle, hover)
            QTest.mousePress(button, Qt.MouseButton.LeftButton)
            self.assertIs(main.visual_window, window)
            self.assertNotEqual(hover, button.grab().toImage())
            QTest.mouseRelease(button, Qt.MouseButton.LeftButton, pos=QPoint(-5, -5))
            self.assertIs(main.visual_window, window)
            self.assertFalse(button.isDown())

        with patch.object(modern_vis, "settings") as settings:
            QTest.mouseClick(button, Qt.MouseButton.RightButton)
            settings.assert_called_once_with(main)
        self.w.desk.set_scale("main", 200)
        self.app.processEvents()
        self.assertAlmostEqual(button.width(), 116 * main.scale, delta=1)
        window.resize(window.minimumSize())
        self.app.processEvents()
        self.assertTrue(window.rect().contains(button.geometry()))
        window.showFullScreen()
        self.assertFalse(button.isVisible())
        QTest.keyClick(window, Qt.Key.Key_Escape)
        self.assertTrue(button.isVisible())
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.assertIsNone(main.visual_window)

    def test_shared_library_frame_has_continuous_side_rails(self):
        self.open_player(["library"])
        modern_tools.album(self.w)
        modern_station.toggle(self.w)
        self.app.processEvents()
        for widget in (
            self.w.album_window,
            self.w.station_info,
            self.w.desk.panels["library"],
        ):
            with self.subTest(window=widget.windowTitle()):
                image = widget.grab().toImage()
                zoom = widget.scale * image.devicePixelRatio()
                # The Library sheet includes an optional divider 51 pixels
                # above the bottom. Neither side rail should inherit it.
                for x in (round(2 * zoom), image.width() - 1 - round(2 * zoom)):
                    y = image.height() - round(51 * zoom)
                    for row in range(y - 2, y + 2):
                        self.assertEqual(image.pixel(x, row), image.pixel(x, y - 4))
