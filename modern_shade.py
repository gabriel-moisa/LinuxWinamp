"""Transport and scrolling display for Modern Silver's two WindowShade faces."""

from functools import partial

from PyQt6.QtCore import QRect, Qt
from PyQt6.QtGui import QColor, QFont, QPen

from modern_art import blit, color
from skin_render import TickerText, display_text, polygon

MAIN = "shade/shade_bg.png"
BUTTONS = "shade/buttons.png"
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
        ("Restore", w - 29, 140, partial(panel.desk.shade, panel.key)),
        ("Hide", w - 17, 80, panel.w.close if is_main else partial(panel.desk.toggle, panel.key)),
    ]
    if is_main:
        buttons.append(("Minimize", w - 41, 40, panel.w.showMinimized))
    # The detached playlist has a dock arrow in the system menu's place.
    if not panel.isWindow():
        buttons.append(("Menu", 6, 20, partial(panel.desk.menu, panel.key)))
    for key, x, sy, fn in buttons:
        down = panel.control(key, x, 3, 12, 12, fn)
        blit(panel.p, "window/titlebar.png", x, 4, 40 if down else 0, sy, 11, 10)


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
    if panel.shade_bitmap:
        _glyphs(p, x, text.upper())
    else:
        font = QFont("DejaVu Sans Mono")
        font.setPixelSize(10)
        font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        p.setFont(font)
        p.setPen(
            QColor(color(getattr(p, "modern_groups", {}), "DisplaySongtickerShade", "#ffffff"))
        )
        p.drawText(
            area,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            display_text(p.fontMetrics(), text),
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
    if panel.key == "playlist":
        blit(panel.p, LIST, thumb, 15, 59 if down else 29, 65, 24, 9)
    else:
        blit(panel.p, "shade/seek.png", thumb, 15, 30 if down else 0, 0, 24, 10)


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
    blit(p, LIST, w - 59, 5, 228, 65 if down else 35, 15, 15)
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
        sx, sy = (
            (19, 45)
            if not offset and panel.s["repeat"] == "Track" and not down
            else (offset, 25 if down else 5)
        )
        blit(p, BUTTONS, x + offset + 1, 8, sx, sy, 15, 15)
        blit(p, "shade/led.png", x + offset + 12, 1, 0 if active else 20, 0, 9, 9)
    if extra >= 68:
        x += 43
        blit(p, "shade/buttons_bg.png", x, 0, 42, 0, 23, 25)
        down = panel.control("Config", x + 3, 4, 17, 17, partial(_config, panel, "eq"))
        blit(p, BUTTONS, x + 3, 4, 109, 21 if down else 1, 17, 17)
    if extra == 127:
        x += 23
        blit(p, EXTRA, x, 1, 26, 0, 59, 23)
        for key, offset, sy, width, fn in (
            ("Always on top", 7, 2, 34, w.toggle_on_top),
            ("Previous color", 6, 13, 8, partial(_theme, panel, -1)),
            ("Colors", 15, 13, 29, partial(_config, panel, "colors")),
            ("Next color", 45, 13, 8, partial(_theme, panel, 1)),
        ):
            down = panel.control(key, x + offset, sy + 1, width, 8, fn)
            blit(p, EXTRA, x + offset, sy + 1, 26 + offset, sy + (60 if down else 30), width, 7)
        blit(p, "shade/led.png", x + 42, 2, 0 if panel.s["always_on_top"] else 20, 0, 9, 9)


def _analyzer(p, scope, x):
    ink = QColor(color(getattr(p, "modern_groups", {}), "DisplayVis", "#eff8ff"))
    if scope.waveform:
        samples = scope.wave
        if scope.live and len(samples):
            p.save()
            p.setPen(QPen(ink, 1))
            p.drawPolyline(
                polygon(
                    (x + i, 10 - 6 * samples[i * len(samples) // 54] / 32768) for i in range(54)
                )
            )
            p.restore()
        else:
            p.fillRect(x, 10, 54, 1, ink)
    else:
        for i in range(18):
            level = (
                max(scope.data[i * 48 // 18 : (i + 1) * 48 // 18], default=0) if scope.live else 0
            )
            height = 1 + round(11 * level)
            p.fillRect(x + i * 3, 16 - height, 2, height, ink)


def _wide_display(panel):
    extra = _extras(panel)
    expandable = panel.logical_width > 573
    p, width = panel.p, panel.logical_width - 356 - extra
    blit(p, LIST, 299, 0, 20, 0, 10, 22)
    blit(p, LIST, 309, 0, 30, 0, 10, 22, dw=width - 20)
    if expandable:
        blit(p, EXTRA, 278 + width, 1, 5, 0, 21, 23)
        down = panel.control("Controls", 288 + width, 7, 10, 10, partial(_switch_buttons, panel))
        blit(p, EXTRA, 289 + width, 8, 16 if extra else 96, 67 if down else 37, 7, 7)
    else:
        blit(p, LIST, 289 + width, 0, 208, 0, 10, 22)
    _display(panel, 302, width - (16 if expandable else 5))
    panel.control("Search", 306, 6, 10, 10, panel.w.jump)
    state = 20 if panel.down == "Search" else 10 if panel.hover == "Search" else 0
    blit(p, "shade/nowplaying.png", 306, 6, state, 0, 10, 10)
    panel.control("Remaining time", 317, 4, 34, 11, panel.w.toggle_time)
    # Keep long times and the minus sign inside the LCD when showing remaining time.
    clock = panel.w.elapsed.text().replace("−", "-")
    span = len(clock) * 6 + 1
    p.save()
    p.translate(317 + max(0, (34 - span) // 2), 0)
    p.scale(min(1, 34 / span), 1)
    _glyphs(p, 0, clock)
    p.restore()
    if panel.logical_width > 433:
        _title(panel, 352)
    if has_visual(panel):
        x = panel.logical_width - extra - 130
        sheet = "shade/display_overlay.png"
        blit(p, sheet, x, 4, 0, 20, 60, 13)
        _analyzer(p, panel.w.scope, x + 3)
        blit(p, sheet, x, 4, 0, 0, 60, 13)
        panel.control(
            "Spectrum" if panel.w.scope.waveform else "Waveform",
            x,
            4,
            60,
            11,
            panel.w.toggle_visual,
        )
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
    status = {"Playing": 0, "Paused": 20, "Stopped": 40}.get(w.engine.state)
    if status is not None:
        blit(p, "shade/playbackstatus.png", 54, 8, 0, status, 51, 9)
    for name, x, y, sx, sy, sw, sh, fn, active in (
        ("Previous", 29, 6, 212, 3, 14, 13, partial(w.step, -1), False),
        ("Play", 49, 4, 232, 1, 17, 17, w.play_from_key, False),
        ("Pause", 71, 4, 254, 1, 17, 17, w.toggle, False),
        ("Stop", 93, 4, 276, 1, 17, 17, w.engine.stop, False),
        ("Next", 116, 6, 299, 3, 14, 13, partial(w.step, 1), False),
        (
            "Mute",
            148,
            8,
            328,
            5,
            13,
            13,
            lambda: w.option("mute", not panel.s["mute"]),
            panel.s["mute"],
        ),
        ("Open files", 229, 10, 349, 7, 14, 9, partial(w.files, True), False),
        (
            "Queue",
            249,
            10,
            369,
            7,
            14,
            9,
            partial(panel.desk.toggle, "playlist"),
            "playlist" in panel.s["skin_panels"],
        ),
        (
            "Library",
            267,
            10,
            387,
            7,
            15,
            9,
            partial(panel.desk.toggle, "library"),
            "library" in panel.s["skin_panels"],
        ),
    ):
        down = panel.control(name, x - 2, y - 2, sw + 4, sh + 4, fn)
        row = 20 if down else 40 if active else 0
        blit(p, BUTTONS, x, y, sx, sy + row, sw, sh)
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
    blit(p, "player/progressbar.png", 168, 17, 10, 1, 2, 2, dw=volume + 5)
    blit(p, "shade/volume.png", 164 + volume, 12, 20 if down else 0, 0, 16, 11)
    if width > 413:
        _wide_display(panel)
