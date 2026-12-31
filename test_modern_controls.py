"""Check the edges of actual Modern Silver controls, including highlighted icons."""

from functools import partial
from types import SimpleNamespace
from unittest.mock import patch

from PyQt6.QtCore import QRect, QRectF, Qt
from PyQt6.QtGui import QImage, QPainter

import modern
import modern_controls as controls
import skin_render
from modern_art import PROFILES, color, luminance, palette, prepare
from skin import MODERN
from test_linxamp import WindowCase

DARK = PROFILES["Good Ol' Winamp"]


def render(paint, width, height, zoom, dpr=1, groups=DARK):
    image = QImage(
        round(width * zoom * dpr),
        round(height * zoom * dpr),
        QImage.Format.Format_ARGB32_Premultiplied,
    )
    image.setDevicePixelRatio(dpr)
    image.fill(Qt.GlobalColor.transparent)
    with QPainter(image) as p:
        p.modern_groups = groups
        p.scale(zoom, zoom)
        paint(p)
    return image


def bounds(image, base=None):
    """Find the actual painted extent, optionally excluding the bevel."""
    extent = QRect()
    for y in range(image.height()):
        for x in range(image.width()):
            if image.pixel(x, y) != (base.pixel(x, y) if base is not None else 0):
                extent |= QRect(x, y, 1, 1)
    return extent


