"""Pixel budgets and high-frequency trace drawing for Modern visualizations."""

from itertools import pairwise
from math import sqrt

from PyQt6.QtCore import QLineF, Qt
from PyQt6.QtGui import QPainter


def _fit(w, h, pixels):
    # Bound both area and scanline length for tall and ultrawide windows.
    scale = min(1, 4096 / max(w, h), sqrt(pixels / (w * h)))
    return max(1, round(w * scale)), max(1, round(h * scale))


def render_size(p, width, height):
    """Include skin zoom and fractional display scaling in the output size."""
    transform = p.deviceTransform()
    w = max(1, width * abs(transform.m11()))
    h = max(1, height * abs(transform.m22()))
    return _fit(w, h, 2560 * 1440)


def feedback_size(width, height):
    """Only the soft echo and blur passes use this smaller surface."""
    return _fit(width, height, 960 * 540)


def draw_trace(p, points):
    # Qt strokes a wide polyline as one complex outline. On noisy audio the
    # crossings can stall the entire player. Rasterize the segments separately.
    pen = p.pen()
    if pen.widthF() <= 1:
        p.drawPolyline(points)
        return
    # Overlapping square caps double the brightness at every sample when
    # a preset adds the trace to its background.
    additive = p.compositionMode() == QPainter.CompositionMode.CompositionMode_Plus
    pen.setCapStyle(Qt.PenCapStyle.FlatCap if additive else Qt.PenCapStyle.SquareCap)
    p.setPen(pen)
    p.drawLines([QLineF(a, b) for a, b in pairwise(points)])
