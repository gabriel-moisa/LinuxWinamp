"""Modern Silver playlist. Positions and sprite slices follow pledit-normal.xml."""

from PyQt6.QtCore import QRect, Qt
from PyQt6.QtGui import QColor, QPainter

from modern import label
from modern_art import blit

ROW_HEIGHT = 14
THUMB = 17
FRAME = "window/plwindow.png"
BUTTONS = "player/buttons_pl.png"
CLOCK = "player/pe_time.png"


def rows_rect(panel):
    return QRect(6, 40, panel.logical_width - 25, panel.logical_height - 65)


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


def hover(p, rect):
    # The reference reuses the normal sprite with a brighter hover palette.
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 40))
    radius = min(rect.width(), rect.height()) / 2
    p.drawRoundedRect(rect, radius, radius)
    p.restore()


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
    blit(p, "window/scrollgrips.png", x + 1, y + 4, 0, 0, 6, 8)
    if not down and panel.hover == "Queue":
        hover(p, QRect(x, y, 8, THUMB))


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
    if len(text) * 4 > display.width() or any(ch not in GLYPHS for ch in text):
        # Keep hour-long remaining and total times visible in the small display.
        label(p, display, text, 8, "#ffffff")
        return
    for i, ch in enumerate(text):
        blit(
            p, "player/pe_time_font.png", display.x() + 4 * i, display.y(), GLYPHS[ch] * 4, 8, 4, 8
        )


def footer(panel):
    p = panel.p
    w, y = panel.logical_width, panel.logical_height - 23
    # The backplates overlap by two pixels. Draw the button within its
    # plate and use that same rectangle for the press and menu action.
    for key, x, sx, width, fn in (
        ("Add", 8, 4, 37, panel.w.add_menu),
        ("Remove", 51, 49, 38, panel.remove_menu),
        ("Select all", 95, 95, 31, panel.select_menu),
        ("Menu", 132, 134, 38, panel.misc_menu),
        ("Playlists", w - 110, 220, 91, panel.list_menu),
    ):
        left = 3 if key == "Add" else 4
        blit(p, BUTTONS, x - left, y, sx - left, 36, width + left + 4, 21)
        down = panel.control(key, x, y + 4, width, 13, fn)
        blit(p, BUTTONS, x, y + 4, sx, 20 if down else 0, width, 13)
        if not down and panel.hover == key:
            hover(p, panel.controls[key][0])
    blit(p, "player/resize_pl.png", w - 19, y + 4, 0, 0, 15, 15)
    clock = clock_rect(panel)
    panel.control("Remaining time", *clock.getRect(), panel.w.toggle_time)
    draw_clock(panel)
    if clock.x() >= 235:
        position = panel.w.index + 1 if panel.w.queue else 0
        label(p, QRect(174, y + 4, clock.x() - 180, 13), f"{position}/{len(panel.w.queue)}", 10)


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
