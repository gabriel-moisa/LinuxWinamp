"""Winamp Modern's video and visualization drawer, sharing the live audio deck."""

from functools import partial
from math import sin
from random import choice

from PyQt6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QMenu

from dialogs import PlayerDialog
from modern import label, sprite
from skin import MODERN_HEIGHT, MODERN_WIDTH
from skin_render import gradient, polygon

MODES = ("Spectrum", "Waveform", "Aurora")


def mode(panel):
    if panel.w.scope.waveform:
        return "Waveform"
    return getattr(panel, "spectrum_style", "Spectrum")


def select(panel, name):
    panel.spectrum_style = "Aurora" if name == "Aurora" else "Spectrum"
    if (name == "Waveform") != panel.w.scope.waveform:
        panel.w.toggle_visual()
    panel.update()
    if panel.visual_window:
        panel.visual_window.update()


def step(panel, delta):
    current = mode(panel)
    select(panel, MODES[(MODES.index(current) + delta) % len(MODES)])


def randomize(panel):
    if panel.random_vis:
        panel.random_vis.stop()
        panel.random_vis.deleteLater()
        panel.random_vis = None
    else:

        def change():
            if panel.desk.visible() and (panel.expanded or panel.visual_window):
                select(panel, choice([name for name in MODES if name != mode(panel)]))

        panel.random_vis = QTimer(panel)
        panel.random_vis.timeout.connect(change)
        panel.random_vis.start(15000)
        change()
    panel.update()


def cleanup(panel):
    if panel.visual_window:
        panel.visual_window.close()
    if panel.random_vis:
        randomize(panel)


def settings(panel):
    menu = QMenu(panel.window())
    for name in MODES:
        item = menu.addAction(panel.w.t(name))
        item.setCheckable(True)
        item.setChecked(name == mode(panel))
        item.triggered.connect(partial(select, panel, name))
    menu.addSeparator()
    menu.addAction(panel.w.t("Full screen"), partial(fullscreen, panel))
    menu.addAction(panel.w.t("Dock" if panel.visual_window else "Detach"), partial(detach, panel))
    panel.w.exec_menu(menu)
    menu.deleteLater()