class TestModernControls(WindowCase):
    def test_hover_labels_and_buttons_share_readable_accents_in_every_theme(self):
        image = QImage(40, 20, QImage.Format.Format_ARGB32_Premultiplied)
        palettes = [None, *(palette(group) for group in PROFILES.values())]
        palettes.extend(
            ["#223344", "#050608", "#eeeeee", c]
            for c in ("#000000", "#ffffff", "#6600ee", "#ff0077")
        )
        with QPainter(image) as p:
            for colors in palettes:
                with self.subTest(colors=colors):
                    prepare(p, colors)
                    fill, ink = controls.hover_colors(p)
                    self.assertEqual((fill, ink), controls.theme_hover(colors))
                    self.assertGreaterEqual((luminance(fill) + 0.05) / (luminance(ink) + 0.05), 7)
                    for role in ("Buttons", "Buttons2", "TitlebarElements"):
                        lit = controls._colors(p, role, False, True)
                        self.assertEqual(lit[1], fill)
                        self.assertNotEqual(lit, controls._colors(p, role, False, False))
                        self.assertNotEqual(lit, controls._colors(p, role, True, True))
        self.assertNotEqual(controls.theme_hover(None), controls.theme_hover(palette(DARK)))

    def test_lcd_hover_survives_partial_redraw_and_clears_on_leave(self):
        w = self.w
        w.s.update(skin_scale=130, skin_panels=[], modern_width=620)
        w.set_skin(MODERN)
        main = w.desk.panels["main"]
        main.grab()
        for key in ("Remaining time", "Settings", "Search", "Beat", "LCD"):
            with self.subTest(key=key):
                main.hover_control(None)
                idle = main.grab().toImage()
                slot = main.controls[key][0]
                self.assertEqual(main.hit(slot.center()), key)
                main.hover_control(key)
                lit = main.grab().toImage()
                self.assertNotEqual(idle, lit)
                main.update_display("clock")
                self.assertEqual(main.grab().toImage(), lit)
                main.hover_control(None)
                self.assertEqual(main.grab().toImage(), idle)

    def test_slim_silver_grips_show_the_theme_accent_on_the_active_band(self):
        for theme in ({}, DARK):
            for zoom, dpr in ((1, 1), (1.3, 1), (1.5, 2)):
                frames = []
                for enabled, hovered, pressed in (
                    (False, False, False),
                    (True, False, False),
                    (True, True, False),
                    (True, True, True),
                ):
                    with self.subTest(zoom=zoom, dpr=dpr, state=(enabled, hovered, pressed)):
                        paint = partial(
                            controls.eq_fader,
                            x=9,
                            y=12,
                            pressed=pressed,
                            hovered=hovered,
                            enabled=enabled,
                        )
                        frame = render(paint, 18, 24, zoom, dpr, theme)
                        grip = bounds(frame)
                        self.assertTrue(frame.rect().adjusted(1, 1, -1, -1).contains(grip))
                        self.assertGreater(grip.height(), grip.width() * 1.5)
                        self.assertNotIn(frame, frames)
                        frames.append(frame)
                        center = frame.pixelColor(frame.rect().center())
                        channels = center.getRgb()[:3]
                        self.assertEqual(max(channels) - min(channels) > 24, hovered)
                        if hovered:
                            self.assertEqual(channels.index(max(channels)), 1 if theme else 2)

    def test_symbols_have_a_clear_margin_when_lit_hovered_and_pressed(self):
        for zoom in (1, 1.25, 1.30, 1.5, 2):
            for glyph, width, height in (
                ("skip-back", 30, 29),
                ("play", 30, 29),
                ("pause", 30, 29),
                ("square", 30, 29),
                ("skip-forward", 30, 29),
                ("play", 21, 21),
                ("volume-2", 19, 19),
                ("repeat-1", 22, 17),
                ("shuffle", 22, 17),
                ("eject", 23, 16),
                ("chevron-down", 27, 9),
            ):
                rect = QRect(3, 3, width, height)
                draw = controls.transport if height >= 21 else controls.pill
                states = []
                for hovered, down in ((False, False), (True, False), (True, True)):
                    with self.subTest(
                        zoom=zoom, glyph=glyph, size=height, hover=hovered, pressed=down
                    ):
                        paint = partial(
                            draw, rect=rect, glyph=glyph, active=True, hovered=hovered, pressed=down
                        )

                        image = render(paint, width + 6, height + 6, zoom)
                        with patch.object(controls, "symbol"):
                            base = render(paint, width + 6, height + 6, zoom)
                        mark = bounds(image, base)
                        frame = bounds(base)
                        self.assertFalse(mark.isEmpty())
                        self.assertTrue(frame.adjusted(1, 1, -1, -1).contains(mark))
                        box = QRectF(rect.x() * zoom, rect.y() * zoom, width * zoom, height * zoom)
                        self.assertTrue(box.toAlignedRect().contains(frame))
                        self.assertLessEqual(abs(mark.center().x() - box.center().x()), 2 * zoom)
                        self.assertLessEqual(abs(mark.center().y() - box.center().y()), 2 * zoom)
                        self.assertNotIn(image, states)
                        states.append(image)

    def test_effective_resolution_includes_desktop_and_window_scaling(self):
        def draw(p):
            controls.window_button(p, "Hide", 1, 2)
            controls.transport(p, QRect(15, 1, 30, 29), "play", active=True)
            controls.pill(p, QRect(47, 6, 32, 16), "PL", active=True)

        for theme in ({}, DARK):
            for zoom, dpr in ((1.25, 1.5), (1.3, 2), (4, 2)):
                with self.subTest(zoom=zoom, dpr=dpr):
                    native = render(draw, 80, 31, zoom * dpr, groups=theme)
                    scaled = render(draw, 80, 31, zoom, dpr, groups=theme)
                    scaled.setDevicePixelRatio(1)
                    self.assertEqual(native, scaled)

    def test_full_and_compact_players_draw_the_same_transport_symbols(self):
        w = self.w
        w.s.update(skin_scale=130, skin_panels=[])
        w.set_skin(MODERN)
        for compact in (False, True):
            if compact:
                w.desk.shade("main")
            self.app.processEvents()
            with patch.object(controls, "symbol", wraps=controls.symbol) as painted:
                w.desk.panels["main"].grab()
            names = [call.args[1] for call in painted.call_args_list]
            for glyph in (
                "skip-back",
                "play",
                "pause",
                "square",
                "skip-forward",
                "volume-2",
                "eject",
            ):
                self.assertIn(glyph, names)

    def test_classic_smoothing_uses_the_same_icons_and_respects_bitmap_mode(self):
        self.w.s.update(skin_scale=130, skin_smooth=True, skin_panels=[])
        self.w.set_skin(self.classic_skin())
        desk = self.w.desk
        main = desk.panels["main"]
        for style in skin_render.STYLES:
            desk.skin.artwork = style
            main.backdrop = None
            with patch.object(skin_render, "paint_icon", wraps=skin_render.paint_icon) as paint:
                main.grab()
                names = {call.args[1] for call in paint.call_args_list}
                self.assertTrue(
                    {"skip-back", "play", "pause", "square", "skip-forward", "eject", "x"} <= names
                )
        desk.change("skin_smooth", False)
        with patch.object(skin_render, "paint_icon") as paint:
            main.grab()
            paint.assert_not_called()

    def test_themed_seek_handle_and_played_line_stay_inside_the_rail(self):
        engine = SimpleNamespace(position=0, duration=0)
        panel = SimpleNamespace(
            logical_width=354,
            expanded=False,
            w=SimpleNamespace(engine=engine),
            down=None,
            hover=None,
        )

        def paint(p):
            p.translate(0, -107)
            panel.p = p
            modern.live_field(panel, "seek")

        def changed_columns(image, base, y):
            return {x for x in range(image.width()) if image.pixel(x, y) != base.pixel(x, y)}

        for theme in ({}, DARK):
            for zoom in (1, 1.30):
                panel.scale = zoom
                engine.duration = 0
                rail = render(paint, 266, 19, zoom, groups=theme)
                self.assertFalse(bounds(rail).isEmpty())
                area = QRectF(6 * zoom, 3 * zoom, 254 * zoom, 13 * zoom).toAlignedRect()
                engine.duration = 120
                for position, left in ((0, 6), (60, 115), (120, 224)):
                    with self.subTest(dark=bool(theme), zoom=zoom, position=position):
                        engine.position = position
                        image = render(paint, 266, 19, zoom, groups=theme)
                        self.assertTrue(area.contains(bounds(image, rail)))
                        # Above the thin played line only the 36-pixel handle changes.
                        top = changed_columns(image, rail, int(7 * zoom))
                        self.assertTrue(top)
                        self.assertAlmostEqual(
                            (min(top) + max(top) + 1) / 2, (left + 18) * zoom, delta=1
                        )
                        self.assertGreater(max(top) - min(top), 24 * zoom)
                        middle = changed_columns(image, rail, int(9.5 * zoom))
                        self.assertTrue(set(range(round(11 * zoom), round(left * zoom))) <= middle)
                        self.assertTrue(middle)
                        start = 10 if position else left + 2
                        self.assertAlmostEqual(min(middle), start * zoom, delta=1.5)
                        self.assertLess(max(middle), round((left + 36) * zoom))

    def test_slider_color_uses_every_progress_profile_and_resets_after_custom_colors(self):
        image = QImage(100, 19, QImage.Format.Format_ARGB32_Premultiplied)
        with QPainter(image) as p:
            for name, groups in PROFILES.items():
                with self.subTest(name=name):
                    prepare(p, palette(groups))
                    self.assertEqual(
                        controls._slider_accent(p), color(groups, "ProgressBar", "#5681d4")
                    )
            for custom in ("#ac36ef", "#02d790", "#000000", "#ffffff"):
                prepare(p, ("#303030", "#090909", "#cccccc", custom))
                self.assertEqual(controls._slider_accent(p), custom)
            prepare(p, None)
            self.assertEqual(controls._slider_accent(p), "#5681d4")

    def test_volume_grip_has_three_distinct_states_and_stays_on_its_rail(self):
        for zoom in (1, 1.25, 1.30, 1.5, 2):
            for width, height, travel in ((21, 13, 65), (16, 11, 40)):
                for position in (0, travel // 2, travel):
                    states = []
                    for hover, down in ((False, False), (True, False), (True, True)):
                        draw = partial(
                            controls.slider_handle,
                            rect=QRect(3 + position, 3, width, height),
                            pressed=down,
                            hovered=hover,
                            rail_start=5,
                        )
                        image = render(draw, travel + width + 6, height + 6, zoom)
                        box = QRectF(3 * zoom, 3 * zoom, (travel + width) * zoom, height * zoom)
                        self.assertTrue(box.toAlignedRect().contains(bounds(image)))
                        self.assertNotIn(image, states)
                        states.append(image)

    def test_lcd_button_feedback_does_not_change_adjacent_indicators(self):
        for theme in ({}, DARK):
            for zoom in (1, 1.3, 2):
                settings = {"enabled": False, "repeat": "Track", "shuffle": True}

                def draw(hover=None, down=None, settings=settings, zoom=zoom, theme=theme):
                    def paint(p):
                        p.translate(-173, -49)
                        modern.readouts(p, {}, settings, hovered=hover, pressed=down)

                    return render(paint, 37, 29, zoom, groups=theme)

                idle = draw()
                for name, x, y, w, h in (
                    ("Equalizer", 17, 3, 17, 11),
                    ("Display repeat", 3, 14, 15, 12),
                    ("Display shuffle", 18, 14, 16, 12),
                ):
                    area = QRectF(x * zoom, y * zoom, w * zoom, h * zoom).toAlignedRect()
                    hover, down = draw(name), draw(name, name)
                    self.assertNotEqual(hover, down)
                    for state in (hover, down):
                        self.assertNotEqual(state, idle)
                        self.assertTrue(area.contains(bounds(state, idle)))

    def test_clock_keeps_hours_sign_and_seconds_inside_its_refresh_area(self):
        engine = SimpleNamespace(state="Playing")
        elapsed = SimpleNamespace(text=lambda: value)
        window = SimpleNamespace(engine=engine, elapsed=elapsed)
        for zoom in (1, 1.30, 2):
            images = []
            for value in ("−1:23:45", "−2:23:45", "−2:23:46", "2:23:46", "0:00"):

                def clock(p):
                    p.translate(-18, -54)
                    modern.clock_face(SimpleNamespace(w=window, p=p))

                image = render(clock, 81, 24, zoom)
                self.assertTrue(image.rect().adjusted(1, 1, -1, -1).contains(bounds(image)))
                self.assertNotIn(image, images)
                images.append(image)
