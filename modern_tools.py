"""Modeless Modern tools for EQ presets and local album art."""

from PyQt6.QtCore import QEvent, QPoint, QRect, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygon
from PyQt6.QtWidgets import (
    QAbstractButton,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollBar,
    QStyle,
    QStyleOptionSlider,
)

import modern_covers
from dialogs import PlayerDialog
from equalizer import PRESETS
from media import basic_info
from modern_art import blit, color, library_frame, prepare
from modern_controls import theme_hover, window_button
from modern_menus import title
from skin_render import gradient
from ui_graphics import FAMILY, draw_caption, ui_font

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


# The original order comes first. LinxAmp has separate Laptop Speakers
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

    pointer = None

    def event(self, event):
        # QSS paints the hovered subcontrol, but initStyleOption() does not
        # include it when we draw the chevrons and grip over the top.
        if event.type() in (QEvent.Type.HoverEnter, QEvent.Type.HoverMove):
            self.pointer = event.position().toPoint()
        elif event.type() == QEvent.Type.HoverLeave:
            self.pointer = None
        return super().event(event)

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

            def ink(area, normal):
                if self.pointer is not None and area.contains(self.pointer):
                    return self.window().hover_ink
                return normal

            for part, direction in (
                (parts.SC_ScrollBarSubLine, -1),
                (parts.SC_ScrollBarAddLine, 1),
            ):
                area = rect(part)
                p.setPen(QPen(QColor(ink(area, "#48628c")), 2 * unit))
                center = area.center()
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
                lines = ((1, "#ffffff"), (0, ink(thumb, "#8ca3c8")))
                for y in (-3, 0, 3):
                    for dy, stroke in lines:
                        start = thumb.center() + QPoint(round(-3 * unit), round((y + dy) * unit))
                        p.setPen(QPen(QColor(stroke), unit))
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
        self.setFont(ui_font(px(11)))
        self.base_style = f"""
            QDialog {{ background:transparent; }}
            QListWidget, QPushButton {{
                color:#111; font:{px(11)}px "{FAMILY}"; padding:0; min-height:0;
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
            QScrollBar::up-arrow:vertical, QScrollBar::down-arrow:vertical {{background:transparent;}}
            QPushButton {{
                background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #fff,stop:0.6 #f1f5fb,
                    stop:0.9 #c7d4e5,stop:1 #97acd2);
                border:1px solid #365783; border-radius:{px(2)}px;
            }}
            QPushButton:default {{border:{max(1, px(2))}px solid #567fc1;}}
            QPushButton:focus {{border:1px dotted #132949;}}
            QPushButton:pressed {{background:#bdcfe6;}}
            QPushButton:disabled {{color:#8f95a0; border-color:#98a1ac;}}
        """
        self.update_hover_style()
        names = self.names = QListWidget(self)
        names.setMouseTracking(True)
        names.setObjectName("modernPresets")
        names.setAccessibleName(self.windowTitle())
        names.setGeometry(px(13), px(40), px(238), px(210))
        names.setVerticalScrollBar(_ScrollBar(Qt.Orientation.Vertical, names))
        names.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        names.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.refresh_presets()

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

    def update_hover_style(self):
        fill, self.hover_ink = theme_hover(self.w.colors)
        style = (
            self.base_style
            + f"""
            QListWidget::item:hover:!selected,
            QPushButton:enabled:hover:!pressed,
            QScrollBar::handle:vertical:hover,
            QScrollBar::sub-line:vertical:hover,
            QScrollBar::add-line:vertical:hover {{
                background:{fill}; color:{self.hover_ink};
            }}
        """
        )
        if self.styleSheet() != style:
            self.setStyleSheet(style)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.StyleChange and hasattr(self, "base_style"):
            self.update_hover_style()

    def refresh_presets(self):
        """Keep the browsing position when the EQ editor changes the preset bank."""
        names = self.names
        selected = names.currentItem()
        role = Qt.ItemDataRole.UserRole
        current = selected.data(role) if selected else self.w.eq_preset_name()
        names.clear()
        extras = sorted(PRESETS.keys() - set(_FIRST), key=str.casefold)
        for key in (*_FIRST, *extras, *sorted(self.w.s["presets"], key=str.casefold)):
            item = QListWidgetItem(_LABEL.get(key, key), names)
            item.setData(role, key)
            item.setToolTip("Flat (0 dB)" if key == "Flat" else key)
            if key == current:
                names.setCurrentItem(item)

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
            p.setFont(ui_font(13, True))
            name = self.windowTitle()
            width = min(252, p.fontMetrics().horizontalAdvance(name) + 2)
            box = QRect(6, 2, width, 26)
            draw_caption(p, box.translated(1, 1), name, "#124384", size=13, stretch=100)
            draw_caption(p, box, name, "#ffffff", size=13, stretch=100)


def choose_preset(w):
    if existing := getattr(w, "preset_window", None):
        existing.raise_()
        existing.activateWindow()
        return
    dialog = w.preset_window = PresetDialog(w)
    dialog.show()
    dialog.names.setFocus()


class ToolClose(QAbstractButton):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.clicked.connect(parent.close)

    def paintEvent(self, event):
        with QPainter(self) as p:
            prepare(p, self.parent().w.colors)
            p.scale(self.width() / 13, self.height() / 12)
            window_button(p, "Hide", 1, 0, self.isDown(), self.underMouse() or self.hasFocus())


