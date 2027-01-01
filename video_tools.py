"""Fullscreen video controls, optional UTF-8 captions and desktop idle inhibition."""

import html
import re
from bisect import bisect_right
from pathlib import Path

import dbus
from PyQt6.QtCore import QEvent, QObject, QRectF, QSignalBlocker, Qt, QTimer
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QPushButton,
    QSlider,
    QSpinBox,
)

from player import clock
from playlists import music_folder, web
from widgets import icon

TIME = r"(?:(\d{1,3}):)?([0-5]\d):([0-5]\d)[.,](\d{3})"
INTERVAL = re.compile(rf"^{TIME}\s+-->\s+{TIME}(?:[ \t].*)?$")
VIDEO_SETTINGS = {
    "video_auto": "Show video on the first frame",
    "video_keep": "Keep the video window open after playback",
    "video_stop": "Stop playback when closing video",
    "video_awake": "Keep the screen awake during video",
}


def video_fields(w, form):
    fields = {}
    for key, title in VIDEO_SETTINGS.items():
        field = QCheckBox(w.t(title))
        field.setObjectName(key)
        field.setChecked(w.s[key])
        form.addRow(field)
        fields[key] = field
    return lambda: {key: field.isChecked() for key, field in fields.items()}


def milliseconds(hours, minutes, seconds, ms):
    return int(hours or 0) * 3600000 + int(minutes) * 60000 + int(seconds) * 1000 + int(ms)


def ass_cues(text):
    """Read dialogue timing and plain text only, ignoring fonts, scripts and drawing tags."""
    columns = [
        "layer",
        "start",
        "end",
        "style",
        "name",
        "marginl",
        "marginr",
        "marginv",
        "effect",
        "text",
    ]
    events = False

    def timestamp(value):
        m = re.fullmatch(r"(\d{1,3}):([0-5]\d):([0-5]\d)\.(\d{2})", value.strip())
        if not m:
            raise ValueError
        return milliseconds(*m.groups()[:3], m[4] + "0")

    for line in text.splitlines():
        line = line.strip()
        if line.startswith("["):
            events = line.casefold() == "[events]"
        elif events:
            key, _, body = line.partition(":")
            if key.lower() == "format":
                columns = [x.strip().lower() for x in body.split(",", 32)]
            elif key.lower() == "dialogue" and columns[-1] == "text":
                fields = dict(zip(columns, body.split(",", len(columns) - 1)))
                try:
                    start = timestamp(fields["start"])
                    end = timestamp(fields["end"])
                    raw = fields["text"][:4096]
                except (KeyError, ValueError):
                    continue
                cue = (
                    re.sub(r"\{[^}]{0,512}\}", "", raw)
                    .replace(r"\N", "\n")
                    .replace(r"\n", "\n")
                    .replace(r"\h", " ")
                    .strip()
                )
                if cue and end > start:
                    yield start, end, cue[:1500]


class Captions:
    """Bounded text cues. Index overlapping intervals without scanning the full track."""

    def __init__(self, path):
        with path.open("rb") as stream:
            raw = stream.read(4 * 1024 * 1024 + 1)
        if len(raw) > 4 * 1024 * 1024:
            raise ValueError("Subtitle file too large")
        text = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
        cues = []
        if path.suffix.casefold() in (".ass", ".ssa"):
            cues = list(ass_cues(text))
            text = ""
        for block in re.split(r"\n[ \t]*\n", text):
            lines = block.strip().splitlines()
            if lines and "-->" not in lines[0]:
                lines = lines[1:]
            if len(lines) < 2:
                continue
            match = INTERVAL.fullmatch(lines[0].strip())
            if not match:
                continue
            start = milliseconds(*match.groups()[:4])
            end = milliseconds(*match.groups()[4:])
            cue = html.unescape(
                re.sub(r"<[^>\n]{1,120}>", "", "\n".join(lines[1:6])[:1500])
            ).strip()
            if cue and end > start:
                cues.append((start, end, cue))
        if not cues:
            raise ValueError("No readable subtitles")
        self.name = path.name
        self.offset = 0
        self.cues = sorted(cues)
        self.starts = [start for start, _, _ in self.cues]
        self.ends = []
        for _, end, _ in self.cues:
            self.ends.append(max(self.ends[-1] if self.ends else 0, end))

    def at(self, seconds):
        t = round(seconds * 1000) - self.offset
        end = bisect_right(self.starts, t)
        first = bisect_right(self.ends, t, hi=end)
        return "\n".join(
            text for _, stop, text in self.cues[max(first, end - 32) : end] if stop > t
        )[:1500]


