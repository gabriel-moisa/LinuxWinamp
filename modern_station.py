"""A nonmodal Modern Silver view of the current HTTP playback session."""

from PyQt6.QtCore import QRect, Qt, QTimer, QUrl
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QApplication, QLabel, QLineEdit, QPushButton

from dialogs import PlayerDialog
from modern import label
from modern_art import blit
from radio import clean
from skin_render import gradient

_LABELS = {
    "en": ("Station Info", "Now Playing", "Copy URL", "No active stream"),
    "ro": ("Informații post", "În redare", "Copiază URL", "Niciun flux activ"),
    "de": ("Senderinfo", "Aktueller Titel", "URL kopieren", "Kein aktiver Stream"),
    "es": ("Emisora", "En reproducción", "Copiar URL", "Sin emisión activa"),
    "fr": ("Infos station", "En cours", "Copier l’URL", "Aucun flux actif"),
    "it": ("Info stazione", "In riproduzione", "Copia URL", "Nessun flusso attivo"),
    "pt": ("Info da estação", "Em reprodução", "Copiar URL", "Nenhuma transmissão ativa"),
    "ru": ("О радиостанции", "Сейчас играет", "Копировать URL", "Нет активного потока"),
    "zh": ("电台信息", "正在播放", "复制网址", "没有正在播放的流"),
    "ja": ("放送局情報", "再生中", "URLをコピー", "ストリーム未再生"),
    "ar": ("معلومات المحطة", "قيد التشغيل", "نسخ الرابط", "لا يوجد بث نشط"),
    "hi": ("स्टेशन की जानकारी", "अभी चल रहा है", "URL कॉपी करें", "कोई सक्रिय स्ट्रीम नहीं है"),
}


def title(w):
    return _LABELS[w.s["lang"]][0]


def toggle(w):
    if getattr(w, "station_info", None) is not None:
        w.station_info.close()
    elif not w.shutting_down:
        w.station_info = StationInfo(w)
        w.station_info.show()
        w.station_info.raise_()
        w.station_info.activateWindow()


def _fields(w):
    session = w.engine.network
    state = w.engine.state
    if not session or session.src != w.src:
        return "", "", "", "", ""
    tags = session.tags
    station = (
        clean(tags.get("station"))
        or w.s["station_names"].get(session.src)
        or QUrl(session.src).host()
    )
    status = w.t(state)
    if state != "Paused" and session.status:
        key, detail = session.status
        status = (w.t(key) + " " + detail).rstrip()
    rate = tags.get("bitrate")
    details = [clean(tags.get("genre")), f"{rate} kbps" if rate else ""]
    # StreamSession.display splits a combined ICY artist/title. Its fallback
    # title can be the station itself, so only use it for an actual track tag.
    info = session.display({}) if tags.get("title") else tags
    song = " — ".join(filter(None, (clean(info.get("artist")), clean(info.get("title")))))
    return station, session.src, "   ·   ".join(filter(None, details)), status, song


class _Close(QPushButton):
    def paintEvent(self, event):
        with QPainter(self) as p:
            p.scale(self.width() / 13, self.height() / 12)
            sheet = "window/titlebar.png"
            blit(p, sheet, 0, 0, 60, 100, 13, 11)
            x = 40 if self.isDown() else 20 if self.underMouse() or self.hasFocus() else 0
            blit(p, sheet, 1, 0, x, 80, 11, 10)


