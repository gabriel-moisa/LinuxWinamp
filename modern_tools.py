"""Modeless Modern tools that share the existing EQ and loaded cover."""

from PyQt6.QtCore import QPoint, QRect, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QPolygon
from PyQt6.QtWidgets import (
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollBar,
    QStyle,
    QStyleOptionSlider,
)

from dialogs import PlayerDialog
from equalizer import PRESETS
from modern_menus import title
from skin_render import gradient

_LOAD = {
    "en": "Load",
    "ro": "Încarcă",
    "de": "Laden",
    "es": "Cargar",
    "fr": "Charger",
    "it": "Carica",
    "pt": "Carregar",
    "ru": "Загрузить",
    "zh": "加载",
    "ja": "読み込む",
    "ar": "تحميل",
    "hi": "लोड करें",
}


# The original order comes first. LinuxWinamp has separate Laptop Speakers
# and Headphones curves, so keep both names instead of implying a combined one.
_FIRST = (
    "Classical",
    "Club",
    "Dance",
    "Full Bass",
    "Full Bass & Treble",
    "Full Treble",
    "Laptop Speakers",
    "Large Hall",
    "Live",
    "Party",
    "Pop",
    "Reggae",
    "Rock",
    "Ska",
    "Soft",
    "Soft Rock",
    "Techno",
    "Flat",
)
_LABEL = {"Large Hall": "Large hall", "Soft Rock": "Soft rock"}


