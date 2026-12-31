"""Scalable Modern Silver buttons. Each face and symbol share one inset box."""

from functools import lru_cache

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFontMetricsF, QPainter, QPen, QRadialGradient
from PyQt6.QtSvg import QSvgRenderer

from media import ROOT
from modern_art import PALETTES, color, contrast, luminance
from skin_render import gradient
from themes import blend
from ui_graphics import WINDOW, draw_caption, symbol, ui_font


@lru_cache(maxsize=256)
def _hover(accent):
    # A lit face in the same hue as the slider. Keep small labels legible
    # even with a black, white or highly saturated custom accent.
    fill = accent
    ink = "#090e18"
    for step in (0.18, 0.32, 0.46, 0.60, 0.74):
        fill = blend(accent, "#ffffff", step)
        if (luminance(fill) + 0.05) >= 7 * (luminance(ink) + 0.05):
            break
    return fill, ink


def hover_colors(p):
    """Accent and text for a prepared Modern Silver painter."""
    return _hover(_slider_accent(p))


def theme_hover(colors):
    """Use the same accent in Qt widgets that do not have a skin painter."""
    groups = PALETTES.get(tuple(colors), {}) if colors else {}
    accent = colors[3] if colors and not groups else color(groups, "ProgressBar", "#5681d4")
    return _hover(accent)


def _lit_face(accent):
    fill, ink = _hover(accent)
    return blend(fill, "#ffffff", 0.65), fill, blend(fill, ink, 0.22)


def _colors(p, role, pressed, hovered):
    if hovered and not pressed:
        return _lit_face(_slider_accent(p))
    groups = getattr(p, "modern_groups", {})
    tones = ("#9098a9", "#c5cad6", "#f7f9ff") if pressed else ("#ffffff", "#e7eaf0", "#acb2c0")
    return tuple(color(groups, role, c) for c in tones)


def _face(p, box, role, pressed, hovered, *, radius=None):
    """Keep shadows, bevels and the face inside the control's own bounds."""
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    hi, mid, lo = _colors(p, role, pressed, hovered)
    edge = blend(mid, "#000312", 0.83)
    r = box.height() / 2 if radius is None else radius
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 10, 98))
    p.drawRoundedRect(box.adjusted(0, 0.6, 0, 0), r, r)
    face = box.adjusted(0.65, 0.65, -0.65, -1.05)
    p.setPen(QPen(QColor(edge), 0.85))
    p.setBrush(gradient(face.y(), face.height(), hi, mid, lo))
    p.drawRoundedRect(face, r, r)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(255, 255, 255, 60 if pressed else 136), 0.6))
    p.drawRoundedRect(face.adjusted(0.8, 0.8, -0.8, -0.8), r, r)
    return mid


@lru_cache(maxsize=1)
def _logo():
    return QSvgRenderer(str(ROOT / "linxamp.svg"))


def bolt(p, x, y, pressed, hovered):
    # Keep the application mark clear of the diagonal resize grip.
    box = QRectF(x, y, 18, 18)
    if hovered and not pressed:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(hover_colors(p)[0]))
        p.drawRoundedRect(box, 4, 4)
    inset = 1 if pressed else -0.5 if hovered else 0
    _logo().render(p, box.adjusted(inset, inset, -inset, -inset))


def window_button(p, name, x, y, pressed=False, hovered=False, dim=False):
    p.save()
    box = QRectF(x, y, 11, 10)
    if dim and not hovered and not pressed:
        p.setOpacity(p.opacity() * 0.65)
    mid = _face(p, box, "TitlebarElements", pressed, hovered, radius=1.5)
    ink = contrast(mid, "#101320")
    symbol(p, WINDOW[name], box.translated(0, 0.35 if pressed else -0.3).center(), 8, ink)
    p.restore()


