"""Navigation for the Modern Silver media library."""

from PyQt6.QtCore import QEvent, QIdentityProxyModel, QObject, QRect, QSignalBlocker, QSize, Qt
from PyQt6.QtGui import QColor, QLinearGradient, QPainter
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStyle,
    QStyleOptionSlider,
    QTreeView,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from columns import FIELDS
from media import basic_info
from modern_art import PALETTES, blit, color, contrast, prepare
from themes import blend
from widgets import Elided, icon

_MEDIA = (
    ("audio", "Audio", "volume-2"),
    ("video", "Video", "list-video"),
    ("stream", "Streams", "radio"),
)
_PRESETS = (
    ("Most played", "audio-lines"),
    ("Recently added", "circle-plus"),
    ("Recently played", "history"),
    ("Never played", "disc-3"),
    ("Unrated", "heart"),
    ("Liked but overlooked", "list-filter"),
)
_TABS = (
    ("Playlists", "list-end"),
    ("Favorites", "heart"),
    ("History", "history"),
    ("Queue", "list-music"),
)


def _palette(colors):
    frame, bg, text, accent = colors or ("#7f8795", "#1c3d7d", "#ffffff", "#bbd2ff")
    groups = PALETTES.get(tuple(colors), {}) if colors else {}
    header = (
        color(groups, "Backgrounds", "#ccd0d9")
        if groups or not colors
        else blend(frame, "#ffffff", 0.42)
    )
    text = contrast(bg, text)
    selected = color(groups, "ListSelBackground", "#6788c9")
    if colors and ("ListSelBackground" not in groups or selected == bg):
        selected = blend(bg, accent if accent != bg else text, 0.36)
    return {
        "frame": frame,
        "frame_text": contrast(frame, text) if colors else text,
        "bg": bg,
        "text": text,
        "accent": contrast(bg, accent),
        "alternate": blend(bg, text, 0.06),
        "header": header,
        "header_text": contrast(header, "#000000"),
        "selected": selected,
        "selected_text": contrast(selected, text) if colors else text,
    }


def draw(panel):
    """The Library frame uses a five-pixel top edge and a ten-pixel bottom."""
    p, w, h = panel.p, panel.logical_width, panel.logical_height
    sheet = "window/mlwindow.png"
    for x, sx, bx, bsx in ((0, 0, 0, 0), (w - 6, 58, w - 20, 44)):
        blit(p, sheet, x, 35, sx, 0, 6, 5)
        blit(p, sheet, x, 40, sx, 5, 6, 5, dh=h - 85)
        blit(p, sheet, bx, h - 52, bsx, 16, 20, 52)
    blit(p, sheet, 6, 35, 20, 0, 10, 5, dw=w - 12)
    blit(p, sheet, 20, h - 10, 30, 58, 10, 10, dw=w - 40)
    ui = _palette(panel.w.colors)
    p.fillRect(6, 40, w - 12, h - 50, QColor(ui["frame"]))
    if hasattr(panel, "navigation") and not panel.navigation.isHidden():
        x = round((panel.navigation.geometry().right() + 1) / panel.scale) + 6
        p.fillRect(x, 40, 1, h - 50, QColor(ui["header"]))


_HEADER = """
    QHeaderView::section {
        background:%(header)s; color:%(header_text)s; font-weight:normal;
        padding:1px 5px; border:1px solid #f6f6f8;
        border-right-color:#161a22; border-bottom-color:#161a22;
    }
    QScrollBar:vertical {width:13px; margin:17px 0;}
    QScrollBar::sub-line:vertical {height:17px; subcontrol-position:top; subcontrol-origin:margin;}
    QScrollBar::add-line:vertical {height:17px; subcontrol-position:bottom; subcontrol-origin:margin;}
    QScrollBar::sub-line:horizontal {width:17px; subcontrol-position:left; subcontrol-origin:margin;}
    QScrollBar::add-line:horizontal {width:17px; subcontrol-position:right; subcontrol-origin:margin;}
    QScrollBar:horizontal {height:13px; margin:0 17px;}
    QScrollBar::handle {
        background:#ccd0d9; border:1px solid white;
        border-bottom-color:#596272; border-right-color:#596272; border-radius:0;
    }
"""


