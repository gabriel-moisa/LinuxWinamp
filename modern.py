"""Modern Silver. Scalable artwork for the built-in dockable player."""

from functools import lru_cache, partial

from PyQt6.QtCore import QPoint, QRect, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QRegion

import modern_lcd
from modern_art import blit, color, contrast, pix
from modern_controls import bolt, hover_colors, pill, slider_handle, transport, window_button
from skin import MODERN_HEIGHT, MODERN_WIDTH
from skin_render import SEGMENTS, gradient
from ui_graphics import draw_caption, symbol, ui_font

INK = "#16263e"
LIGHT = "#e7f3ff"
METAL = ("#ffffff", "#e7e9ef", "#a3a8b7", "#d9dce6", "#f7f8fd")


def label(p, rect, text, size=7, color=INK, bold=True):
    draw_caption(p, rect, text, color, size=size, bold=bold, stretch=100)


def panel_box(p, box, fill, edge, radius=0, thickness=0.7):
    p.setPen(QPen(QColor(edge), thickness) if edge else Qt.PenStyle.NoPen)
    p.setBrush(QColor(fill) if isinstance(fill, str) else fill)
    p.drawRoundedRect(QRectF(box), radius, radius)


def titlebar(panel):
    p, width = panel.p, panel.logical_width
    sheet = "window/titlebar.png"
    blit(p, sheet, 0, 0, 0, 0, 10, 18)
    blit(p, sheet, 10, 0, 10, 0, 10, 18, dw=width - 20)
    blit(p, sheet, width - 10, 0, 43, 0, 10, 18)
    main = panel.key == "main"
    name = {
        "main": "LinxAmp",
        "playlist": "PLAYLIST EDITOR",
        "library": "MEDIA LIBRARY",
        "eq": "EQUALIZER",
        "thinger": "THINGER",
    }[panel.key]
    end = width - (47 if main else 35)
    center = width // 2
    dim = panel.s["skin_dim_titles"] and (
        not panel.isActiveWindow() or panel.desk.focus_key() != panel.key
    )
    if panel.shaded and panel.key == "playlist":
        label(
            p,
            QRect(22, 0, end - 23, 18),
            p.fontMetrics().elidedText(panel.desk.title, Qt.TextElideMode.ElideRight, end - 25),
            11,
            LIGHT,
        )
    else:
        p.save()
        font = ui_font(12, bold=True)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.3)
        p.setFont(font)
        half = (p.fontMetrics().horizontalAdvance(name) + 1) // 2
        left = 21 if main or panel.isWindow() else 5
        sy = 110 if dim else 100
        for start, stop in [(left, center - half - 5), (center + half + 5, end)]:
            if stop - start < 21:
                continue
            blit(p, sheet, start, 4, 0, sy, 10, 9)
            blit(p, sheet, start + 10, 4, 10, sy, 10, 9, dw=stop - start - 20)
            blit(p, sheet, stop - 10, 4, 43, sy, 10, 9)
        if dim:
            p.setOpacity(0.5)
        box = QRect(center - half, 0, half * 2, 17)
        p.setPen(Qt.GlobalColor.black)
        p.drawText(box.translated(1, 1), Qt.AlignmentFlag.AlignCenter, name)
        p.setPen(QColor(color(p.modern_groups, "TitlebarText", "#ffffff")))
        p.drawText(box, Qt.AlignmentFlag.AlignCenter, name)
        p.restore()
    buttons = [
        (
            "Restore" if panel.shaded else "Compact mode",
            width - 29,
            partial(panel.desk.shade, panel.key),
        ),
        ("Hide", width - 17, panel.w.close if main else partial(panel.desk.toggle, panel.key)),
    ]
    if main:
        buttons.extend(
            [("Minimize", width - 41, panel.w.showMinimized), ("Menu", 6, panel.desk.menu)]
        )
    for name, x, action in buttons:
        down = panel.control(name, x, 3, 12, 12, action)
        window_button(p, name, x, 4, down, panel.hover == name, dim)
    if panel.w.colors and not p.modern_groups:
        tint = QColor(panel.w.colors[0])
        tint.setAlpha(78)
        p.fillRect(1, 1, width - 2, 16, tint)


