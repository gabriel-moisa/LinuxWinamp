"""Modern Silver. Scalable artwork for the built-in dockable player."""

from functools import lru_cache, partial

from PyQt6.QtCore import QPoint, QPointF, QRect, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QRegion

import modern_lcd
from modern_art import blit, color, contrast, pix
from modern_menus import draw_caption
from skin import MODERN_HEIGHT, MODERN_WIDTH
from skin_render import display_text, gradient

INK = "#16263e"
LIGHT = "#e7f3ff"
METAL = ("#ffffff", "#e7e9ef", "#a3a8b7", "#d9dce6", "#f7f8fd")
PILL = ("#ffffff", "#fbfcff", "#d4d7df", "#b2b5c3", "#f4f4fa")


def label(p, rect, text, size=7, color=INK, bold=True):
    p.save()
    font = QFont("Liberation Sans")
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    font.setPixelSize(size)
    font.setBold(bold)
    p.setFont(font)
    p.setPen(QColor(color))
    box = QRectF(rect)
    p.translate(box.center())
    width = p.fontMetrics().horizontalAdvance(text)
    if width > box.width() and width:
        p.scale(box.width() / width, 1)
        box.setWidth(width)
    box.moveCenter(QPointF())
    p.drawText(box, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextDontClip, text)
    p.restore()


def panel_box(p, box, fill, edge, radius=0, thickness=0.7):
    p.setPen(QPen(QColor(edge), thickness) if edge else Qt.PenStyle.NoPen)
    p.setBrush(QColor(fill) if isinstance(fill, str) else fill)
    p.drawRoundedRect(QRectF(box), radius, radius)


def button(p, rect, text, pressed=False, active=False, *, size=7):
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    box = QRectF(rect).adjusted(0.55, 0.7, -0.55, -0.65)
    r = box.height() / 2
    panel_box(p, box.translated(0, 0.6), "#fff", "#fff", r)
    stops = ("#8596b2", "#c5d5ef", "#ffffff") if pressed else PILL
    if active and not pressed:
        stops = ("#f1f8ff", "#b3cef6", "#89a7d6", "#edf5ff")
    panel_box(p, box, gradient(box.y(), box.height(), *stops), "#303849", r)
    p.setPen(QPen(QColor("#5c78aa" if active else "#ffffff"), 0.65))
    p.drawLine(box.topLeft() + QPointF(r, 1.1), box.topRight() + QPointF(-r, 1.1))
    if text:
        label(
            p, box.adjusted(1.7, pressed, -1.7, 0), text, size, "#103776" if active else "#111621"
        )
    p.restore()


