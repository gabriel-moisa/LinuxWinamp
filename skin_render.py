"""Resolution-independent details for classic panels."""

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QPolygonF

# Match the supplied Main.bmp artwork, not a particular archive filename.
SILVER = 0xDCCD1C7F
CLASSIFIED = 0x1E4D4982
BASE = 0x470AE1C0


def gradient(top, height, *colors):
    brush = QLinearGradient(0, top, 0, top + height)
    for i, c in enumerate(colors):
        brush.setColorAt(i / (len(colors) - 1), QColor(c))
    return brush


def polygon(coords):
    return QPolygonF([QPointF(x, y) for x, y in coords])


def label(p, box, value, size, color, mono=False):
    font = QFont("DejaVu Sans Mono" if mono else "Liberation Sans")
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    font.setBold(True)
    font.setPixelSize(size)
    p.setFont(font)
    p.setPen(QColor(color))
    p.drawText(box, Qt.AlignmentFlag.AlignCenter, value)


def lcd(p, style, x, y, text, limit):
    p.save()
    color = "#00f625" if style == BASE else "#ffffff"
    p.setClipRect(QRectF(x, y - 2, limit * 5, 10))
    # Render type at the actual device scale. The full string, including
    # accented letters, occupies the same cells as the original 5x6 font.
    label(p, QRectF(x, y - 2, len(text) * 5, 10), text.upper(), 8, color, True)
    p.restore()


SEGMENTS = ("abcdef", "bc", "abged", "abgcd", "fgbc", "afgcd", "afgecd", "abc", "abcdefg", "abcdfg")
LINES = (
    (1, 0, 8, 0),
    (8, 0, 8, 6),
    (8, 6, 8, 12),
    (1, 12, 8, 12),
    (1, 6, 1, 12),
    (1, 0, 1, 6),
    (1, 6, 8, 6),
)


def digit(p, x, n, style):
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(x, 26.5)
    silver = style == SILVER
    p.setBrush(QColor("#00ff42" if style == BASE else "#fafcff"))
    p.setPen(Qt.PenStyle.NoPen)
    half = 0.82 if silver else 0.59
    for segment in SEGMENTS[n]:
        x1, y1, x2, y2 = LINES[ord(segment) - 97]
        p.save()
        p.translate(x1, y1)
        if x1 == x2:
            p.rotate(90)
        length = max(y2 - y1, x2 - x1)
        p.drawPolygon(
            polygon(
                (
                    (0.12, 0),
                    (half + 0.1, -half),
                    (length - half - 0.1, -half),
                    (length - 0.12, 0),
                    (length - half - 0.1, half),
                    (half + 0.1, half),
                )
            )
        )
        p.restore()
    p.restore()


def chrome(p, rect, pressed=False, enabled=False):
    radius = rect.height() / 2
    p.setPen(QPen(QColor("#303849"), 0.95))
    colors = (
        ("#132957", "#546da0", "#344b80")
        if enabled
        else ("#fefeff", "#f8fbff", "#c7cbd4", "#eaf0f9")
    )
    if pressed:
        colors = ("#7b8390", "#c1c6d0", "#dee5ee")
    p.setBrush(gradient(rect.top(), rect.height(), *colors))
    p.drawRoundedRect(rect, radius, radius)


def bevel(p, rect, pressed, style):
    colors = ("#e5f1fc", "#b4c7d7") if style == BASE else ("#e6ded5", "#a9a197")
    p.setBrush(gradient(rect.top(), rect.height(), *(colors if pressed else reversed(colors))))
    p.setPen(QPen(QColor("#302d34"), 0.9))
    p.drawRect(rect)
    p.setPen(QPen(QColor("#52515b" if pressed else "#ffffff"), 0.7))
    p.drawLine(rect.topLeft() + QPointF(0.9, 0.9), rect.topRight() + QPointF(-0.9, 0.9))
    p.drawLine(rect.topLeft() + QPointF(0.9, 0.9), rect.bottomLeft() + QPointF(0.9, -0.9))


