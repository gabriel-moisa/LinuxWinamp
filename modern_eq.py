"""Silver equalizer drawer. All dimensions are in the panel's logical pixels."""

from functools import partial

from PyQt6.QtCore import QPointF, QRect, QRectF, Qt
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF
from PyQt6.QtWidgets import QMenu, QToolTip

import modern
from equalizer import frequencies
from skin_render import band_text

ZERO = 51
TRAVEL = 24
FIRST_BAND = 121
STEP = 15


def line(p, x, y, x2, y2, color, width=0.7):
    p.setPen(QPen(QColor(color), width))
    p.drawLine(QPointF(x, y), QPointF(x2, y2))


def bevel(p, rect, colors, radius, edge=None):
    modern.panel_box(p, rect, modern.gradient(rect.y(), rect.height(), *colors), edge, radius)


def thumb(p, x, y, pressed):
    """A narrow chrome capsule, also rotated for the horizontal balance rail."""
    box = QRectF(x - 3.2, y - 7, 6.4, 14)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(13, 23, 49, 90))
    p.drawRoundedRect(box.translated(0.65, 1.1), 3.3, 3.3)
    colors = (
        ("#82abe0", "#f0f9ff", "#9abce9", "#42669d")
        if pressed
        else ("#fefeff", "#edf2fc", "#c5cad6", "#737d91")
    )
    bevel(p, box, colors, 3.2, "#101c34")
    line(p, x - 1.8, y - 4.5, x - 1.8, y + 3.7, "#f7faff", 0.8)
    line(p, x + 1.9, y - 4, x + 1.9, y + 4, "#8d97ac", 0.55)


def lamp(p, x, y, active):
    box = QRectF(x - 2.8, y - 2.8, 5.6, 5.6)
    bevel(p, box, ("#353e51", "#f6faff"), 2.8)
    colors = ("#e0faff", "#599bff", "#0445a3") if active else ("#596476", "#c9ced7")
    bevel(p, box.adjusted(1, 1, -1, -1), colors, 1.8)


def slide(panel, index, pos):
    gain = max(-12, min(12, round((ZERO - pos.y()) * 12 / TRAVEL, 1)))
    panel.set_gain(index, gain)
    QToolTip.showText(panel.mapToGlobal(pos * panel.scale), f"{gain:+.1f} dB", panel)


def display_colors(panel, background):
    return panel.w.colors[1:3] if panel.w.colors else (background, "#ffffff")


def draw_bands(panel):
    p = panel.p
    background, ink = display_colors(panel, "#68748a")
    bevel(p, QRectF(68, 16, 200, 80), ("#f7f9ff", "#d4d8e2", "#fcfdff"), 5, "#a5adbf")
    p.fillRect(72, 85, 193, 9, QColor(background))
    for db in range(-12, 13):
        y = ZERO - db * TRAVEL / 12
        width = 2.7 if db % 6 == 0 else 1.5
        for side, direction in ((86, 1), (112, -1)):
            line(p, side, y, side + width * direction, y, "#485569")
        if db in (12, 0, -12):
            text = f"{db:+d}" if db else "0"
            modern.label(p, QRect(90, int(y) - 4, 18, 8), text + " dB", 6)
    bands = frequencies(panel.s["eq_layout"])
    for i, (hz, gain) in enumerate(zip((0, *bands), panel.s["eq"], strict=True)):
        x = FIRST_BAND + (i - 1) * STEP if i else 78
        name = f"{hz:g} Hz" if hz else "Preamp"
        pressed = panel.control(
            name,
            x - 7,
            18,
            STEP,
            67,
            drag=partial(slide, panel, i),
            reset=partial(panel.set_gain, i, 0),
        )
        rail = QRectF(x - 4.25, 18.5, 8.5, 65)
        groove = QLinearGradient(rail.left(), 0, rail.right(), 0)
        for offset, color in ((0, "#616c81"), (0.32, "#b2b9c7"), (0.8, "#e1e6f0"), (1, "#ffffff")):
            groove.setColorAt(offset, QColor(color))
        p.setPen(QPen(QColor("#eef2fb"), 0.6))
        p.setBrush(groove)
        p.drawRoundedRect(rail, 4, 4)
        line(p, x, 23, x, 79, "#1c2940", 1.6)
        line(p, x + 1.2, 23, x + 1.2, 79, "#fbfdff", 0.65)
        for side in (-1, 1):
            line(p, x + 4.5 * side, ZERO, x + 6.6 * side, ZERO, "#536179")
        thumb(p, x, ZERO - gain * TRAVEL / 12, pressed)
        if i:
            bounds = QRect(x - 7, 85, STEP, 9)
            line(p, x - 7.5, 85, x - 7.5, 94, "#dce1ec")
            modern.label(p, bounds, band_text(hz), 6, ink)
        else:
            modern.label(p, QRect(72, 85, 41, 9), "PREAMP", 6, ink)


