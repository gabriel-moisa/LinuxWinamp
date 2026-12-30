"""Classic ticker, Unicode fallback and clocks at the original panel width."""

import unittest
from unittest.mock import patch

from PyQt6.QtCore import QPoint, QRect, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter
from PyQt6.QtTest import QTest

import skin_render as render
from classic_panels import Main
from skin import GLYPHS, glyphs
from test_linuxwinamp import WindowCase, wait_for
from ui_graphics import display_text


class TestTickerText(unittest.TestCase):
    def test_native_cells_and_fallback_for_unmapped_characters(self):
        self.assertEqual(glyphs("A…−"), (GLYPHS["a"], GLYPHS["…"], GLYPHS["-"]))
        for title in ("Cântec", "S\u0326i", "Солнце", "東京", "العربية", "?", "👩‍🎤"):
            self.assertIsNone(glyphs(title))

    def test_scroll_by_grapheme_and_fit_wide_letters(self):
        for title in ("a" * 30, "東京" * 7 + "AB", "S\u0326" * 30):
            self.assertFalse(render.TickerText(title, Main.separator).scrolls)
        wide = render.TickerText("東京" * 8, Main.separator)
        self.assertTrue(wide.scrolls)
        self.assertEqual(wide.page(0), "東京" * 7 + "東")
        title = "A" * 28 + "👩‍🎤S\u0326ț" + "B" * 20
        ticker = render.TickerText(title, Main.separator)
        self.assertEqual(ticker.page(0), "A" * 28 + "👩‍🎤")
        self.assertTrue(ticker.page(28).startswith("👩‍🎤Șț"))
        self.assertTrue(ticker.page(29).startswith("Șț"))
        self.assertEqual(ticker.page(len(ticker.units)), ticker.page(0))
        self.assertEqual(ticker.page(len(ticker.units) - 1), " " + "A" * 28)