class StationInfo(PlayerDialog):
    def __init__(self, w):
        super().__init__(w, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.w = w
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setObjectName("stationInfo")
        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        area = self.work_area()
        z = min(w.desk.scale if w.desk else 1, area.width() / 430, area.height() / 250)
        self.scale = z
        self.setFixedSize(round(418 * z), round(230 * z))
        self.setStyleSheet(
            f"""
            QDialog#stationInfo QWidget {{
                color:white; background:transparent; font-family:"Liberation Sans";
                font-size:{max(10, round(12 * z))}px; border:none; padding:0; min-height:0; min-width:0;
            }}
            QDialog#stationInfo QLabel#station {{font-weight:bold; font-size:{max(11, round(15 * z))}px;}}
            QDialog#stationInfo QLabel#heading {{font-weight:bold;}}
            QDialog#stationInfo QLineEdit {{
                color:#c8ddff; text-decoration:underline; selection-background-color:#6788c9;
            }}
            QDialog#stationInfo QPushButton#copy {{
                background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #ffffff,stop:1 #bbc4d7);
                color:#101526; border:1px solid #131828; border-radius:0; min-height:0;
            }}
            QDialog#stationInfo QPushButton#copy:hover {{background:white;}}
            QDialog#stationInfo QPushButton#copy:pressed {{background:#9daac5;}}
            """
        )

        def place(widget, x, y, width, height):
            widget.setGeometry(round(x * z), round(y * z), round(width * z), round(height * z))
            return widget

        def field(name, x, y, width, height):
            widget = place(QLabel(self), x, y, width, height)
            widget.setObjectName(name)
            widget.setTextFormat(Qt.TextFormat.PlainText)
            widget.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            return widget

        self.close_btn = place(_Close(self), 401, 4, 13, 12)
        self.close_btn.setAutoDefault(False)
        self.close_btn.setFixedSize(round(13 * z), round(12 * z))
        self.close_btn.clicked.connect(self.close)
        self.station = field("station", 40, 23, 366, 37)
        self.url = place(QLineEdit(self), 13, 68, 282, 20)
        self.url.setReadOnly(True)
        self.url.setAccessibleName("URL")
        self.copy = place(QPushButton(self), 299, 68, 106, 20)
        self.copy.setObjectName("copy")
        self.copy.setAutoDefault(False)
        self.copy.clicked.connect(self.copy_url)
        self.details = field("details", 13, 93, 392, 20)
        self.heading = field("heading", 13, 120, 215, 23)
        self.status = field("status", 228, 120, 177, 23)
        self.status.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.track = field("track", 13, 151, 392, 62)
        self.track.setWordWrap(True)
        self.track.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self.refresh)
        self.snapshot = None
        self.drag_offset = None
        if QApplication.platformName() == "xcb":
            owner = w.desk.panels["library"] if w.desk else w
            if not owner.isVisible():
                owner = w
            center = owner.mapToGlobal(owner.rect().center())
            self.move(
                max(
                    area.left(),
                    min(center.x() - self.width() // 2, area.right() - self.width() + 1),
                ),
                max(
                    area.top(),
                    min(center.y() - self.height() // 2, area.bottom() - self.height() + 1),
                ),
            )

    def refresh(self):
        if self.w.shutting_down:
            self.close()
            return
        fields = _fields(self.w)
        snapshot = self.w.s["lang"], fields
        if snapshot == self.snapshot:
            return
        self.snapshot = snapshot
        caption, heading, copy, idle = _LABELS[self.w.s["lang"]]
        name, url, details, status, song = fields
        self.setWindowTitle(caption)
        self.close_btn.setAccessibleName(self.w.t("Close"))
        self.copy.setText(copy)
        self.copy.setVisible(bool(url))
        self.heading.setText(heading)
        self.station.setText(
            self.station.fontMetrics().elidedText(
                name or idle, Qt.TextElideMode.ElideRight, self.station.width()
            )
        )
        self.details.setText(details)
        self.status.setText(status)
        self.track.setText(song)
        if self.url.text() != url:
            self.url.setText(url)
            self.url.setCursorPosition(0)
        self.update()

    def copy_url(self):
        self.refresh()
        if self.url.text():
            self.url.setFocus()
            self.url.selectAll()
            self.url.copy()

    def showEvent(self, event):
        super().showEvent(event)
        self.timer.start()
        self.refresh()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def done(self, result):
        self.timer.stop()
        if self.w.station_info is self:
            self.w.station_info = None
        super().done(result)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() < 18 * self.scale:
            if not self.windowHandle().startSystemMove():
                self.drag_offset = event.globalPosition().toPoint() - self.pos()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_offset)

    def mouseReleaseEvent(self, event):
        self.drag_offset = None
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.scale(self.scale, self.scale)
            sheet = "window/titlebar.png"
            blit(p, sheet, 0, 0, 0, 0, 10, 18)
            blit(p, sheet, 10, 0, 10, 0, 10, 18, dw=398)
            blit(p, sheet, 408, 0, 43, 0, 10, 18)
            name = self.windowTitle().upper()
            half = min(117, len(name) * 4 + 3)
            for x, end in ((20, 209 - half), (209 + half, 396)):
                blit(p, sheet, x, 4, 0, 100, 10, 9)
                blit(p, sheet, x + 10, 4, 10, 100, 10, 9, dw=end - x - 20)
                blit(p, sheet, end - 10, 4, 43, 100, 10, 9)
            rect = QRect(209 - half, 0, 2 * half, 17)
            label(p, rect.translated(1, 1), name, 11, "#101a2d")
            label(p, rect, name, 11, "#e1e9fa")
            sheet = "window/mlwindow.png"
            for x, sx, bx, bsx in ((0, 0, 0, 0), (412, 58, 398, 44)):
                blit(p, sheet, x, 18, sx, 0, 6, 5)
                blit(p, sheet, x, 23, sx, 5, 6, 5, dh=162)
                blit(p, sheet, bx, 178, bsx, 16, 20, 52)
            blit(p, sheet, 6, 18, 20, 0, 10, 5, dw=406)
            blit(p, sheet, 20, 220, 30, 58, 10, 10, dw=378)
            p.fillRect(6, 23, 406, 197, QColor("#1c3d7d"))
            p.fillRect(6, 23, 406, 39, gradient(23, 39, "#ccd2e3", "#546c9c", "#223a66", "#415c92"))
            blit(p, "player/bolt.png", 13, 30, 33, 1, 18, 20, dw=22, dh=25)
            p.fillRect(6, 120, 406, 23, QColor("#6788c9"))