def pill(
    p,
    rect,
    caption="",
    *,
    glyph="",
    pressed=False,
    hovered=False,
    active=False,
    size=9,
    role="Buttons",
):
    p.save()
    box = QRectF(rect)
    mid = _face(p, box, role, pressed, hovered)
    groups = getattr(p, "modern_groups", {})
    ink = contrast(mid, color(groups, "ButtonsActive", "#193f84") if active else "#090e18")
    inner = box.adjusted(2, 1, -2, -1).translated(0, 0.4 if pressed else -0.4)
    if glyph:
        side = min(inner.width(), inner.height() - 3)
        if glyph.startswith("chevron-"):
            side = min(inner.width(), box.height())
        center = inner.center()
        if caption:
            # Centre the icon and text as a group. Keep both away from the
            # curved ends, even in a wide drawer or a short playlist button.
            z = p.deviceTransform().m11()
            advance = QFontMetricsF(ui_font(size * z, True)).horizontalAdvance(caption) / z
            gap = 1.5
            pad = max(1.5, (inner.width() - side - gap - advance) / 2)
            center.setX(inner.left() + side / 2 + pad)
            inner.adjust(pad + side + gap, 0, -pad, 0)
        symbol(p, glyph, center, side, ink)
    if caption:
        draw_caption(p, inner, caption, ink, size=size, stretch=96)
    p.restore()


def _slider_accent(p):
    # Use the blue from the original player/progressbar.png for the same
    # gamma transformation as the rest of the skin.
    return getattr(p, "modern_accent", None) or color(
        getattr(p, "modern_groups", {}), "ProgressBar", "#5681d4"
    )


@lru_cache(maxsize=256)
def _slider_colors(accent, pressed, hovered):
    # Keep the direction of the bevel visible even on near-black or white themes.
    raw = accent
    if luminance(accent) < 0.16:
        accent = blend(accent, "#ffffff", 0.32)
    dark = "#080d19"
    rail = (blend(accent, "#ffffff", 0.42), blend(accent, dark, 0.12))
    if pressed:
        tones = (blend(accent, dark, 0.46), blend(accent, dark, 0.12), rail[0])
    elif hovered:
        tones = _lit_face(raw)
    else:
        tones = (blend(accent, "#ffffff", 0.68), accent, blend(accent, dark, 0.36))
    edge = blend(accent, dark, 0.84)
    return rail, tones, edge, contrast(tones[1], edge)


def slider_handle(p, rect, *, pressed, hovered, rail_start=None):
    """Draw the playhead and volume grip at the actual display resolution."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    center = QRectF(rect).center()
    x, y = center.x(), center.y()
    rail, tones, edge, ink = _slider_colors(_slider_accent(p), pressed, hovered)
    if rail_start is not None:
        p.setBrush(gradient(y - 1, 2, *rail))
        p.drawRoundedRect(QRectF(rail_start, y - 1, x - rail_start, 2), 1, 1)
    body = QRectF(rect).adjusted(2, 1.65, -2, -1.65)
    radius = body.height() / 2
    p.setBrush(QColor(0, 0, 12, 118))
    p.drawRoundedRect(body.translated(0, 0.9), radius, radius)
    p.setBrush(gradient(body.top(), body.height(), *tones))
    p.setPen(QPen(QColor(edge), 1.05))
    p.drawRoundedRect(body, radius, radius)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(ink))
    for dx in (-3, 0, 3) if body.width() >= 16 else (-1.5, 1.5):
        half = body.height() * 0.23
        p.drawRoundedRect(QRectF(x + dx - 0.6, y - half, 1.2, 2 * half), 0.5, 0.5)
    p.restore()


def eq_lamp(p, x, y, on):
    """A small recessed lamp next to the button, in the skin's display color."""
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    center = QPointF(x, y)
    hue = color(p.modern_groups, "DisplayElements", "#4082ff")
    if on:
        halo = QRadialGradient(center, 6)
        glow = QColor(hue)
        glow.setAlpha(138)
        halo.setColorAt(0.35, glow)
        glow.setAlpha(0)
        halo.setColorAt(1, glow)
        p.setBrush(halo)
        p.drawEllipse(center, 6, 6)
    p.setBrush(gradient(y - 4, 8, "#0b1020", "#6a7388"))
    p.drawEllipse(center, 3.9, 3.9)
    light = contrast("#0b1020", hue) if on else "#333949"
    p.setBrush(
        gradient(
            y - 3,
            6,
            blend(light, "#ffffff", 0.6 if on else 0.18),
            light,
            blend(light, "#090d18", 0.56),
        )
    )
    p.drawEllipse(center, 2.85, 2.85)
    if on:
        p.setBrush(QColor(255, 255, 255, 205))
        p.drawEllipse(center - QPointF(0.55, 0.75), 1.15, 0.9)
    p.restore()


