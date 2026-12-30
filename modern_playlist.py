"""Recessed list, scroll thumb and footer for the Modern Silver playlist."""

from math import ceil

from PyQt6.QtCore import QRect, QRectF
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPen

from modern import INK, PILL, button, gradient, label, panel_box

ROW_HEIGHT = 11
THUMB = 14


def rows_rect(panel):
    return QRect(5, 28, panel.logical_width - 20, panel.logical_height - 46)


def rail(panel):
    return QRect(panel.logical_width - 15, 27, 10, panel.logical_height - 45)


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
    metal = QLinearGradient(rect.x(), 0, rect.x() + rect.width(), 0)
    for stop, color in ((0, "#929bac"), (0.45, "#fcfcff"), (1, "#777f92")):
        metal.setColorAt(stop, QColor(color))
    p.fillRect(rect, metal)
    groove = rect.adjusted(3, 0, -1, 0)
    p.fillRect(groove, QColor("#101622"))
    grip = QRectF(groove.x(), round(thumb_y(panel)), groove.width(), THUMB)
    fill = ("#6888b2", "#e7f2ff", "#83a2cc") if down else PILL
    panel_box(
        p, grip.adjusted(0.2, 0.4, -0.2, -0.4), gradient(grip.y(), THUMB, *fill), "#08101f", 1
    )
    for y in (4, 6.5, 9):
        slot = QRectF(grip.x() + 1.4, grip.y() + y, grip.width() - 2.8, 0.8)
        p.fillRect(slot.translated(0, 0.7), QColor("#fff"))
        p.fillRect(slot, QColor("#3b4554"))


def clock_rect(panel):
    # Reserve the corner grip, drawn in device-independent pixels.
    right = panel.logical_width - max(13, ceil(21 / panel.scale)) - 74
    width = min(right - 133, 86)
    return QRect(right - width, panel.logical_height - 15, width, 12)


def draw_clock(panel):
    p = panel.p
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    box = QRectF(clock_rect(panel)).adjusted(0.5, 0.6, -0.5, -0.6)
    panel_box(p, box.translated(0, 0.8), "#fff", "#fff", 5)
    panel_box(p, box, gradient(box.y(), box.height(), "#747e91", "#d9e3f6"), "#30394c", 5)
    inside = box.adjusted(1.5, 1.4, -1.5, -1.4)
    glass = gradient(inside.y(), inside.height(), "#5476b3", "#173977", "#09205a", "#325590")
    panel_box(p, inside, glass, "#081839", 3.8)
    text = panel.w.elapsed.text() + "/" + panel.w.total.text()
    label(p, inside.adjusted(3, 0, -3, 0), text, 7, "#f5f8ff")
    p.restore()


def icon(p, key, box):
    p.save()
    p.translate(box.x() + 4.5, box.y() + 3.5)
    p.setPen(QPen(QColor(INK), 0.85))
    if key in ("Add", "Remove"):
        panel_box(p, QRectF(0, 0, 5, 5), INK, None, 1)
        p.fillRect(QRectF(0.7, 2, 3.6, 1), QColor("#fff"))
        if key == "Add":
            p.fillRect(QRectF(2, 0.7, 1, 3.6), QColor("#fff"))
    elif key == "Select all":
        for y in (0, 2, 4):
            p.fillRect(QRectF(0, y, 1, 1), QColor(INK))
            p.fillRect(QRectF(2, y, 3.5, 1), QColor(INK))
    elif key == "Menu":
        p.translate(2.5, 2.5)
        for _ in range(4):
            p.drawLine(-2, 0, 2, 0)
            p.rotate(45)
    else:
        p.drawLine(0, 1, 0, 0)
        p.drawLine(0, 0, 2, 0)
        panel_box(p, QRectF(0, 1, 6, 4), "#eef3fc", INK, 0.3)
    p.restore()


def footer(panel):
    p = panel.p
    clock = clock_rect(panel)
    panel.control("Remaining time", *clock.getRect(), panel.w.toggle_time)
    draw_clock(panel)
    if clock.x() >= 195:
        position = panel.w.index + 1 if panel.w.queue else 0
        label(p, QRect(133, clock.y(), clock.x() - 136, 12), f"{position}/{len(panel.w.queue)}", 8)
    for key, title, x, width, fn in (
        ("Add", "Add", 5, 30, panel.w.add_menu),
        ("Remove", "Rem", 38, 30, panel.remove_menu),
        ("Select all", "Sel", 71, 25, panel.select_menu),
        ("Menu", "Misc", 99, 31, panel.misc_menu),
        ("Playlists", "Manage Playlist", clock.right() + 4, 71, panel.list_menu),
    ):
        rect = QRect(x, clock.y(), width, clock.height())
        down = panel.control(key, *rect.getRect(), fn)
        button(p, rect, "", down)
        box = rect.translated(0, int(down))
        icon(p, key, box)
        label(p, box.adjusted(12, 0, -4, 0), title, 7, "#10141e")


def draw(panel):
    p = panel.p
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    area = rows_rect(panel)
    panel.sync()
    box = QRectF(area.adjusted(-1, -1, 11, 0))
    panel_box(p, box.adjusted(-0.6, -0.7, 0.7, 0.9), "#9da5b3", "#fff", 1)
    panel_box(p, box, panel.desk.colors["normalbg"], "#0a1326", 0.8, 1.1)
    panel.draw_rows()
    scrollbar(panel)
    footer(panel)
    p.restore()