def tool_titlebar(p, width, title):
    """Keep translated names and the title ornament clear of the close button."""
    sheet = "window/titlebar.png"
    blit(p, sheet, 0, 0, 0, 0, 10, 18)
    blit(p, sheet, 10, 0, 10, 0, 10, 18, dw=width - 20)
    blit(p, sheet, width - 10, 0, 43, 0, 10, 18)
    name = title.upper()
    p.setFont(ui_font(12, True))
    center = width // 2
    half = min(center - 21, (p.fontMetrics().horizontalAdvance(name) + 1) // 2 + 2)
    for x, end in ((5, center - half - 3), (center + half + 3, width - 20)):
        if end - x < 11:
            continue
        cap = min(10, (end - x - 1) // 2)
        blit(p, sheet, x, 4, 0, 100, 10, 9, dw=cap)
        blit(p, sheet, x + cap, 4, 10, 100, 10, 9, dw=end - x - 2 * cap)
        blit(p, sheet, end - cap, 4, 43, 100, 10, 9, dw=cap)
    rect = QRect(center - half, 0, 2 * half, 17)
    ink = color(p.modern_groups, "TitlebarText", "#ffffff")
    draw_caption(p, rect.translated(1, 1), name, "#101a2d", size=12, stretch=100)
    draw_caption(p, rect, name, ink, size=12, stretch=100)


class Cover(PlayerDialog):
    """Resizable, tray-aware artwork with an optional Library selection."""

    def __init__(self, w, selection=False):
        super().__init__(w, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.w = w
        self.selection = selection
        self.preview = modern_covers.Preview(w, self)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        area = self.work_area()
        self.scale = min(w.desk.scale if w.desk else 1, area.width() / 164, area.height() / 164)
        self.close_btn = ToolClose(self)
        self.drag_origin = self.resize_origin = None
        self.setMouseTracking(True)
        self.setMinimumSize(round(107 * self.scale), round(86 * self.scale))
        self.resize(round(164 * self.scale), round(164 * self.scale))
        self.poll = QTimer(self)
        self.poll.setInterval(350)
        self.poll.timeout.connect(self.refresh)
        w.table.selectionModel().currentChanged.connect(self.refresh)
        self.key = None

    def current(self):
        w = self.w
        # The menu follows playback unless a track is focused in Local
        # Media. Clicking a thumbnail also opens the first visible result.
        if (
            w.desk
            and w.desk.panels["library"].isVisible()
            and (self.selection or w.view == "Library")
        ):
            row = w.table.currentIndex().row()
            if self.selection and row < 0:
                row = 0
            if 0 <= row < len(w.visible):
                i = w.visible[row]
                rows = w.collection()
                if i < len(rows):
                    return rows[i]
        return w.src

    def refresh(self):
        if not self.isVisible() or self.w.shutting_down:
            return
        w = self.w
        src = self.current()
        self.preview.select(src)
        key = (src, w.s["lang"], tuple(w.colors or ()), w.art.art.cacheKey())
        if key != self.key:
            self.key = key
            self.setWindowTitle(title(w, "Album Art"))
            self.close_btn.setAccessibleName(w.t("Close"))
            self.close_btn.setToolTip(w.t("Close"))
            info = w.lookup.get(src) or basic_info(src) if src else {}
            caption = " — ".join(
                filter(None, (info.get("artist"), info.get("album") or info.get("title")))
            )
            self.setToolTip(caption)
            self.setAccessibleDescription(caption)
            self.update()

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()
        self.poll.start()

    def hideEvent(self, event):
        self.poll.stop()
        self.preview.select(None)
        super().hideEvent(event)

    def done(self, result):
        if self.w.album_window is self:
            self.w.album_window = None
        super().done(result)

    def resizeEvent(self, event):
        z = self.scale
        self.close_btn.setGeometry(
            self.width() - round(17 * z), round(4 * z), round(13 * z), round(12 * z)
        )
        self.grip = QRect(
            self.width() - round(16 * z),
            self.height() - round(16 * z),
            round(16 * z),
            round(16 * z),
        )
        super().resizeEvent(event)

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return
        if self.grip.contains(event.position().toPoint()):
            if not self.windowHandle().startSystemResize(Qt.Edge.RightEdge | Qt.Edge.BottomEdge):
                self.resize_origin = (event.globalPosition().toPoint(), self.size())
        elif not self.windowHandle().startSystemMove():
            self.drag_origin = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event):
        mouse = event.globalPosition().toPoint()
        if event.buttons() & Qt.MouseButton.LeftButton:
            if self.drag_origin is not None:
                self.move(mouse - self.drag_origin)
            elif self.resize_origin:
                point, size = self.resize_origin
                self.resize(
                    size.width() + mouse.x() - point.x(), size.height() + mouse.y() - point.y()
                )
        else:
            self.setCursor(
                Qt.CursorShape.SizeFDiagCursor
                if self.grip.contains(event.position().toPoint())
                else Qt.CursorShape.ArrowCursor
            )

    def mouseReleaseEvent(self, event):
        self.drag_origin = self.resize_origin = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            area = self.work_area()
            side = round((320 if self.width() <= 170 * self.scale else 164) * self.scale)
            side = min(area.width(), area.height(), side)
            self.resize(side, side)

    def paintEvent(self, event):
        z = self.scale
        width, height = round(self.width() / z), round(self.height() / z)
        with QPainter(self) as p:
            prepare(p, self.w.colors)
            p.scale(self.width() / width, self.height() / height)
            tool_titlebar(p, width, self.windowTitle())
            library_frame(p, width, height)
            modern_covers.paint(
                p, QRect(6, 23, width - 12, height - 33), self.preview.pixmap, self.w.colors
            )


def album(w, *, selection=False):
    if existing := getattr(w, "album_window", None):
        if not selection:
            existing.close()
            return
        existing.selection = True
        existing.refresh()
        existing.raise_()
        existing.activateWindow()
    elif not w.shutting_down:
        w.album_window = Cover(w, selection)
        w.album_window.show()