def shifted(panel, dy, draw_face, dx=0):
    # A translated face must also translate pointer locations during slider drags.
    fixed = set(panel.controls)
    panel.p.save()
    panel.p.translate(dx, dy)
    draw_face(panel)
    panel.p.restore()
    for name in panel.controls.keys() - fixed:
        rect, click, drag, reset = panel.controls[name]
        rect.translate(dx, dy)
        if drag:
            panel.controls[name] = (
                rect,
                click,
                lambda pos, fn=drag: fn(pos - QPoint(dx, dy)),
                reset,
            )


def draw(panel):
    p = panel.p
    p.setRenderHint(
        QPainter.RenderHint.SmoothPixmapTransform,
        not (panel.scale * p.device().devicePixelRatioF()).is_integer(),
    )
    key = panel.key
    if key in ("main", "playlist") and panel.shaded:
        import modern_shade

        if key == "main":
            modern_shade.draw(panel)
        else:
            modern_shade.playlist(panel)
        return
    if key != "eq" or panel.isWindow() or panel.shaded:
        titlebar(panel)
    if panel.shaded:
        return
    if key in ("main", "playlist", "library"):
        from modern_menus import draw_bar

        draw_bar(panel)
    if key == "main":
        face = panel.desk.skin.wal
        draw_face = face.draw if face else main_face
        if face and not panel.expanded:
            # The header stays usable even if the package has no VIS button.
            box = QRect(panel.logical_width - 44, 19, 42, 15)
            down = panel.control("Visualizations", *box.getRect(), panel.toggle_drawer)
            if down or panel.hover == "Visualizations":
                fill, ink = hover_colors(p)
                p.fillRect(box, QColor(fill).darker(115 if down else 100))
                draw_caption(p, box, "VIDEO/VIS", ink)
        if panel.expanded:
            import modern_vis

            modern_vis.draw(panel)
            shifted(panel, panel.logical_height - MODERN_HEIGHT, draw_face)
        else:
            draw_face(panel)
    elif key == "eq":
        import modern_eq

        top = 18 if panel.isWindow() else 0
        margin = (panel.logical_width - MODERN_WIDTH) // 2
        # A detached EQ has a full-width title bar. The attached drawer
        # keeps the sheet's transparent eight-pixel gutters at either end.
        inset = drawer_inset(panel)
        edge = 12 + inset
        sprite(p, "drawer_bg", 0, top, 8 - inset, 17, edge, 116)
        sprite(p, "drawer_bg", edge, top, 20, 17, 20, 116, dw=panel.logical_width - 2 * edge)
        sprite(p, "drawer_bg", panel.logical_width - edge, top, 50, 17, edge, 116)
        shifted(panel, top, modern_eq.draw, margin)
    elif key == "playlist":
        import modern_playlist

        modern_playlist.draw(panel)
    elif key == "library":
        import modern_library

        modern_library.draw(panel)
    else:
        p.fillRect(0, 18, panel.logical_width, panel.logical_height - 18, gradient(18, 42, *METAL))
        panel_box(p, QRectF(5, 18, 265, 34), "#233f72", "#101623", 3)
        panel.shortcuts()


def drawer_inset(panel):
    return 8 if not panel.isWindow() and not panel.shaded else 0


def frame_region(panel):
    """Follow the curved bottom of the artwork for painting and mouse input."""
    drawer = panel.key == "eq"
    inset = drawer_inset(panel) if drawer else 0
    margin = round(inset * panel.scale)
    region = QRegion(panel.rect().adjusted(margin, 0, -margin, 0))
    # Both rails have six curved rows. The player also exposes three rows
    # of the inset drawer below them. Round shared edges just once at zoom.
    corners = (6, 4, 3, 2, 1, 1)
    if not drawer:
        corners = (14, 12, 11) + corners
    bottom = panel.height()
    for row, offset in enumerate(corners, 1):
        y = round((panel.logical_height - row) * panel.scale)
        edge = round((inset + offset) * panel.scale)
        region -= QRegion(0, y, edge, bottom - y)
        region -= QRegion(panel.width() - edge, y, edge, bottom - y)
        bottom = y
    return region


def sprite(p, name, *args, **kwargs):
    blit(p, "player/" + name + ".png", *args, **kwargs)


