"""Navigation for the Modern Silver media library."""

from PyQt6.QtCore import QRect, QSignalBlocker, QSize, Qt
from PyQt6.QtWidgets import QAbstractItemView, QTreeWidget, QTreeWidgetItem

from themes import blend
from widgets import icon

_MEDIA = (
    ("audio", "Audio", "music-2"),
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


def style():
    """Additional rules for the shared controls, appended once by Classic."""
    return """
        QFrame#card QHeaderView::section {
            background:qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #f6f7fb, stop:1 #c0c6d3);
            color:#101829; padding:2px 5px; border-right:1px solid #687286;
            border-bottom:1px solid #37435b;
        }
        QFrame#card QLineEdit, QFrame#card QComboBox, QFrame#card QPushButton {
            border-radius:1px;
        }
    """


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
        self.setExpandsOnDoubleClick(False)
        self.setMouseTracking(True)
        self.itemClicked.connect(self.choose)

    def rebuild(self, panel):
        w = self.w
        ui = panel.desk.ui
        font = max(10, min(16, round(8.5 * panel.scale)))
        signature = (font, w.s["lang"], tuple(w.s["smart_views"]), ui["text"], ui["bg"])
        if self.signature == signature:
            return
        self.signature = signature
        self.setAccessibleName(w.t("Library"))
        self.setIconSize(QSize(font, font))
        self.setIndentation(max(8, round(font * 0.72)))
        self.setStyleSheet(
            f"""
            QTreeWidget#modernNavigation {{
                background: {ui["bg"]}; color: {ui["text"]};
                border: 0; border-right: 2px solid #aeb8cc;
                font-family: "Liberation Sans"; font-size: {font}px; outline: none;
            }}
            QTreeWidget::item {{
                height: {font + 5}px; padding: 0 1px;
            }}
            QTreeWidget::item:hover {{
                background: {blend(ui["bg"], ui["text"], 0.14)};
            }}
            QTreeWidget::item:selected {{
                color: {ui["text"]}; background: {blend(ui["bg"], ui["text"], 0.32)};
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

        library = add("Library", w.t("Library"), "library")
        for kind, label, image in _MEDIA:
            add(("kind", kind), w.t(label), image, library)
        for label, image in _PRESETS:
            add(("preset", label), w.t(label), image, library)
        for name in w.s["smart_views"]:
            add(("saved", name), name, "list-filter", library)
        library.setExpanded(True)
        for key, image in _TABS:
            add(key, w.t(key), image)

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


def restore(panel):
    if hasattr(panel, "navigation"):
        panel.navigation.hide()
        panel.w.search.setMaximumWidth(panel.navigation.search_limit)
        for button in panel.w.tabs.values():
            button.show()


def arrange(panel):
    w, z = panel.w, panel.scale
    bounds = QRect(
        round(5 * z),
        round(27 * z),
        panel.width() - 2 * round(5 * z),
        max(1, panel.height() - round(33 * z)),
    )
    width = round(min(bounds.width() * 0.22, 122 * z))
    if panel.shaded or width < 100 or bounds.width() - width < 420:
        restore(panel)
    else:
        if not hasattr(panel, "navigation"):
            panel.navigation = _Navigation(panel)
        for button in w.tabs.values():
            button.hide()
        w.search.setMaximumWidth(bounds.width())
        panel.navigation.setGeometry(bounds.x(), bounds.y(), width, bounds.height())
        panel.navigation.show()
        bounds.setLeft(bounds.left() + width)
        sync(panel)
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