def style(colors=None):
    """Additional rules for the shared controls, appended once by Classic."""
    return (
        _HEADER
        + """
        QFrame#card QWidget {font-family:"Liberation Sans";}
        QFrame#card QTableView, QFrame#card QTreeView, QFrame#card QLineEdit {
            background:%(bg)s; color:%(text)s; border:1px solid #151d2b;
            border-bottom-color:#ccd0d9; border-right-color:#ccd0d9;
            selection-color:%(selected_text)s; selection-background-color:%(selected)s; border-radius:0;
        }
        QFrame#card QTableView::item {padding:0 3px;}
        QFrame#card QTreeView {alternate-background-color:%(alternate)s; outline:0;}
        QFrame#card QTreeView::item {padding:0 3px;}
        QFrame#card #modernInfo {background:%(bg)s; border:1px solid #ccd0d9;}
        QFrame#card QLabel#modernTitle {background:%(selected)s; color:%(selected_text)s; padding:1px 5px;}
        QFrame#card QLabel#modernLine {color:%(text)s; padding:0 4px;}
        QFrame#card QPushButton#silverAction {
            background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #f6f7fb,stop:1 #c0c6d3);
            color:#000000; border:1px solid #1b2030; border-radius:0; padding:0 5px;
        }
        QFrame#card QPushButton#silverAction:disabled {color:#707887;}
        QFrame#card QPushButton#silverAction:hover {background:#ffffff;}
        QFrame#card QPushButton#silverAction:pressed {background:#aeb8cb;}
        QFrame#card QPushButton#silverAction:focus {border:1px dotted #131c2c;}
        QFrame#card QLineEdit {padding:0 3px;}
        QFrame#card QLabel#minor, QFrame#card QLabel#silverSearch {color:%(frame_text)s;}
        QFrame#card QLineEdit:focus {border-color:#ccd0d9;}
        QFrame#card QComboBox, QFrame#card QPushButton {border-radius:1px;}
    """
    ) % _palette(colors)