def draw_balance(panel):
    p = panel.p
    # The grip is 14 pixels wide; its centre travels from x=14 to x=58.
    pressed = panel.control(
        "Balance",
        7,
        16,
        59,
        18,
        drag=lambda pos: panel.w.option(
            "balance", max(-100, min(100, round((pos.x() - 36) * 100 / 22)))
        ),
        reset=partial(panel.w.option, "balance", 0),
    )
    for x, text in ((7, "L"), (57, "R")):
        modern.label(p, QRect(x, 16, 8, 9), text, 7)
    for i in range(-6, 7):
        x = 36 + i * 3.1
        length = 4 if not i else 1 + abs(i) * 0.4
        line(p, x, 21.5 - length, x, 21.5, "#465774", 1.1)
    bevel(p, QRectF(7, 26, 58, 4), ("#4e586b", "#182034", "#e7ebf3"), 1.9)
    p.save()
    p.translate(36 + panel.s["balance"] * 0.22, 28)
    p.rotate(90)
    thumb(p, 0, 0, pressed)
    p.restore()


def change_fade(panel, delta=None):
    current = panel.s["fade"]
    if delta is None:
        value = 0 if current else getattr(panel, "last_fade", 2)
    else:
        value = min(12, max(0, current + delta))
    if current != value:
        if current:
            panel.last_fade = current
        panel.w.option("fade", value)


def draw_crossfade(panel):
    p, fade = panel.p, panel.s["fade"]
    pressed = panel.control("Crossfade", 7, 35, 26, 13, partial(change_fade, panel))
    modern.button(p, QRect(8, 36, 18, 11), "", pressed, bool(fade))
    lamp(p, 30, 41.5, fade)
    for y, end in ((39.5, 43.5), (43.5, 39.5)):
        line(p, 12, y, 14, y, "#213553")
        line(p, 14, y, 20, end, "#213553")
        line(p, 20, end, 22, end, "#213553")
    bevel(p, QRectF(34, 36, 31, 11), ("#333e50", "#fbfcff"), 5.5)
    background, ink = display_colors(panel, "#19335c")
    p.fillRect(43, 37, 13, 9, QColor(background))
    modern.label(p, QRect(43, 37, 13, 9), str(fade), 7, ink)
    for x, delta in ((34, -1), (56, 1)):
        pressed = panel.control(f"{delta:+d} s", x, 35, 9, 13, partial(change_fade, panel, delta))
        modern.button(p, QRect(x, 36, 9, 11), "", pressed)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#22304c"))
        p.drawPolygon(
            QPolygonF(
                [QPointF(x + 4.5 + delta * u, y) for u, y in ((-1.6, 39), (1.6, 41.5), (-1.6, 44))]
            )
        )


def colors(panel):
    parent = QMenu(panel.window())
    try:
        panel.w.colors_menu(parent)
        panel.w.exec_menu(parent.actions()[0].menu())
    finally:
        parent.deleteLater()


def tab(p, rect, text, pressed, active):
    """Sloped lower edge of the drawer, with a continuous lip on the active tab."""
    x, y, w, h = rect.getRect()
    path = QPainterPath(QPointF(x, y))
    path.lineTo(x + 4, y + h - 3)
    path.quadTo(x + 5, y + h, x + 8, y + h)
    path.lineTo(x + w - 8, y + h)
    path.quadTo(x + w - 5, y + h, x + w - 4, y + h - 3)
    path.lineTo(x + w, y)
    if not active:
        path.closeSubpath()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(13, 23, 49, 80))
    p.drawPath(path.translated(0.7, 1))
    stops = (
        ("#75859e", "#dbe6f8", "#ffffff")
        if pressed
        else ("#f6f7fc" if active else "#8790a3", "#ffffff", "#d0d5df", "#ffffff")
    )
    p.setPen(QPen(QColor("#263049"), 0.7))
    p.setBrush(modern.gradient(y, h, *stops))
    p.drawPath(path)
    modern.label(p, rect.translated(0, int(pressed)), text)


def draw(panel):
    p, w = panel.p, panel.w
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    draw_balance(panel)
    draw_crossfade(panel)
    bevel(p, QRectF(7, 50, 59, 45), ("#737e92", "#abb2c1", "#d6dbe5"), 6, "#eff2f8")
    for name, text, key, y, width in (
        ("Equalizer", "ON", "enabled", 54, 22),
        ("Auto EQ", "AUTO", "eq_auto", 66, 32),
    ):
        active = panel.s[key]
        pressed = panel.control(
            name, 14, y, width + 10, 11, lambda key=key: w.option(key, not panel.s[key])
        )
        modern.button(p, QRect(15, y, width, 11), text, pressed, active)
        lamp(p, 20 + width, y + 5.5, active)
    preset = QRect(15, 78, 44, 11)
    pressed = panel.control("Presets", *preset.getRect(), panel.presets)
    modern.button(p, preset, "PRESETS", pressed)
    draw_bands(panel)
    for x, width, action, name, text in (
        (8, 61, w.eq_dialog, "Frequency bands", "EQUALIZER"),
        (70, 51, w.preferences, "Settings", "OPTIONS"),
        (122, 76, partial(colors, panel), "Colors", "COLOR THEMES"),
    ):
        rect = QRect(x, 98, width, 12)
        pressed = panel.control(name, *rect.getRect(), action)
        tab(p, rect, text, pressed, name == "Frequency bands")
    reset = QRect(201, 98, 36, 13)
    pressed = panel.control("Reset", *reset.getRect(), partial(w.apply_eq_preset, "Flat"))
    modern.button(p, reset, "RESET", pressed)
    modern.config_button(panel)
    p.restore()
