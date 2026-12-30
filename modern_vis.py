"""Winamp Modern's video and visualization drawer, sharing the live audio deck."""

from collections import deque
from functools import cache, lru_cache, partial
from math import sin
from random import choice

from PyQt6.QtCore import QEvent, QPoint, QRect, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPen, QTransform
from PyQt6.QtWidgets import QAbstractButton, QMenu

import modern_presets
from dialogs import PlayerDialog
from media import VISUAL_MS
from modern import label, sprite
from modern_art import color, contrast, prepare
from modern_controls import pill
from modern_effects import EFFECTS
from skin import MODERN_HEIGHT, MODERN_WIDTH
from skin_render import gradient, polygon
from widgets import spectrum_ranges

MODES = ("Spectrum", "Waveform", *EFFECTS, "Aurora")


def mode(panel):
    effect = panel.s["modern_effect"]
    if effect == "Spectrum" and panel.w.scope.waveform:
        return "Waveform"
    return effect


def select(panel, name):
    preset = name in modern_presets.ENGINES
    panel.spectrum_style = name if preset or name in EFFECTS or name == "Aurora" else "Spectrum"
    panel.s["modern_effect"] = panel.spectrum_style
    if preset or name in ("Spectrum", "Waveform"):
        panel.animation = None
    if not preset:
        panel.preset_view = None
        panel.preset_wave = None
    if name in ("Waveform", "Spectrum") and (name == "Waveform") != panel.w.scope.waveform:
        panel.w.toggle_visual()
    panel.w.update_visuals()
    panel.w.dirty()
    panel.update()
    if panel.visual_window:
        panel.visual_window.update()


def step(panel, delta):
    current = mode(panel)
    if current in modern_presets.ENGINES:
        return modern_presets.step(panel, delta)
    select(panel, MODES[(MODES.index(current) + delta) % len(MODES)])


def randomize(panel):
    if panel.random_vis:
        panel.random_vis.stop()
        panel.random_vis.deleteLater()
        panel.random_vis = None
    else:

        def change():
            if (
                panel.w.engine.state == "Playing"
                and panel.desk.visible()
                and (
                    (panel.isVisible() and panel.expanded and not panel.video_page)
                    or (
                        panel.visual_window
                        and panel.visual_window.isVisible()
                        and not panel.visual_window.isMinimized()
                    )
                )
            ):
                if mode(panel) in modern_presets.ENGINES:
                    modern_presets.step(panel, 0)
                else:
                    select(panel, choice([name for name in MODES if name != mode(panel)]))

        panel.random_vis = QTimer(panel)
        panel.random_vis.timeout.connect(change)
        panel.random_vis.start(15000)
        change()
    panel.update()


def cleanup(panel):
    panel.animation = None
    panel.preset_view = None
    panel.preset_wave = None
    if panel.visual_window:
        panel.visual_window.close()
    if panel.random_vis:
        randomize(panel)


def settings(panel):
    menu = QMenu(panel.visual_window or panel.window())
    for name in MODES:
        item = menu.addAction(panel.w.t(name))
        item.setCheckable(True)
        item.setChecked(name == mode(panel))
        item.triggered.connect(partial(select, panel, name))
    modern_presets.add_menus(panel, menu)
    menu.addSeparator()
    full = menu.addAction(panel.w.t("Full screen"), partial(fullscreen, panel))
    full.setShortcut("F11")
    full.setCheckable(True)
    full.setChecked(bool(panel.visual_window and panel.visual_window.isFullScreen()))
    menu.addAction(panel.w.t("Dock" if panel.visual_window else "Detach"), partial(detach, panel))
    panel.w.exec_menu(menu)


@cache
def _palette():
    """Map a continuous field to hot amber, deep shadows and an icy core."""
    stops = (
        (0, "#8e1001"),
        (22, "#db3200"),
        (44, "#ffbc17"),
        (51, "#c14c03"),
        (57, "#e87a04"),
        (73, "#602704"),
        (84, "#230801"),
        (104, "#160201"),
        (117, "#281805"),
        (126, "#261403"),
        (136, "#632b0d"),
        (146, "#462404"),
        (156, "#55816f"),
        (163, "#5ebdf4"),
        (180, "#61d7ff"),
        (198, "#b2ffff"),
        (217, "#92effe"),
        (231, "#5cbbff"),
        (255, "#71c6ff"),
    )
    tones = QLinearGradient(0, 0, 256, 0)
    for value, rgb in stops:
        tones.setColorAt(value / 255, QColor(rgb))
    ramp = QImage(256, 1, QImage.Format.Format_RGB32)
    with QPainter(ramp) as p:
        p.fillRect(ramp.rect(), tones)
    return [ramp.pixel(i, 0) for i in range(256)]