def playback(panel):
    w, p = panel.w, panel.p
    for i, (name, glyph, state, fn) in enumerate(
        (
            ("Previous", "skip-back", None, partial(w.step, -1)),
            ("Play", "play", "Playing", w.play_from_key),
            ("Pause", "pause", "Paused", w.toggle),
            ("Stop", "square", "Stopped", w.engine.stop),
            ("Next", "skip-forward", None, partial(w.step, 1)),
        )
    ):
        x = 4 + 30 * i
        rect = QRect(x, 128, 30, 29)
        down = panel.control(name, *rect.getRect(), fn)
        transport(
            p,
            rect,
            glyph,
            pressed=down,
            hovered=panel.hover == name,
            active=state == w.engine.state,
        )


def volume(panel):
    w, p, s = panel.w, panel.p, panel.s
    down = panel.control("Mute", 160, 134, 23, 24, lambda: w.option("mute", not s["mute"]))
    pill(
        p,
        QRect(162, 137, 19, 19),
        glyph="volume-x" if s["mute"] else "volume-2",
        pressed=down,
        hovered=panel.hover == "Mute",
        active=s["mute"],
        role="Buttons2",
    )
    sprite(p, "volume_bar_bg", 183, 135)
    down = panel.control(
        "Volume",
        183,
        142,
        86,
        17,
        drag=lambda pos: w.set_volume(round(100 * (pos.x() - 193) / 65)),
        reset=lambda: w.option("mute", not s["mute"]),
    )
    offset = round(65 * s["volume"] / 100) if not s["mute"] else 0
    slider_handle(
        p,
        QRect(183 + offset, 145, 21, 13),
        pressed=down,
        hovered=panel.hover == "Volume",
        rail_start=185,
    )


def about(panel):
    from PyQt6.QtWidgets import QMessageBox

    from launcher import VERSION

    QMessageBox.about(
        panel.window(),
        "LinxAmp",
        f"LinxAmp {VERSION}\n\nModern Silver · Winamp Modern++\nSven Kistner, Eris Lund, mirzi\nWACUP · MIT License",
    )


def pattern(p, sheet, x, y, sx, sy, width, height, span):
    # Tile the LCD dot grid. Stretching even one dot breaks the pitch.
    for offset in range(0, span, width):
        sprite(p, sheet, x + offset, y, sx, sy, min(width, span - offset), height)


def readouts(p, info, settings, *, hovered=None, pressed=None):
    rate = info.get("rate")
    ink = color(p.modern_groups, "DisplayElements", "#ffffff")
    digits_ink = contrast(ink, color(p.modern_groups, "Display", "#1c3d7d"))
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    draw_caption(p, QRect(100, 55, 22, 7), "KBPS:", ink)
    draw_caption(p, QRect(152, 55, 19, 7), "~KHZ:", ink)
    # Keep the original variable-width slots for lossless rates and 192 kHz.
    for x, value, digits in (
        (123, info.get("bitrate"), 3),
        (174, round(rate / 1000) if rate else 0, 2),
    ):
        if not value:
            continue
        length = len(str(value))
        if digits == 2 and length > 2:
            x -= 2
        span = min(max(digits, length) * 4, 20 if digits == 3 else 12)
        panel_box(p, QRectF(x, 54.5, span + 8, 8), ink, None, 1.2)
        draw_caption(p, QRect(x + 1, 55, span + 6, 7), str(value), digits_ink)
    channels = info.get("channels")
    if channels in (1, 2, None, 0):
        for count, x, width, text in ((2, 101, 42, "STEREO"), (1, 145, 30, "MONO")):
            p.setOpacity(1 if channels == count else 0.18)
            panel_box(p, QRectF(x, 64, width, 9), ink, None, 1.4)
            draw_caption(p, QRect(x + 11, 65, width - 13, 7), text, digits_ink)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(digits_ink), 0.85))
            for i in range(count):
                p.drawEllipse(QRectF(x + 2.5 + 2.9 * i, 66.5, 4, 4))
    else:
        sprite(p, "songinfo", 101, 64, 0, 43, 74, 9)
    # These three status indicators are also buttons. Light only the target,
    # preserving its actual on/off state when the pointer leaves.
    repeat = "repeat-1" if settings["repeat"] == "Track" else "repeat"
    for name, rect, glyph, active in (
        ("Equalizer", QRectF(190, 52, 17, 11), "", settings["enabled"]),
        ("Display repeat", QRectF(176, 63, 15, 12), repeat, settings["repeat"] != "None"),
        ("Display shuffle", QRectF(191, 63, 16, 12), "shuffle", settings["shuffle"]),
    ):
        down = pressed == name
        lit = hovered == name or down
        p.setOpacity(1 if lit or active else 0.28)
        fg = ink
        if lit:
            fill, fg = (ink, digits_ink) if down else hover_colors(p)
            panel_box(p, rect.adjusted(0.5, 0.5, -0.5, -0.5), fill, None, 2)
        if glyph:
            symbol(p, glyph, rect.center(), 10 if lit else 11, fg)
        else:
            draw_caption(p, QRect(192, 54, 13, 7), "EQ", fg)
    p.restore()