def visual(p, panel, box):
    """Use actual analyzer bins or decoded samples, including on the pop-out."""
    p.save()
    p.setClipRect(box, Qt.ClipOperation.IntersectClip)
    p.translate(box.topLeft())
    width, height = box.width(), box.height()
    scope = panel.w.scope
    bands = scope.data
    selected = mode(panel)
    p.fillRect(0, 0, width, height, gradient(0, height, "#071427", "#112b54", "#030a1c"))
    if selected == "Waveform":
        p.setPen(QPen(QColor("#9befff"), 1.4))
        if scope.live and len(scope.wave):
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.drawPolyline(
                polygon(
                    (i, height * (0.5 - 0.46 * scope.wave[i * len(scope.wave) // width] / 32768))
                    for i in range(width)
                )
            )
        else:
            p.drawLine(0, height // 2, width, height // 2)
    elif selected == "Aurora":
        # Layer smooth waves over the same frequency bins as the small LCD.
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = panel.w.engine.position
        p.setPen(Qt.PenStyle.NoPen)
        for layer in range(18):
            previous = 0.0
            surface = QPainterPath(QPointF(0, height))
            for i in range(len(bands) + 1):
                u = i / len(bands)
                level = bands[i % len(bands)] if scope.live else 0
                y = height * (
                    0.17
                    + layer / 23
                    + 0.12 * sin(10 * u + layer * 0.34 + t)
                    + (0.1 + 0.25 * level) * sin(20 * u - 2 * t + layer * 0.26)
                )
                x = u * width
                if i == 0:
                    surface.lineTo(0, y)
                else:
                    surface.cubicTo(x - width / 96, previous, x - width / 96, y, x, y)
                previous = y
            surface.lineTo(width, height)
            brush = QLinearGradient(0, 0, width, 0)
            for pos, hue in [(0, 27), (0.3, 10), (0.45, 185), (0.6, 206), (0.75, 16), (1, 39)]:
                brush.setColorAt(
                    pos,
                    QColor.fromHsv(
                        hue, 235 - layer * 4, max(50, round(155 + 90 * sin(layer * 0.94 + t))), 196
                    ),
                )
            p.fillPath(surface, brush)
    else:
        dx = width / len(bands)
        fill = gradient(0, height, "#fff8c7", "#54ddff", "#508aff", "#314dce")
        for i, level in enumerate(bands):
            high = max(3, round((height - 4) * level)) if scope.live else 3
            p.fillRect(QRectF(i * dx, height - high, dx - 1, high), fill)
        for y in range(height - 1, 0, -3):
            p.fillRect(0, y, width, 1, QColor(8, 21, 54, 170))
    p.restore()


class Visualizer(PlayerDialog):
    def __init__(self, panel):
        super().__init__(panel.w)
        self.panel = panel
        self.setWindowTitle("LinuxWinamp · " + panel.describe_control("Visualizations"))
        self.setMinimumSize(250, 126)
        self.resize(550, 310)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint)
        self.finished.connect(self.reattach)

    def reattach(self):
        self.panel.visual_window = None
        self.panel.update()
        self.panel.w.update_visuals()
        self.deleteLater()

    def paintEvent(self, event):
        with QPainter(self) as p:
            visual(p, self.panel, self.rect())
            if not self.isFullScreen():
                sprite(p, "buttons_detach", 4, 4, 148, 76, 114, 21)
                sprite(p, "buttons_detach", 9, 6, 153, 0, 106, 11)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            settings(self.panel)
        elif not self.isFullScreen() and QRect(4, 4, 114, 21).contains(event.pos()):
            self.close()

    def mouseDoubleClickEvent(self, event):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            step(self.panel, -1 if event.key() == Qt.Key.Key_Left else 1)
        elif self.isFullScreen() and event.key() == Qt.Key.Key_Escape:
            self.showNormal()
        else:
            super().keyPressEvent(event)


def detach(panel):
    if panel.visual_window:
        panel.visual_window.close()
    else:
        panel.visual_window = Visualizer(panel)
        panel.visual_window.show()
        panel.w.update_visuals()
    panel.update()


def fullscreen(panel):
    if not panel.visual_window:
        detach(panel)
    panel.visual_window.showFullScreen()


def video_size(panel, zoom):
    frame = panel.w.video.frame
    if not frame.isNull():
        panel.desk.resize_panel(
            "main",
            max(MODERN_WIDTH * panel.scale, frame.width() * zoom + 8 * panel.scale),
            frame.height() * zoom + (47 + MODERN_HEIGHT) * panel.scale,
        )


def maximize(panel):
    if panel.before_maximize:
        width, height = panel.before_maximize
        panel.before_maximize = None
    else:
        panel.before_maximize = panel.width(), panel.height()
        area = panel.screen().availableGeometry()
        width, height = (
            area.width() - panel.w.width() + panel.width(),
            area.height() - panel.w.height() + panel.height() - 8,
        )
    panel.desk.resize_panel("main", width, height)


def show_video(panel, show):
    w = panel.w
    if show:
        panel.video_page = True
        if w.video_seen:
            w.embed_video()
    else:
        panel.video_page = False
        if w.inline_video:
            w.inline_video = False
            w.engine.set_video_visible(False)
    panel.update()


def surface(panel):
    return QRect(4, 56, panel.logical_width - 8, panel.logical_height - MODERN_HEIGHT - 47)


def draw(panel):
    w, p, width = panel.w, panel.p, panel.logical_width
    box = surface(panel)
    bottom = box.bottom() + 1
    video = w.inline_video or panel.video_page
    for x, sx, sw, dw in [(0, 0, 10, 10), (10, 10, 10, width - 20), (width - 10, 84, 10, 10)]:
        sprite(p, "videoavs_bg", x, 35, sx, 0, sw, 21, dw=dw)
    for x, sx in [(0, 0), (width - 4, 90)]:
        sprite(p, "videoavs_bg", x, 56, sx, 21, 4, 10, dh=box.height())
    for x, sx, sw, dw in [(0, 0, 10, 10), (10, 10, 10, width - 60), (width - 50, 44, 50, 50)]:
        sprite(p, "videoavs_bg", x, bottom, sx, 47, sw, 26, dw=dw)
    p.fillRect(box, Qt.GlobalColor.black)

    if video:
        detached = w.video_seen and not w.inline_video
        callback = (
            w.embed_video if detached else w.show_video if w.video_seen else partial(w.files, True)
        )
    else:
        detached = bool(panel.visual_window)
        callback = partial(detach, panel)
    name = "Dock" if detached else "Detach"
    pressed = panel.control(name, 5, 38, 116 if detached else 93 if video else 108, 15, callback)
    if detached:
        sprite(p, "buttons_detach", 5, 36, 148, 106 if video else 76, 105 if video else 114, 21)
    else:
        sprite(p, "buttons_detach", 5, 38, 0, 118 if video else 78, 92 if video else 108, 15)
    sprite(
        p,
        "buttons_detach",
        8,
        40,
        153 if detached else 3,
        (40 if video else 0) + 20 * pressed,
        (97 if video else 106) if detached else (86 if video else 102),
        11,
    )
    down = panel.control(
        "Drawer:Visualizations" if video else "Drawer:Video",
        width - 170,
        38,
        120,
        15,
        partial(show_video, panel, not video),
    )
    sx = 1 if video else 131
    sprite(p, "buttons_switchto", width - 170, 38, sx, 40, 120, 15)
    sprite(p, "buttons_switchto", width - 167, 40, sx + 3, 2 + 20 * down, 113, 11)
    down = panel.control("Visualizations", width - 45, 35, 43, 18, panel.toggle_drawer)
    sprite(p, "videoavs_buttonup_bg", width - 45, 35)
    sprite(p, "button_videoavs", width - 37, 37, 50 if down else 0, 10, 27, 9)
    y = bottom + 5

    def control(name, x, sx, sw, callback, vis=False):
        pressed = panel.control(name, x, y, sw, 16, callback)
        sprite(p, "buttons_vis" if vis else "buttons_video", x, y + 2, sx, 19 * pressed, sw, 13)

    if video:
        sprite(p, "buttons_video", 10, y, 0, 38, 97, 18)
        sprite(p, "buttons_video", 107, y, 97, 38, 10, 18, dw=width - 149)
        sprite(p, "buttons_video", width - 42, y, 111, 38, 52, 18)
        if w.video_seen:
            control("Full screen", 13, 3, 17, w.fullscreen_video)
            control("1×", 36, 26, 17, partial(video_size, panel, 1))
            control("2×", 59, 49, 18, partial(video_size, panel, 2))
            control(
                "Restore" if panel.before_maximize else "Maximize",
                83,
                173 if panel.before_maximize else 73,
                17,
                partial(maximize, panel),
            )
            control("Drawer:Video", width - 30, 143, 17, w.video_menu)
            if w.inline_video:
                panel.control("Video", *box.getRect(), w.fullscreen_video)
            size = w.video.frame.size()
            label(
                p,
                QRect(110, y, width - 164, 16),
                f"{size.width()} × {size.height()}",
                10,
                bold=False,
            )
        else:
            panel.control("Open video", *box.getRect(), partial(w.files, True))
            label(p, QRect(110, y, width - 164, 16), w.t("Open files"), 10, bold=False)
    else:
        sprite(p, "buttons_vis", 10, y, 0, 38, 213, 18)
        sprite(p, "buttons_vis", width - 33, y, 216, 38, 23, 18)
        control("Full screen", 13, 3, 17, partial(fullscreen, panel))
        control("Drawer:Previous", 48, 3, 40, partial(step, panel, -1), True)
        control("Drawer:Next", 94, 49, 41, partial(step, panel, 1), True)
        control("Drawer:Random", 152, 107, 60, partial(randomize, panel), True)
        sprite(p, "shufflerepeat_led", 210, y - 2, 0 if panel.random_vis else 20, 0, 13, 13)
        control("Drawer:Settings", width - 30, 143, 17, partial(settings, panel))
        panel.control(
            "Drawer:Dock" if detached else "Drawer:Full screen",
            *box.getRect(),
            callback if detached else partial(fullscreen, panel),
        )


def live(panel):
    p, w = panel.p, panel.w
    box = surface(panel)
    if w.inline_video:
        image = w.video.frame
        if not image.isNull():
            target = QRect(
                QPoint(), image.size().scaled(box.size(), Qt.AspectRatioMode.KeepAspectRatio)
            )
            target.moveCenter(box.center())
            p.drawImage(target, image)
    elif panel.video_page or panel.visual_window:
        name = "Dock" if panel.visual_window or w.video_seen else "Open files"
        label(p, box, w.t(name), 12, "#d4e6ff")
    else:
        visual(p, panel, box)
