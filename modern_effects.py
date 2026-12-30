"""Original Modern Silver visualizers. Motion comes from the current audio frame."""

from functools import cache, lru_cache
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

from modern_render import draw_trace
from modern_space import peaks, warp
from skin_render import gradient, polygon


def _ramp(brush, *colors):
    for i, tone in enumerate(colors):
        brush.setColorAt(i / (len(colors) - 1), QColor(tone))
    return brush


@cache
def _palette(*colors):
    """Sample a gradient once for solid, antialiased strokes and indexed images."""
    ramp = QImage(256, 1, QImage.Format.Format_RGB32)
    with QPainter(ramp) as p:
        p.fillRect(ramp.rect(), _ramp(QLinearGradient(0, 0, 256, 0), *colors))
    return [ramp.pixel(x, 0) for x in range(256)]


def ring(p, w, h, audio):
    """A circular analyzer with a pair of opposed bass lobes and a midrange corona."""
    size = min(w, h)
    p.translate(w / 2, h / 2)
    radius = size * (0.193 + 0.044 * audio.bass + 0.028 * audio.pulse)
    center = QPointF()
    glow = QRadialGradient(center, size * 0.68)
    halo = radius / (size * 0.68)
    glow.setColorAt(0, QColor("#04041c"))
    glow.setColorAt(halo - 0.07, QColor("#110c38"))
    glow.setColorAt(halo, QColor("#7445ba"))
    glow.setColorAt(halo + 0.07, QColor("#341e69"))
    glow.setColorAt(0.7, QColor("#120d30"))
    glow.setColorAt(1, QColor("#040419"))
    p.fillRect(QRectF(-w / 2, -h / 2, w, h), glow)
    # Mirror the spectrum around the horizontal axis with high frequencies at the poles.
    tilt = 20 * sin(audio.phase)
    colors = ("#32fff0", "#468aff", "#ea44ff", "#ff6780", "#32fff0")
    paint = _ramp(QConicalGradient(center, tilt), *colors)
    shades = _palette(*colors)
    tips = []
    width = max(1.0, size * 0.005)
    for i in range(192):
        angle = tau * i / 192
        x, y = cos(angle), sin(angle)
        level = audio.bands[min(47, abs((i + 48) % 96 - 48))]
        inner = radius + size * (0.018 + 0.008 * sin(6 * angle + audio.phase * 4))
        end = inner + size * (0.008 + 0.17 * level**1.6)
        # Each ray is at a single angle. Avoid evaluating atan2 for every pixel.
        shade = shades[round(256 * (-i / 192 - tilt / 360)) % 256]
        p.setPen(QPen(QColor(shade), width, cap=Qt.PenCapStyle.RoundCap))
        p.drawLine(QLineF(x * inner, y * inner, x * end, y * end))
        distance = end + size * (0.011 + 0.015 * audio.treble)
        tips.append(QPointF(x * distance, y * distance))
    p.setPen(
        QPen(
            QColor(192, 230, 255, 95 + int(150 * audio.treble)),
            max(1, size * 0.004),
            cap=Qt.PenCapStyle.RoundCap,
        )
    )
    p.drawPoints(tips)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(paint, size * 0.013))
    p.drawEllipse(center, radius, radius)
    p.setPen(QPen(QColor("#eafaff"), max(0.8, size * 0.004)))
    p.drawEllipse(center, radius, radius)
    # Keep the five-lobed oscillator smooth when the ring spans a large display.
    count = min(480, max(120, size // 3))
    for k in range(4):
        path = []
        for i in range(count):
            a = tau * i / count
            wave = sin(a * 5 + audio.phase * 5 + k * 0.65)
            r = radius * (0.79 + (0.04 + 0.10 * audio.mid) * wave)
            path.append(QPointF(r * cos(a), r * sin(a)))
        p.setOpacity(0.87 - k * 0.14)
        p.setPen(QPen(paint, max(0.85, size * 0.0025) if k == 0 else 1))
        p.drawPolygon(QPolygonF(path))


@lru_cache(maxsize=2)
def _led(width, height):
    """Fractional band widths produce at most two pixel widths per screen."""
    strip = QImage(width, height, QImage.Format.Format_RGB32)
    with QPainter(strip) as p:
        fill = gradient(0, height, "#fffce3", "#ffd437", "#ff5821", "#eb1848", "#9d0f68")
        p.fillRect(strip.rect(), fill)
        if width >= 10:
            sheen = _ramp(
                QLinearGradient(0, 0, width, 0), "#38140312", "#2afff3a5", "#0aff964f", "#42140312"
            )
            p.fillRect(strip.rect(), sheen)
    return strip


def afterglow(p, w, h, audio):
    """Segmented LED columns, independent falling peak caps and a floor reflection."""
    base = round(h * 0.79)
    p.fillRect(0, 0, w, h, gradient(0, h, "#100619", "#210719", "#390e23", "#080614"))
    mirror = gradient(base, h - base, "#911040", "#440b26", "#17071a")
    dx = w / len(audio.bands)
    step = max(3, base // 40)
    gap = max(1, round(dx * 0.15))
    seam = max(1, step // 4)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    caps = []
    for i, value in enumerate(audio.bands):
        x = round(i * dx) + gap // 2
        width = max(1, round((i + 1) * dx) - x - (gap + 1) // 2)
        level = max(step, round(value * (base - step) / step) * step)
        p.drawImage(x, base - level, _led(width, base), 0, base - level, width, level)
        p.fillRect(x, base + 2, width, int(level * 0.255), mirror)
        peak = int(audio.peaks[i] * (base - step))
        if peak > step:
            caps.append((x, base - max(peak, level) - 2, width))
    for y in range(base, -1, -step):
        p.fillRect(0, y, w, seam, QColor(15, 3, 10, 200))
        if step >= 8:
            p.fillRect(0, y + seam, w, 1, QColor(255, 223, 185, 26))
    for y in range(base + 3, h, max(2, step // 2)):
        p.fillRect(0, y, w, 1, QColor(16, 5, 23, 140))
    # A moving cap must remain continuous while passing across a segment gap.
    for x, y, width in caps:
        p.fillRect(x, y, width, max(1, step // 2), QColor("#fff4aa"))
        if step >= 8:
            p.fillRect(x, y, width, 2, QColor("#fffff4"))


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
        colors = _palette(start, end)
        strength = 0.06 + level * 0.255 + audio.pulse * 0.053
        phase = speed * t * 2.4 + j * 2.1
        # Reserve a longitudinal gradient for the highlight, tint the fine
        # threads across the ribbon. Qt can stroke them at native resolution.
        count = min(21, max(12, h // 18))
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
            p.setOpacity((0.18 + 0.8 * level) * (1 - 0.5 * abs(u)))
            p.setPen(QPen(QColor(colors[round(255 * line / (count - 1))]), 1))
            p.drawPath(path)
            if line == count // 2:
                p.setOpacity(0.44 + 0.5 * level)
                p.setPen(QPen(ribbon, max(1, h * 0.0025)))
                p.drawPath(path)


def waterfall(p, w, h, audio):
    """Frequency runs from low to high, newest samples enter along the bottom."""
    image = QImage(48, audio.history.maxlen, QImage.Format.Format_Grayscale8)
    image.fill(0)
    for row, bands in enumerate(audio.history):
        line = image.scanLine(image.height() - 1 - row)
        line.setsize(48)
        line[:] = bytes(round(v * 255) for v in bands)
    # Interpolate levels before applying the heat map. Mixing the final colors
    # directly would wash out fine transitions between cool and hot regions.
    if w >= 384 and h >= 288:
        image = image.scaled(
            min(576, w),
            min(384, h),
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    image.reinterpretAsFormat(QImage.Format.Format_Indexed8)
    image.setColorTable(
        _palette(
            "#04071c",
            "#100f3c",
            "#292689",
            "#2049a2",
            "#155fb3",
            "#16d1c6",
            "#92f2a0",
            "#ffdc41",
            "#ff5917",
            "#ff833f",
            "#fff5c3",
        )
    )
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.drawImage(QRectF(0, 0, w, h), image.convertToFormat(QImage.Format.Format_RGB32))
    # A bright live trace makes the first notes visible while the history fills.
    points = polygon(
        ((i + 0.5) * w / 48, h * (0.99 - 0.26 * value)) for i, value in enumerate(audio.bands)
    )
    if h >= 360:
        p.fillRect(
            QRectF(0, 0.65 * h, w, 0.35 * h), gradient(0.65 * h, 0.35 * h, "#00081934", "#bf030b21")
        )
    p.setPen(QPen(QColor(12, 31, 72, 152), max(3, h * 0.008)))
    draw_trace(p, points)
    p.setPen(QPen(QColor("#cffcfa"), max(1.0, h * 0.003)))
    draw_trace(p, points)
    if h >= 360:
        p.setPen(QPen(QColor("#ffffff"), h * 0.006, cap=Qt.PenCapStyle.RoundCap))
        p.drawPoints(points)


EFFECTS = {
    "Pulse Ring": ring,
    "Afterglow": afterglow,
    "Silk": silk,
    "Waterfall": waterfall,
    "Warp Drive": warp,
    "Neon Peaks": peaks,
}