def screen(panel):
    w, p, s = panel.w, panel.p, panel.s
    width = panel.logical_width - 49
    for sy, h, top in [(0, 67, 38), (80, 44, 38), (124, 19, 82)]:
        sprite(p, "display", 5, top, 0, sy, 60, h)
        pattern(p, "display", 65, top, 60, sy, 60, h, width - 120)
        sprite(p, "display", width - 55, top, 247, sy, 60, h)
    if w.colors and not p.modern_groups:
        color = QColor(w.colors[1])
        color.setAlpha(208)
        p.fillRect(10, 44, width - 10, 54, color)
    sprite(p, "displayoverlay", 5, 38, 0, 0, 21, 63)
    sprite(p, "displayoverlay", width - 16, 38, 56, 0, 17, 63)
    readouts(p, w.now_info(), s, hovered=panel.hover, pressed=panel.down)
    panel.control("Settings", 98, 51, 78, 25, w.preferences)
    panel.control("Equalizer", 190, 51, 17, 12, lambda: w.option("enabled", not s["enabled"]))
    panel.control("Display repeat", 176, 63, 15, 12, w.cycle)
    panel.control("Display shuffle", 191, 63, 16, 12, w.shuffle_click)
    panel.control("Remaining time", 18, 51, 78, 24, w.toggle_time)
    panel.control(
        "Search",
        11,
        81,
        width - 13,
        18,
        w.jump,
        reset=lambda: w.edit_tags(w.src) if w.src else None,
    )
    modern_lcd.controls(panel)


def display_feedback(panel, p):
    # Apply this after the animated fields have been composited. An inset
    # outline leaves the timer, title and analyzer readable during playback.
    name = panel.down or panel.hover
    if (
        name not in ("Remaining time", "Settings", "Search", "LCD", "Beat")
        or name not in panel.controls
    ):
        return
    rect = QRectF(panel.controls[name][0]).adjusted(0.5, 0.5, -0.5, -0.5)
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    fill = QColor(hover_colors(p)[0])
    p.setPen(QPen(fill, 1))
    fill.setAlpha(63 if panel.down else 28)
    p.setBrush(fill)
    p.drawRoundedRect(rect, 2, 2)
    p.restore()


def player_frame(panel):
    p = panel.p
    width = panel.logical_width
    # Only the last three rows of the drawer show below the rail.
    sprite(p, "drawer_bg", 10, 148, 10, 117, 10, 16)
    sprite(p, "drawer_bg", 20, 148, 20, 117, 20, 16, dw=width - 40)
    sprite(p, "drawer_bg", width - 20, 148, 50, 117, 10, 16)
    pressed = panel.control("Config", width - 78, 138, 37, 25, partial(panel.desk.toggle, "eq"))
    opened = "eq" in panel.s["skin_panels"]
    sprite(p, "config_tabs", width - 80, 148, 139, 117, 41, 15)
    # The upper and lower rails have separate fixed ends. Only their middles stretch.
    blit(p, "window/main.png", 0, 35, 0, 0, 180, 126)
    blit(p, "window/main.png", 180, 35, 200, 0, 20, 126, dw=width - 270)
    blit(p, "window/main.png", width - 90, 35, 264, 0, 90, 126)
    blit(p, "window/main2.png", 138, 130, 0, 0, 60, 31)
    blit(p, "window/main2.png", 198, 130, 60, 0, 20, 31, dw=width - 288)
    blit(p, "window/main2.png", width - 90, 130, 126, 0, 90, 31)
    bg = color(p.modern_groups, "Backgrounds2", "#dadbe1")
    original = color(p.modern_groups, "BG2Textoverlay", "#000000")
    ink = contrast(bg, original)
    # Cover the lettering baked into the sheet with the adjacent blank gradient.
    blit(p, "window/main2.png", width - 74, 141, 139, 11, 3, 7, dw=29)
    if panel.hover == "Config" and not pressed:
        fill, ink = hover_colors(p)
        panel_box(p, QRect(width - 77, 140, 35, 9), fill, None, 2)
    draw_caption(p, QRect(width - 76, 141, 33, 7), "CONFIG", ink)
    # Paint the complete button last. At fractional scale the rail's edge
    # can otherwise bleed into the bevel and the tip of the arrow.
    pill(
        p,
        QRect(width - 73, 152, 27, 9),
        glyph="chevron-up" if opened else "chevron-down",
        pressed=pressed,
        hovered=panel.hover == "Config",
    )