class TestClassicText(WindowCase):
    def setUp(self):
        super().setUp()
        w = self.w
        w.s.update(skin_scale=100, skin_smooth=False)
        w.set_transparency(0)
        w.set_skin(self.classic_skin(), startup=True)
        self.desk = w.desk
        self.main = self.desk.panels["main"]
        self.editor = self.desk.panels["playlist"]
        wait_for(self.main.isVisible)

    def test_unsupported_unicode_uses_font_fallback_without_losing_marks(self):
        metrics = QFontMetrics(QFont("DejaVu Sans Mono"))
        text = "ȘȚĂ Îâ ☁\ufe0f \U0010ffff"
        self.assertEqual(display_text(metrics, text), text[:-1] + "�")

    def test_bitmap_ascii_and_unicode_ticker_repaint_only_the_title(self):
        self.desk.title = "Original - 012"
        with patch.object(render, "lcd", wraps=render.lcd) as lcd:
            baseline = self.main.grab().toImage().scaled(275, 116)
            lcd.assert_not_called()
        for text in ("Șoapte în zori", "Москва 東京", "أغنية", "A😀"):
            self.desk.title = text
            with patch.object(render, "lcd", wraps=render.lcd) as lcd:
                image = self.main.grab().toImage().scaled(275, 116)
                self.assertEqual(lcd.call_args.args[4], text)
            self.assertNotEqual(image, baseline)
            self.assertEqual(image.copy(0, 0, 109, 110), baseline.copy(0, 0, 109, 110))
            self.assertEqual(image.copy(110, 38, 155, 70), baseline.copy(110, 38, 155, 70))

    def test_scrolling_keeps_the_same_font_between_pages(self):
        self.desk.title = "a" * 50 + "?"
        for offset in (0, 40):
            self.desk.offset = offset
            with patch.object(render, "lcd", wraps=render.lcd) as lcd:
                self.main.grab()
                self.assertEqual(lcd.call_count, 1)
        self.desk.title = "Native…"
        with patch.object(render, "lcd", wraps=render.lcd) as lcd:
            self.main.grab()
            lcd.assert_not_called()

    def test_audio_lcd_keeps_the_last_digit_without_overwriting_unit_labels(self):
        skin = self.desk.skin
        skin.artwork = render.BASE
        with QPainter(skin.sheets["text"]) as painter:
            for n in range(10):
                painter.fillRect(n * 5, 6, 5, 6, QColor.fromHsv(n * 36, 255, 255))

        def image(kbps, hz):
            with patch.object(self.w, "now_info", return_value={"rate": hz, "bitrate": kbps}):
                return self.main.grab().toImage().scaled(275, 116)

        for smooth in (False, True):
            self.desk.change("skin_smooth", smooth)
            for scale in (100, 125, 200):
                self.desk.change("skin_scale", scale)
                blank = image(0, 44100)
                for kbps in (96, 128, 320, 832, 1411, 12288):
                    with self.subTest(smooth=smooth, scale=scale, kbps=kbps):
                        actual = image(kbps, 192000)
                        changed = image(kbps + 1, 193000)
                        for x, width in ((110, 17), (155, 12)):
                            box = QRect(x, 41, width, 10)
                            self.assertNotEqual(actual.copy(box), blank.copy(box))
                            self.assertNotEqual(actual.copy(box), changed.copy(box))
                        for x in (128, 168):
                            box = QRect(x, 41, 20, 10)
                            self.assertEqual(actual.copy(box), blank.copy(box))

    def test_unicode_timer_sleeps_when_hidden_or_shaded_and_reuses_the_layout(self):
        d, w = self.desk, self.w
        w.player_exposed = True
        d.title = "楽" * 17
        with (
            patch.object(w.engine, "state", "Playing"),
            patch.object(d, "visible", return_value=True),
        ):
            d.ticker()
            self.assertTrue(d.timer.isActive())
            cached = self.main.ticker_text()
            for _ in range(40):
                d.scroll_title()
                self.assertIs(self.main.ticker_text(), cached)
            self.main.hide()
            d.ticker()
            self.assertFalse(d.timer.isActive())
            self.main.show()
            w.s["skin_shaded"] = ["main"]
            d.ticker()
            self.assertFalse(d.timer.isActive())

    def test_elapsed_and_remaining_clocks_keep_hour_minute_and_second_digits(self):
        w = self.w
        for smooth in (False, True):
            self.desk.skin.artwork = render.BASE
            self.desk.change("skin_smooth", smooth)
            for scale in (100, 125, 200):
                self.desk.change("skin_scale", scale)
                for elapsed, expected in ((59, "0059"), (3600, "10000"), (90138, "250218")):
                    for remaining in (False, True):
                        w.s["remaining_time"] = remaining
                        w.engine.duration = 100000
                        w.engine.position = 100000 - elapsed if remaining else elapsed
                        w.draw_time(w.engine.position, w.engine.duration)
                        with patch.object(
                            self.main, "draw_digit", wraps=self.main.draw_digit
                        ) as draw:
                            self.main.grab()
                        self.assertEqual(
                            "".join(str(c.args[1]) for c in draw.call_args_list), expected
                        )
                        self.assertEqual(w.elapsed.text().startswith("−"), remaining)
                        self.assertEqual(self.main.hit(QPoint(50, 30)), "Remaining time")

    def test_hour_clock_can_repaint_without_rebuilding_the_panel(self):
        w = self.w
        w.s["remaining_time"] = True
        w.engine.duration = 3601
        w.draw_time(0, 3601)
        QTest.qWait(50)
        with (
            patch.object(self.main, "draw", wraps=self.main.draw) as rebuild,
            patch.object(self.main, "draw_digits", wraps=self.main.draw_digits) as draw,
        ):
            w.engine.position = 2
            w.draw_time(2, 3601)
            wait_for(lambda: draw.called)
            rebuild.assert_not_called()

    def test_narrow_playlist_keeps_duration_separate_from_title(self):
        editor = self.editor
        image = QImage(275, 116, QImage.Format.Format_RGB32)
        with QPainter(image) as painter:
            editor.begin(painter)
            with patch.object(painter, "drawText", wraps=painter.drawText) as draw:
                editor.line(15, 21, 238, "Școală 東京 " * 20, duration="100:35:12")
            duration, title = draw.call_args_list
            rect, flags, text = duration.args
            self.assertEqual(text, "100:35:12")
            self.assertTrue(flags & Qt.AlignmentFlag.AlignRight)
            self.assertGreaterEqual(rect.width(), painter.fontMetrics().horizontalAdvance(text))
            self.assertIsInstance(title.args[0], QRect)
            self.assertLess(title.args[0].right(), rect.left())
            self.assertTrue(title.args[2].endswith("…"))
