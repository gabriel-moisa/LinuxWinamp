"""Transport, width-dependent controls and titles in Modern WindowShade."""

from PyQt6.QtCore import QPoint, QRect, Qt
from PyQt6.QtTest import QTest

import modern_shade
from media import DEMO
from modern_controls import theme_hover
from skin import MODERN
from test_linxamp import WindowCase, wait_for

LEFT = Qt.MouseButton.LeftButton


class TestModernShade(WindowCase):
    def open_shades(self, width=354, zoom=100):
        w = self.w
        w.s.update(
            modern_width=width,
            skin_scale=zoom,
            skin_panels=["playlist"],
            skin_shaded=["main", "playlist"],
        )
        w.queue[:] = [DEMO] * 2
        w.refresh()
        w.set_skin(MODERN)
        QTest.qWait(45)
        main, playlist = (w.desk.panels[key] for key in ("main", "playlist"))
        for panel in main, playlist:
            panel.grab()
            # At reduced zoom, rounding either edge can cost a widget pixel.
            self.assertAlmostEqual(panel.height(), 25 * panel.scale, delta=1)
        self.assertEqual(main.logical_width, width)
        return main, playlist

    def click(self, panel, key):
        panel.grab()
        center = panel.controls[key][0].center()
        self.assertEqual(panel.hit(center), key)
        QTest.mouseClick(panel, LEFT, pos=center * panel.scale)
        self.app.processEvents()

    def test_search_clock_and_lcd_highlight_only_the_hovered_control(self):
        main, _ = self.open_shades(806)
        self.w.set_colors("Good Ol' Winamp")
        fill, _ = theme_hover(self.w.colors)
        main.hover_control(None)
        for key in ("Search", "Remaining time", "LCD"):
            with self.subTest(key=key):
                box = main.controls[key][0]
                box = QRect(box.topLeft() * main.scale, box.size() * main.scale)
                idle = main.grab(box).toImage()
                main.hover_control(key)
                lit = main.grab(box).toImage()
                self.assertNotEqual(lit, idle)
                self.assertTrue(
                    any(
                        lit.pixelColor(x, y).name() == fill
                        for y in range(lit.height())
                        for x in range(lit.width())
                    )
                )
                main.hover_control(None)
                self.assertEqual(main.grab(box).toImage(), idle)

    def test_minimum_transport_keeps_playback_while_toggling_playlist_and_restoring(self):
        w = self.w
        main, playlist = self.open_shades(zoom=130)
        self.assertNotIn("Remaining time", main.controls)
        self.assertFalse(modern_shade.scrolls(main))
        self.click(main, "Play")
        wait_for(lambda: w.engine.position > 0.1)
        self.click(main, "Pause")
        wait_for(lambda: w.engine.state == "Paused")
        self.click(main, "Pause")
        wait_for(lambda: w.engine.state == "Playing")
        self.click(main, "Next")
        wait_for(lambda: w.index == 1 and w.engine.position > 0)
        self.click(main, "Previous")
        wait_for(lambda: w.index == 0 and w.engine.position > 0)
        deck = w.engine.current
        self.click(main, "Mute")
        self.assertTrue(w.s["mute"])
        QTest.mouseClick(main, LEFT, pos=QPoint(192, 16) * main.scale)
        self.assertFalse(w.s["mute"])
        self.assertAlmostEqual(w.s["volume"], 50, delta=3)
        for visible in False, True:
            self.click(main, "Queue")
            self.assertEqual(playlist.isVisible(), visible)
        for panel in playlist, main:
            self.click(panel, "Restore")
            self.assertFalse(panel.shaded)
            self.assertGreater(panel.height(), 25 * panel.scale)
        self.assertIs(w.engine.current, deck)

    def test_seek_both_shades_while_paused_without_selecting_a_playlist_row(self):
        w = self.w
        main, playlist = self.open_shades(518)
        w.start(0)
        wait_for(lambda: w.engine.position > 0.1 and w.engine.duration > 0)
        self.click(main, "Pause")
        wait_for(lambda: w.engine.state == "Paused")
        deck = w.engine.current
        for panel, fraction in ((playlist, 0.5), (main, 0.75)):
            panel.grab()
            rect = panel.controls["Jump to time"][0]
            x = rect.x() + 12 + round((rect.width() - 24) * fraction)
            point = QPoint(x, rect.center().y()) * panel.scale
            QTest.mousePress(panel, LEFT, pos=rect.center() * panel.scale)
            QTest.mouseMove(panel, point)
            self.assertAlmostEqual(panel.preview, fraction, delta=0.02)
            QTest.mouseRelease(panel, LEFT, pos=point)
            wait_for(
                lambda target=fraction: abs(w.engine.position / w.engine.duration - target) < 0.03
            )
        self.assertFalse(playlist.selection)
        self.assertIs(w.engine.current, deck)
        self.assertEqual(w.engine.state, "Paused")
        was_remaining = w.s["remaining_time"]
        self.click(main, "Remaining time")
        self.assertNotEqual(w.s["remaining_time"], was_remaining)

    def test_wide_shade_reveals_controls_in_stages(self):
        w = self.w
        main, _ = self.open_shades(574)
        self.assertTrue(modern_shade.has_visual(main))
        initial = w.scope.waveform
        self.click(main, "LCD")
        self.assertNotEqual(w.scope.waveform, initial)
        self.click(main, "Controls")
        self.assertFalse(modern_shade.has_visual(main))
        repeat, shuffle = w.s["repeat"], w.s["shuffle"]
        self.click(main, "Repeat")
        self.click(main, "Shuffle")
        self.assertNotEqual(w.s["repeat"], repeat)
        self.assertNotEqual(w.s["shuffle"], shuffle)
        self.assertNotIn("Config", main.controls)
        w.desk.change("modern_width", 598)
        self.click(main, "Config")
        eq = w.desk.panels["eq"]
        self.assertTrue(eq.isVisible())
        self.click(main, "Config")
        self.assertFalse(eq.isVisible())
        self.assertNotIn("Colors", main.controls)
        w.desk.change("modern_width", 704)
        self.click(main, "Colors")
        self.assertEqual(eq.config_tab, "colors")
        self.assertTrue(modern_shade.has_visual(main))
        original = w.s["color_theme"]
        self.click(main, "Next color")
        self.assertNotEqual(w.s["color_theme"], original)
        self.click(main, "Previous color")
        self.assertEqual(w.s["color_theme"], original)
        self.click(main, "Controls")
        main.grab()
        self.assertNotIn("Colors", main.controls)

    def test_title_scrolls_in_both_shades_and_falls_back_to_unicode(self):
        main, playlist = self.open_shades(518)
        desk = self.w.desk
        desk.title = "Artist - Track " * 8
        for panel in main, playlist:
            self.assertTrue(modern_shade.scrolls(panel))
            self.assertTrue(panel.shade_bitmap)
            before = panel.grab().toImage()
            desk.scroll_title()
            self.assertNotEqual(panel.grab().toImage(), before)
        desk.title = "Școală 東京"
        for panel in main, playlist:
            self.assertFalse(modern_shade.scrolls(panel))
            self.assertFalse(panel.shade_bitmap)
            panel.grab()
        desk.detach("playlist")
        playlist.grab()
        self.assertIn("Dock", playlist.controls)
        self.assertNotIn("Menu", playlist.controls)
        self.click(playlist, "Dock")
        self.assertFalse(playlist.isWindow())

    def test_long_remaining_time_keeps_minus_and_hour_inside_clock(self):
        main, _ = self.open_shades(435)
        images = []
        rect = main.controls["Remaining time"][0]
        area = QRect(rect.topLeft() * main.scale, rect.size() * main.scale)
        for value in ("−1:23:45", "−2:23:45", "−2:23:46"):
            self.w.elapsed.setText(value)
            images.append(main.grab(area).toImage())
        self.assertNotEqual(images[0], images[1])
        self.assertNotEqual(images[1], images[2])

    def test_shaded_lcd_shares_vu_scope_and_disabled_modes_without_beat_probe(self):
        w = self.w
        main, _ = self.open_shades(806, 125)
        self.click(main, "Play")
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        self.assertFalse(w.engine.stereo_meter)
        self.click(main, "LCD")
        self.assertTrue(w.scope.waveform)
        self.click(main, "LCD")
        self.assertEqual(w.s["modern_lcd"], "vu")
        wait_for(lambda: min(w.scope.levels) > 0)
        self.assertTrue(w.engine.stereo_meter)
        self.assertIsNone(w.engine.visual_mode)
        self.click(main, "LCD")
        self.assertFalse(w.engine.stereo_meter)
        self.assertIsNone(deck.wave_probe)
        self.assertEqual(w.s["modern_lcd"], "off")
        self.click(main, "Restore")
        self.assertTrue(w.engine.stereo_meter)  # Wide player has a separate beat display.
        self.assertIs(w.engine.current, deck)