def balance_handle(p, x, *, pressed, hovered):
    p.save()
    mid = _face(p, QRectF(x - 8.5, 10.5, 17, 10.5), "Buttons", pressed, hovered)
    p.fillRect(QRectF(x - 0.65, 12, 1.3, 6.5), QColor(blend(mid, "#1a1f2c", 0.6)))
    p.restore()


def eq_fader(p, x, y, *, pressed, hovered, enabled):
    """The original slim silver grip with a vertical highlight at native resolution."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    hi, mid, lo = _colors(p, "Buttons", pressed, hovered)
    if not enabled:
        hi, mid, lo = (blend(c, "#666c7a", 0.36) for c in (hi, mid, lo))
    box = QRectF(x - 3.9, y - 8.6, 7.8, 17.2)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 8, 115))
    p.drawRoundedRect(box.adjusted(-0.4, 0, 0.8, 1.3), 4, 4)
    p.setPen(QPen(QColor("#161a25"), 0.95))
    p.setBrush(gradient(box.top(), box.height(), hi, mid, mid, lo))
    p.drawRoundedRect(box, 3.9, 3.9)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 95 if pressed else 150))
    p.drawRoundedRect(QRectF(x - 2.2, y - 6, 1.4, 11.5), 0.7, 0.7)
    if pressed or hovered:
        ink = contrast(mid, "#090d18")
        p.setBrush(QColor(blend(_slider_accent(p), ink, 0.58 if pressed else 0.33)))
        p.drawRoundedRect(QRectF(x - 2.7, y - 0.65, 5.4, 1.3), 0.65, 0.65)
    p.restore()


def transport(p, rect, glyph, *, pressed=False, hovered=False, active=False):
    """The bezel and the lit symbol stay concentric through every button state."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    groups = getattr(p, "modern_groups", {})
    box = QRectF(rect)
    scale = min(box.height(), box.width()) / 28
    p.translate(box.center())
    p.scale(scale, scale)
    # A recessed ring follows the housing, not the lighter button palette.
    rim = color(groups, "Backgrounds", "#a9afbc")
    shadow = blend(rim, "#000212", 0.76)
    edge = blend(rim, "#ffffff", 0.33)
    if hovered and not pressed:
        edge = hover_colors(p)[0]
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(gradient(-13.5, 27, shadow, rim, edge))
    p.drawEllipse(QRectF(-13.5, -13.5, 27, 27))
    p.setBrush(QColor(shadow))
    p.drawEllipse(QRectF(-12.4, -12.4, 24.8, 24.8))
    hi, mid, lo = _colors(p, "Buttons", pressed, hovered)
    face = QRectF(-11.5, -11.5, 23, 23)
    p.setBrush(gradient(-11, 22, hi, mid, lo))
    p.drawEllipse(face)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(255, 255, 255, 75 if pressed else 180), 0.9))
    p.drawEllipse(face.adjusted(1.05, 1.05, -1.05, -1.05))
    ink = contrast(mid, "#090e18")
    center = face.translated(0, 0.6 if pressed else 0).center()
    side = {"play": 13.8, "pause": 12, "square": 10.8}.get(glyph, 13)
    if active:
        # Keep a contrasting silhouette when a theme uses a bright status color.
        status = color(groups, "ButtonStatus", "#346bc4")
        if contrast(mid, status) != status:
            symbol(p, glyph, center, side + 1.8, ink)
        ink = status
    symbol(p, glyph, center, side, ink)
    p.restore()


def dialog_feedback(colors):
    """Match menu, form and button feedback to the active player accent."""
    fill, ink = theme_hover(colors)
    return f"""
    QMenu::item:selected:enabled, QComboBox QAbstractItemView::item:selected,
    QDialog QPushButton:hover:enabled, QDialog QPushButton#formAction:hover:enabled,
    QDialog QPushButton#primary:hover:enabled, QDialog QPushButton#audioOutput:hover:enabled,
    QDialogButtonBox QPushButton:hover:enabled, QDialog QListView::item:hover:!selected {{
        background:{fill}; color:{ink}; border-color:{fill};
    }}
    QDialog QPushButton:focus, QDialog QLineEdit:focus, QDialog QSpinBox:focus,
    QDialog QDoubleSpinBox:focus, QDialog QComboBox:focus, QDialog QKeySequenceEdit:focus,
    QDialog QCheckBox::indicator:hover:enabled, QDialog QComboBox:hover:enabled {{
        border-color:{fill};
    }}
    QDialog QSlider::handle:hover:enabled {{ background:{fill}; }}
    """
