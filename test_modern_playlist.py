"""Interaction and painting checks for the Modern Silver playlist."""

from unittest.mock import patch

from PyQt6.QtCore import QEvent, QPoint, QPointF, QRect, Qt
from PyQt6.QtGui import QImage, QMouseEvent, QPainter, QPaintEvent
from PyQt6.QtTest import QTest

import modern_playlist
from media import DEMO, basic_info
from modern_art import luminance
from modern_controls import theme_hover
from skin import MODERN
from test_linxamp import WindowCase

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

    def test_bubblegum_current_track_is_readable_on_both_backgrounds(self):
        e = self.editor()
        self.w.set_colors("BubbleGum")
        colors = e.desk.playlist_colors
        self.assertNotEqual(colors["current"], e.desk.colors["current"])
        for prefix, bg in (("", "normalbg"), ("selected", "selectedbg")):
            for role in ("normal", "current"):
                low, high = sorted((luminance(colors[bg]), luminance(colors[prefix + role])))
                self.assertGreaterEqual((high + 0.05) / (low + 0.05), 4.5)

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
        e = self.editor(500, skin_floating=["playlist"], skin_sizes={"playlist": [500, 300]})
        old_rows = e.rows
        e.desk.shade("playlist")
        e.desk.resize_panel("playlist", 354, 164)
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
        for scale in (100, 125, 130, 200):
            e.desk.change("skin_scale", scale)
            QTest.qWait(30)
            for name in ("Add", "Remove", "Select all", "Menu", "Playlists"):
                rect, *_ = e.controls[name]
                self.assertEqual(e.hit(rect.center()), name)
                self.assertIsNone(e.row(rect.center()))
                self.assertLess(rect.right(), e.logical_width - 19)
                with patch.object(self.w, "menu") as menu:
                    QTest.mouseClick(e, LEFT, pos=rect.center() * e.scale)
                    menu.assert_called_once()
            old = self.w.s["remaining_time"]
            point = e.controls["Remaining time"][0].center()
            QTest.mouseClick(e, LEFT, pos=point * e.scale)
            self.assertNotEqual(self.w.s["remaining_time"], old)

    def test_native_footer_positions_and_pressed_art(self):
        e = self.editor(skin_panels=["playlist"], skin_floating=["playlist"])
        e.desk.set_scale("main", 100)
        self.app.processEvents()
        self.assertEqual(e.rows_rect(), QRect(6, 40, 329, 99))
        self.assertEqual(e.rows, 7)
        self.assertEqual(e.controls["Queue"][0], QRect(335, 40, 13, 99))
        for name, x, width in (
            ("Add", 8, 37),
            ("Remove", 51, 38),
            ("Select all", 95, 31),
            ("Menu", 132, 38),
            ("Playlists", 244, 91),
        ):
            rect = e.controls[name][0]
            self.assertEqual(rect, QRect(x, 145, width, 13))
            e.hover = None
            normal = e.grab(rect).toImage()
            e.hover = name
            hover = e.grab(rect).toImage()
            QTest.mousePress(e, LEFT, pos=rect.center())
            pressed = e.grab(rect).toImage()
            QTest.mouseRelease(e, LEFT, pos=QPoint(10, 38))
            self.assertNotEqual(normal, hover, name)
            self.assertNotEqual(hover, pressed, name)
            self.assertNotEqual(normal, pressed, name)

    def test_clock_changes_width_at_reference_threshold_and_repaints_in_place(self):
        e = self.editor(skin_panels=["playlist"], skin_floating=["playlist"])
        self.w.set_transparency(0)
        e.desk.set_scale("main", 100)
        for width, control_width in [(394, 66), (395, 106)]:
            e.desk.resize_panel("playlist", width, 164)
            self.app.processEvents()
            self.w.total.setText("1:20:30")
            self.w.elapsed.setText("−1:15:55")
            image = e.grab().toImage()
            clock = e.controls["Remaining time"][0]
            self.assertEqual(clock.width(), control_width)
            self.assertGreater(clock.left(), e.controls["Menu"][0].right())
            self.assertLess(clock.right(), e.controls["Playlists"][0].left())
            self.w.elapsed.setText("0:23")
            after = e.grab().toImage()
            self.assertNotEqual(image, after)
            with QPainter(image) as p:
                # Match Panel.paintEvent's rounded-corner rendering at fractional DPR.
                p.setRenderHint(QPainter.RenderHint.Antialiasing, bool(e.corner_radius))
                p.setClipRect(e.clock_rect())
                e.paint_surface(p, QPaintEvent(e.clock_rect()))
            e.p = None
            self.assertEqual(image, after)

    def test_track_hover_follows_pointer_without_shifting_selection(self):
        e = self.editor()
        e.select([1, 2])
        e.hover_control(None)
        self.w.set_transparency(0)
        e.leaveEvent(QEvent(QEvent.Type.Leave))
        idle = e.grab().toImage()
        area = e.rows_rect()
        initial = (e.anchor, e.lead, self.w.index)
        for slot in (0, 1, 3):
            y = area.y() + slot * e.row_height + 5
            point = QPoint(50, y) * e.scale
            event = QMouseEvent(
                QEvent.Type.MouseMove,
                QPointF(point),
                QPointF(e.mapToGlobal(point)),
                Qt.MouseButton.NoButton,
                Qt.MouseButton.NoButton,
                Qt.KeyboardModifier.NoModifier,
            )
            self.app.sendEvent(e, event)
            lit = e.grab().toImage()
            self.assertNotEqual(lit, idle)
            self.assertEqual(e.hover_slot, slot)
            self.assertEqual(list(e.selection), [1, 2])
            self.assertEqual((e.anchor, e.lead, self.w.index), initial)
            if slot in (0, 1):
                right = QPoint(area.right() - 1, y) * (e.scale * lit.devicePixelRatio())
                self.assertEqual(lit.pixelColor(right), idle.pixelColor(right))
        self.app.sendEvent(e, QEvent(QEvent.Type.Leave))
        self.assertEqual(e.grab().toImage(), idle)

    def test_hover_clock_and_thumb_follow_theme_without_changing_selection(self):
        e = self.editor(skin_panels=["playlist"], skin_floating=["playlist"])
        self.w.set_transparency(0)
        e.select([1, 2])
        for scale, theme in ((100, "Good Ol' Winamp"), (130, "Glacier")):
            e.desk.set_scale("main", scale)
            self.w.set_colors(theme)
            self.app.processEvents()
            self.w.elapsed.setText("0:23")
            self.w.total.setText("2:22")
            fill, ink = theme_hover(self.w.colors)
            e.hover_control(None)
            original = e.grab().toImage()
            z = e.scale * original.devicePixelRatio()
            clock = modern_playlist.clock_rect(e)
            rail = modern_playlist.rail(e)
            for name, rect in (
                ("Remaining time", clock),
                ("Queue", QRect(rail.x() + 5, rail.y(), 8, modern_playlist.THUMB)),
            ):
                e.hover_control(name)
                frame = e.grab().toImage()
                colors = [
                    frame.pixelColor(x, y).name()
                    for x in range(round(rect.left() * z), round((rect.right() + 1) * z))
                    for y in range(round(rect.top() * z), round((rect.bottom() + 1) * z))
                ]
                self.assertGreater(colors.count(fill), len(colors) // 3)
                if z == 1:
                    self.assertIn(ink, colors)
                e.hover_control(None)
                self.assertEqual(e.grab().toImage(), original)
            self.assertEqual(list(e.selection), [1, 2])

    def test_hinted_row_keeps_duration_separate_at_fractional_zoom(self):
        e = self.editor()
        self.w.set_colors("Good Ol' Winamp")

        def render(zoom, title):
            image = QImage(600, 50, QImage.Format.Format_ARGB32_Premultiplied)
            image.fill(Qt.GlobalColor.transparent)
            with QPainter(image) as p, patch.object(e, "p", p):
                p.scale(zoom, zoom)
                p.translate(3, 4)
                before = p.deviceTransform()
                modern_playlist.line(e, 0, 0, 260, title, True, "100:02:03", True)
                self.assertEqual(p.deviceTransform(), before)
            return image

        for zoom in (1.3, 1.67, 1.3 * 1.25):
            duration = render(zoom, "")
            both = render(zoom, "[4] 12345. Țară 東京 " * 15)
            # Locate the actual ink so the test is independent of the installed fonts.
            start = next(
                x
                for x in range(duration.width())
                for y in range(duration.height())
                if duration.pixelColor(x, y).alpha()
            )
            split = start - round(4 * zoom)
            self.assertEqual(
                duration.copy(split, 0, 600 - split, 50), both.copy(split, 0, 600 - split, 50)
            )
            self.assertNotEqual(duration, both)
            self.assertTrue(
                all(
                    not both.pixelColor(x, y).alpha()
                    for x in range(both.width())
                    for y in (round(4 * zoom) - 1, round(18 * zoom))
                )
            )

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
            with patch.object(
                modern_playlist, "draw_caption", wraps=modern_playlist.draw_caption
            ) as draw:
                e.paint_surface(p, QPaintEvent(e.clock_rect()))
            rows.assert_not_called()
            self.assertEqual(draw.call_args.args[2], "−1:22:05/1:45:37")
        e.p = None
        self.assertEqual(e.controls, controls)
