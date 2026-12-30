"""Original Modern Silver visualizers. Motion comes from the current audio frame."""

from functools import cache
from math import cos, sin, tau

from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor,
    QConicalGradient,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)

from modern_space import peaks, warp
from skin_render import gradient, polygon


def _ramp(brush, *colors):
    for i, tone in enumerate(colors):
        brush.setColorAt(i / (len(colors) - 1), QColor(tone))
    return brush


def ring(p, w, h, audio):
    """A circular analyzer with a pair of opposed bass lobes and a midrange corona."""
    size = min(w, h)
    p.translate(w / 2, h / 2)
    radius = size * (0.193 + 0.044 * audio.bass + 0.028 * audio.pulse)
    center = QPointF()
    glow = QRadialGradient(center, size * 0.68)
    glow.setColorAt(0, QColor("#04041c"))
    glow.setColorAt(radius * 0.82 / size / 0.68, QColor("#110c38"))
    glow.setColorAt(radius / size / 0.68, QColor("#503593"))
    glow.setColorAt(0.7, QColor("#120d30"))
    glow.setColorAt(1, QColor("#040419"))
    p.fillRect(QRectF(-w / 2, -h / 2, w, h), glow)
    # Mirror the spectrum around the horizontal axis with high frequencies at the poles.
    paint = _ramp(
        QConicalGradient(center, 20 * sin(audio.phase)),
        "#32fff0",
        "#468aff",
        "#ea44ff",
        "#ff6780",
        "#32fff0",
    )
    lines, tips = [], []
    for i in range(192):
        angle = tau * i / 192
        x, y = cos(angle), sin(angle)
        level = audio.bands[min(47, abs((i + 48) % 96 - 48))]
        inner = radius + size * (0.018 + 0.008 * sin(6 * angle + audio.phase * 4))
        end = inner + size * (0.008 + 0.17 * level**1.6)
        lines.append(QLineF(x * inner, y * inner, x * end, y * end))
        distance = end + size * (0.011 + 0.015 * audio.treble)
        tips.append(QPointF(x * distance, y * distance))
    p.setPen(QPen(paint, max(1.0, size * 0.005), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLines(lines)
    p.setPen(QPen(QColor(192, 230, 255, 95 + int(150 * audio.treble)), max(1, size * 0.004)))
    p.drawPoints(tips)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(paint, size * 0.013))
    p.drawEllipse(center, radius, radius)
    p.setPen(QPen(QColor("#eafaff"), max(0.8, size * 0.004)))
    p.drawEllipse(center, radius, radius)
    for k in range(4):
        path = []
        for i in range(120):
            a = tau * i / 120
            wave = sin(a * 5 + audio.phase * 5 + k * 0.65)
            r = radius * (0.79 + (0.04 + 0.10 * audio.mid) * wave)
            path.append(QPointF(r * cos(a), r * sin(a)))
        p.setOpacity(0.7 - k * 0.15)
        p.setPen(QPen(paint, max(0.85, size * 0.003)))
        p.drawPolygon(QPolygonF(path))


def afterglow(p, w, h, audio):
    """Segmented LED columns, independent falling peak caps and a floor reflection."""
    base = round(h * 0.79)
    p.fillRect(0, 0, w, h, gradient(0, h, "#110616", "#270716", "#351020", "#080614"))
    fill = gradient(0, base, "#fffce3", "#ffd437", "#ff5821", "#eb1848", "#9d0f68")
    mirror = gradient(base, h - base, "#911040", "#440b26", "#17071a")
    dx = w / len(audio.bands)
    step = max(3, base // 40)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    for i, value in enumerate(audio.bands):
        x = round(i * dx)
        width = max(1, round((i + 1) * dx) - x - max(1, int(dx * 0.15)))
        level = max(step, round(value * (base - step) / step) * step)
        p.fillRect(x, base - level, width, level, fill)
        p.fillRect(x, base + 2, width, int(level * 0.255), mirror)
        peak = int(audio.peaks[i] * (base - step))
        if peak > step:
            p.fillRect(x, base - peak - 2, width, max(1, step // 2), QColor("#fff4aa"))
    for y in range(base, -1, -step):
        p.fillRect(0, y, w, max(1, step // 4), QColor(15, 3, 10, 190))
    for y in range(base + 3, h, max(2, step // 2)):
        p.fillRect(0, y, w, 1, QColor(16, 5, 23, 140))


def silk(p, w, h, audio):
    """Threaded ribbons. Each frequency region controls a separate strand."""
    p.fillRect(0, 0, w, h, gradient(0, h, "#050922", "#14103b", "#080724"))
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
    layers = (
        (audio.bass, "#f62186", "#ff693c", 1.0),
        (audio.mid, "#395dff", "#d126fc", -1.32),
        (audio.treble, "#00ebca", "#23afff", 1.72),
    )
    t = audio.phase
    for j, (level, start, end, speed) in enumerate(layers):
        ribbon = _ramp(QLinearGradient(0, 0, w, 0), start, end, start)
        strength = 0.06 + level * 0.255 + audio.pulse * 0.053
        phase = speed * t * 2.4 + j * 2.1
        # Qt can rasterize a one-pixel stroke directly. Keep each thread
        # fine and increase the thread count on larger screens.
        count = min(32, max(12, h // 18))
        for line in range(count):
            u = line * 2 / (count - 1) - 1
            path = QPainterPath()
            prev = 0.0
            for i in range(15):
                x = i / 14
                sway = sin(x * 7.2 + phase + u * 0.65)
                ripple = sin(x * (11.4 + j * 2) - phase * 1.2 + u)
                y = 0.5 + strength * (sway + ripple * 0.36) + u * (0.036 + level * 0.065)
                if i == 0:
                    path.moveTo(0, h * y)
                else:
                    path.quadTo(w * (x - 1 / 14), h * prev, w * (x - 1 / 28), h * (y + prev) / 2)
                prev = y
            path.lineTo(w, h * y)
            p.setOpacity((0.14 + 0.55 * level) * (1 - 0.55 * abs(u)))
            p.setPen(QPen(ribbon, 1))
            p.drawPath(path)
            if line == count // 2:
                p.setOpacity(0.44 + 0.5 * level)
                p.setPen(QPen(ribbon, max(1, h * 0.003)))
                p.drawPath(path)


@cache
def _heatmap():
    ramp = QImage(256, 1, QImage.Format.Format_RGB32)
    with QPainter(ramp) as p:
        p.fillRect(
            ramp.rect(),
            _ramp(
                QLinearGradient(0, 0, 256, 0),
                "#050718",
                "#141048",
                "#173e96",
                "#057bad",
                "#27ddba",
                "#f7e75b",
                "#ff6728",
                "#fff3c9",
            ),
        )
    return [ramp.pixel(x, 0) for x in range(256)]


def waterfall(p, w, h, audio):
    """Frequency runs from low to high, newest samples enter along the bottom."""
    image = QImage(48, audio.history.maxlen, QImage.Format.Format_Indexed8)
    image.setColorTable(_heatmap())
    image.fill(0)
    for row, bands in enumerate(audio.history):
        line = image.scanLine(image.height() - 1 - row)
        line.setsize(48)
        line[:] = bytes(round(v * 255) for v in bands)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.drawImage(QRectF(0, 0, w, h), image.convertToFormat(QImage.Format.Format_RGB32))
    # A bright live trace makes the first notes visible while the history fills.
    points = polygon(
        ((i + 0.5) * w / 48, h * (0.99 - 0.26 * value)) for i, value in enumerate(audio.bands)
    )
    p.setPen(QPen(QColor(12, 31, 72, 152), max(3, h * 0.018)))
    p.drawPolyline(points)
    p.setPen(QPen(QColor("#cffcfa"), max(1.0, h * 0.006)))
    p.drawPolyline(points)


EFFECTS = {
    "Pulse Ring": ring,
    "Afterglow": afterglow,
    "Silk": silk,
    "Waterfall": waterfall,
    "Warp Drive": warp,
    "Neon Peaks": peaks,
}