class IdleLock:
    """Close the request even if the player pauses before the portal replies."""

    def __init__(self):
        self.active = False
        self.handle = None
        self.generation = 0

    @staticmethod
    def release(bus, handle):
        try:
            request = bus.get_object("org.freedesktop.portal.Desktop", handle, introspect=False)
            request.Close(
                dbus_interface="org.freedesktop.portal.Request",
                reply_handler=lambda: None,
                error_handler=lambda error: None,
            )
        except dbus.DBusException:
            pass

    def change(self, playing):
        if self.active == playing:
            return
        self.active = playing
        self.generation += 1
        generation = self.generation
        if self.handle:
            self.release(*self.handle)
            self.handle = None
        if not playing:
            return
        try:
            bus = dbus.SessionBus()
            portal = bus.get_object(
                "org.freedesktop.portal.Desktop",
                "/org/freedesktop/portal/desktop",
                introspect=False,
            )

            def registered(path):
                if generation == self.generation:
                    self.handle = (bus, path)
                else:
                    self.release(bus, path)

            portal.Inhibit(
                "",
                dbus.UInt32(8),
                dbus.Dictionary({"reason": "LinxAmp video playback"}, signature="sv"),
                dbus_interface="org.freedesktop.portal.Inhibit",
                reply_handler=registered,
                error_handler=lambda error: None,
            )
        except dbus.DBusException:
            pass


