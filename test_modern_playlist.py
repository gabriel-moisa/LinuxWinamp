"""Interaction and painting checks for the Modern Silver playlist."""

from unittest.mock import patch

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QImage, QPainter, QPaintEvent
from PyQt6.QtTest import QTest

import modern_playlist
from media import DEMO, basic_info
from skin import MODERN
from test_linuxwinamp import WindowCase

LEFT = Qt.MouseButton.LeftButton
SHIFT = Qt.KeyboardModifier.ShiftModifier


class TestModernPlaylist(WindowCase):
    def editor(self, count=60, **settings):
        w = self.w
        w.queue[:] = [DEMO] * count
        w.s.update(skin_scale=125, **settings)
        w.refresh()
        w.set_skin(MODERN)
        QTest.qWait(60)
        return w.desk.panels["playlist"]

    def test_row_selection_requests_and_double_click(self):
        e = self.editor()
        e.setFocus()
        area = e.rows_rect()
        self.assertIsNone(e.row(QPoint(50, area.top() - 1)))
        self.assertIsNone(e.row(QPoint(50, area.top() + e.rows * e.row_height)))
        for row in range(e.rows):
            point = QPoint(50, area.top() + row * e.row_height + 5)
            self.assertEqual(e.row(point), row)
            self.assertIsNone(e.row(QPoint(area.right() + 1, point.y())))
        start = QPoint(50, area.top() + e.row_height + 5) * e.scale
        end = QPoint(50, area.top() + 3 * e.row_height + 5) * e.scale
        QTest.mouseClick(e, LEFT, pos=start)
        QTest.mouseClick(e, LEFT, SHIFT, end)
        self.assertEqual(list(e.selection), [1, 2, 3])
        QTest.keyClick(e, Qt.Key.Key_Down, SHIFT)
        self.assertEqual(list(e.selection), [1, 2, 3, 4])
        QTest.mouseClick(e, LEFT, Qt.KeyboardModifier.AltModifier, start)
        self.assertEqual(self.w.requests.pending, [1])
        self.assertTrue(e.row_text(1, DEMO, {})[0].startswith("[1]"))
        with patch.object(self.w, "start") as play:
            QTest.mouseDClick(e, LEFT, pos=end)
            play.assert_called_once_with(3)

    def test_resize_reveal_and_keyboard_menu_anchor(self):
        e = self.editor(500, skin_sizes={"playlist": [420, 290]})
        old_rows = e.rows
        e.desk.shade("playlist")
        e.desk.resize_panel("playlist", 344, 145)
        self.w.reveal_queue_row(369)
        QTest.qWait(55)
        self.assertLess(e.rows, old_rows)
        self.assertTrue(e.top <= 369 < e.top + e.rows)
        with patch.object(self.w, "menu") as menu:
            e.command("Shift+F10")
            anchor = e.mapFromGlobal(menu.call_args.args[1])
            self.assertEqual(e.row(anchor / e.scale), 369)
        self.assertEqual(self.w.index, 0)
        self.assertIsNone(self.w.engine.current)

    def test_large_queue_scroll_thumb_keeps_grab_offset(self):
        e = self.editor(17000)
        e.shift(6213)
        e.grab()
        track = e.controls["Queue"][0]
        x = track.center().x()
        press = QPoint(x, round(modern_playlist.thumb_y(e)) + 2)
        QTest.mousePress(e, LEFT, pos=press * e.scale)
        self.assertEqual(e.top, 6213)
        QTest.mouseMove(e, QPoint(x, track.bottom()) * e.scale)
        self.assertEqual(e.top + e.rows, len(self.w.queue))
        QTest.mouseMove(e, QPoint(x, track.top()) * e.scale)
        self.assertEqual(e.top, 0)
        QTest.mouseRelease(e, LEFT, pos=press * e.scale)
        self.assertFalse(e.selection)

    def test_footer_actions_are_separate_from_menu_bar_and_resize_grip(self):
        e = self.editor()
        for scale in (100, 125, 200):
            e.desk.change("skin_scale", scale)
            QTest.qWait(30)
            for name in ("Add", "Remove", "Select all", "Menu", "Playlists"):
                rect, *_ = e.controls[name]
                self.assertEqual(e.hit(rect.center()), name)
                self.assertIsNone(e.row(rect.center()))
                self.assertLess(rect.right() * e.scale, e.width() - 20)
                with patch.object(self.w, "menu") as menu:
                    QTest.mouseClick(e, LEFT, pos=rect.center() * e.scale)
                    menu.assert_called_once()
            old = self.w.s["remaining_time"]
            point = e.controls["Remaining time"][0].center()
            QTest.mouseClick(e, LEFT, pos=point * e.scale)
            self.assertNotEqual(self.w.s["remaining_time"], old)

    def test_long_title_highlight_duration_and_partial_clock(self):
        e = self.editor()
        self.w.set_transparency(0)
        self.w.lookup[DEMO] = dict(basic_info(DEMO), title="Școală 東京 " * 20, length=6337)
        e.select([1])
        self.w.total.setText("1:45:37")
        self.w.elapsed.setText("−1:22:05")
        image = e.grab().toImage()
        z = e.scale * image.devicePixelRatio()
        area = e.rows_rect()
        for row, color in [(1, "selectedbg"), (2, "normalbg")]:
            x = round((area.right() - 40) * z)
            y = round((area.top() + row * e.row_height + 5) * z)
            self.assertEqual(image.pixelColor(x, y).rgb(), e.desk.colors[color].rgb())
        x = round((area.right() - 30) * z)
        y = round(area.top() * z)
        self.assertTrue(
            any(
                image.pixelColor(a, b).lightness() > 170
                for a in range(x, x + round(29 * z))
                for b in range(y, y + round(e.row_height * z))
            )
        )
        self.assertTrue(e.clock_rect().contains(e.controls["Remaining time"][0].center() * e.scale))
        controls = e.controls.copy()
        surface = QImage(e.size(), QImage.Format.Format_ARGB32_Premultiplied)
        with patch.object(e, "draw_rows") as rows, QPainter(surface) as p:
            with patch.object(modern_playlist, "label", wraps=modern_playlist.label) as draw:
                e.paint_surface(p, QPaintEvent(e.clock_rect()))
            rows.assert_not_called()
            self.assertEqual(draw.call_args.args[2], "−1:22:05/1:45:37")
        e.p = None
        self.assertEqual(e.controls, controls)