def main_face(panel):
    w, p, s = panel.w, panel.p, panel.s
    width = panel.logical_width
    player_frame(panel)
    screen(panel)
    playback(panel)
    volume(panel)
    for name, action, y, active in (
        ("Repeat", w.cycle, 53, s["repeat"] != "None"),
        ("Shuffle", w.shuffle_click, 76, s["shuffle"]),
    ):
        pressed = panel.control(name, width - 44, y, 40, 23, action)
        glyph = "repeat-1" if name == "Repeat" and s["repeat"] == "Track" else name.lower()
        pill(
            p,
            QRect(width - 41, y + 3, 22, 17),
            glyph=glyph,
            pressed=pressed,
            hovered=panel.hover == name,
            active=active,
        )
        sprite(p, "shufflerepeat_led", width - 19, y + 4, 0 if active else 20, 0, 13, 13)
    if w.engine.duration:
        panel.control(
            "Jump to time", 6, 110, width - 100, 13, drag=panel.seek, click=panel.seek_end
        )
    for i, (key, name) in enumerate(
        ((None, "Open files"), ("playlist", "Queue"), ("library", "Library"))
    ):
        x = width - 86 + 26 * i
        fn = partial(panel.desk.toggle, key) if key else partial(w.files, True)
        pressed = panel.control(name, x - 2, 108, 25, 17, fn)
        pill(
            p,
            QRect(x - 1, 109, 23, 16),
            ("", "PL", "ML")[i],
            glyph="" if key else "eject",
            pressed=pressed,
            hovered=panel.hover == name,
            active=key in s["skin_panels"],
            size=10,
        )
    pressed = panel.control("About", width - 33, 135, 21, 22, partial(about, panel))
    bolt(p, width - 31, 137, pressed, panel.hover == "About")
    sprite(p, "resizer", width - 17, 144)
    if not panel.expanded:
        sprite(p, "videoavs_button_overlay", width - 43, 35)
        down = panel.control("Visualizations", width - 43, 35, 38, 16, panel.toggle_drawer)
        pill(
            p,
            QRect(width - 37, 37, 27, 10),
            glyph="chevron-down",
            pressed=down,
            hovered=panel.hover == "Visualizations",
            role="Buttons2",
        )


def fields(panel):
    expanded = panel.expanded
    width = panel.logical_width
    shift = panel.logical_height - MODERN_HEIGHT if expanded else 0
    if face := panel.desk.skin.wal:
        values = face.fields(panel)
        if expanded:
            values.append(("drawer", 4, 56, width - 8, shift - 47))
        return values
    values = [
        ("clock", 18, 54 + shift, 81, 24),
        ("spectrum", width - 144, 50 + shift, 90, 33),
        ("title", 11, 81 + shift, width - 59, 19),
        ("seek", 6, 110 + shift, width - 100, 13),
    ]
    if modern_lcd.has_beat(panel):
        values.append(("beat", modern_lcd.beat_x(panel), 49 + shift, 167, 31))
    if expanded:
        values.append(("drawer", 4, 56, width - 8, shift - 47))
    return values


@lru_cache(maxsize=12)
def clock_glyph(ch):
    """Seven-segment paths in the original 12 × 20 clock cells."""
    path = QPainterPath()
    if ch == ":":
        for y in (5, 12):
            path.addRect(1, y, 2, 2)
        return path
    segments = "g" if ch == "-" else SEGMENTS[int(ch)]
    for key, y in (("a", 2), ("g", 10), ("d", 18)):
        if key in segments:
            path.moveTo(2, y)
            path.lineTo(3, y - 1)
            path.lineTo(9, y - 1)
            path.lineTo(10, y)
            path.lineTo(9, y + 1)
            path.lineTo(3, y + 1)
            path.closeSubpath()
    for key, x, y in (("b", 10, 6), ("c", 10, 14), ("e", 2, 14), ("f", 2, 6)):
        if key in segments:
            path.moveTo(x, y - 3.8)
            path.lineTo(x + 1, y - 2.8)
            path.lineTo(x + 1, y + 2.8)
            path.lineTo(x, y + 3.8)
            path.lineTo(x - 1, y + 2.8)
            path.lineTo(x - 1, y - 2.8)
            path.closeSubpath()
    return path