def titlebar(panel):
    p, width = panel.p, panel.logical_width
    sheet = "window/titlebar.png"
    blit(p, sheet, 0, 0, 0, 0, 10, 18)
    blit(p, sheet, 10, 0, 10, 0, 10, 18, dw=width - 20)
    blit(p, sheet, width - 10, 0, 43, 0, 10, 18)
    main = panel.key == "main"
    name = {
        "main": "LinuxWinamp",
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
        font = QFont("Liberation Sans")
        font.setPixelSize(12)
        font.setBold(True)
        font.setHintingPreference(QFont.HintingPreference.PreferFullHinting)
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
        blit(p, "window/titlebar_overlay.png", box.x(), 4, dw=box.width())
        p.restore()
    buttons = [
        (
            "Restore" if panel.shaded else "Compact mode",
            width - 29,
            140 if panel.shaded else 60,
            partial(panel.desk.shade, panel.key),
        ),
        ("Hide", width - 17, 80, panel.w.close if main else partial(panel.desk.toggle, panel.key)),
    ]
    if main:
        buttons.extend(
            [("Minimize", width - 41, 40, panel.w.showMinimized), ("Menu", 6, 20, panel.desk.menu)]
        )
    for name, x, sy, action in buttons:
        down = panel.control(name, x, 3, 12, 12, action)
        blit(p, sheet, x - 1, 4, 60, 100, 13, 11)
        blit(p, sheet, x, 4, 40 if down else 60 if dim else 0, sy, 11, 10)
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
        if panel.expanded:
            import modern_vis

            modern_vis.draw(panel)
            shifted(panel, panel.logical_height - MODERN_HEIGHT, main_face)
        else:
            main_face(panel)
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
    sheet = "player_buttons"
    for i, (name, fn) in enumerate(
        (
            ("Previous", partial(w.step, -1)),
            ("Play", w.play_from_key),
            ("Pause", w.toggle),
            ("Stop", w.engine.stop),
            ("Next", partial(w.step, 1)),
        )
    ):
        x = 4 + 30 * i
        h = 26 if i in (0, 4) else 29
        down = panel.control(name, x, 128, 30, h, fn)
        row = 80 if down else 120 if panel.hover == name else 40
        sprite(p, sheet, x, 128, x - 4, 0, 30, h)
        sprite(p, sheet, x, 128, x - 4, row, 30, h)
    status = {"Playing": 0, "Paused": 40, "Stopped": 80}.get(w.engine.state)
    if status is not None:
        sprite(p, "player_buttons_status", 34, 128, 30, status, 90, 29)


def volume(panel):
    w, p, s = panel.w, panel.p, panel.s
    down = panel.control("Mute", 160, 134, 23, 24, lambda: w.option("mute", not s["mute"]))
    sprite(p, "button_mute_bg", 160, 134)
    sprite(p, "button_mute", 164, 139, 30 if down else 0, 30 if s["mute"] else 0, 15, 15)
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
    sprite(p, "progressbar", 185, 150, 10, 1, 2, 2, dw=offset + 5)
    sprite(p, "button_volume", 183 + offset, 145, 60 if down else 0, 0, 21, 13)


def about(panel):
    from PyQt6.QtWidgets import QMessageBox

    from launcher import VERSION

    QMessageBox.about(
        panel.window(),
        "LinuxWinamp",
        f"LinuxWinamp {VERSION}\n\nModern Silver · Winamp Modern++\nSven Kistner, Eris Lund, mirzi\nWACUP · MIT License",
    )


def pattern(p, sheet, x, y, sx, sy, width, height, span):
    # Tile the LCD dot grid. Stretching even one dot breaks the pitch.
    for offset in range(0, span, width):
        sprite(p, sheet, x + offset, y, sx, sy, min(width, span - offset), height)


def readouts(p, info, enabled):
    rate = info.get("rate")
    fractional = not p.deviceTransform().m11().is_integer()
    if fractional:
        ink = color(p.modern_groups, "DisplayElements", "#ffffff")
        digits_ink = contrast(ink, color(p.modern_groups, "Display", "#1c3d7d"))
        draw_caption(p, QRect(100, 56, 22, 5), "KBPS:", ink)
        draw_caption(p, QRect(152, 56, 19, 5), "~KHZ:", ink)
    else:
        sprite(p, "songinfo", 101, 55, 0, 0, 20, 7)
        sprite(p, "songinfo", 151, 55, 47, 0, 22, 7)
    if fractional and enabled:
        draw_caption(p, QRect(193, 56, 10, 5), "EQ", ink)
    else:
        sprite(p, "songinfo", 193, 55, 94, 0 if enabled else 30, 10, 7)
    # Keep the original variable-width slots for lossless rates and 192 kHz.
    for x, value, digits in [
        (123, info.get("bitrate"), 3),
        (174, round(rate / 1000) if rate else 0, 2),
    ]:
        if not value:
            continue
        text = str(value).rjust(digits)
        if digits == 2 and len(text) > 2:
            x -= 2
        span = min(len(text) * 4, 20 if digits == 3 else 12)
        if fractional:
            p.save()
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            panel_box(p, QRectF(x, 54.5, span + 8, 8), ink, None, 1.2)
            draw_caption(p, QRect(x + 1, 56, span + 6, 5), str(value), digits_ink)
            p.restore()
            continue
        # The two brackets in the bitmap font form the ends of the badge.
        sprite(p, "songinfofont", x, 55, 88, 8, 4, 7)
        sprite(p, "songinfofont", x + span + 4, 55, 92, 8, 4, 7)
        p.save()
        p.translate(x + 4, 55)
        p.scale(span / (4 * len(text)), 1)
        for i, char in enumerate(text):
            sx = int(char) * 4 if char.isdecimal() else 0
            sprite(p, "songinfofont", i * 4, 0, sx, 8 if char.isdecimal() else 0, 4, 7)
        p.restore()


def screen(panel):
    w, p, s = panel.w, panel.p, panel.s
    width = panel.logical_width - 49
    for sy, h in [(0, 67), (80, 63)]:
        sprite(p, "display", 5, 38, 0, sy, 60, h)
        pattern(p, "display", 65, 38, 60, sy, 60, h, width - 120)
        sprite(p, "display", width - 55, 38, 247, sy, 60, h)
    if w.colors and not p.modern_groups:
        color = QColor(w.colors[1])
        color.setAlpha(208)
        p.fillRect(10, 44, width - 10, 54, color)
    sprite(p, "displayoverlay", 5, 38, 0, 0, 21, 63)
    sprite(p, "displayoverlay", width - 16, 38, 56, 0, 17, 63)
    info = w.now_info()
    readouts(p, info, s["enabled"])
    channels = info.get("channels")
    row = 33 if not channels else 13 if channels == 2 else 23 if channels == 1 else 43
    sprite(p, "songinfo", 101, 64, 0, row, 74, 9)
    panel.control("Settings", 98, 51, 78, 25, w.preferences)
    panel.control("Equalizer", 190, 51, 17, 12, lambda: w.option("enabled", not s["enabled"]))
    panel.control("Display repeat", 176, 63, 15, 12, w.cycle)
    panel.control("Display shuffle", 191, 63, 16, 12, w.shuffle_click)
    sprite(p, "songinfo", 177, 64, 76, {"Playlist": 13, "Track": 27}.get(s["repeat"], 43), 14, 10)
    sprite(p, "songinfo", 192, 64, 91, 13 if s["shuffle"] else 43, 13, 10)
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


def player_frame(panel):
    p = panel.p
    width = panel.logical_width
    # Only the last three rows of the drawer show below the rail. The CONFIG
    # button sits behind the rail's transparent notch, just like the drawer.
    sprite(p, "drawer_bg", 10, 148, 10, 117, 10, 16)
    sprite(p, "drawer_bg", 20, 148, 20, 117, 20, 16, dw=width - 40)
    sprite(p, "drawer_bg", width - 20, 148, 50, 117, 10, 16)
    pressed = panel.control("Config", width - 78, 138, 37, 25, partial(panel.desk.toggle, "eq"))
    opened = "eq" in panel.s["skin_panels"]
    sprite(p, "config_tabs", width - 80, 148, 139, 117, 41, 15)
    sprite(
        p, "button_config_drawer", width - 72, 153, 50 if pressed else 0, 20 if opened else 0, 25, 7
    )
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
    if p.deviceTransform().m11() == 1 and ink == original:
        sprite(p, "txt_config", width - 72, 142, 0, 0, 25, 5)
    else:
        # Cover the lettering baked into both sheets with a blank sample of
        # the same gradient, leaving the curve of the recess intact.
        blit(p, "window/main2.png", width - 74, 141, 139, 11, 3, 7, dw=29)
        draw_caption(p, QRect(width - 76, 142, 33, 5), "CONFIG", ink)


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
        row = y - 53
        sprite(p, "shufflerepeat_bg", width - 44, y, 0, row, 40, 23)
        pressed = panel.control(name, width - 44, y, 40, 23, action)
        sheet = (
            "button_repeat2"
            if name == "Repeat" and s["repeat"] == "Track"
            else "button_shufflerepeat"
        )
        sprite(p, sheet, width - 40, y + 4, 30 if pressed else 0, row, 20, 15)
        sprite(p, "shufflerepeat_led", width - 19, y + 4, 0 if active else 20, 0, 13, 13)
    if w.engine.duration:
        panel.control(
            "Jump to time", 6, 110, width - 100, 13, drag=panel.seek, click=panel.seek_end
        )
    sprite(p, "buttons_mlpl_bg", width - 94, 104)
    for i, (key, name) in enumerate(
        ((None, "Open files"), ("playlist", "Queue"), ("library", "Library"))
    ):
        x = width - 86 + 26 * i
        fn = partial(panel.desk.toggle, key) if key else partial(w.files, True)
        pressed = panel.control(name, x - 2, 108, 25, 17, fn)
        sprite(p, "buttons_mlpl", x, 110, 26 * i, 40 if pressed else 0, 22 if i else 19, 13)
        if key in s["skin_panels"] and not pressed:
            sprite(p, "buttons_mlpl", x, 110, 26 * i, 20, 22, 13)
    pressed = panel.control("About", width - 33, 135, 21, 22, partial(about, panel))
    sprite(p, "bolt", width - 31, 136, 3, 1, 18, 20)
    sprite(
        p,
        "bolt",
        width - 31,
        136,
        93 if pressed else 63 if panel.hover == "About" else 33,
        1,
        18,
        20,
    )
    sprite(p, "resizer", width - 17, 144)
    if not panel.expanded:
        sprite(p, "videoavs_button_overlay", width - 43, 35)
        down = panel.control("Visualizations", width - 43, 35, 38, 16, panel.toggle_drawer)
        sprite(p, "button_videoavs", width - 37, 37, 50 if down else 0, 0, 27, 9)


def fields(panel):
    expanded = panel.expanded
    width = panel.logical_width
    shift = panel.logical_height - MODERN_HEIGHT if expanded else 0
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


def clock_face(panel):
    w, p = panel.w, panel.p
    state = {"Playing": 20, "Paused": 40}.get(w.engine.state, 0)
    sprite(p, "playbackstatus", 22, 55, state, 0, 10, 23)
    sprite(p, "playbacksymbol", 19, 63, 0 if state else 4, 0, 4, 8)
    value = w.elapsed.text().replace("−", "-") or "0:00"
    width = sum(5 if ch == ":" else 12 for ch in value)
    p.save()
    p.translate(36, 55)
    p.scale(min(1, 61 / width), 1)
    x = 0
    for ch in value:
        index = 12 if ch == ":" else 15 if ch == "-" else int(ch)
        sprite(p, "numfont", x, 0, index * 13, 20, 13, 20)
        x += 5 if ch == ":" else 12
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
    font = QFont("DejaVu Sans Mono")
    font.setHintingPreference(QFont.HintingPreference.PreferFullHinting)
    font.setPixelSize(15)
    p.setFont(font)
    p.setPen(QColor(panel.w.colors[2] if panel.w.colors else LIGHT))
    metrics = p.fontMetrics()
    text = display_text(metrics, text)
    width = max(1, metrics.horizontalAdvance(text))
    p.translate(box.x(), box.y())
    p.scale(min(1, box.width() / width), 1)
    p.drawText(
        QRectF(0, 0, max(box.width(), width), box.height()), Qt.AlignmentFlag.AlignCenter, text
    )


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
            sprite(p, "seekbar", 6 + round((size - 36) * pos), 110, 137 if down else 97, 0, 36, 13)
