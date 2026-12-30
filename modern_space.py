"""Audio-driven flight through a star field and a synthwave spectrogram."""

from math import cos, sin, tau
from random import Random

from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)


def _stars():
    # Immutable coordinates. Evaluate each trajectory from audio phase alone.
    rng = Random(1977)
    for i in range(510):
        angle = rng.random() * tau
        yield cos(angle), sin(angle), rng.random(), rng.random(), i % 48


_STARS = tuple(_stars())
_COLORS = ("#39beff", "#7767ff", "#ed5fff", "#50ffea", "#ffae6e")
_TINTS = (0, 0, 0, 0, 0, 1, 1, 1, 2, 2, 3, 4)


def _glow(p, x, y, radius, color):
    gradient = QRadialGradient(x, y, radius)
    gradient.setColorAt(0, color)
    color.setAlpha(0)
    gradient.setColorAt(1, color)
    p.fillRect(QRectF(x - radius, y - radius, radius * 2, radius * 2), gradient)


def _space(p, w, h, cx, cy, rect):
    size = min(w, h)
    sky = QRadialGradient(cx, cy, max(w, h) * 0.62)
    for at, color in (
        (0, "#e5ffff"),
        (0.014, "#699bff"),
        (0.055, "#34359b"),
        (0.19, "#160e55"),
        (0.52, "#050928"),
        (1, "#020212"),
    ):
        sky.setColorAt(at, QColor(color))
    p.fillRect(rect, sky)
    _glow(p, cx - w * 0.19, cy + h * 0.14, size * 0.51, QColor(152, 15, 204, 48))
    _glow(p, cx + w * 0.20, cy - h * 0.12, size * 0.46, QColor(0, 114, 198, 50))