def _ripple(source, margin, shift):
    """Shift whole rows. Crop the overscan so there are no seams at the edges."""
    width, height = source.width() - 2 * margin, source.height()
    out = QImage(width, height, QImage.Format.Format_Grayscale8)
    pixels = source.constBits().asstring(source.sizeInBytes())
    dst = out.bits()
    dst.setsize(out.sizeInBytes())
    rows = memoryview(dst)
    stride, dest_stride = source.bytesPerLine(), out.bytesPerLine()
    for i in range(height):
        offset = i * stride + margin + round(shift(i / height))
        start = i * dest_stride
        rows[start : start + width] = pixels[offset : offset + width]
    return out


@lru_cache(maxsize=2)
def _field(step):
    """Slowly drifting current. Cache only the two adjacent keyframes."""
    t = step / 8
    width, height = 52, 24
    table = bytearray(width * height)
    for j in range(height):
        y = j / height
        axis = 0.466 + 0.032 * sin(t + 7 * y) + 0.035 * sin(3 * y - 0.84 * t)
        peak = 177 + 22 * sin(4 * y - 0.8 * t)
        for i in range(width):
            x = i / width
            u = x + 0.024 * sin(7 * x + 8 * y + t) + 0.017 * sin(17 * x + 12 * y - 1.6 * t)
            v = y + 0.064 * sin(15 * x - 3 * y + t) + 0.033 * sin(27 * x + 7 * y - 0.85 * t)
            core = (
                peak
                - 670 * abs(u - axis)
                + 18 * sin(107 * u + 3 * v + t)
                + 10 * sin(132 * u - 12 * v - t)
            )
            fire = (
                41
                + 14 * sin(14 * u + 9 * v - 0.54 * t)
                + 9 * sin(23 * v - 12 * u + t)
                + 7 * sin(40 * u - 21 * v + 1.6 * t)
            )
            fire += 69 * max(0, 1 - abs((u - 0.29) * 5)) + 18 * max(0, 1 - abs((u - 0.55) * 10))
            table[j * width + i] = int(max(fire, core))
    return QImage(table, width, height, width, QImage.Format.Format_Grayscale8).copy()


def _flow(t, bass, mid, treble):
    # Interpolate the slow current before adding fast, audio-driven ripples.
    # Only the final blit depends on the display resolution.
    step = int(t * 8)
    current = _field(step).copy()
    with QPainter(current) as painter:
        painter.setOpacity(t * 8 - step)
        painter.drawImage(0, 0, _field(step + 1))
    field = QImage(768, 240, QImage.Format.Format_Grayscale8)
    with QPainter(field) as painter:
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawImage(field.rect(), current)
    field = _ripple(
        field,
        60,
        lambda y: (
            (8 + 16 * bass) * sin(23 * y + t)
            + (7 + 7 * mid) * sin(37 * y - 2 * t)
            + 4.5 * sin(58 * y + t)
            + 2 * sin(98 * y - 1.5 * t)
            + 1.5 * sin(172 * y + 2 * t)
        ),
    )
    field = _ripple(
        field.transformed(QTransform().rotate(90)),
        18,
        lambda x: (
            7.5 * sin(27 * x + t)
            + 3 * sin(39 * x - 1.4 * t)
            + 1.5 * sin(92 * x + t)
            + (0.5 + treble) * sin(187 * x - 1.5 * t)
        ),
    )
    field = _ripple(
        field.transformed(QTransform().rotate(-90)),
        24,
        lambda y: (
            (6 + 8 * bass) * sin(17 * y - 1.6 * t)
            + 4.5 * sin(32 * y + 1.54 * t)
            + 1.5 * sin(64 * y - t)
            + (1 + 3 * treble) * sin(113 * y + 2 * t)
        ),
    )
    field.reinterpretAsFormat(QImage.Format.Format_Indexed8)
    field.setColorTable(_palette())
    return field.convertToFormat(QImage.Format.Format_RGB32)