class _Navigation(QTreeWidget):
    def __init__(self, panel):
        super().__init__(panel)
        self.w = panel.w
        self.search_limit = self.w.search.maximumWidth()
        self.signature = None
        self.setObjectName("modernNavigation")
        self.setHeaderHidden(True)
        self.setUniformRowHeights(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.setExpandsOnDoubleClick(False)
        self.setMouseTracking(True)
        self.itemClicked.connect(self.clicked_item)

    def rebuild(self, panel):
        w = self.w
        font = max(10, min(17, round(11 * panel.scale)))
        signature = (font, w.s["lang"], tuple(w.s["smart_views"]), tuple(w.colors or ()))
        if self.signature == signature:
            return
        self.signature = signature
        ui = _palette(w.colors)
        self.setAccessibleName(w.t("Library"))
        self.setIconSize(QSize(font + 2, font + 2))
        self.setIndentation(max(8, font - 2))
        self.setStyleSheet(
            _HEADER % ui
            + f"""
            QTreeWidget#modernNavigation {{
                background: {ui["bg"]}; color: {ui["text"]};
                border: 1px solid #141b2b; border-bottom-color:#ccd0d9; border-right-color:#ccd0d9;
                font-family: "Liberation Sans"; font-size: {font}px; outline: none;
            }}
            QTreeWidget::item {{
                height: {round(font * 1.6)}px; padding: 0 1px;
            }}
            QTreeWidget::item:hover {{
                background: {blend(ui["bg"], ui["text"], 0.14)};
            }}
            QTreeWidget::item:selected {{
                color: {ui["selected_text"]}; background: {ui["selected"]};
            }}
            QTreeWidget::item:selected:focus {{border: 1px dotted {ui["text"]};}}
            """
        )
        self.clear()
        self.links = {}

        def add(key, text, image, parent=None):
            item = QTreeWidgetItem(self if parent is None else parent)
            item.setIcon(0, icon(image, ui["text"]))
            item.setText(0, text)
            item.setToolTip(0, text)
            item.setData(0, Qt.ItemDataRole.UserRole, key)
            self.links[key] = item
            return item

        library = add(
            "Library", "Local Media" if w.s["lang"] == "en" else w.t("Library"), "library"
        )
        for kind, label, image in _MEDIA:
            add(("kind", kind), w.t(label), image, library)
        for label, image in _PRESETS:
            add(("preset", label), w.t(label), image, library)
        for name in w.s["smart_views"]:
            add(("saved", name), name, "list-filter", library)
        library.setExpanded(True)
        for key, image in _TABS:
            add(key, w.t(key), image)

    def clicked_item(self, item):
        if item is self.links["Library"]:
            # Selecting the root reveals its children. Clicking it again
            # folds the branch while leaving the full collection selected.
            same = self.w.view == "Library" and not self.w.filtered()
            item.setExpanded(not same or not item.isExpanded())
        self.choose(item)

    def choose(self, item):
        key = item.data(0, Qt.ItemDataRole.UserRole)
        w = self.w
        if key in w.tabs and key != "Library":
            w.switch(key)
            return
        bar = w.library_bar
        if key == "Library" or key[0] == "kind":
            # Leaving a Smart View must also release any media constraint
            # and stop its timer. Do not retain nested artist/album filters.
            if bar.picker.key:
                bar.clear()
            bar.values = dict.fromkeys(bar.values)
            bar.values["kind"] = None if key == "Library" else key[1]
            w.switch("Library")
            return
        # SmartPicker.use refreshes the entire collection. Select the target
        # before invoking it to avoid filtering a large library twice.
        w.view = "Library"
        with QSignalBlocker(w.search):
            w.search.clear()
        bar.picker.use(key)

    def keyPressEvent(self, event):
        current = self.currentItem()
        if current and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.choose(current)
            return
        super().keyPressEvent(event)
        if self.currentItem() and self.currentItem() is not current:
            self.choose(self.currentItem())


_LABELS = {
    "en": ("Clear Search", "Enqueue", "Show Info", "Hide Info", "Filters"),
    "ro": ("Șterge căutarea", "Adaugă în coadă", "Arată detalii", "Ascunde detalii", "Filtre"),
    "de": ("Suche löschen", "Einreihen", "Info anzeigen", "Info ausblenden", "Filter"),
    "es": ("Borrar búsqueda", "Encolar", "Mostrar info.", "Ocultar info.", "Filtros"),
    "fr": (
        "Effacer la recherche",
        "Ajouter à la file",
        "Afficher les infos",
        "Masquer les infos",
        "Filtres",
    ),
    "it": ("Cancella ricerca", "Accoda", "Mostra info", "Nascondi info", "Filtri"),
    "pt": ("Limpar pesquisa", "Enfileirar", "Mostrar info.", "Ocultar info.", "Filtros"),
    "ru": ("Очистить поиск", "В очередь", "Показать сведения", "Скрыть сведения", "Фильтры"),
    "zh": ("清除搜索", "加入队列", "显示信息", "隐藏信息", "筛选器"),
    "ja": ("検索をクリア", "キューに追加", "情報を表示", "情報を隠す", "フィルター"),
    "ar": ("مسح البحث", "إضافة للطابور", "عرض المعلومات", "إخفاء المعلومات", "عوامل التصفية"),
    "hi": ("खोज हटाएँ", "कतार में जोड़ें", "जानकारी दिखाएँ", "जानकारी छिपाएँ", "फ़िल्टर"),
}


class _Choices(QIdentityProxyModel):
    """Reuse the library's live, sorted choices without copying their contents."""

    def __init__(self, combo, view):
        super().__init__(view)
        self.combo = combo
        self.setSourceModel(combo.model())

    def headerData(self, section, orientation, role):
        if role == Qt.ItemDataRole.DisplayRole:
            return QObject.parent(self).accessibleName()


class _Browser(QTreeView):
    def __init__(self, combo, parent):
        super().__init__(parent)
        self.setObjectName("modernBrowser")
        self.setRootIsDecorated(False)
        self.setUniformRowHeights(True)
        self.setAlternatingRowColors(True)
        self.setModel(_Choices(combo, self))
        self.selectionModel().currentChanged.connect(self.choose)

    def choose(self, index):
        if index.isValid():
            self.model().combo.setCurrentIndex(index.row())

    def sync(self, label):
        combo = self.model().combo
        if self.accessibleName() != label:
            self.setAccessibleName(label)
            self.header().viewport().update()
        if self.currentIndex().row() != combo.currentIndex():
            with QSignalBlocker(self.selectionModel()):
                self.setCurrentIndex(self.model().index(combo.currentIndex(), 0))


class _Contents(QObject):
    """Add the navigation and action rows only while the silver layout has room."""

    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel
        self.w = w = panel.w
        self.active = self.filters = False
        self.show_info = True
        self.beside_albums = False
        self.layout = w.bottom.layout()
        self.top = self.layout.itemAt(0).layout()
        self.foot = self.layout.itemAt(self.layout.count() - 1).layout()
        self.extras = [
            layout.itemAt(i).widget()
            for layout in (self.top, self.foot)
            for i in range(layout.count())
            if isinstance(layout.itemAt(i).widget(), QPushButton)
        ]

        def button(callback):
            b = QPushButton(panel)
            b.setObjectName("silverAction")
            b.clicked.connect(callback)
            return b

        self.search_label = QLabel(panel)
        self.search_label.setObjectName("silverSearch")
        self.search_label.setBuddy(w.search)
        self.clear = button(self.clear_search)
        self.play = button(self.play_tracks)
        self.enqueue = button(self.enqueue_tracks)
        self.info = button(self.toggle_info)
        self.library = button(self.menu)
        self.panes = QWidget(panel)
        row = QHBoxLayout(self.panes)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(5)
        self.browsers = {}
        for field in ("artist", "album"):
            browser = _Browser(w.library_bar.combos[field], self.panes)
            row.addWidget(browser, 4 if field == "artist" else 3)
            self.browsers[field] = browser

        self.scrollbars = [
            bar
            for view in (w.table, panel.navigation, *self.browsers.values())
            for bar in (view.horizontalScrollBar(), view.verticalScrollBar())
        ]
        self.details = QFrame(panel)
        self.details.setObjectName("modernInfo")
        box = QVBoxLayout(self.details)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        self.title = Elided("modernTitle")
        self.artist = Elided("modernLine")
        self.album = Elided("modernLine")
        self.track = Elided("modernLine")
        box.addWidget(self.title)
        body = QHBoxLayout()
        body.setSpacing(3)
        box.addLayout(body, 3)
        self.cover = QLabel()
        self.cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover_key = None
        body.addWidget(self.cover)
        metadata = QVBoxLayout()
        metadata.setSpacing(0)
        body.addLayout(metadata, 1)
        for field in (self.artist, self.album, self.track):
            metadata.addWidget(field)
        w.table.selectionModel().currentChanged.connect(self.update_info)
        w.table.selectionModel().selectionChanged.connect(self.update_actions)

    def eventFilter(self, bar, event):
        if event.type() != QEvent.Type.Paint:
            return False
        # Keep Qt's range, mouse capture and page/line targets. Only change
        # the pixels in the style's own subcontrol rectangles.
        option = QStyleOptionSlider()
        option.initFrom(bar)
        option.orientation = bar.orientation()
        option.minimum, option.maximum = bar.minimum(), bar.maximum()
        option.sliderPosition = option.sliderValue = bar.value()
        option.pageStep = bar.pageStep()
        vertical = option.orientation == Qt.Orientation.Vertical
        sheet = "window/scrollbars.png"
        sc = QStyle.SubControl
        parts = (sc.SC_ScrollBarSubLine, sc.SC_ScrollBarAddLine, sc.SC_ScrollBarSlider)
        with QPainter(bar) as painter:
            prepare(painter, self.w.colors)
            painter.fillRect(bar.rect(), QColor(self.rail))
            for part in parts:
                area = bar.style().subControlRect(
                    QStyle.ComplexControl.CC_ScrollBar, option, part, bar
                )
                if area.isEmpty():
                    continue
                x, y, width, height = area.getRect()
                if part == sc.SC_ScrollBarSlider:
                    if option.maximum == option.minimum:
                        continue
                    stops = QLinearGradient(
                        0, 0, width if vertical else 0, 0 if vertical else height
                    )
                    stops.setColorAt(0, QColor("#f9faff"))
                    stops.setColorAt(1, QColor("#909baf" if bar.isSliderDown() else "#c4ccda"))
                    painter.fillRect(
                        area.adjusted(1, 0, -1, 0) if vertical else area.adjusted(0, 1, 0, -1),
                        stops,
                    )
                    blit(
                        painter,
                        "window/scrollgrips.png",
                        x + width // 2 - 3,
                        y + height // 2 - 4,
                        0 if vertical else 7,
                        0,
                        6 if vertical else 8,
                        8 if vertical else 6,
                    )
                elif vertical:
                    blit(
                        painter,
                        sheet,
                        x,
                        y,
                        60,
                        26 if part == sc.SC_ScrollBarAddLine else 0,
                        13,
                        17,
                        dw=width,
                        dh=height,
                    )
                else:
                    blit(
                        painter,
                        sheet,
                        x,
                        y,
                        26 if part == sc.SC_ScrollBarAddLine else 0,
                        110,
                        17,
                        13,
                        dw=width,
                        dh=height,
                    )
        return True

    def install(self):
        if self.active:
            return
        self.active = True
        for bar in self.scrollbars:
            bar.installEventFilter(self)
        w = self.w
        self.minimum = w.table.verticalHeader().minimumSectionSize()
        header = w.table.horizontalHeader()
        self.original_order = [header.logicalIndex(i) for i in range(header.count())]
        self.top.insertWidget(self.top.indexOf(w.search), self.search_label)
        self.top.addWidget(self.clear)
        self.foot.insertWidget(0, self.play)
        self.foot.insertWidget(1, self.enqueue)
        self.foot.addWidget(self.info)
        self.layout.insertWidget(1, self.panes)
        self.layout.addWidget(self.details)
        for widget in self.extras:
            widget.hide()
        for widget in (self.library, self.play, self.enqueue, self.search_label, self.clear):
            widget.show()
        w.search.setClearButtonEnabled(False)
        w.search_icon.setVisible(False)

    def order_columns(self, order):
        # Move only the visible presentation. Sorting and selection still use
        # logical model indices, and hidden fields retain their configuration.
        header = self.w.table.horizontalHeader()
        for target, logical in enumerate(order):
            source = header.visualIndex(logical)
            if source != target:
                header.moveSection(source, target)

    def restore(self):
        if not self.active:
            return
        self.active = False
        for bar in self.scrollbars:
            bar.removeEventFilter(self)
        w = self.w
        self.order_columns(self.original_order)
        self.beside_albums = False
        self.library.hide()
        for widget in (
            self.play,
            self.enqueue,
            self.info,
            self.search_label,
            self.clear,
            self.panes,
            self.details,
        ):
            widget.hide()
            widget.setParent(self.panel)
        for widget in self.extras:
            widget.show()
        w.empty.setStyleSheet("")
        w.search.setClearButtonEnabled(True)
        w.search.setPlaceholderText(w.t("Search"))
        w.search_icon.setVisible(True)
        w.library_bar.setVisible(w.view == "Library")
        w.library_bar.picker.setVisible(w.view == "Library")
        w.table.verticalHeader().setMinimumSectionSize(self.minimum)
        self.panel.desk.styled = None

    def clear_search(self):
        self.w.search.clear()
        self.w.search.setFocus()

    def play_tracks(self):
        w = self.w
        if not w.visible:
            return
        selected = w.selected()
        if w.view == "Queue":
            w.activate((selected or w.visible)[0])
        elif not selected and w.view == "Library":
            w.play_results()
        else:
            rows, indices = w.collection(), selected or w.visible
            w.play_rows([rows[i] for i in indices], 0, titles=w.copy_titles(indices))

    def enqueue_tracks(self):
        w = self.w
        indices = w.selected() or ([] if w.view == "Queue" else w.visible)
        if indices:
            w.enqueue(indices)

    def menu(self):
        w = self.w
        items = [
            w.library_import_menu,
            ("Watched folders", w.watch_folders),
            ("Folder", w.folder),
            ("Save playlist", w.export, "Ctrl+S"),
            ("Remove", w.remove_selected, "Del"),
            None,
            ("Columns", w.choose_columns),
            ("Sort", w.list_menu),
        ]
        if w.view == "Library":
            items.extend(
                [
                    (_LABELS[w.s["lang"]][4], self.toggle_filters, "", self.filters),
                    w.library_bar.picker.submenu,
                ]
            )
        w.menu(items, self.library)

    def toggle_filters(self):
        self.filters = not self.filters
        self.sync()

    def toggle_info(self):
        self.show_info = not self.show_info
        self.sync()

    def update_actions(self):
        if self.active:
            w = self.w
            self.play.setEnabled(bool(w.visible))
            self.enqueue.setEnabled(
                bool(w.visible) and (w.view != "Queue" or w.table.selectionModel().hasSelection())
            )

    def update_info(self):
        w = self.w
        if not self.active or self.details.isHidden() or not w.visible:
            return
        idx = w.table.currentIndex().row()
        rows = w.collection()
        i = w.visible[idx if 0 <= idx < len(w.visible) else 0]
        if i >= len(rows):
            return
        src = rows[i]
        # Never inspect a file or contact a station while scrolling.
        info = w.lookup.get(src) or basic_info(src)
        self.title.show_text(w.entry_override(i) or info["title"])
        self.artist.show_text(w.t("Artist") + "   " + (info.get("artist") or "—"))
        self.album.show_text(w.t("Album") + "   " + (info.get("album") or "—"))
        attrs = (info.get("genre"), info.get("date"), info.get("fmt"))
        self.track.show_text("   ·   ".join(str(item) for item in attrs if item))
        cover = w.art.art if src == w.src else None
        size = self.cover.width() - 6
        key = (cover.cacheKey() if cover else 0, size)
        if key != self.cover_key:
            self.cover_key = key
            pixmap = (
                cover.scaled(
                    size,
                    size,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                if cover and not cover.isNull()
                else w.windowIcon().pixmap(size, size)
            )
            self.cover.setPixmap(pixmap)

    def resize(self, bounds, width):
        self.install()
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(3)
        w = self.w
        z = self.panel.scale
        font = max(11, min(16, round(10 * z)))
        height = max(18, font + 6)
        gap = max(3, round(4 * z))
        w.search.setMaximumWidth(bounds.width())
        w.search.setFixedHeight(height)
        for button in (self.clear, self.play, self.enqueue, self.info):
            button.setFixedHeight(height)
        self.play.setMinimumWidth(round(52 * z))
        self.enqueue.setMinimumWidth(round(52 * z))
        self.library.setStyleSheet(
            f"QPushButton {{font: {font}px 'Liberation Sans';color:black;border:1px solid #151d2b;"
            "border-radius:0;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #ffffff,stop:1 #c1c8d6);padding:0;}"
            "QPushButton:hover{background:#ffffff;} QPushButton:pressed{background:#bac7df;}"
        )
        self.library.setGeometry(bounds.x(), bounds.bottom() + 1 - height, width, height)
        self.panel.navigation.setGeometry(
            bounds.x(), bounds.y(), width, bounds.height() - height - gap
        )
        bounds.setLeft(bounds.left() + width + round(13 * z))
        bounds.adjust(0, 1, -round(4 * z), 0)
        w.table.verticalHeader().setMinimumSectionSize(font + 3)
        w.table.verticalHeader().setDefaultSectionSize(font + 3)
        ui = _palette(w.colors)
        self.rail = blend(ui["bg"], "#000000", 0.48)
        self.cover.setStyleSheet("background:" + blend(ui["bg"], "#000000", 0.24) + ";")
        w.empty.setStyleSheet(
            "background:{bg};color:{text};border:1px solid {header};".format(**ui)
        )
        self.panes.setFixedHeight(min(round(120 * z), round(bounds.height() * 0.37)))
        self.detail_height = max(78, 6 * font + 12)
        self.cover.setFixedWidth(self.detail_height - font - 7)
        self.wide = bounds.width() >= round(570 * z)
        self.room = bounds.height() >= 15 * font + 60
        self.short = bounds.height() < 180
        if self.short:
            self.layout.setSpacing(1)
        w.library_bar.reset.setFixedHeight(height)

    def sync(self):
        w = self.w
        library = w.view == "Library"
        browser = library and self.room and w.library_bar.values["kind"] == "audio"
        clear, enqueue, show, hide, _ = _LABELS[w.s["lang"]]
        self.search_label.setText(w.t("Search"))
        w.search.setPlaceholderText("")
        self.library.setText(w.t("Library"))
        self.clear.setText(clear)
        self.play.setText(w.t("Play"))
        self.enqueue.setText(enqueue)
        self.info.setText(hide if self.show_info else show)
        self.update_actions()
        w.library_bar.setVisible(library and self.filters)
        w.library_bar.picker.setVisible(library and self.filters and not self.short)
        self.panes.setVisible(browser)
        if library:
            first = (
                ("artist", "album", "tracknumber", "title", "length", "genre")
                if browser
                else ("artist", "title", "album", "length", "tracknumber")
            )
            self.order_columns([FIELDS.index(field) for field in first])
        else:
            self.order_columns(self.original_order)
        if browser:
            for field, pane in self.browsers.items():
                pane.sync(w.t(field.capitalize()))
        # On the wide Audio layout the cover and metadata live beside the
        # linked album list. Reuse the same view to follow keyboard selection.
        beside = browser and self.wide
        self.details.setFixedHeight(self.panes.height() if beside else self.detail_height)
        if beside != self.beside_albums:
            self.beside_albums = beside
            if beside:
                self.panes.layout().addWidget(self.details, 5)
            else:
                self.layout.addWidget(self.details)
        detail = self.room and (not browser or beside) and bool(w.visible)
        self.info.setVisible(detail)
        self.details.setVisible(detail and self.show_info)
        self.update_info()


def restore(panel):
    if hasattr(panel, "navigation"):
        panel.contents.restore()
        panel.navigation.hide()
        panel.w.search.setMaximumWidth(panel.navigation.search_limit)
        for button in panel.w.tabs.values():
            button.show()


def arrange(panel):
    w, z = panel.w, panel.scale
    bounds = QRect(
        round(6 * z),
        round(40 * z),
        panel.width() - 2 * round(6 * z),
        max(1, panel.height() - round(50 * z)),
    )
    width = round(min(bounds.width() * 0.19, 130 * z))
    if panel.shaded or width < 100 or bounds.width() - width - round(17 * z) < 480:
        restore(panel)
        panel.desk.style_library()
        w.bottom.layout().setContentsMargins(2, 1, 2, 1)
        w.bottom.layout().setSpacing(1)
        w.table.verticalHeader().setDefaultSectionSize(18)
    else:
        if not hasattr(panel, "navigation"):
            panel.navigation = _Navigation(panel)
            panel.contents = _Contents(panel)
        panel.contents.resize(bounds, width)
        panel.navigation.show()
        sync(panel)
    ui = _palette(w.colors)
    w.table.model().muted = QColor(ui["text"])
    w.table.model().accent = QColor(ui["accent"])
    w.bottom.setGeometry(bounds)
    w.bottom.setVisible(not panel.shaded)


def sync(panel):
    if not hasattr(panel, "navigation") or panel.navigation.isHidden():
        return
    nav, w = panel.navigation, panel.w
    nav.rebuild(panel)
    key = w.view
    if key == "Library":
        bar = w.library_bar
        kind = bar.values["kind"]
        key = bar.picker.key or (("kind", kind) if kind else "Library")
    item = nav.links.get(key, nav.links["Library"])
    if item is not nav.currentItem():
        nav.setCurrentItem(item)
        nav.scrollToItem(item)
    panel.contents.sync()