class _ScrollBar(QScrollBar):
    """Draw the blue chevrons and thumb grip over Qt's working scrollbar."""

    def paintEvent(self, event):
        super().paintEvent(event)
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        parts = QStyle.SubControl

        def rect(part):
            return self.style().subControlRect(
                QStyle.ComplexControl.CC_ScrollBar, option, part, self
            )

        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            unit = self.width() / 17
            p.setPen(QPen(QColor("#48628c"), 2 * unit))
            for part, direction in (
                (parts.SC_ScrollBarSubLine, -1),
                (parts.SC_ScrollBarAddLine, 1),
            ):
                center = rect(part).center()
                d = round(3 * unit)
                p.drawPolyline(
                    QPolygon(
                        [
                            center + QPoint(-d, -direction * d // 2),
                            center + QPoint(0, direction * d // 2),
                            center + QPoint(d, -direction * d // 2),
                        ]
                    )
                )
            thumb = rect(parts.SC_ScrollBarSlider)
            if thumb.height() >= self.width():
                p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
                for y in (-3, 0, 3):
                    for dy, ink in ((1, "#ffffff"), (0, "#8ca3c8")):
                        start = thumb.center() + QPoint(round(-3 * unit), round((y + dy) * unit))
                        p.setPen(QPen(QColor(ink), unit))
                        p.drawLine(start, start + QPoint(round(6 * unit), 0))


class PresetDialog(PlayerDialog):
    def __init__(self, w):
        super().__init__(w, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.w = w
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("Load EQ preset" if w.s["lang"] == "en" else w.t("Browse presets"))
        self.drag_offset = None
        area = self.work_area()
        eq = w.desk.panels["eq"] if w.desk else None
        zoom = eq.scale if eq and eq.isVisible() else w.desk.scale if w.desk else 1
        z = self.scale = min(zoom, area.width() / 264, area.height() / 296)

        def px(n):
            return round(n * z)

        self.setFixedSize(px(264), px(296))
        self.setStyleSheet(f"""
            QDialog {{ background:transparent; }}
            QListWidget, QPushButton {{
                color:#111; font:{px(11)}px "Liberation Sans"; padding:0; min-height:0;
                min-width:0; border-radius:0;
            }}
            QListWidget {{
                background:white; border:1px solid #879eb9; outline:0;
            }}
            QListWidget::item {{height:{px(13)}px; padding:0 {px(2)}px; border-radius:0;}}
            QListWidget::item:selected {{background:#316ac5; color:white;}}
            QScrollBar:vertical {{background:#f6f7fa; width:{px(17)}px; margin:{px(17)}px 0;}}
            QScrollBar::sub-line:vertical, QScrollBar::add-line:vertical, QScrollBar::handle:vertical {{
                background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #f6faff,stop:1 #c8d8f3);
                min-height:{px(15)}px; border:1px solid #99afd2;
                border-radius:{px(2)}px;
            }}
            QScrollBar::sub-line:vertical, QScrollBar::add-line:vertical {{
                height:{px(17)}px; subcontrol-origin:margin;
            }}
            QScrollBar::sub-line:vertical {{subcontrol-position:top;}}
            QScrollBar::add-line:vertical {{subcontrol-position:bottom;}}
            QScrollBar::handle:vertical:hover {{background:#b4cfed;}}
            QScrollBar::up-arrow:vertical, QScrollBar::down-arrow:vertical {{background:transparent;}}
            QPushButton {{
                background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #fff,stop:0.6 #f1f5fb,
                    stop:0.9 #c7d4e5,stop:1 #97acd2);
                border:1px solid #365783; border-radius:{px(2)}px;
            }}
            QPushButton:default {{border:{max(1, px(2))}px solid #567fc1;}}
            QPushButton:focus {{border:1px dotted #132949;}}
            QPushButton:hover {{background:#f9fbfe; border-color:#3370bb;}}
            QPushButton:pressed {{background:#bdcfe6;}}
            QPushButton:disabled {{color:#8f95a0; border-color:#98a1ac;}}
        """)
        names = self.names = QListWidget(self)
        names.setObjectName("modernPresets")
        names.setAccessibleName(self.windowTitle())
        names.setGeometry(px(13), px(40), px(238), px(210))
        names.setVerticalScrollBar(_ScrollBar(Qt.Orientation.Vertical, names))
        names.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        names.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        current = w.eq_preset_name()
        extras = sorted(PRESETS.keys() - set(_FIRST), key=str.casefold)
        for key in (*_FIRST, *extras, *sorted(w.s["presets"], key=str.casefold)):
            item = QListWidgetItem(_LABEL.get(key, key), names)
            item.setData(Qt.ItemDataRole.UserRole, key)
            item.setToolTip("Flat (0 dB)" if key == "Flat" else key)
            if key == current:
                names.setCurrentItem(item)

        self.load = QPushButton(_LOAD.get(w.s["lang"], "Load"), self)
        self.cancel = QPushButton(w.t("Cancel"), self)
        for button, x in ((self.load, 48), (self.cancel, 144)):
            button.setGeometry(px(x), px(261), px(71), px(22))
        self.load.setDefault(True)
        self.load.setEnabled(names.currentItem() is not None)
        names.currentRowChanged.connect(lambda index: self.load.setEnabled(index >= 0))
        names.itemActivated.connect(self.apply)
        self.load.clicked.connect(self.apply)
        self.cancel.clicked.connect(self.reject)

    def apply(self):
        item = self.names.currentItem()
        if self.w.preset_window is not self or item is None:
            return
        key = item.data(Qt.ItemDataRole.UserRole)
        if key not in PRESETS and key not in self.w.s["presets"]:
            # The separate EQ editor can delete a user curve while this tool is open.
            self.names.takeItem(self.names.row(item))
            self.names.setCurrentRow(-1)
            return
        self.w.apply_eq_preset(key)
        self.accept()

    def done(self, result):
        if self.w.preset_window is self:
            self.w.preset_window = None
        super().done(result)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() < 29 * self.scale:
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
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor("#36619f"), 1))
            p.setBrush(gradient(0, 29, "#b2d8fa", "#679ee8", "#3276d4", "#1a5ac1", "#1956ab"))
            p.drawRoundedRect(QRectF(0.5, 0.5, 263, 37), 7, 7)
            p.fillRect(0, 29, 264, 267, QColor("#5984b9"))
            p.fillRect(2, 29, 260, 265, QColor("#ffffff"))
            p.fillRect(3, 30, 258, 263, QColor("#ecebf0"))
            font = QFont("Liberation Sans")
            font.setPixelSize(13)
            font.setBold(True)
            p.setFont(font)
            box = QRect(6, 2, 252, 26)
            align = Qt.AlignmentFlag.AlignLeading | Qt.AlignmentFlag.AlignVCenter
            p.setPen(QColor("#124384"))
            p.drawText(box.translated(1, 1), align, self.windowTitle())
            p.setPen(QColor("#fff"))
            p.drawText(box, align, self.windowTitle())


def choose_preset(w):
    if existing := getattr(w, "preset_window", None):
        existing.raise_()
        existing.activateWindow()
        return
    dialog = w.preset_window = PresetDialog(w)
    dialog.show()
    dialog.names.setFocus()


class Cover(PlayerDialog):
    def __init__(self, w):
        super().__init__(w)
        self.w = w
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(title(w, "Album Art"))
        self.resize(320, 320)
        self.finished.connect(lambda: setattr(w, "album_window", None))
        self.poll = QTimer(self)
        self.poll.setInterval(350)
        self.poll.timeout.connect(self.refresh)
        self.key = None

    def refresh(self):
        key = (self.w.art.art.cacheKey(), self.w.src, self.w.s["color_theme"])
        if key != self.key:
            self.key = key
            self.update()

    def showEvent(self, event):
        super().showEvent(event)
        self.poll.start()

    def hideEvent(self, event):
        self.poll.stop()
        super().hideEvent(event)

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.fillRect(self.rect(), QColor(self.w.colors[1] if self.w.colors else "#1c3d7d"))
            art = self.w.art.art
            if art.isNull():
                # Match the Library placeholder until the existing artwork job finishes.
                self.w.art.render(p, self.rect().center() - self.w.art.rect().center())
                return
            area = QRect()
            area.setSize(art.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio))
            area.moveCenter(self.rect().center())
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.drawPixmap(area, art)


def album(w):
    if getattr(w, "album_window", None):
        w.album_window.close()
    else:
        w.album_window = Cover(w)
        w.album_window.show()