class Audio:
    """One step per 40 ms post-master spectrum, independent of paint frequency."""

    RELEASE = 5  # 200 ms to settle after a cut to silence

    def __init__(self):
        self.bands = self.peaks = (0.0,) * 48
        self.history = deque(maxlen=96)
        self.bass = self.mid = self.treble = self.pulse = self.phase = 0.0
        self.average = 0.0
        self.hold = 0
        self.quiet = self.RELEASE

    def advance(self, bins):
        # Remove the analyzer's -80 dB noise floor before summing power. The
        # 48 kHz / 512 FFT gives bins ~94 Hz apart, before LCD bin duplication.
        audible = max(bins, default=-80) > -74
        if not audible and self.quiet >= self.RELEASE:
            return False
        self.quiet = 0 if audible else self.quiet + 1
        power = [max(0, 10 ** (min(0, db) / 10) - 1e-8) for db in bins] if audible else []
        # Compress each region independently so quiet details remain visible.
        levels = (
            min(1.0, (sum(group) * gain) ** 0.22)
            for group, gain in ((power[:3], 20), (power[3:43], 32), (power[43:], 72))
        )
        bass, mid, treble = levels
        # A transient above the running average gives a single kick.
        # Leave four analyzer frames between attacks to avoid double strikes.
        energy = bass + 0.25 * mid + 0.1 * treble
        onset = max(0, energy - self.average * 1.15 - 0.035)
        self.average += 0.14 * (energy - self.average)
        self.pulse *= 0.64
        if self.hold:
            self.hold -= 1
        elif onset > 0.04:
            self.pulse = min(1, onset * 3.8)
            self.hold = 4

        def smooth(old, new):
            if self.quiet >= self.RELEASE:
                return 0.0
            return max(new, old * (0.52 if self.quiet else 0.72))

        self.bass = smooth(self.bass, bass)
        self.mid = smooth(self.mid, mid)
        self.treble = smooth(self.treble, treble)
        if audible:
            speed = 0.22 + 0.55 * self.bass + 0.24 * self.mid + 0.18 * self.treble + self.pulse
            self.phase += speed * VISUAL_MS / 1000
        elif self.quiet >= self.RELEASE:
            self.pulse = self.average = 0.0
        self.bands = tuple(
            smooth(old, min(1, max(0, (max(bins[a:b], default=-80) + 77) / 66)) if audible else 0)
            for old, (a, b) in zip(self.bands, spectrum_ranges(len(bins), 48), strict=True)
        )
        self.peaks = tuple(
            max(level, peak - 0.035) if not self.quiet else level
            for level, peak in zip(self.bands, self.peaks, strict=True)
        )
        self.history.appendleft(self.bands)
        return True


class Animation:
    """Keep the same audio state across inline, detached and full-screen paints."""

    def __init__(self):
        self.audio = Audio()
        self.frame = QImage()
        self.source = self.key = None

    def image(self, panel, selected, width, height):
        scope, engine = panel.w.scope, panel.w.engine
        bins = scope.spectrum_bins
        active = scope.live and engine.state == "Playing" and engine.visual_mode
        changed = False
        if active and bins is not None and bins is not self.source:
            self.source = bins
            changed = self.audio.advance(bins)
        # Bound software rendering work on high-DPI monitors.
        scale = min(1, 1600 / width, 1000 / height)
        w, h = max(1, round(width * scale)), max(1, round(height * scale))
        key = (selected, w, h) if selected != "Aurora" else selected
        if self.key == key and not changed:
            return self.frame
        self.key = key
        a = self.audio
        if selected == "Aurora":
            self.frame = _flow(a.phase, min(1, a.bass + 0.25 * a.pulse), a.mid, a.treble)
        else:
            self.frame = QImage(w, h, QImage.Format.Format_RGB32)
            with QPainter(self.frame) as painter:
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                EFFECTS[selected](painter, w, h, a)
        return self.frame


def visual(p, panel, box):
    """Use actual analyzer bins or decoded samples, including on the pop-out."""
    if box.isEmpty():
        return
    p.save()
    p.setClipRect(box, Qt.ClipOperation.IntersectClip)
    p.translate(box.topLeft())
    width, height = box.width(), box.height()
    scope = panel.w.scope
    bands = scope.data
    selected = mode(panel)
    if selected in modern_presets.ENGINES:
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(QRect(0, 0, width, height), modern_presets.image(panel))
        p.restore()
        return
    if selected in EFFECTS or selected == "Aurora":
        if getattr(panel, "animation", None) is None:
            panel.animation = Animation()
        transform = p.deviceTransform()
        frame = panel.animation.image(
            panel, selected, width * transform.m11(), height * transform.m22()
        )
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(QRect(0, 0, width, height), frame)
        p.restore()
        return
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
    else:
        dx = width / len(bands)
        fill = gradient(0, height, "#fff8c7", "#54ddff", "#508aff", "#314dce")
        for i, level in enumerate(bands):
            high = max(3, round((height - 4) * level)) if scope.live else 3
            p.fillRect(QRectF(i * dx, height - high, dx - 1, high), fill)
        for y in range(height - 1, 0, -3):
            p.fillRect(0, y, width, 1, QColor(8, 21, 54, 170))
    p.restore()


