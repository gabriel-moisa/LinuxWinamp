"""Modern Silver playlist. Positions and sprite slices follow pledit-normal.xml."""

from PyQt6.QtCore import QRect, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter

from modern_art import blit, color, contrast, pix
from modern_controls import hover_colors, pill
from themes import blend
from ui_graphics import display_text, draw_caption, ui_font

ROW_HEIGHT = 14
THUMB = 17
FRAME = "window/plwindow.png"
BUTTONS = "player/buttons_pl.png"
CLOCK = "player/pe_time.png"


def rows_rect(panel):
    return QRect(6, 40, panel.logical_width - 25, panel.logical_height - 65)


def highlight_row(panel, area, y, selected, current):
    colors = panel.desk.playlist_colors
    accent, _ = hover_colors(panel.p)
    # Large rows use a subtler wash. Keep the playing track's distinctive
    # foreground and multi-selection background, with a mark at the left.
    if not selected and not current:
        tint = blend(colors["normalbg"], accent, 0.16)
        if contrast(tint, colors["normal"]) == colors["normal"]:
            panel.p.fillRect(area.x(), y, area.width(), ROW_HEIGHT, QColor(tint))
    panel.p.fillRect(area.x(), y, 2, ROW_HEIGHT, QColor(accent))


def line(panel, x, y, width, value, current=False, duration="", selected=False):
    """Align the title and duration on one physical baseline at fractional zoom."""
    p = panel.p
    transform = p.deviceTransform()
    sx, sy = transform.m11(), transform.m22()
    rect = transform.mapRect(QRectF(x, y, width, ROW_HEIGHT))
    p.save()
    p.translate(-transform.dx() / sx, -transform.dy() / sy)
    p.scale(1 / sx, 1 / sy)
    p.setFont(ui_font(11 * sy))
    colors = panel.desk.playlist_colors
    key = "current" if current else "normal"
    p.setPen(colors.get("selected" + key, colors[key]) if selected else colors[key])
    metrics = p.fontMetrics()
    # Qt vertically centers fallback scripts independently of the duration.
    # Anchor both to the same baseline, rounding each shared row edge once.
    left, right = round(rect.left()), round(rect.right())
    top, bottom = round(rect.top()), round(rect.bottom())
    baseline = round((top + bottom + metrics.ascent() - metrics.descent()) / 2)
    p.setClipRect(left, top, right - left, bottom - top, Qt.ClipOperation.IntersectClip)
    if duration:
        advance = metrics.horizontalAdvance(duration)
        p.drawText(right - advance, baseline, duration)
        right -= max(round(36 * sx), advance + round(2 * sx)) + round(4 * sx)
        p.setClipRect(left, top, right - left, bottom - top, Qt.ClipOperation.IntersectClip)
    title = metrics.elidedText(value, Qt.TextElideMode.ElideRight, right - left)
    p.drawText(left, baseline, display_text(metrics, title))
    p.restore()


def rail(panel):
    area = rows_rect(panel)
    return QRect(area.right() + 1, area.top(), 13, area.height())


def thumb_y(panel):
    track = rail(panel)
    maximum = max(1, len(panel.w.queue) - panel.rows)
    return track.y() + (track.height() - THUMB) * panel.top / maximum


def grab_offset(panel, pos):
    # Keep the exact position on long lists where a pixel can span hundreds of songs.
    y = thumb_y(panel)
    return pos.y() - y if round(y) <= pos.y() < round(y) + THUMB else THUMB / 2


def scroll_fraction(panel, pos):
    track = rail(panel)
    return (pos.y() - track.y() - panel.scroll_grab) / (track.height() - THUMB)


def scrollbar(panel):
    p = panel.p
    rect = rail(panel)
    down = panel.control("Queue", *rect.getRect(), drag=panel.scroll_to_pointer)
    sheet = "window/scrollbars.png"
    blit(p, sheet, rect.x(), rect.y(), 0, 0, 13, 17, dh=rect.height())
    # The Playlist Editor has a narrower thumb than the Media Library.
    x, y = rect.x() + 5, round(thumb_y(panel))
    p.fillRect(x, rect.y(), 8, rect.height(), QColor("#000000"))
    blit(p, sheet, x, y, 40 if down else 20, 0, 13, 31, dw=8, dh=THUMB)
    if not down and panel.hover == "Queue":
        fill, ink = hover_colors(p)
        p.fillRect(x, y + 1, 8, THUMB - 2, QColor(fill))
        for offset in (5, 8, 11):
            p.fillRect(x + 2, y + offset, 4, 1, QColor(ink))
    else:
        blit(p, "window/scrollgrips.png", x + 1, y + 4, 0, 0, 6, 8)


def clock_rect(panel):
    # pltime.m adds a second 40px section on wide playlists. Keep repaint
    # and click bounds inside the metal bezel, clear of the adjacent buttons.
    width = 110 if panel.logical_width > 394 else 70
    return QRect(panel.logical_width - 112 - width, panel.logical_height - 22, width, 20).adjusted(
        2, 3, -2, -3
    )


