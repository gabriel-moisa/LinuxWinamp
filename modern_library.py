"""Navigation for the Modern Silver media library."""

from PyQt6.QtCore import (
    QAbstractTableModel,
    QEvent,
    QObject,
    QRect,
    QRectF,
    QSignalBlocker,
    QSize,
    Qt,
)
from PyQt6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSizePolicy,
    QStyle,
    QStyleOptionSlider,
    QTreeView,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

import modern_covers
from columns import FIELDS
from library_meta import format_title
from media import basic_info
from modern_art import PALETTES, blit, color, contrast, library_frame, prepare
from modern_controls import theme_hover
from player import clock
from themes import blend
from ui_graphics import FAMILY, symbol, ui_font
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
    hover, hover_ink = theme_hover(colors)
    return {
        "frame": frame,
        "frame_text": contrast(frame, text) if colors else text,
        "bg": bg,
        "text": text,
        "accent": contrast(bg, accent),
        "alternate": blend(bg, text, 0.06),
        "rule": blend(bg, text, 0.09),
        "header": header,
        "header_text": contrast(header, "#000000"),
        "selected": selected,
        "selected_text": contrast(selected, text) if colors else text,
        "row_hover": blend(bg, hover, 0.16),
        "row_ink": contrast(blend(bg, hover, 0.16), text),
        "hover": hover,
        "hover_ink": hover_ink,
    }


def draw(panel):
    """The Library frame uses a five-pixel top edge and a ten-pixel bottom."""
    p, w, h = panel.p, panel.logical_width, panel.logical_height
    library_frame(p, w, h, top=35)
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
    QHeaderView::section:enabled:hover:!pressed {
        background:%(hover)s; color:%(hover_ink)s;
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
    QScrollBar::handle:enabled:hover:!pressed {background:%(hover)s;}
"""


def style(colors=None):
    """Additional rules for the shared controls, appended once by Classic."""
    return (
        _HEADER
        + """
        QFrame#card QWidget {font-family:"%(family)s";}
        QFrame#card QTableView, QFrame#card QTreeView, QFrame#card QLineEdit {
            background:%(bg)s; color:%(text)s; border:1px solid #151d2b;
            border-bottom-color:#ccd0d9; border-right-color:#ccd0d9;
            selection-color:%(selected_text)s; selection-background-color:%(selected)s; border-radius:0;
        }
        QFrame#card QTableView::item, QFrame#card QTreeView::item {
            padding:0 2px; border-bottom:1px solid %(rule)s;
        }
        QFrame#card QTableView::item:enabled:hover:!selected, QFrame#card QTreeView::item:enabled:hover:!selected {
            background:%(row_hover)s; color:%(row_ink)s;
        }
        QFrame#card QTreeView {alternate-background-color:%(alternate)s; outline:0;}
        QFrame#card #modernInfo {background:%(bg)s; border:1px solid #ccd0d9;}
        QFrame#card QLabel#modernTitle {
            background:%(selected)s; color:%(selected_text)s; padding:1px 5px; font-weight:bold;
        }
        QFrame#card QLabel#modernLine {color:%(text)s; padding:0 4px;}
        QFrame#card QLabel#modernTag {color:%(text)s; padding-left:3px; font-weight:bold;}
        QFrame#card #modernTechnical {border-left:1px solid %(selected)s;}
        QFrame#card QPushButton#silverAction {
            background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #f6f7fb,stop:1 #c0c6d3);
            color:#000000; border:1px solid #1b2030; border-radius:0; padding:0 5px;
        }
        QFrame#card QPushButton#silverAction[iconOnly="true"] {padding:0;}
        QFrame#card QPushButton#silverAction:disabled {color:#707887;}
        QFrame#card QPushButton#silverAction:checked {background:#aeb8cb;}
        QFrame#card QPushButton:enabled:hover:!pressed,
        QFrame#card QPushButton#silverAction:enabled:hover:!pressed,
        QFrame#card QComboBox:enabled:hover:!on {
            background:%(hover)s; color:%(hover_ink)s;
        }
        QFrame#card QPushButton#silverAction:pressed {background:#aeb8cb;}
        QFrame#card QPushButton#silverAction:focus {border:1px dotted #131c2c;}
        QFrame#card QLineEdit {padding:0 3px;}
        QFrame#card QLabel#minor, QFrame#card QLabel#silverSearch {color:%(frame_text)s;}
        QFrame#card QLineEdit:focus {border-color:#ccd0d9;}
        QFrame#card QComboBox, QFrame#card QPushButton {border-radius:1px;}
    """
    ) % dict(_palette(colors), family=FAMILY)


def _view_icon(image, ui, size):
    """A folded silver page with the Smart View's own symbol."""
    sheet = QPixmap(2 * size, 2 * size)
    sheet.setDevicePixelRatio(2)
    sheet.fill(Qt.GlobalColor.transparent)
    with QPainter(sheet) as p:
        p.scale(size / 16, size / 16)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        gradient = QLinearGradient(2, 1, 10, 14)
        gradient.setColorAt(0, QColor("#e6edf9"))
        gradient.setColorAt(1, QColor("#768db4"))
        p.setPen(QPen(QColor("#243860"), 0.8))
        p.setBrush(gradient)
        p.drawRoundedRect(1, 1, 11, 14, 1, 1)
        p.fillRect(8, 1, 4, 4, QColor("#6883a8"))
        p.setPen(QColor("#ffffff"))
        p.drawLine(8, 1, 12, 5)
        p.setBrush(QColor(ui["bg"]))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(5, 6, 11, 10, 2, 2)
        icon(image, ui["text"]).paint(p, QRect(5, 6, 11, 10))
    return QIcon(sheet)