class _Reattach(QAbstractButton):
    """Use the drawer control over the detached picture, including drag cancellation."""

    def __init__(self, window):
        super().__init__(window)
        self.setText("Reattach Visualizer")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.clicked.connect(window.close)

    def paintEvent(self, event):
        with QPainter(self) as p:
            prepare(p, self.parent().panel.w.colors)
            p.scale(self.width() / 116, self.height() / 15)
            pill(
                p,
                QRect(0, 0, 116, 15),
                self.text(),
                glyph="arrow-down",
                pressed=self.isDown(),
                hovered=self.underMouse(),
                size=9.5,
            )


class Visualizer(PlayerDialog):
    def __init__(self, panel):
        # Mutter rejects fullscreen for transient dialogs, even if Qt reports
        # success. Keep the Qt parent for tray handling but request a normal
        # top-level window before its native surface is created.
        super().__init__(panel.w, Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.panel = panel
        self.setWindowTitle("LinuxWinamp · " + panel.describe_control("Visualizations"))
        self.setMinimumSize(250, 126)
        self.resize(550, 310)
        self.tray_geometry = None
        self.dock_button = _Reattach(self)
        panel.installEventFilter(self)
        self.finished.connect(self.reattach)

    def layout_button(self):
        scale = min(self.panel.scale, self.width() / 124)
        margin = round(4 * scale)
        self.dock_button.setGeometry(margin, margin, round(116 * scale), round(15 * scale))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.layout_button()

    def eventFilter(self, source, event):
        if event.type() == QEvent.Type.Resize and source is self.panel:
            # The desk assigns panel.scale just after resizing the panel.
            QTimer.singleShot(0, self.layout_button)
        return super().eventFilter(source, event)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange and hasattr(self, "dock_button"):
            self.dock_button.setVisible(not self.isFullScreen())
            self.panel.w.update_visuals()

    def hideEvent(self, event):
        # XWayland clears the fullscreen state when the surface is unmapped.
        if self.in_tray and self.isFullScreen():
            self.tray_geometry = self.normalGeometry()
        super().hideEvent(event)

    def restore_from_tray(self):
        if self.tray_geometry is None:
            return super().restore_from_tray()
        self.in_tray = False
        previous, self.tray_geometry = self.tray_geometry, None
        if previous.isValid() and not self.isFullScreen():
            self.setGeometry(previous)
        self.showFullScreen()

    def leave_fullscreen(self):
        self.saved_rect = self.normalGeometry()
        self.showNormal()
        if not self.panel.w.wayland:
            # Mutter sends a second resize when the title bar reappears.
            # Only correct the case where it took space from the client.
            QTimer.singleShot(100, self.restore_client_size)

    def restore_client_size(self):
        rect = self.saved_rect
        if (
            self.isVisible()
            and not self.isFullScreen()
            and not self.isMaximized()
            and self.frameGeometry().size() == rect.size()
            and self.size() != rect.size()
            and self.screen().availableGeometry().contains(rect)
        ):
            self.setGeometry(rect)

    def reattach(self):
        self.panel.visual_window = None
        self.panel.update()
        self.panel.w.update_visuals()
        self.deleteLater()

    def paintEvent(self, event):
        with QPainter(self) as p:
            visual(p, self.panel, self.rect())

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            settings(self.panel)
        else:
            super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            fullscreen(self.panel)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_F11, Qt.Key.Key_F):
            if not event.isAutoRepeat():
                fullscreen(self.panel)
        elif event.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            step(self.panel, -1 if event.key() == Qt.Key.Key_Left else 1)
        elif event.key() == Qt.Key.Key_R:
            randomize(self.panel)
        elif event.key() == Qt.Key.Key_Menu:
            settings(self.panel)
        elif self.isFullScreen() and event.key() == Qt.Key.Key_Escape:
            self.leave_fullscreen()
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
        # Map the window in its final state. A preceding normal show can
        # race the fullscreen request under an asynchronous window manager.
        panel.visual_window = Visualizer(panel)
    if panel.visual_window.isFullScreen():
        panel.visual_window.leave_fullscreen()
    else:
        panel.visual_window.showFullScreen()
    panel.w.update_visuals()
    panel.update()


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
            return w.embed_video()
    else:
        panel.video_page = False
        if w.inline_video:
            w.inline_video = False
            w.engine.set_video_visible(False)
    w.update_visuals()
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

    def control(key, rect, fn, caption="", glyph="", *, enabled=True):
        pressed = enabled and panel.control(key, *rect.getRect(), fn)
        p.save()
        if not enabled:
            p.setOpacity(0.4)
        pill(
            p,
            rect,
            caption,
            glyph=glyph,
            pressed=pressed,
            hovered=enabled and panel.hover == key,
            size=9.5,
        )
        p.restore()

    source = "Video" if video else "Visualizer"
    control(
        name,
        QRect(5, 38, 116 if detached else 93 if video else 108, 15),
        callback,
        ("Reattach " if detached else "Detach ") + source,
        "arrow-down" if detached else "arrow-up",
    )
    control(
        "Drawer:Visualizations" if video else "Drawer:Video",
        QRect(width - 170, 38, 120, 15),
        partial(show_video, panel, not video),
        "Switch to " + ("Visualizer" if video else "Video"),
        "audio-lines" if video else "monitor",
    )
    sprite(p, "videoavs_buttonup_bg", width - 45, 35)
    down = panel.control("Visualizations", width - 45, 35, 43, 18, panel.toggle_drawer)
    pill(
        p,
        QRect(width - 37, 37, 27, 10),
        glyph="chevron-up",
        pressed=down,
        hovered=panel.hover == "Visualizations",
        role="Buttons2",
    )
    y = bottom + 5
    ink = contrast(color(p.modern_groups, "Backgrounds", "#d4d7de"), "#14233a")
    if video:
        control(
            "Full screen",
            QRect(13, y, 17, 16),
            w.fullscreen_video,
            glyph="scan",
            enabled=w.video_seen,
        )
        control(
            "1×", QRect(36, y, 17, 16), partial(video_size, panel, 1), "1×", enabled=w.video_seen
        )
        control(
            "2×", QRect(59, y, 18, 16), partial(video_size, panel, 2), "2×", enabled=w.video_seen
        )
        control(
            "Restore" if panel.before_maximize else "Maximize",
            QRect(83, y, 17, 16),
            partial(maximize, panel),
            glyph="minimize-2" if panel.before_maximize else "maximize-2",
        )
        control("Open URL", QRect(width - 55, y, 19, 16), w.url, glyph="globe")
        control(
            "Drawer:Video",
            QRect(width - 30, y, 17, 16),
            w.video_menu,
            glyph="menu",
            enabled=w.video_seen,
        )
        if w.video_seen:
            if w.inline_video:
                panel.control("Video", *box.getRect(), w.fullscreen_video)
            else:
                panel.control("Drawer:Dock", *box.getRect(), w.embed_video)
            size = w.video.frame.size()
            fmt = w.now_info().get("fmt")
            source = fmt if fmt and fmt != "RADIO" else w.t("Video")
            status = f"{source} · {size.width()} × {size.height()}"
        else:
            panel.control("Open video", *box.getRect(), partial(w.files, True))
            status = w.t("Open files")
        label(p, QRect(110, y, width - 174, 16), status, 11, ink, bold=False)
    else:
        control("Full screen", QRect(13, y, 17, 16), partial(fullscreen, panel), glyph="scan")
        control(
            "Drawer:Previous", QRect(48, y, 40, 16), partial(step, panel, -1), "Prev", "skip-back"
        )
        control(
            "Drawer:Next", QRect(94, y, 41, 16), partial(step, panel, 1), "Next", "skip-forward"
        )
        control(
            "Drawer:Random", QRect(152, y, 60, 16), partial(randomize, panel), "Random", "shuffle"
        )
        sprite(p, "shufflerepeat_led", 212, y + 1, 0 if panel.random_vis else 20, 0, 13, 13)
        name = mode(panel)
        caption = modern_presets.caption(panel) if name in modern_presets.ENGINES else w.t(name)
        area = QRect(225, y, width - 260, 16)
        panel.control("Drawer:Preset", *area.getRect(), partial(settings, panel))
        label(p, area, caption, 10, ink, bold=panel.hover == "Drawer:Preset")
        control(
            "Drawer:Settings",
            QRect(width - 30, y, 17, 16),
            partial(settings, panel),
            glyph="settings",
        )
        panel.control("Drawer:Full screen", *box.getRect(), partial(fullscreen, panel))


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
    elif panel.video_page:
        label(p, box, w.t("Dock" if w.video_seen else "Open files"), 12, "#d4e6ff")
    elif panel.visual_window:
        label(p, box, w.t("Full screen") + "   F11", 12, "#d4e6ff")
    else:
        visual(p, panel, box)