# The second row of the PE bitmap font has 4x8 cells with no spacing.
GLYPHS = {str(n): n for n in range(10)} | {":": 12, "−": 15, "–": 15, "-": 15, "/": 21}


def draw_clock(panel):
    p = panel.p
    # A tick can skip modern.draw(). Use the same sampling for both paths,
    # including a fractional desktop scale at 100% playlist zoom.
    scale = panel.scale * p.device().devicePixelRatioF()
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, scale != int(scale))
    area = clock_rect(panel).adjusted(-2, -3, 2, 3)
    x, y = area.right() - 69, area.y()
    blit(p, CLOCK, x, y, 0, 0, 70, 20)
    blit(p, CLOCK, x + 5, y + 4, 5, 34, 60, 11)
    if area.width() > 70:
        blit(p, CLOCK, x - 40, y, 0, 0, 55, 20)
        blit(p, CLOCK, x - 35, y + 4, 5, 34, 50, 11)
    text = panel.w.elapsed.text() + "/" + panel.w.total.text()
    display = area.adjusted(7, 6, -7, -6)
    hot = panel.hover == "Remaining time" and not panel.down and not panel.armed
    if hot:
        fill, ink = hover_colors(p)
        p.save()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(fill))
        p.drawRoundedRect(display.adjusted(-2, -2, 2, 2), 3, 3)
        p.restore()
    if scale == 1 and len(text) * 4 <= display.width() and all(ch in GLYPHS for ch in text):
        # Preserve the bitmap digits and their alignment on a native-size LCD.
        if hot:
            mask = pix("player/pe_time_font.png").mask()
            p.save()
            p.setPen(QColor(ink))
        for i, ch in enumerate(text):
            x, y, sx = display.x() + 4 * i, display.y(), GLYPHS[ch] * 4
            if hot:
                p.drawPixmap(x, y, mask, sx, 8, 4, 8)
            else:
                blit(p, "player/pe_time_font.png", x, y, sx, 8, 4, 8)
        if hot:
            p.restore()
    else:
        # Keep hour-long remaining and total times visible in the small display.
        if not hot:
            ink = contrast(
                color(p.modern_groups, "Backgrounds", "#1c3d7d"),
                color(p.modern_groups, "DisplayElements", "#ffffff"),
            )
        draw_caption(p, display.adjusted(0, -1, 0, 1), text, ink, size=8.5)


def footer(panel):
    p = panel.p
    w, y = panel.logical_width, panel.logical_height - 23
    # The backplates overlap by two pixels. Draw the button within its
    # plate and use that same rectangle for the press and menu action.
    for key, title, icon, x, sx, width, fn in (
        ("Add", "Add", "plus", 8, 4, 37, panel.w.add_menu),
        ("Remove", "Rem", "minus", 51, 49, 38, panel.remove_menu),
        ("Select all", "Sel", "check", 95, 95, 31, panel.select_menu),
        ("Menu", "Misc", "ellipsis", 132, 134, 38, panel.misc_menu),
        ("Playlists", "Manage Playlist", "folder", w - 110, 220, 91, panel.list_menu),
    ):
        left = 3 if key == "Add" else 4
        blit(p, BUTTONS, x - left, y, sx - left, 36, width + left + 4, 21)
        rect = QRect(x, y + 4, width, 13)
        down = panel.control(key, *rect.getRect(), fn)
        pill(
            p, rect, title, glyph=icon, pressed=down, hovered=panel.hover == key and not panel.armed
        )
    blit(p, "player/resize_pl.png", w - 19, y + 4, 0, 0, 15, 15)
    clock = clock_rect(panel)
    panel.control("Remaining time", *clock.getRect(), panel.w.toggle_time)
    draw_clock(panel)
    if clock.x() >= 235:
        position = panel.w.index + 1 if panel.w.queue else 0
        ink = contrast(
            color(p.modern_groups, "Backgrounds", "#d9dbe4"),
            color(p.modern_groups, "TextDark", "#16263e"),
        )
        draw_caption(
            p,
            QRect(174, y + 4, clock.x() - 180, 13),
            f"{position}/{len(panel.w.queue)}",
            ink,
            size=10,
        )


def draw(panel):
    p = panel.p
    w, h = panel.logical_width, panel.logical_height
    area = rows_rect(panel)
    panel.sync()
    blit(p, FRAME, 0, 35, 0, 0, 6, 5)
    blit(p, FRAME, 6, 35, 20, 0, 10, 5, dw=w - 12)
    blit(p, FRAME, w - 6, 35, 58, 0, 6, 5)
    for x, sx in ((0, 0), (w - 6, 58)):
        blit(p, FRAME, x, 40, sx, 5, 6, 5, dh=h - 107)
    blit(p, FRAME, 0, h - 67, 0, 16, 20, 67)
    blit(p, FRAME, 20, h - 25, 30, 58, 10, 25, dw=w - 40)
    blit(p, FRAME, w - 20, h - 67, 44, 16, 20, 67)
    p.fillRect(area, panel.desk.colors["normalbg"])
    panel.draw_rows()
    scrollbar(panel)
    footer(panel)