def _backdrop(audio, w, h):
    """Overscan just enough for the vanishing point's full range of motion."""
    width, height = round(w * 1.16), round(h * 1.17)
    image = getattr(audio, "warp_background", None)
    if image is None or image.width() != width or image.height() != height:
        image = QImage(width, height, QImage.Format.Format_RGB32)
        with QPainter(image) as p:
            _space(p, w, h, width // 2, height // 2, image.rect())
        audio.warp_background = image
    return image


def _trails(p, lines, color, width, large):
    if not large:
        p.setPen(QPen(color, width))
        p.drawLines(lines)
        return
    # Use a one-pixel alpha ramp on each edge. Qt's full path rasterizer
    # otherwise spends most of a UHD frame antialiasing long diagonals.
    fade = QColor(color)
    fade.setAlpha(0)
    margin = 1 / (width + 1)
    for line in lines:
        slope = (line.p2() - line.p1()) * ((width + 1) * 0.5 / line.length())
        off = QPointF(-slope.y(), slope.x())
        gradient = QLinearGradient(line.p1() - off, line.p1() + off)
        gradient.setColorAt(0, fade)
        gradient.setColorAt(margin, color)
        gradient.setColorAt(1 - margin, color)
        gradient.setColorAt(1, fade)
        p.setPen(QPen(QBrush(gradient), width + 1, cap=Qt.PenCapStyle.FlatCap))
        p.drawLine(line)


def warp(p, w, h, audio):
    """Project approaching stars from a vanishing point that follows the music."""
    p.save()
    p.setClipRect(QRectF(0, 0, w, h), Qt.ClipOperation.IntersectClip)
    phase = audio.phase
    cx = w * (0.50 + 0.075 * sin(phase * 0.58))
    cy = h * (0.49 + 0.069 * sin(phase * 0.89))
    size = min(w, h)
    scale = max(0.8, size / 350)
    large = w * h > 2560 * 1440 and scale >= 2
    # Pan a single native-resolution sky. Bound the cache even on 8K screens.
    if large and w * h <= 10_000_000:
        image = _backdrop(audio, w, h)
        p.drawImage(round(cx) - image.width() // 2, round(cy) - image.height() // 2, image)
    else:
        audio.warp_background = None
        _space(p, w, h, cx, cy, QRectF(0, 0, w, h))

    # Project two depths per star, as if the shutter stayed open during flight.
    # Grouping by colour lets Qt paint hundreds of trails in a few calls.
    trails = [[] for _ in _COLORS]
    glows = [[] for _ in _COLORS]
    dust, tips, flares = [], [], []
    shutter = 0.034 + 0.062 * audio.bass + 0.075 * audio.pulse
    for dx, dy, start, brightness, band in _STARS:
        u = (start + phase * (0.34 + 0.16 * brightness)) % 1
        energy = audio.bands[band]
        # A near clipping plane bounds perspective at the outside of the frame.
        z = 1.22 - u
        r = 0.255 / z - 0.206
        x, y = dx * w, dy * h
        end_x, end_y = cx + r * x, cy + r * y
        if brightness < 0.37 or u < 0.31:
            dust.append(QPointF(end_x, end_y))
            continue
        tail = 0.255 / (z + shutter * (0.45 + brightness + energy)) - 0.206
        tail = max(0.002, tail)
        line = QLineF(cx + tail * x, cy + tail * y, end_x, end_y)
        group = _TINTS[band % len(_TINTS)]
        trails[group].append(line)
        if brightness > 0.69:
            glows[group].append(line)
        if brightness + energy > 0.82:
            tips.append(QLineF(line.pointAt(0.74), line.p2()))
        if brightness > 0.94 and u > 0.56:
            s = (1.3 + energy * 2.4 + 2.5 * audio.treble) * scale
            flares.extend(
                (
                    QLineF(end_x - s, end_y, end_x + s, end_y),
                    QLineF(end_x, end_y - s, end_x, end_y + s),
                )
            )
    p.setPen(QPen(QColor(160, 197, 255, 164), scale))
    p.drawPoints(dust)
    if large:
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    for tint, lines, glow in zip(_COLORS, trails, glows):
        color = QColor(tint)
        color.setAlpha(50 + int(audio.pulse * 28))
        p.setPen(QPen(color, 3.6 * scale, cap=Qt.PenCapStyle.FlatCap))
        p.drawLines(glow)
        color.setAlpha(180 + int(audio.mid * 75))
        _trails(p, lines, color, scale, large)
    _trails(p, tips, QColor(223, 250, 255, 226), 0.86 * scale, large)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(212, 244, 255, 190), 0.68 * scale))
    p.drawLines(flares)

    # An anamorphic glint at the focus expands on sharp transients.
    p.translate(cx, cy)
    p.scale(1, 0.047)
    _glow(p, 0, 0, size * (0.31 + 0.33 * audio.pulse), QColor(160, 229, 255, 201))
    p.restore()


def _sky(p, w, h, audio):
    sky = QLinearGradient(0, 0, 0, 0.58 * h)
    for at, color in ((0, "#080726"), (0.32, "#291059"), (0.77, "#ac247f"), (1, "#ff9457")):
        sky.setColorAt(at, QColor(color))
    p.fillRect(QRectF(0, 0, w, 0.58 * h), sky)
    cx, cy = 0.5 * w, 0.397 * h
    r = min(w * 0.21, h * (0.219 + 0.014 * audio.bass))
    _glow(p, cx, cy, 1.88 * r, QColor(255, 68, 87, 98 + int(70 * audio.pulse)))
    p.setPen(QPen(QColor(255, 220, 247, 124 + int(audio.treble * 125)), max(0.7, h / 340)))
    p.drawPoints([QPointF(x * w, y * 0.42 * h) for _, _, x, y, _ in _STARS[:90]])
    # Horizontal gaps narrow towards the crown of the sun.
    stripes = QPainterPath()
    for top, bottom in (
        (-1, -0.26),
        (-0.23, -0.04),
        (0, 0.16),
        (0.22, 0.37),
        (0.45, 0.57),
        (0.67, 0.77),
        (0.89, 0.96),
    ):
        stripes.addRect(QRectF(cx - r, cy + top * r, r * 2, (bottom - top) * r))
    sun = QLinearGradient(cx, cy - r, cx, cy + r)
    sun.setColorAt(0, QColor("#fff69f"))
    sun.setColorAt(0.43, QColor("#ff934c"))
    sun.setColorAt(1, QColor("#ff0b74"))
    p.save()
    p.setClipPath(stripes, Qt.ClipOperation.IntersectClip)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(sun)
    p.drawEllipse(QPointF(cx, cy), r, r)
    p.restore()