class VideoControls(QObject):
    def __init__(self, w):
        super().__init__(w.video)
        self.w = w
        self.video = w.video
        self.video.controls = self
        self.pip_geometry = None
        self.lock = IdleLock()
        self.captions = None
        self.text = ""
        self.bar = QFrame(self.video)
        self.bar.setObjectName("videoBar")
        self.bar.hide()
        self.bar.setStyleSheet("""
            QFrame#videoBar {background:rgba(10,14,21,222);border-radius:8px;}
            QFrame#videoBar QLabel {color:white;background:transparent;}
            QFrame#videoBar QPushButton {border:none;background:transparent;min-width:28px;padding:3px;}
            QFrame#videoBar QPushButton:hover {background:#44516a;}
        """)
        row = QHBoxLayout(self.bar)
        row.setContentsMargins(10, 6, 10, 6)
        self.title = QLabel()
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.time = QLabel()

        def button(key, glyph, action):
            b = QPushButton(icon(glyph, "#ffffff"), "")
            b.setAccessibleName(w.t(key))
            b.setToolTip(w.t(key))
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(lambda: action())
            row.addWidget(b)
            return b

        def slider(caption, maximum):
            field = QSlider(Qt.Orientation.Horizontal)
            field.setRange(0, maximum)
            field.setAccessibleName(w.t(caption))
            field.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            return field

        self.play = button("Play", "play", w.toggle)
        button("Stop", "square", w.engine.stop)
        row.addWidget(self.title)
        self.seek = slider("Jump to time", 10000)
        row.addWidget(self.seek, 1)
        self.seek.setTracking(False)
        self.seek.valueChanged.connect(
            lambda value: (
                w.engine.seek(w.engine.duration * value / 10000) if w.engine.duration else None
            )
        )
        row.addWidget(self.time)
        self.volume = slider("Volume", 100)
        self.volume.setMaximumWidth(110)
        self.volume.valueChanged.connect(w.set_volume)
        row.addWidget(self.volume)
        button("Exit full screen", "minimize-2", self.video.toggle_fullscreen)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.fade)
        self.video.setMouseTracking(True)
        self.video.installEventFilter(self)

    def eventFilter(self, obj, event):
        kind = event.type()
        if (
            kind == QEvent.Type.Close
            and self.w.video_seen
            and self.w.s["video_stop"]
            and not self.w.shutting_down
        ):
            self.w.engine.stop()
        if kind in (
            QEvent.Type.Hide,
            QEvent.Type.WindowStateChange,
            QEvent.Type.Resize,
            QEvent.Type.MouseMove,
            QEvent.Type.KeyPress,
        ):
            if self.video.isFullScreen() and self.video.isVisible() and kind != QEvent.Type.Hide:
                self.reveal()
            else:
                self.bar.hide()
                self.timer.stop()
        return False

    def reveal(self):
        size = self.video.width()
        self.bar.setGeometry(12, 12, max(1, size - 24), 52)
        self.title.setVisible(size >= 720)
        self.volume.setVisible(size >= 480)
        self.bar.show()
        self.timer.start(2500)
        self.update_bar()

    def fade(self):
        if self.bar.underMouse() or self.seek.isSliderDown() or self.volume.isSliderDown():
            self.timer.start(1000)
        else:
            self.bar.hide()

    def update_bar(self):
        if self.bar.isHidden():
            return
        w = self.w
        e = w.engine
        playing = e.state == "Playing"
        action = w.t("Pause" if playing else "Play")
        if action != self.play.accessibleName():
            self.play.setIcon(icon("pause" if playing else "play", "#ffffff"))
            self.play.setAccessibleName(action)
            self.play.setToolTip(action)
        self.title.setText(
            self.title.fontMetrics().elidedText(
                self.video.windowTitle(), Qt.TextElideMode.ElideRight, self.video.width() // 4
            )
        )
        self.time.setText(clock(e.position) + " / " + (clock(e.duration) if e.duration else "–:––"))
        with QSignalBlocker(self.seek), QSignalBlocker(self.volume):
            self.seek.setEnabled(bool(e.duration))
            if e.duration and not self.seek.isSliderDown():
                self.seek.setValue(round(10000 * e.position / e.duration))
            if not self.volume.isSliderDown():
                self.volume.setValue(w.s["volume"])

    def sync(self):
        w = self.w
        visible = w.video_visible()
        if w.inline_video and w.desk:
            main = w.desk.panels["main"]
            visible = w.player_visible() and main.isVisible() and main.expanded and not main.shaded
        self.lock.change(
            bool(
                w.s["video_awake"]
                and w.video_seen
                and visible
                and not w.in_tray
                and not w.shutting_down
                and w.engine.state == "Playing"
            )
        )
        self.update_bar()

    def position(self, pos):
        self.update_bar()
        text = self.captions.at(pos) if self.captions else ""
        if self.text != text:
            self.text = text
            if self.w.inline_video and self.w.desk:
                self.w.desk.panels["main"].update_display("drawer")
            else:
                self.video.update()

    def paint(self, p, box):
        if not self.text:
            return
        p.save()
        font = p.font()
        font.setPixelSize(max(10, min(64, round(box.height() / 24))))
        font.setBold(True)
        p.setFont(font)
        area = QRectF(box).adjusted(10, 0, -10, -box.height() * 0.065)
        align = int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom) | int(
            Qt.TextFlag.TextWordWrap
        )
        bounds = p.boundingRect(area, align, self.text)
        p.setClipRect(area, Qt.ClipOperation.IntersectClip)
        p.fillRect(bounds.adjusted(-6, -3, 6, 3), QColor(0, 0, 0, 180))
        p.setPen(Qt.GlobalColor.white)
        p.drawText(area, align, self.text)
        p.restore()

    def clear(self):
        self.captions = None
        self.position(0)

    def load(self, deck):
        w = self.w
        start = Path(w.src).parent if w.src and not web(w.src) else music_folder()
        path, _ = QFileDialog.getOpenFileName(
            self.video if self.video.isVisible() else w,
            w.t("Load subtitles"),
            str(start),
            "Subtitles (*.srt *.vtt *.SRT *.VTT *.ass *.ssa *.ASS *.SSA)",
        )
        if not path or w.engine.current is not deck:
            return
        try:
            cues = Captions(Path(path))
        except (ValueError, OSError) as exc:
            w.error(w.t(str(exc)))
            return
        if deck.stream_count("text"):
            deck.request_stream("text", -1)
        self.captions = cues
        self.position(w.engine.position)

    def offset(self, deck):
        cues = self.captions
        if not cues:
            return
        delay, ok = QInputDialog.getInt(
            self.video if self.video.isVisible() else self.w,
            self.w.t("Subtitle delay"),
            "ms",
            cues.offset,
            -600000,
            600000,
            100,
        )
        if ok and self.w.engine.current is deck and self.captions is cues:
            cues.offset = delay
            self.position(self.w.engine.position)

    def pip(self):
        video = self.video
        self.w.show_video()
        enable = self.pip_geometry is None
        if enable:
            if video.isFullScreen():
                video.showNormal()
            self.pip_geometry = (video.geometry(), video.windowFlags())
            video.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
            area = video.screen().availableGeometry()
            video.resize(min(area.width(), 360), min(area.height(), 210))
            video.move(area.right() - video.width() - 12, area.bottom() - video.height() - 12)
        else:
            geometry, flags = self.pip_geometry
            self.pip_geometry = None
            video.setWindowFlags(flags)
            video.setGeometry(geometry)
        video.show()

    def adjust(self, deck):
        w = self.w
        dlg, layout = w.dialog("Video")
        form = QFormLayout(dlg.scrollable_fields())
        fields = {}
        for name, title, low, high, step in (
            ("av_ms", "A/V · ms", -5000, 5000, 10),
            ("brightness", "Brightness", -100, 100, 1),
            ("contrast", "Contrast", 0, 200, 1),
            ("saturation", "Saturation", 0, 200, 1),
            ("zoom", "Zoom %", 100, 400, 5),
            ("crop", "Crop %", 0, 40, 1),
            ("rotation", "Rotation °", 0, 270, 90),
        ):
            field = QSpinBox()
            field.setRange(low, high)
            field.setSingleStep(step)
            field.setValue(w.s[name])
            form.addRow(w.t(title), field)
            fields[name] = field
        sw = QCheckBox(w.t("Software decoding"))
        sw.setChecked(w.s["software_video"])
        sw.setToolTip(w.t("Apply to the next output stream on supported devices."))
        form.addRow(sw)
        if w.accept_dialog(dlg, layout):
            for name, field in fields.items():
                w.s[name] = field.value()
            w.s["rotation"] = w.s["rotation"] // 90 * 90
            w.s["software_video"] = sw.isChecked()
            if w.engine.current is deck:
                deck.adjust_video(w.s)
            self.video.update()
            w.dirty()

    def menu(self, menu, deck):
        from appearance_tools import monitor_menu

        menu.addAction(self.w.t("Video") + " · A/V…", lambda: self.adjust(deck))
        pip = menu.addAction("PiP", self.pip)
        pip.setCheckable(True)
        pip.setChecked(self.pip_geometry is not None)
        monitor_menu(menu, lambda: self.video, lambda: self.video, self.w.t("Full screen"))
        menu.addSeparator()
        menu.addAction(self.w.t("Load subtitles") + "…", lambda: self.load(deck))
        if self.captions:
            menu.addAction(self.w.t("Subtitle delay") + "…", lambda: self.offset(deck))
            menu.addAction(
                self.w.t("Remove subtitles") + " · " + self.captions.name.replace("&", "&&"),
                lambda: self.clear() if self.w.engine.current is deck else None,
            )
