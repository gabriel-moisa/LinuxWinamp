"""Transport and scrolling display for Modern Silver's two WindowShade faces."""

from functools import partial

from PyQt6.QtCore import QRect, QRectF, Qt
from PyQt6.QtGui import QPainter

import modern_lcd
from modern import panel_box
from modern_art import blit, color
from modern_controls import hover_colors, pill, slider_handle, transport, window_button
from skin_render import TickerText
from ui_graphics import draw_caption, symbol

MAIN = "shade/shade_bg.png"
LIST = "shade/pl_shade.png"
EXTRA = "shade/buttons2.png"


def _extras(panel):
    """Space reserved by the successive control groups from shadecontrol.m."""
    width = panel.logical_width
    if width <= 573 or not getattr(panel, "shade_buttons", False):
        return 0
    return 127 if width > 655 else 68 if width > 596 else 45


def has_visual(panel):
    return (
        panel.key == "main"
        and panel.modern
        and panel.shaded
        and getattr(panel, "logical_width", 0) > 573
        and (not _extras(panel) or panel.logical_width > 673)
    )


def _window_buttons(panel):
    w = panel.logical_width
    is_main = panel.key == "main"
    buttons = [
        ("Restore", w - 29, partial(panel.desk.shade, panel.key)),
        ("Hide", w - 17, panel.w.close if is_main else partial(panel.desk.toggle, panel.key)),
    ]
    if is_main:
        buttons.append(("Minimize", w - 41, panel.w.showMinimized))
    # The detached playlist has a dock arrow in the system menu's place.
    if not panel.isWindow():
        buttons.append(("Menu", 6, partial(panel.desk.menu, panel.key)))
    for key, x, fn in buttons:
        down = panel.control(key, x, 3, 12, 12, fn)
        window_button(panel.p, key, x, 4, down, panel.hover == key)