def peaks(p, w, h, audio):
    """A receding wireframe valley. Each ridge samples a past spectrum."""
    p.save()
    p.setClipRect(QRectF(0, 0, w, h), Qt.ClipOperation.IntersectClip)
    _sky(p, w, h, audio)
    scale = max(0.67, min(w, h) / 300)
    neon = QLinearGradient(0, 0, w, 0)
    for at, color in (
        (0, "#ff35e6"),
        (0.35, "#f24cff"),
        (0.5, "#a698ff"),
        (0.68, "#42bfff"),
        (1, "#20fffa"),
    ):
        neon.setColorAt(at, QColor(color))
    # Keep Qt's fast one-pixel raster path. At full screen a second stroke
    # brightens the ridges without the cost of wide gradient joins.
    wire = QPen(QBrush(neon), min(1, 0.85 * scale))
    cross = QPen(QColor(120, 101, 249, 122 + int(audio.mid * 77)), min(1, 0.76 * scale))
    previous = []
    for age in range(18, -1, -1):
        # Perspective is shared by the floor and the projected ridge widths.
        depth = 1 / (1 + age / 7)
        span = w * 1.87 * depth
        floor = h * (0.329 + 0.85 * depth)
        elevation = h * depth**0.56
        spectrum = audio.bands
        if age and audio.history:
            spectrum = audio.history[min(age * 5, len(audio.history) - 1)]
        row = []
        # Skip off-screen columns while retaining one vertex beyond each edge.
        limit = min(24, int(12 / (1.87 * depth)) + 1)
        for i in range(-limit, limit + 1):
            x = i / 24
            slope = min(1.0, max(0, abs(x) * 4.7 - 0.33))
            # Interleaved bands on the two banks leave a narrow valley at zero.
            band = max(0, (abs(i) - 1) * 2 + int(i < 0))
            rock = sin(17 * x + age * 0.25 + 0.55 * audio.phase)
            detail = cos(36 * x - age * 0.31 + 0.72 * audio.phase)
            height = 0.195 + 0.063 * rock + 0.042 * detail + 0.31 * spectrum[band]
            row.append(QPointF(w * 0.5 + x * span, floor - elevation * slope * height))
        if previous:
            offset = (len(previous) - len(row)) // 2
            p.setPen(cross)
            p.drawLines([QLineF(previous[i + offset], point) for i, point in enumerate(row)])
        # Paint back to front so a nearer face conceals the wires behind it.
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(10 + age * 2, 5, 37 + age * 3))
        # The antialiased wire covers the top edge of each solid face.
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        # The next ridge covers every pixel below its own valley floor.
        bottom = min(h + 1, h * (0.329 + 0.85 / (1 + (age - 1) / 7)) + 2)
        p.drawPolygon(QPolygonF([*row, QPointF(row[-1].x(), bottom), QPointF(row[0].x(), bottom)]))
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(wire)
        ridge = QPolygonF(row)
        p.drawPolyline(ridge)
        # On large screens, draw the brighter second stroke in the foreground
        # and let the more distant wires recede to one physical pixel.
        if scale > 1.5 and (w * h <= 2560 * 1440 or age < 7):
            p.drawPolyline(ridge.translated(0, -1))
        previous = row
    p.restore()
