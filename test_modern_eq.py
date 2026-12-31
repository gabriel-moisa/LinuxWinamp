"""Integration checks for the native CONFIG drawer, including its detached origin."""

from itertools import pairwise
from unittest.mock import patch

from PyQt6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, QSizeF, Qt
from PyQt6.QtGui import QImage, QMouseEvent, QPainter, QWheelEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QMenu, QMessageBox

import modern_eq
import themes
from equalizer import PRESETS, frequencies
from languages import LANGS
from skin import MODERN, MODERN_NAME
from state import validate
from test_linxamp import WindowCase, wait_for

LEFT = Qt.MouseButton.LeftButton
READOUT = QRect(23, 39, 67, 9)


class TestModernEqualizer(WindowCase):
    def setUp(self):
        super().setUp()
        self.w.s.update(skin_scale=125, skin_panels=["eq"], skin_floating=[])
        self.w.set_skin(MODERN, startup=True)
        self.app.processEvents()
        self.eq = self.w.desk.panels["eq"]
        self.eq.grab()

    def point(self, x, y):
        y += 18 if self.eq.isWindow() else 0
        return (QPointF(x + 0.5, y + 0.5) * self.eq.scale).toPoint()

    def click(self, x, y):
        QTest.mouseClick(self.eq, LEFT, pos=self.point(x, y))

    def tab(self, name):
        self.click({"eq": 62, "options": 132, "colors": 209}[name], 104)
        self.eq.grab()
        self.assertEqual(self.eq.config_tab, name)

    def test_fractional_drawer_captions_follow_their_slots_when_detached(self):
        self.w.set_colors("Good Ol' Winamp")
        self.w.desk.change("skin_scale", 130)
        self.w.desk.change("modern_width", 529)
        self.w.option("eq_layout", "ISO")
        for detached in (False, True):
            if detached:
                self.w.desk.detach("eq")
            with patch.object(modern_eq, "draw_caption", wraps=modern_eq.draw_caption) as draw:
                face = self.eq.grab().toImage()
            with patch.object(modern_eq, "draw_caption"):
                bare = self.eq.grab().toImage()
            labels = {call.args[2]: call.args[1] for call in draw.call_args_list}
            self.assertTrue({"PREAMP", "31.5", "16K", "0 dB", "L", "R"} <= labels.keys())
            dx = (self.eq.logical_width - 354) // 2
            dy = 18 if detached else 0
            scale = self.eq.scale * face.devicePixelRatio()
            for title, slot in labels.items():
                slot = slot.translated(dx, dy)
                if title in ("EQUALIZER", "OPTIONS", "COLOR THEMES"):
                    self.assertTrue(self.eq.controls[title.title()][0].contains(slot))
                rect = QRectF(QPointF(slot.topLeft()) * scale, QSizeF(slot.size()) * scale).toRect()
                self.assertNotEqual(face.copy(rect), bare.copy(rect), title)

    def captions(self):
        with (
            patch.object(modern_eq, "draw_caption", wraps=modern_eq.draw_caption) as draw,
            patch("modern_controls.draw_caption", draw),
        ):
            self.eq.grab()
        return {tuple(call.args[1].getRect()): call.args[2] for call in draw.call_args_list}

    def test_gain_display_fits_signed_extremes_and_returns_to_preset(self):
        w = self.w
        w.option("eq_layout", "ISO")
        w.desk.change("skin_show_tips", False)
        readout = READOUT.getRect()
        for zoom in (100, 130, 175):
            if zoom == 130:
                w.set_colors("Good Ol' Winamp")
            if zoom == 175:
                w.desk.detach("eq")
            w.desk.change("skin_scale", zoom)
            w.apply_eq_preset("Rock")
            self.eq.hover_control(None)
            self.assertEqual(self.captions()[readout], "Rock")
            self.eq.hover_control("Preamp")
            self.assertEqual(self.captions()[readout], "PRE  +0.0 dB")
            for value in (12, -12, -0.1):
                w.option("eq", [value] * 11)
                for control, label in (("Preamp", "PRE"), ("31.5 Hz", "31.5"), ("16000 Hz", "16K")):
                    with self.subTest(zoom=zoom, value=value, control=control):
                        self.eq.hover_control(control)
                        self.assertEqual(self.captions()[readout], f"{label}  {value:+.1f} dB")
            self.eq.hover_control(None)
            self.assertEqual(self.captions()[readout], w.t("Custom"))

    def test_left_controls_use_visible_hover_without_changing_lamps_or_settings(self):
        self.w.option("fade", 3)
        self.w.apply_eq_preset("Full Bass & Treble")
        keys = ("balance", "fade", "enabled", "eq_auto", "eq_choice")
        before = [self.w.s[k] for k in keys]
        for zoom, theme in ((100, ""), (130, "Good Ol' Winamp"), (175, "Blues")):
            if zoom == 175:
                self.w.desk.detach("eq")
            self.w.set_colors(theme)
            self.w.desk.change("skin_scale", zoom)
            self.eq.hover_control(None)
            idle = self.eq.grab().toImage()
            for name in (
                "Balance",
                "Crossfade",
                "-1 s",
                "+1 s",
                "Preset display",
                "EQ on/off",
                "Auto EQ",
                "Presets",
                "Equalizer",
                "Options",
                "Color Themes",
            ):
                with self.subTest(zoom=zoom, name=name):
                    rect = self.eq.controls[name][0]
                    point = (QPointF(rect.center()) * self.eq.scale).toPoint()
                    event = QMouseEvent(
                        QEvent.Type.MouseMove,
                        QPointF(point),
                        QPointF(self.eq.mapToGlobal(point)),
                        Qt.MouseButton.NoButton,
                        Qt.MouseButton.NoButton,
                        Qt.KeyboardModifier.NoModifier,
                    )
                    self.app.sendEvent(self.eq, event)
                    self.assertEqual(self.eq.hover, name)
                    lit = self.eq.grab().toImage()
                    scale = self.eq.scale * idle.devicePixelRatio()
                    box = QRectF(
                        QPointF(rect.topLeft()) * scale, QSizeF(rect.size()) * scale
                    ).toRect()
                    self.assertNotEqual(lit.copy(box), idle.copy(box))
                    for x, y in ((50, 32), (59, 53), (72, 67)):
                        lamp = self.point(x, y) * idle.devicePixelRatio()
                        self.assertEqual(lit.pixelColor(lamp), idle.pixelColor(lamp))
                    self.assertEqual([self.w.s[k] for k in keys], before)
                    self.app.sendEvent(self.eq, QEvent(QEvent.Type.Leave))
                    self.assertEqual(self.eq.grab().toImage(), idle)

    def test_active_preset_name_balance_and_switches(self):
        w = self.w
        long_name = "My favourite preset for open headphones"
        w.s["presets"][long_name] = PRESETS["Rock"].copy()
        w.apply_eq_preset(long_name)
        self.eq.hover_control("Presets")
        w.apply_eq_preset("Flat")
        self.assertIn("Flat", self.eq.toolTip())
        w.apply_eq_preset(long_name)
        self.assertIn(long_name, self.eq.toolTip())
        self.assertTrue(self.captions()[READOUT.getRect()].endswith("…"))
        self.eq.hover_control("Balance")
        w.option("balance", -53)
        w.option("enabled", False)
        self.assertTrue({"-53%", "OFF", "AUTO", "PRESETS"} <= set(self.captions().values()))
        w.option("enabled", True)
        w.option("balance", 100)
        self.assertTrue({"+100%", "ON"} <= set(self.captions().values()))

    def test_readout_and_presets_button_open_the_same_preset_menu(self):
        self.w.apply_eq_preset("Rock")
        for zoom in (100, 130, 175):
            if zoom == 175:
                self.w.desk.detach("eq")
            self.w.desk.change("skin_scale", zoom)
            self.eq.grab()
            for point in (READOUT.center(), QPoint(57, 81)):
                with (
                    self.subTest(zoom=zoom, point=point),
                    patch.object(self.w, "exec_menu") as show,
                ):
                    self.click(point.x(), point.y())
                    show.assert_called_once()
                    menu = show.call_args.args[0]
                    actions = (a for group in menu.findChildren(QMenu) for a in group.actions())
                    self.assertTrue(any(a.data() == "Rock" for a in actions))
                    menu.deleteLater()

    def test_drag_strip_beside_preamp_does_not_change_gain_at_fractional_zoom(self):
        for zoom in (100, 125, 130, 175, 200):
            with self.subTest(zoom=zoom):
                self.w.desk.change("skin_scale", zoom)
                self.eq.grab()
                before = self.w.s["eq"].copy()
                point = QPoint(115, 5) * self.eq.scale
                QTest.mousePress(self.eq, LEFT, pos=point)
                try:
                    self.assertEqual(self.eq.down, "title")
                    self.assertEqual(self.w.s["eq"], before)
                finally:
                    QTest.mouseRelease(self.eq, LEFT, pos=point)

    def test_stacked_switches_and_their_lamps_share_click_targets(self):
        self.w.set_colors("Good Ol' Winamp")
        for zoom in (100, 125, 175):
            if zoom == 175:
                self.w.desk.detach("eq")
            self.w.desk.change("skin_scale", zoom)
            self.eq.grab()
            rows = [
                self.eq.controls[name][0]
                for name in ("Crossfade", "EQ on/off", "Auto EQ", "Presets")
            ]
            for above, below in pairwise(rows):
                self.assertLess(above.bottom(), below.top())
            for key, x, y, lamp_x in (
                ("fade", 33, 32, 50),
                ("enabled", 42, 53, 59),
                ("eq_auto", 48, 67, 72),
            ):
                with self.subTest(zoom=zoom, key=key):
                    self.w.option(key, 0 if key == "fade" else False)
                    original = self.eq.grab().toImage()
                    self.click(lamp_x, y)
                    self.assertTrue(self.w.s[key])
                    illuminated = self.eq.grab().toImage()
                    lamp = self.point(lamp_x, y) * original.devicePixelRatio()
                    self.assertNotEqual(original.pixelColor(lamp), illuminated.pixelColor(lamp))
                    self.click(x, y)
                    self.assertFalse(self.w.s[key])

    def test_full_bass_and_treble_fits_before_and_after_a_gain_reading(self):
        name = "Full Bass & Treble"
        self.w.apply_eq_preset(name)
        for zoom in (100, 125, 128, 130, 150, 200):
            with self.subTest(zoom=zoom):
                self.w.desk.change("skin_scale", zoom)
                self.eq.hover_control("320 Hz")
                self.assertIn("320  +0.0 dB", self.captions().values())
                self.eq.hover_control(None)
                self.assertIn(name, self.captions().values())

    def test_translated_menu_options_fit_the_drawer_at_fractional_zoom(self):
        class Captions(QPainter):
            def drawText(self, rect, flags, text):
                self.width = (
                    self.fontMetrics().horizontalAdvance(text) * self.deviceTransform().m11()
                )
                self.caption = text
                super().drawText(rect, flags, text)

        slot = QRect(140, 64, 167, 13)
        image = QImage(630, 155, QImage.Format.Format_ARGB32_Premultiplied)
        for language, (_, words) in LANGS.items():
            label = words.get("Open playlist menus on press", "Open playlist menus on press")
            for zoom in (1, 1.3, 1.67, 2):
                with self.subTest(language=language, zoom=zoom), Captions(image) as p:
                    p.scale(zoom, zoom)
                    modern_eq.caption(p, slot, label, "#ffffff", fit=True)
                    self.assertEqual(p.caption, label)
                    self.assertLessEqual(p.width, round(slot.width() * zoom))

    def test_preamp_and_all_ten_bands_in_both_frequency_layouts(self):
        for layout, scale in (("Classic", 125), ("ISO", 175)):
            if layout == "ISO":
                self.w.desk.detach("eq")
            self.w.desk.change("skin_scale", scale)
            self.w.option("eq_layout", layout)
            self.eq.grab()
            names = ["Preamp"] + [f"{hz:g} Hz" for hz in frequencies(layout)]
            for i, (name, x) in enumerate(zip(names, [105, *range(157, 320, 18)], strict=True)):
                with self.subTest(layout=layout, band=name):
                    self.assertIn(name, self.eq.controls)
                    for y, gain in ((6, 12), (42, 0), (80, -12)):
                        self.click(x, y)
                        expected = [0] * 11
                        expected[i] = gain
                        self.assertEqual(self.w.s["eq"], expected)
                    QTest.mouseDClick(self.eq, LEFT, pos=self.point(x, 71))
                    self.assertEqual(self.w.s["eq"], PRESETS["Flat"])

    def test_playback_auto_and_editor_stay_in_sync(self):
        w = self.w
        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        self.tab("options")
        self.click(64, 80)
        self.eq.grab()
        self.click(61, 68)
        self.eq.grab()
        self.click(173, 54)
        self.assertTrue(w.equalizer.isVisible())
        self.tab("eq")
        self.click(73, 67)
        self.assertTrue(w.equalizer.auto.isChecked())
        self.click(105, 13)
        self.assertEqual(w.equalizer.values[0].value(), 12)
        self.assertAlmostEqual(deck.pre.props.amplification, 10 ** (12 / 20), places=5)
        self.click(42, 53)
        self.assertFalse(w.equalizer.enabled.isChecked())
        self.assertEqual(deck.pre.props.amplification, 1)
        with patch.object(w, "exec_menu") as show:
            self.click(55, 81)
            menu = show.call_args.args[0]
            presets = (a for group in menu.findChildren(QMenu) for a in group.actions())
            next(a for a in presets if a.data() == "Rock").trigger()
            menu.deleteLater()
        self.assertEqual(w.s["eq"], PRESETS["Rock"])
        self.assertTrue(w.equalizer.enabled.isChecked())
        self.assertEqual(w.s["track_eq"][w.src], PRESETS["Rock"])
        for y, gain in ((11, 12), (71, -12), (41, 0)):
            self.click(131, y)
            expected = [PRESETS["Rock"][0]] + [gain] * 10
            self.assertEqual(w.s["eq"], expected)
            self.assertEqual([v.value() for v in w.equalizer.values], expected)
        self.assertIs(w.engine.current, deck)

    def test_dark_crossfade_symbols_and_seconds_have_separate_slots(self):
        self.w.set_colors("Good Ol' Winamp")
        self.w.option("fade", 12)
        for zoom in (100, 130):
            self.w.desk.change("skin_scale", zoom)
            with patch.object(modern_eq, "draw_caption", wraps=modern_eq.draw_caption) as draw:
                face = self.eq.grab().toImage()
            seconds = next(call.args[1] for call in draw.call_args_list if call.args[2] == "12")
            with patch("modern_controls.symbol"):
                bare = self.eq.grab().toImage()
            scale = self.eq.scale * face.devicePixelRatio()
            for name in ("Crossfade", "-1 s", "+1 s"):
                slot = self.eq.controls[name][0]
                self.assertFalse(seconds.intersects(slot))
                self.assertEqual(self.eq.hit(slot.center()), name)
                rect = QRectF(QPointF(slot.topLeft()) * scale, QSizeF(slot.size()) * scale).toRect()
                self.assertNotEqual(face.copy(rect), bare.copy(rect), name)
            rect = QRectF(
                QPointF(seconds.topLeft()) * scale, QSizeF(seconds.size()) * scale
            ).toRect()
            self.assertEqual(face.copy(rect), bare.copy(rect))

    def test_balance_drag_and_crossfade_limits_without_waiting_for_repaint(self):
        QTest.mousePress(self.eq, LEFT, pos=self.point(29, 16))
        self.assertEqual(self.w.s["balance"], -100)
        QTest.mouseMove(self.eq, self.point(83, 16))
        QTest.mouseRelease(self.eq, LEFT, pos=self.point(83, 16))
        self.assertEqual(self.w.s["balance"], 100)
        QTest.mouseDClick(self.eq, LEFT, pos=self.point(83, 16))
        self.assertEqual(self.w.s["balance"], 0)
        self.click(35, 32)
        self.assertGreater(self.w.s["fade"], 0)
        for _ in range(13):
            self.click(84, 32)
        self.assertEqual(self.w.s["fade"], 12)
        self.click(63, 32)
        self.click(50, 32)
        self.assertEqual(self.w.s["fade"], 0)
        self.click(35, 32)
        self.assertEqual(self.w.s["fade"], 11)
        for _ in range(13):
            self.click(63, 32)
        self.assertEqual(self.w.s["fade"], 0)

    def test_options_change_live_layout_menu_shade_and_playback_settings(self):
        self.tab("options")
        self.assertNotIn("Preamp", self.eq.controls)
        # Wayland does not allow QTest.mouseMove to warp the desktop pointer.
        point = self.point(172, 22)
        event = QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(point),
            QPointF(self.eq.mapToGlobal(point)),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
        self.app.sendEvent(self.eq, event)
        wait_for(lambda: self.eq.toolTip() == self.w.t("Keep size when docking"))
        self.click(172, 22)
        self.assertTrue(self.w.s["skin_keep_size"])
        self.click(62, 40)
        self.eq.grab()
        self.click(172, 38)
        self.assertFalse(self.w.s["skin_show_tips"])
        self.click(62, 54)
        self.eq.grab()
        self.click(172, 22)
        self.assertTrue(self.w.desk.panels["main"].shaded)
        with patch.object(self.w, "preferences") as settings:
            self.click(64, 80)
            self.eq.grab()
            self.click(62, 68)
            self.eq.grab()
            self.click(172, 22)
            self.click(172, 38)
            self.click(172, 70)
            self.assertTrue(self.w.s["remaining_time"])
            self.assertTrue(self.w.scope.waveform)
            settings.assert_called_once_with()
        self.tab("eq")
        self.assertIn("Preamp", self.eq.controls)
        self.assertNotIn("Settings", self.eq.controls)

    def test_detach_and_reattach_preserve_zoom_tab_and_drag_origins(self):
        size = self.eq.size()
        self.tab("options")
        for floating in (True, False):
            if floating:
                self.w.desk.detach("eq")
            else:
                self.w.desk.dock("eq")
            self.eq.grab()
            self.assertEqual(self.eq.isWindow(), floating)
            self.assertEqual(self.eq.width(), size.width())
            self.assertEqual(self.eq.config_tab, "options")
            self.assertEqual("Hide" in self.eq.controls, floating)
            self.tab("eq")
            QTest.mousePress(self.eq, LEFT, pos=self.point(319, 42))
            QTest.mouseMove(self.eq, self.point(319, 7))
            QTest.mouseRelease(self.eq, LEFT, pos=self.point(319, 7))
            self.assertEqual(self.w.s["eq"], [0] * 10 + [12])
            self.click(319, 42)
            self.assertEqual(self.w.s["eq"], PRESETS["Flat"])
            self.tab("options")
        self.assertEqual(self.eq.size(), size)

    def test_color_list_selection_switch_arrows_double_click_and_close(self):
        self.tab("colors")
        self.click(56, 39)
        self.assertEqual(self.w.s["color_theme"], "")
        self.click(290, 79)
        self.assertEqual(self.w.s["color_theme"], "Blues")
        self.click(257, 79)
        self.assertEqual(self.w.s["color_theme"], "BubbleGum")
        self.click(245, 79)
        self.assertEqual(self.w.s["color_theme"], "Blues")
        QTest.mouseDClick(self.eq, LEFT, pos=self.point(56, 13))
        self.assertEqual(self.w.s["color_theme"], "")
        self.click(294, 108)
        self.assertFalse(self.eq.isVisible())
        self.w.desk.toggle("eq")
        self.eq.grab()
        self.assertEqual(self.eq.config_tab, "colors")
        self.tab("eq")

    def test_custom_themes_can_be_reached_from_a_detached_drawer(self):
        self.w.s["custom_themes"] = {
            f"My theme {i}": list(themes.BUILTIN["Forest"]) for i in range(16)
        }
        self.w.desk.detach("eq")
        self.eq.grab()
        with patch("themes.edit") as edit:
            self.tab("colors")
            self.click(284, 55)
            edit.assert_called_once_with(self.w)
        self.click(225, 79)
        self.assertEqual(self.eq.theme_top, 1)
        point = self.point(70, 45)
        volume = self.w.s["volume"]
        event = QWheelEvent(
            QPointF(point),
            QPointF(self.eq.mapToGlobal(point)),
            QPoint(),
            QPoint(0, -120),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        )
        self.app.sendEvent(self.eq, event)
        self.assertEqual(self.eq.theme_top, 2)
        self.assertEqual(self.w.s["volume"], volume)
        self.click(225, 70)
        self.eq.grab()
        self.assertIn("Theme: My theme 15", self.eq.controls)
        self.click(42, 78)
        self.click(290, 79)
        self.assertEqual(self.w.s["color_theme"], "My theme 15")
        self.click(257, 79)
        self.assertEqual(self.w.s["color_theme"], "")
        self.assertEqual(self.eq.theme_top, 0)

    def test_reference_palettes_survive_restart_and_switching_to_regular(self):
        names = themes.available(self.w.s)
        self.assertEqual(len(themes.MODERN_PRESETS), 66)
        self.assertTrue(all(themes.valid_colors(colors) for colors in names.values()))
        self.assertEqual(names["Good Ol' Winamp"], ("#2a2a3a", "#000000", "#00ff00", "#ffffff"))
        self.assertEqual(names["Copper"], themes.BUILTIN["Copper"])
        self.assertEqual(names["Copper (Modern)"], ("#454a51", "#7e430d", "#c17214", "#e8d4d3"))
        self.tab("colors")
        self.click(42, 26)
        self.click(290, 79)
        self.assertEqual(self.w.s["color_theme"], "Good Ol' Winamp")
        w = self.reopen()
        self.assertEqual(w.s["skin"], MODERN)
        self.assertEqual(w.colors, names["Good Ol' Winamp"])
        w.set_skin("")
        self.assertEqual(w.colors, names["Good Ol' Winamp"])
        self.assertNotIn("Blues", themes.available(w.s))
        w = self.reopen()
        self.assertEqual(w.colors, names["Good Ol' Winamp"])
        w.set_colors("Copper")
        self.assertEqual(w.colors, themes.BUILTIN["Copper"])
        self.assertEqual(themes.available(w.s), themes.BUILTIN)

    def test_theme_menu_offers_all_presets_and_keeps_copper_separate(self):
        self.w.set_colors("Blues")
        menu = QMenu(self.w)
        self.w.colors_menu(menu)
        root = menu.actions()[0].menu()
        modern = next(a.menu() for a in root.actions() if a.text() == MODERN_NAME)
        entries = {
            item.text(): item for section in modern.actions() for item in section.menu().actions()
        }
        self.assertEqual(set(entries), set(themes.MODERN_PRESETS))
        self.assertTrue(entries["Blues"].isChecked())
        entries["Copper (Modern)"].trigger()
        self.assertEqual(self.w.colors, themes.MODERN_PRESETS["Copper (Modern)"])
        next(a for a in root.actions() if a.text() == "Copper").trigger()
        self.assertEqual(self.w.colors, themes.BUILTIN["Copper"])
        menu.deleteLater()

    def test_legacy_user_colors_keep_their_names_and_presets_are_protected(self):
        w = self.w
        custom = {"blues": list(themes.BUILTIN["Forest"])}
        checked = validate(dict(w.s, custom_themes=custom, color_theme="blues"))
        self.assertEqual(checked["custom_themes"], custom)
        w.s["custom_themes"] = custom
        w.set_colors("blues")
        self.assertEqual(w.colors, custom["blues"])
        self.assertEqual(themes.available(w.s)["Blues (Modern)"], themes.MODERN_PRESETS["Blues"])
        editor = themes.ColorEditor(w)
        self.assertTrue(editor.save.isEnabled())
        for name in ("Copper", "cOpPer (modern)", "CITY NIGHT", "BLUES (MODERN)"):
            editor.name.setText(name)
            self.assertFalse(editor.save.isEnabled())
        editor.deleteLater()
        w.set_colors("Blues (Modern)")
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            themes.delete(w, "blues")
        self.assertEqual(w.s["color_theme"], "Blues")
        self.assertEqual(w.colors, themes.MODERN_PRESETS["Blues"])

    def test_wide_layout_centers_eq_but_keeps_close_button_right_aligned(self):
        for width in (806, 807):
            self.w.desk.change("modern_width", width)
            self.eq.grab()
            self.assertEqual(self.eq.logical_width, width)
            margin = (width - 354) // 2
            self.click(105 + margin, 6)
            self.assertEqual(self.w.s["eq"][0], 12)
            self.click(105 + margin, 42)
            self.assertEqual(self.w.s["eq"][0], 0)
            self.click(width - 60, 108)
            self.assertFalse(self.eq.isVisible())
            self.w.desk.toggle("eq")

    def test_scrolling_options_visualization_controls_and_detached_lcd_menu(self):
        w = self.w
        main = w.desk.panels["main"]
        self.tab("options")
        self.click(62, 68)
        self.eq.grab()
        self.assertEqual(self.eq.config_page, "Visualizations")
        self.click(166, 22)
        self.assertFalse(w.s["modern_beat"])
        self.click(166, 38)
        self.assertTrue(main.visual_window.isVisible())
        self.click(166, 38)
        self.assertIsNone(main.visual_window)
        w.desk.detach("eq")
        self.eq.grab()
        with patch.object(w, "exec_menu") as show:
            self.click(166, 54)
            menu = show.call_args.args[0]
            self.assertIs(menu.parent(), self.eq)
            next(a for a in menu.actions() if a.text() == "VU Meter").trigger()
            self.assertEqual(w.s["modern_lcd"], "vu")
            self.click(166, 70)
            self.assertIn("Full screen", [a.text() for a in show.call_args.args[0].actions()])
        volume = w.s["volume"]
        point = self.point(66, 42)
        event = QWheelEvent(
            QPointF(point),
            QPointF(self.eq.mapToGlobal(point)),
            QPoint(),
            QPoint(0, -120),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        )
        self.app.sendEvent(self.eq, event)
        self.eq.grab()
        self.assertIn("Misc", self.eq.controls)
        self.assertEqual(w.s["volume"], volume)
        self.click(62, 15)
        self.eq.grab()
        self.assertIn("Drawers", self.eq.controls)
        self.assertNotIn("Misc", self.eq.controls)