def _ticker(panel):
    from modern import GLYPHS

    if panel.key == "playlist":
        available = panel.logical_width - 96
    else:
        available = panel.logical_width - 414 - _extras(panel)
        if panel.logical_width > 573:
            available -= 11 + (60 if has_visual(panel) else 0)
    cells = max(1, available // 6)
    text = getattr(panel, "shade_text", None)
    if text is None or text.title != panel.desk.title or text.cells != cells:
        text = TickerText(panel.desk.title, "  ***  ", cells)
        panel.shade_text = text
        panel.shade_bitmap = all(c == " " or c.upper() in GLYPHS for c in text.title)
    return text


def scrolls(panel):
    return (
        panel.modern
        and panel.shaded
        and (panel.key == "playlist" or panel.logical_width > 433)
        and _ticker(panel).scrolls
    )


def _glyphs(p, x, text):
    from modern import GLYPHS

    for i, char in enumerate(text):
        if char != " ":
            sx, sy = GLYPHS.get(char, GLYPHS["?"])
            blit(p, "shade/songtickerfont.png", x + 6 * i, 4, sx // 10 * 7, sy // 22 * 12, 7, 12)


def _title(panel, x):
    p = panel.p
    title = _ticker(panel)
    text = title.page(panel.desk.offset)
    area = QRect(x, 4, title.cells * 6 + 1, 13)
    p.save()
    p.setClipRect(area, Qt.ClipOperation.IntersectClip)
    if panel.shade_bitmap and p.deviceTransform().m11().is_integer():
        _glyphs(p, x, text.upper())
    else:
        ink = color(p.modern_groups, "DisplaySongtickerShade", "#ffffff")
        draw_caption(
            p,
            area,
            text.upper() if panel.shade_bitmap else text,
            ink,
            size=10,
            bold=False,
            stretch=100,
            lcd=True,
            left=True,
        )
    p.restore()


def _display(panel, x, width):
    p = panel.p
    blit(p, LIST, x, 4, 23, 34, 10, 14)
    # Tile the dot grid so its spacing stays constant as the title grows.
    for offset in range(10, width - 6, 50):
        blit(p, LIST, x + offset, 4, 33, 34, min(50, width - 6 - offset), 14)
    blit(p, LIST, x + width - 6, 4, 214, 34, 6, 14)


def _seek(panel, x, width):
    engine = panel.w.engine
    if not engine.duration:
        return
    travel = width - 24

    def preview(pos):
        panel.preview = max(0, min(1, (pos.x() - x - 12) / travel))
        panel.update()

    down = panel.control(
        "Jump to time",
        x,
        15,
        width,
        9,
        click=lambda: engine.seek(panel.preview * engine.duration),
        drag=preview,
    )
    value = panel.preview if down else max(0, min(1, engine.position / engine.duration))
    thumb = x + round(value * travel)
    slider_handle(
        panel.p, QRect(thumb, 15, 24, 9), pressed=down, hovered=panel.hover == "Jump to time"
    )


def playlist(panel):
    p, w = panel.p, panel.logical_width
    blit(p, LIST, 0, 0, 0, 0, 30, 25)
    blit(p, LIST, 30, 0, 36, 0, 10, 25, dw=w - 104)
    blit(p, LIST, w - 74, 0, 208, 0, 74, 25)
    blit(p, LIST, w - 40, 1, 137, 57, 9, 23)
    _display(panel, 23, w - 89)
    _title(panel, 26)
    _seek(panel, 22, w - 87)
    down = panel.control("Playlists", w - 59, 5, 15, 15, panel.list_menu)
    pill(
        p,
        QRect(w - 59, 5, 15, 15),
        glyph="folder",
        pressed=down,
        hovered=panel.hover == "Playlists",
    )
    _window_buttons(panel)


def _switch_buttons(panel):
    panel.shade_buttons = not getattr(panel, "shade_buttons", False)
    panel.w.update_visuals()
    panel.desk.ticker()
    panel.update()


def _config(panel, tab):
    eq = panel.desk.panels["eq"]
    if eq.isVisible() and not eq.shaded and getattr(eq, "config_tab", "eq") == tab:
        panel.desk.toggle("eq")
        return
    eq.config_tab = tab
    if not eq.isVisible():
        panel.desk.toggle("eq")
    if eq.shaded:
        panel.desk.shade("eq")
    eq.update()
    eq.raise_()


def _theme(panel, direction):
    from themes import available

    choices = ["", *available(panel.s)]
    index = choices.index(panel.s["color_theme"]) if panel.s["color_theme"] in choices else 0
    panel.w.set_colors(choices[(index + direction) % len(choices)])


def _extra_controls(panel, extra):
    p, w = panel.p, panel.w
    x = panel.logical_width - extra - 55
    blit(p, "shade/buttons_bg.png", x, 0, 0, 0, 42, 25)
    for key, offset, fn, active in (
        ("Repeat", 0, w.cycle, panel.s["repeat"] != "None"),
        ("Shuffle", 19, w.shuffle_click, panel.s["shuffle"]),
    ):
        down = panel.control(key, x + offset + 1, 2, 19, 21, fn)
        glyph = "repeat-1" if not offset and panel.s["repeat"] == "Track" else key.lower()
        pill(
            p,
            QRect(x + offset + 1, 8, 16, 15),
            glyph=glyph,
            pressed=down,
            hovered=panel.hover == key,
            active=active,
        )
        blit(p, "shade/led.png", x + offset + 12, 1, 0 if active else 20, 0, 9, 9)
    if extra >= 68:
        x += 43
        blit(p, "shade/buttons_bg.png", x, 0, 42, 0, 23, 25)
        down = panel.control("Config", x + 3, 4, 17, 17, partial(_config, panel, "eq"))
        pill(
            p, QRect(x + 3, 4, 17, 17), "EQ", pressed=down, hovered=panel.hover == "Config", size=8
        )
    if extra == 127:
        x += 23
        blit(p, EXTRA, x, 1, 26, 0, 59, 23)
        for key, offset, sy, width, text, glyph, fn in (
            ("Always on top", 7, 2, 34, "ON TOP", "", w.toggle_on_top),
            ("Previous color", 6, 13, 8, "", "chevron-left", partial(_theme, panel, -1)),
            ("Colors", 15, 13, 29, "COLORS", "", partial(_config, panel, "colors")),
            ("Next color", 45, 13, 8, "", "chevron-right", partial(_theme, panel, 1)),
        ):
            down = panel.control(key, x + offset, sy + 1, width, 8, fn)
            pill(
                p,
                QRect(x + offset, sy, width, 10),
                text,
                glyph=glyph,
                pressed=down,
                hovered=panel.hover == key,
                size=7,
            )
        blit(p, "shade/led.png", x + 42, 2, 0 if panel.s["always_on_top"] else 20, 0, 9, 9)


def _wide_display(panel):
    extra = _extras(panel)
    expandable = panel.logical_width > 573
    p, width = panel.p, panel.logical_width - 356 - extra
    blit(p, LIST, 299, 0, 20, 0, 10, 22)
    blit(p, LIST, 309, 0, 30, 0, 10, 22, dw=width - 20)
    if expandable:
        blit(p, EXTRA, 278 + width, 1, 5, 0, 21, 23)
        down = panel.control("Controls", 288 + width, 7, 10, 10, partial(_switch_buttons, panel))
        pill(
            p,
            QRect(288 + width, 7, 10, 10),
            glyph="chevron-right" if extra else "chevron-left",
            pressed=down,
            hovered=panel.hover == "Controls",
        )
    else:
        blit(p, LIST, 289 + width, 0, 208, 0, 10, 22)
    _display(panel, 302, width - (16 if expandable else 5))
    ink = color(p.modern_groups, "DisplaySongtickerShade", "#ffffff")

    def display_button(name, rect, fn):
        down = panel.control(name, *rect.getRect(), fn)
        if panel.hover != name and not down:
            return ink
        fill, text = hover_colors(p)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        panel_box(p, rect, fill, text if down else None, 2)
        p.restore()
        return text

    search = QRect(306, 6, 10, 10)
    tint = display_button("Search", search, panel.w.jump)
    symbol(p, "search", QRectF(search).center(), 8 if panel.down == "Search" else 10, tint)
    tint = display_button("Remaining time", QRect(317, 4, 34, 11), panel.w.toggle_time)
    # Keep long times and the minus sign inside the LCD when showing remaining time.
    clock = panel.w.elapsed.text().replace("−", "-")
    draw_caption(p, QRect(317, 4, 34, 13), clock, tint, size=10, stretch=100, lcd=True)
    if panel.logical_width > 433:
        _title(panel, 352)
    if has_visual(panel):
        x = panel.logical_width - extra - 130
        sheet = "shade/display_overlay.png"
        blit(p, sheet, x, 4, 0, 20, 60, 13)
        modern_lcd.analyzer(panel, x + 3, 4, 54, 13)
        blit(p, sheet, x, 4, 0, 0, 60, 13)
        panel.control("LCD", x, 4, 60, 11, partial(modern_lcd.cycle, panel))
        if panel.hover == "LCD" or panel.down == "LCD":
            # Keep the meter itself visible, even against a custom skin color.
            p.save()
            p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
            panel_box(
                p, QRectF(x + 0.5, 4.5, 59, 12), Qt.BrushStyle.NoBrush, hover_colors(p)[0], 1, 0
            )
            p.restore()
    _seek(panel, 300, width - (11 if expandable else 1))
    if extra:
        _extra_controls(panel, extra)


def draw(panel):
    p, w, width = panel.p, panel.w, panel.logical_width
    blit(p, MAIN, 0, 0, 0, 0, 303, 25)
    blit(p, MAIN, 303, 0, 305, 0, 5, 25, dw=width - 352)
    blit(p, MAIN, width - 49, 0, 305, 0, 49, 25)
    blit(p, "shade/bg_overlay.png", 128, 5)
    blit(p, MAIN, width - 54, 0, 358, 0, 9, 21)
    blit(p, LIST, width - 54, 1, 137, 57, 9, 23)
    _window_buttons(panel)
    # Shade has the same commands as the large face, within 25 logical pixels.
    for name, glyph, x, state, fn in (
        ("Previous", "skip-back", 36, None, partial(w.step, -1)),
        ("Play", "play", 57, "Playing", w.play_from_key),
        ("Pause", "pause", 79, "Paused", w.toggle),
        ("Stop", "square", 101, "Stopped", w.engine.stop),
        ("Next", "skip-forward", 123, None, partial(w.step, 1)),
    ):
        rect = QRect(x - 10, 2, 21, 21)
        down = panel.control(name, *rect.getRect(), fn)
        transport(
            p,
            rect,
            glyph,
            pressed=down,
            hovered=panel.hover == name,
            active=state == w.engine.state,
        )
    for name, x, button_width, glyph, caption, fn, active in (
        (
            "Mute",
            146,
            17,
            "volume-x" if panel.s["mute"] else "volume-2",
            "",
            lambda: w.option("mute", not panel.s["mute"]),
            panel.s["mute"],
        ),
        ("Open files", 227, 18, "eject", "", partial(w.files, True), False),
        (
            "Queue",
            247,
            18,
            "",
            "PL",
            partial(panel.desk.toggle, "playlist"),
            "playlist" in panel.s["skin_panels"],
        ),
        (
            "Library",
            265,
            19,
            "",
            "ML",
            partial(panel.desk.toggle, "library"),
            "library" in panel.s["skin_panels"],
        ),
    ):
        rect = QRect(x, 6 if name == "Mute" else 8, button_width, 17 if name == "Mute" else 13)
        down = panel.control(name, *rect.getRect(), fn)
        pill(
            p,
            rect,
            caption,
            glyph=glyph,
            pressed=down,
            hovered=panel.hover == name,
            active=active,
            size=8,
        )
    down = panel.control(
        "Volume",
        164,
        12,
        56,
        11,
        drag=lambda pos: w.set_volume(round((pos.x() - 172) * 2.5)),
        reset=lambda: w.option("mute", not panel.s["mute"]),
    )
    volume = 0 if panel.s["mute"] else round(panel.s["volume"] * 0.4)
    slider_handle(
        p,
        QRect(164 + volume, 12, 16, 11),
        pressed=down,
        hovered=panel.hover == "Volume",
        rail_start=168,
    )
    if width > 413:
        _wide_display(panel)
