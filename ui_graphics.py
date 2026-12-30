"""Icons and text at the target resolution for Qt, Classic and Modern controls."""

from functools import lru_cache
from pathlib import Path
from unicodedata import category

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtSvg import QSvgRenderer

ICONS = Path(__file__).resolve().with_name("icons")
WINDOW = {
    "Hide": "x",
    "Minimize": "minus",
    "Compact mode": "compact",
    "Restore": "restore",
    "Menu": "menu",
    "Dock": "arrow-up",
}


@lru_cache(maxsize=256)
def svg_symbol(name, color, weight=2):
    """Share the same paths between Qt actions and directly painted controls."""
    svg = (ICONS / (name + ".svg")).read_bytes().replace(b"currentColor", color.encode())
    if name in ["play", "pause", "square", "skip-forward", "skip-back"]:
        svg = svg.replace(b'fill="none"', f'fill="{color}"'.encode())
    if weight != 2:
        svg = svg.replace(b'stroke-width="2"', f'stroke-width="{weight}"'.encode())
    return QSvgRenderer(svg)


def symbol(p, name, center, size, ink):
    # Render the same SVG as the regular player directly at the effective
    # device resolution, with slightly heavier strokes on the smallest faces.
    box = QRectF(0, 0, size, size)
    box.moveCenter(center)
    weight = 3.2 if size <= 9 else 2.6 if size <= 12 else 2
    svg_symbol(name, ink, weight).render(p, box)


def display_text(metrics, text):
    """Let Qt shape each script and try installed fallback fonts before substituting."""
    if text.isascii():
        return text
    return "".join(
        ch if ch.isascii() or category(ch) in ("Cf", "Mn") or metrics.inFontUcs4(ord(ch)) else "�"
        for ch in text
    )


FAMILY = "Liberation Sans"


def ui_font(size, bold=False):
    """The common hinted face, at the requested pixel size."""
    font = QFont(FAMILY)
    font.setHintingPreference(QFont.HintingPreference.PreferFullHinting)
    font.setPixelSize(max(1, round(size)))
    font.setBold(bold)
    return font


def draw_caption(p, rect, text, ink, *, size=7.5, bold=True, stretch=88, lcd=False, left=False):
    """Fit a label to its physical pixels, retaining fixed-width LCD cells."""
    transform = p.deviceTransform()
    sx, sy = transform.m11(), transform.m22()
    box = transform.mapRect(QRectF(rect)).toRect()
    if not text or box.isEmpty() or not sx or not sy:
        return
    p.save()
    # Account for the drawer's translation as well as skin and desktop scaling.
    p.translate(-transform.dx() / sx, -transform.dy() / sy)
    p.scale(1 / sx, 1 / sy)
    p.setClipRect(box, Qt.ClipOperation.IntersectClip)
    font = ui_font(size * abs(sy), bold)
    if lcd:
        font.setFamily("DejaVu Sans Mono")
    font.setStretch(stretch)
    p.setFont(font)
    if lcd:
        text = display_text(p.fontMetrics(), text)
    area = p.fontMetrics().tightBoundingRect(text)
    # Hinted advances change in whole pixel steps, particularly on fallback
    # fonts. Measure the result again before centering to keep both ends intact.
    while area.height() > box.height() and font.pixelSize() > 1:
        font.setPixelSize(max(1, font.pixelSize() * box.height() // area.height()))
        p.setFont(font)
        area = p.fontMetrics().tightBoundingRect(text)
    while (
        width := area.width() + (max(0, area.x()) if left else 0)
    ) > box.width() and font.stretch() > 1:
        font.setStretch(max(1, font.stretch() * box.width() // width))
        p.setFont(font)
        area = p.fontMetrics().tightBoundingRect(text)
    origin = QRectF(box).center() - QRectF(area).center()
    if left:
        origin.setX(box.x() - min(0, area.x()))
    p.setPen(QColor(ink))
    p.drawText(origin.toPoint(), text)
    p.restore()