def square_knob(p, x, y, pressed, style):
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    bevel(p, QRectF(x, y, 10, 10), pressed, style)
    p.setPen(QPen(QColor("#222530"), 0.8))
    for offset in (3.4, 5, 6.6):
        p.drawLine(QPointF(x + 3, y + offset), QPointF(x + 7, y + offset))
    p.restore()


def transport(p, i, x, y, pressed, style):
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(x + (11.5 if i < 5 else 11), y + (9 if i < 5 else 8))
    if style == SILVER:
        if i in (0, 4):
            p.scale(0.88, 0.88)
        if i == 5:
            p.scale(0.82, 0.82)
        chrome(p, QRectF(-8.8, -8.8, 17.6, 17.6), pressed)
    else:
        bevel(
            p,
            QRectF(-10.6, -8.2, 21.2, 16.4) if i < 5 else QRectF(-9.8, -7, 19.6, 14),
            pressed,
            style,
        )
        p.scale(1.3, 1.3)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor({SILVER: "#10141b", CLASSIFIED: "#494443", BASE: "#516578"}[style]))
    if pressed:
        p.translate(0.4, 0.6)
    if i in (0, 4):
        if i == 0:
            p.scale(-1, 1)
        for start in (-4, 0):
            p.drawPolygon(polygon(((start, -3.3), (start, 3.3), (start + 3.4, 0))))
        p.drawRect(QRectF(3.6, -3.3, 1.1, 6.6))
    elif i == 1:
        p.drawPolygon(polygon(((-2.6, -3.8), (-2.6, 3.8), (3.9, 0))))
    elif i == 2:
        for bar in (-2.5, 0.65):
            p.drawRect(QRectF(bar, -3.3, 1.85, 6.6))
    elif i == 3:
        p.drawRect(QRectF(-2.9, -2.9, 5.8, 5.8))
    else:
        p.drawPolygon(polygon(((-4, 1), (4, 1), (0, -3))))
        p.drawRect(QRectF(-4, 2, 8, 1.5))
    p.restore()


def header(p, text, x, y, w):
    p.save()
    p.fillRect(
        QRectF(x, y + 1, w, 11.5), gradient(y, 12, "#333f5d", "#475570", "#172649", "#0b1831")
    )
    label(p, QRectF(x + 0.6, y + 0.8, w, 11), text, 10, "#020819")
    label(p, QRectF(x, y, w, 11), text, 10, "#d6e0f0")
    p.restore()


def eq_labels(p, settings, pressed, frequencies):
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.fillRect(QRectF(26, 7, 60, 8), gradient(7, 8, "#c7cbd6", "#e7e9ef"))
    label(p, QRectF(26, 5, 60, 12), "EQUALIZER", 8, "#101724")
    for x, w, title, key, button in (
        (15, 23, "ON", "enabled", "Equalizer"),
        (40, 31, "AUTO", "eq_auto", "Auto EQ"),
        (217, 45, "PRESETS", None, "Presets"),
    ):
        rect = QRectF(x, 18.3, w, 11)
        chrome(p, rect, pressed == button, settings.get(key))
        label(p, rect, title, 8, "white" if settings.get(key) else "#121822")
    for y, name in ((39, "+12 dB"), (67, "0 dB"), (97, "−12 dB")):
        p.fillRect(
            QRectF(44, y - 4, 21, 8), QColor({39: "#f3f4f7", 67: "#caced6", 97: "#d1d5dc"}[y])
        )
        label(p, QRectF(44, y - 4, 21, 8), name, 6, "#353c49")
    p.fillRect(QRectF(12, 103, 245, 7), QColor("#858fa0"))
    for i, hz in enumerate((0, *frequencies)):
        x = 27 if i == 0 else 84 + (i - 1) * 18
        value = "PREAMP" if not hz else (f"{hz / 1000:g}K" if hz >= 1000 else f"{hz:g}")
        label(p, QRectF(x - 15, 102, 30, 9), value, 6, "white")
    p.restore()


def knob(p, x, y, w, h, pressed):
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    chrome(p, QRectF(x, y, w, h), pressed)
    p.restore()