class _Navigation(QTreeWidget):
    def __init__(self, panel):
        super().__init__(panel)
        self.w = panel.w
        self.search_limit = self.w.search.maximumWidth()
        self.signature = None
        self.setObjectName("modernNavigation")
        self.setHeaderHidden(True)
        self.setUniformRowHeights(True)
        self.header().setStretchLastSection(False)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.setExpandsOnDoubleClick(False)
        self.setMouseTracking(True)
        self.itemClicked.connect(self.clicked_item)

    def rebuild(self, panel):
        w = self.w
        font = max(11, min(17, round(10.5 * panel.scale)))
        signature = (font, w.s["lang"], tuple(w.s["smart_views"]), tuple(w.colors or ()))
        if self.signature == signature:
            return
        self.signature = signature
        ui = _palette(w.colors)
        self.setAccessibleName(w.t("Library"))
        self.setIconSize(QSize(font + 2, font + 2))
        self.setIndentation(max(8, font - 3))
        self.setFont(ui_font(font))
        self.setStyleSheet(
            _HEADER % ui
            + f"""
            QTreeWidget#modernNavigation {{
                background: {ui["bg"]}; color: {ui["text"]};
                border: 1px solid #141b2b; border-bottom-color:#ccd0d9; border-right-color:#ccd0d9;
                font-family: "{FAMILY}"; font-size: {font}px; outline: none;
            }}
            QTreeWidget::item {{
                height: {round(font * 1.6)}px; padding: 0 1px;
            }}
            QTreeWidget::item:enabled:hover:!selected {{
                background: {ui["hover"]}; color: {ui["hover_ink"]};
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
            smart = isinstance(key, tuple) and key[0] in ("preset", "saved")
            item.setIcon(0, _view_icon(image, ui, font + 2) if smart else icon(image, ui["text"]))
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
        # Fit built-in labels without trimming. Long user-defined names can
        # still be read with horizontal scrolling or their plain-text tooltip.
        self.ensurePolished()
        self.setColumnWidth(0, self.sizeHintForColumn(0) + 2)
        self.preferred_width = self.columnWidth(0) + self.verticalScrollBar().sizeHint().width() + 2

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
        if not w.s["remember_searches"]:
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


_ALBUMS = {
    "en": "Albums",
    "ro": "Albume",
    "de": "Alben",
    "es": "Álbumes",
    "fr": "Albums",
    "it": "Album",
    "pt": "Álbuns",
    "ru": "Альбомы",
    "zh": "专辑",
    "ja": "アルバム",
    "ar": "الألبومات",
    "hi": "एल्बम",
}


class _Choices(QAbstractTableModel):
    """Show counts against the same source choices as the shared filter bar."""

    def __init__(self, field, bar, view):
        super().__init__(view)
        self.field = field
        self.combo = bar.combos[field]
        self.bar = bar
        self.choices = None
        self.headers = ()
        self.order = []
        self.sort_column = 0
        self.reverse = False

    def rowCount(self, parent=None):
        return 0 if parent is not None and parent.isValid() else len(self.order)

    def columnCount(self, parent=None):
        return 0 if parent is not None and parent.isValid() else 3

    def headerData(self, section, orientation, role):
        if (
            orientation == Qt.Orientation.Horizontal
            and role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole)
            and section < len(self.headers)
        ):
            return self.headers[section]

    def data(self, index, role):
        if index.isValid() and role in (
            Qt.ItemDataRole.DisplayRole,
            Qt.ItemDataRole.AccessibleTextRole,
            Qt.ItemDataRole.ToolTipRole,
        ):
            return str(self.rows[self.order[index.row()]][index.column()])

    def stale(self, query):
        # LibraryBar replaces this list only when the parent filter, locale,
        # source order or indexed metadata change. Playback sync is frequent.
        return self.choices is not self.bar.choices[self.field] or self.query != query

    def rebuild(self, hits, query):
        bar, field = self.bar, self.field
        w = bar.player
        artists = field == "artist"
        self.headers = (
            (w.t("Artist"), _ALBUMS[w.s["lang"]], w.t("Tracks"))
            if artists
            else (w.t("Album"), w.t("Tracks"), "Year" if w.s["lang"] == "en" else w.t("Date"))
        )
        self.choices = bar.choices[field]
        self.query = query
        # The parent level already includes media, genre and Smart View
        # constraints. Keeping it independent of the current selection makes
        # sibling counts useful when browsing from one artist to the next.
        indices = bar.levels["genre" if artists else "artist"][1]
        data = w.lookup.data
        totals, groups = {}, {}
        albums = set()
        tracks = 0
        for i in indices:
            if hits is not None and i not in hits:
                continue
            entry = data.get(bar.rows[i]) or {}
            key = (entry.get(field) or "").strip()
            totals[key] = totals.get(key, 0) + 1
            tracks += 1
            if artists:
                album = (entry.get("album") or "").strip()
                if album:
                    albums.add(album)
                    groups.setdefault(key, set()).add(album)
            else:
                year = (entry.get("date") or "")[:4]
                if year.isdigit():
                    groups[key] = year if groups.get(key, year) == year else "—"
        count = len(totals) - int("" in totals)
        if w.s["lang"] == "en":
            noun = field if count == 1 else field + "s"
            label = f"All ({count} {noun})"
        else:
            label = f"{self.combo.itemText(0)} ({count})"
        self.rows = [(label, len(albums), tracks) if artists else (label, tracks, "")]
        for key in self.choices[1:]:
            label = key or w.t("Unknown")
            n = totals.get(key, 0)
            self.rows.append(
                (label, len(groups.get(key, ())), n) if artists else (label, n, groups.get(key, ""))
            )

    def reorder(self):
        # The first row always clears the filter. All other source indices
        # stay tied to the combo, including after a numeric sort.
        self.order = list(range(1, len(self.rows)))
        if self.sort_column:
            self.order.sort(key=lambda i: self.rows[i][self.sort_column], reverse=self.reverse)
        elif self.reverse:
            self.order.reverse()
        self.order.insert(0, 0)
        self.positions = {source: row for row, source in enumerate(self.order)}


class _Browser(QTreeView):
    def __init__(self, field, bar, parent):
        super().__init__(parent)
        self.setObjectName("modernBrowser")
        self.setRootIsDecorated(False)
        self.setUniformRowHeights(True)
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setModel(_Choices(field, bar, self))
        self.selectionModel().currentChanged.connect(self.choose)
        header = self.header()
        header.setSectionsClickable(True)
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setSortIndicator(0, Qt.SortOrder.AscendingOrder)
        header.setSortIndicatorShown(True)
        header.sortIndicatorChanged.connect(self.sort_changed)

    def choose(self, index):
        if index.isValid():
            model = self.model()
            model.combo.setCurrentIndex(model.order[index.row()])

    def sort_changed(self, section, order):
        model = self.model()
        model.sort_column = section
        model.reverse = order == Qt.SortOrder.DescendingOrder
        if model.choices is not None:
            self.sync(resort=True)

    def sync(self, hits=None, query="", *, resort=False):
        model = self.model()
        with QSignalBlocker(self.selectionModel()):
            if resort or model.stale(query):
                model.beginResetModel()
                if not resort:
                    model.rebuild(hits, query)
                model.reorder()
                model.endResetModel()
                self.setAccessibleName(model.headers[0])
            row = model.positions.get(model.combo.currentIndex(), 0)
            if self.currentIndex().row() != row:
                self.setCurrentIndex(model.index(row, 0))
        metrics = self.header().fontMetrics()
        for col in (1, 2):
            pad = 26 if col == model.sort_column else 14
            width = max(
                metrics.horizontalAdvance(model.headers[col]) + pad,
                metrics.horizontalAdvance("88888") + 12,
            )
            if self.columnWidth(col) != width:
                self.setColumnWidth(col, width)


class _Thumbnail(QAbstractButton):
    def __init__(self, w):
        super().__init__()
        self.w = w
        self.preview = modern_covers.Preview(w, self)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.clicked.connect(self.enlarge)

    def enlarge(self):
        from modern_tools import album

        album(self.w, selection=True)

    def paintEvent(self, event):
        with QPainter(self) as p:
            modern_covers.paint(p, self.rect(), self.preview.pixmap, self.w.colors)
            if self.underMouse() and self.isEnabled() and not self.isDown():
                p.setPen(QPen(QColor(theme_hover(self.w.colors)[0]), 2))
                p.drawRect(self.rect().adjusted(1, 1, -1, -1))
            elif self.hasFocus() or self.underMouse():
                p.setPen(QColor("#ccd8ed"))
                p.drawRect(self.rect().adjusted(0, 0, -1, -1))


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
        self.tools = []
        for image, action in (
            ("panels-top-left", self.toggle_info),
            ("list-filter", self.toggle_filters),
            ("columns", w.choose_columns),
        ):
            tool = button(action)
            tool.setProperty("iconOnly", True)
            tool.setIcon(icon(image, "#171b25"))
            tool.setCheckable(image != "columns")
            self.tools.append(tool)
        self.panes = QWidget(panel)
        row = QHBoxLayout(self.panes)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(5)
        self.browsers = {
            field: _Browser(field, w.library_bar, self.panes) for field in ("artist", "album")
        }
        row.addWidget(self.browsers["artist"], 1)
        self.albums = QVBoxLayout()
        self.albums.setSpacing(1)
        self.albums.addWidget(self.browsers["album"], 1)
        row.addLayout(self.albums, 1)

        self.scrollbars = [
            bar
            for view in (w.table, panel.navigation, *self.browsers.values())
            for bar in (view.horizontalScrollBar(), view.verticalScrollBar())
        ]
        self.scroll_hover = None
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
        self.cover = _Thumbnail(w)
        body.addWidget(self.cover)
        self.technical = QFrame()
        self.technical.setObjectName("modernTechnical")
        self.tags = {}
        self.duration = Elided("modernLine")
        self.format = Elided("modernLine")
        self.bitrate = Elided("modernLine")
        for parent, items in (
            (None, (("Artist", self.artist), ("Album", self.album), ("Genre", self.track))),
            (
                self.technical,
                (("Time", self.duration), ("Format", self.format), ("Bitrate", self.bitrate)),
            ),
        ):
            grid = QGridLayout(parent)
            grid.setContentsMargins(2, 1, 2, 1)
            grid.setSpacing(1)
            grid.setColumnStretch(1, 1)
            for row, (name, value) in enumerate(items):
                tag = self.tags[name] = QLabel()
                tag.setObjectName("modernTag")
                grid.addWidget(tag, row, 0)
                grid.addWidget(value, row, 1)
            if parent is None:
                body.addLayout(grid, 3)
            else:
                body.addWidget(parent, 2)
        w.table.selectionModel().currentChanged.connect(self.update_info)
        w.table.selectionModel().selectionChanged.connect(self.update_actions)

    def eventFilter(self, bar, event):
        if event.type() in (QEvent.Type.HoverEnter, QEvent.Type.HoverMove):
            self.scroll_hover = (bar, event.position().toPoint())
        elif event.type() == QEvent.Type.HoverLeave:
            self.scroll_hover = None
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
        point = None
        if (
            self.scroll_hover
            and self.scroll_hover[0] is bar
            and bar.isEnabled()
            and not bar.isSliderDown()
            and not QApplication.mouseButtons()
        ):
            point = self.scroll_hover[1]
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
                hot = point is not None and area.contains(point)
                if hot:
                    fill, ink = theme_hover(self.w.colors)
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
                        QColor(fill) if hot else stops,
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
                elif hot:
                    back, forward = ("up", "down") if vertical else ("left", "right")
                    direction = forward if part == sc.SC_ScrollBarAddLine else back
                    painter.fillRect(area.adjusted(1, 1, -1, -1), QColor(fill))
                    symbol(painter, "chevron-" + direction, QRectF(area).center(), 10, ink)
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
        for tool in self.tools:
            self.top.insertWidget(self.top.indexOf(w.search), tool)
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
        self.cover.preview.select(None)
        for bar in self.scrollbars:
            bar.removeEventFilter(self)
        self.scroll_hover = None
        w = self.w
        self.order_columns(self.original_order)
        self.beside_albums = False
        self.library.hide()
        for widget in (
            *self.tools,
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
                    ("Browse album covers", w.library_bar.browse),
                    ("Library preferences", w.library_bar.preferences),
                    w.library_bar.picker.submenu,
                    lambda menu: w.request_menu(menu, w.selected()),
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
            self.cover.preview.select(None)
            return
        idx = w.table.currentIndex().row()
        rows = w.collection()
        i = w.visible[idx if 0 <= idx < len(w.visible) else 0]
        if i >= len(rows):
            self.cover.preview.select(None)
            return
        src = rows[i]
        # Never inspect a file or contact a station while scrolling.
        info = w.lookup.get(src) or basic_info(src)
        if title := w.entry_override(i):
            info = {**info, "title": title}
        self.title.show_text(format_title(w.s, src, info) or info["title"])
        self.artist.show_text(info.get("artist") or "—")
        self.album.show_text(info.get("album") or "—")
        self.track.show_text(info.get("genre") or "—")
        self.duration.show_text(clock(info["length"]) if info.get("length") else "—")
        self.format.show_text(info.get("fmt") or "—")
        self.bitrate.show_text(f"{info['bitrate']} kbps" if info.get("bitrate") else "—")
        self.cover.preview.select(src)
        self.cover.setToolTip(self.title.full)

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
        for button in self.tools:
            button.setFixedSize(height + 6, height)
            button.setIconSize(QSize(height - 4, height - 4))
        self.play.setMinimumWidth(round(52 * z))
        self.enqueue.setMinimumWidth(round(52 * z))
        self.library.setFont(ui_font(font))
        ui = _palette(w.colors)
        self.library.setStyleSheet(
            f"QPushButton {{font: {font}px '{FAMILY}';color:black;border:1px solid #151d2b;"
            "border-radius:0;background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #ffffff,stop:1 #c1c8d6);padding:0;}"
            f"QPushButton:enabled:hover:!pressed{{background:{ui['hover']};color:{ui['hover_ink']};}}"
            "QPushButton:pressed{background:#bac7df;}"
        )
        self.library.setGeometry(bounds.x(), bounds.bottom() + 1 - height, width, height)
        self.panel.navigation.setGeometry(
            bounds.x(), bounds.y(), width, bounds.height() - height - gap
        )
        bounds.setLeft(bounds.left() + width + round(13 * z))
        bounds.adjust(0, 1, -round(4 * z), 0)
        w.table.verticalHeader().setMinimumSectionSize(font + 3)
        w.table.verticalHeader().setDefaultSectionSize(font + 3)
        self.rail = blend(ui["bg"], "#000000", 0.48)
        w.empty.setStyleSheet(
            "background:{bg};color:{text};border:1px solid {header};".format(**ui)
        )
        self.panes.setFixedHeight(min(round(137 * z), round(bounds.height() * 0.4)))
        self.detail_height = min(8 * font + 6, round(bounds.height() * 0.33))
        self.compact_height = 4 * font + 6
        self.wide = bounds.width() >= 44 * font and self.panes.height() >= 10 * font + 6
        self.room = bounds.height() >= 15 * font + 60
        self.short = bounds.height() < 180
        if self.short:
            self.layout.setSpacing(1)
        w.library_bar.reset.setFixedHeight(height)

    def sync(self):
        from modern_menus import title

        w = self.w
        library = w.view == "Library"
        browser = (
            library
            and self.room
            and w.library_bar.values["kind"] == "audio"
            and not w.waiting_search
        )
        clear, enqueue, show, hide, filters = _LABELS[w.s["lang"]]
        self.search_label.setText(w.t("Search"))
        w.search.setPlaceholderText("")
        self.library.setText(w.t("Library"))
        self.clear.setText(clear)
        self.play.setText(w.t("Play"))
        self.enqueue.setText(enqueue)
        self.info.setText(hide if self.show_info else show)
        self.cover.setAccessibleName(title(w, "Album Art"))
        for name, tag in self.tags.items():
            tag.setText(w.t(name))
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
            query = w.search.text().strip()
            hits = None
            for pane in self.browsers.values():
                model = pane.model()
                if query and hits is None and model.stale(query):
                    bar = w.library_bar
                    if bar.values["artist"] is None and bar.values["album"] is None:
                        hits = set(w.visible)
                    else:
                        hits = set(w.lookup.filter_rows(bar.rows, query)[0])
                pane.sync(hits, query)
        # On Audio the album list shares its column with compact details.
        # Keep the same metadata view when moving back to Local Media.
        beside = browser and self.wide
        self.details.setFixedHeight(self.compact_height if beside else self.detail_height)
        self.cover.setFixedWidth(
            self.compact_height - 2
            if beside
            else self.detail_height - self.title.sizeHint().height() - 3
        )
        self.title.setVisible(not beside)
        self.technical.setVisible(not beside)
        if beside != self.beside_albums:
            self.beside_albums = beside
            if beside:
                self.albums.addWidget(self.details)
            else:
                self.layout.addWidget(self.details)
        detail = self.room and (not browser or beside) and bool(w.visible)
        for tool, label in zip(
            self.tools, (self.info.text(), filters, w.t("Columns")), strict=True
        ):
            tool.setAccessibleName(label)
            tool.setToolTip(label)
            tool.setVisible(browser)
        self.tools[0].setEnabled(detail)
        self.tools[0].setChecked(self.show_info and detail)
        self.tools[1].setChecked(self.filters)
        self.info.setVisible(detail and not browser)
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
        panel.navigation.rebuild(panel)
        width = min(
            max(width, panel.navigation.preferred_width),
            bounds.width() - round(17 * z) - 480,
            # A wider system fallback such as DejaVu Sans needs room for
            # "Recently Modified" and the scrollbar at the default width.
            round(bounds.width() * 0.27),
        )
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