def clock_face(panel):
    w, p = panel.w, panel.p
    state = {"Playing": "play", "Paused": "pause"}.get(w.engine.state, "square")
    ink = color(p.modern_groups, "DisplayElements", "#ffffff")
    value = w.elapsed.text().replace("−", "-") or "0:00"
    width = sum(5 if ch == ":" else 12 for ch in value)
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    symbol(p, state, QRectF(21, 60, 10, 10).center(), 8.5, ink)
    p.translate(36, 55)
    p.scale(min(1, 61 / width), 1)
    for ch in value:
        p.fillPath(clock_glyph(ch), QColor(ink))
        p.translate(5 if ch == ":" else 12, 0)
    p.restore()


GLYPHS = {
    ch: (i * 10, j * 22)
    for j, letters in enumerate(
        (
            'ABCDEFGHIJKLMNOPQRSTUVWXYZ"@',
            "0123456789.,:()-'!_+\\/[]^&%" + chr(96) + "=$#",
            "ÄÖÜ?*",
        )
    )
    for i, ch in enumerate(letters)
}


@lru_cache(maxsize=len(GLYPHS))
def ticker_dots(char):
    """Keep the original LCD pattern without interpolating the faint glow twice."""
    sheet = pix("player/songtickerfont.png").toImage()
    sx, sy = GLYPHS[char]
    return [
        QRectF(x - 0.25, y - 0.25, 1.5, 1.5)
        for y in range(22)
        for x in range(10)
        if sheet.pixelColor(sx + x, sy + y).alpha() == 255
    ]


def ticker(panel):
    p = panel.p
    text = panel.ticker_text().page(panel.desk.offset).upper()
    box = QRect(12, 82, panel.logical_width - 62, 17)
    if panel._bitmap_title and (not panel.w.colors or p.modern_groups):
        x = box.x() if panel._ticker.scrolls else box.x() + (box.width() - len(text) * 9) // 2
        fractional = not p.deviceTransform().m11().is_integer()
        if fractional:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setBrush(QColor(color(p.modern_groups, "DisplaySongticker", "#ffffff")))
            p.setPen(Qt.PenStyle.NoPen)
        p.translate(x, 80)
        for char in text:
            if char in GLYPHS:
                if fractional:
                    p.drawRects(ticker_dots(char))
                else:
                    sprite(p, "songtickerfont", 0, 0, *GLYPHS[char], 10, 22)
            p.translate(9, 0)
        return
    ink = panel.w.colors[2] if panel.w.colors else LIGHT
    draw_caption(p, box, text, ink, size=15, bold=False, stretch=100, lcd=True)


def live_field(panel, field):
    p = panel.p
    p.setRenderHint(
        QPainter.RenderHint.SmoothPixmapTransform,
        not (panel.scale * p.device().devicePixelRatioF()).is_integer(),
    )
    if field == "drawer":
        import modern_vis

        modern_vis.live(panel)
        return
    if panel.expanded:
        p.translate(0, panel.logical_height - MODERN_HEIGHT)
    if field in ("clock", "title") and (face := panel.desk.skin.wal):
        face.live(panel, field)
        return
    if field == "clock":
        clock_face(panel)
    elif field == "title":
        ticker(panel)
    elif field == "spectrum":
        modern_lcd.draw(panel)
    elif field == "beat":
        modern_lcd.beat(panel)
    elif field == "seek":
        size = panel.logical_width - 100
        sprite(p, "seekbar", 6, 110, 0, 0, 10, 13)
        sprite(p, "seekbar", 16, 110, 10, 0, 10, 13, dw=size - 20)
        sprite(p, "seekbar", size - 4, 110, 73, 0, 10, 13)
        e = panel.w.engine
        if e.duration:
            down = panel.down == "Jump to time"
            pos = panel.preview if down else max(0, min(1, e.position / e.duration))
            slider_handle(
                p,
                QRect(6 + round((size - 36) * pos), 110, 36, 13),
                pressed=down,
                hovered=panel.hover == "Jump to time",
                rail_start=10,
            )
