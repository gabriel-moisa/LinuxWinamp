"""Find a queue entry without opening or reconfiguring the media library."""

from pathlib import Path
from time import monotonic

from PyQt6.QtCore import QAbstractListModel, QEvent, QModelIndex, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QDialog, QLineEdit, QListView, QPushButton

from player import search_key
from widgets import box, label


class Matches(QAbstractListModel):
    finished = pyqtSignal()

    def __init__(self, window, parent):
        super().__init__(parent)
        self.sources = window.queue.copy()
        self.lookup = window.lookup
        self.indices = range(len(self.sources))
        self.timer = QTimer(self)
        self.timer.setInterval(1)
        self.timer.timeout.connect(self.scan)

    def rowCount(self, parent=None):
        return 0 if parent is not None and parent.isValid() else len(self.indices)

    def data(self, index, role):
        if not index.isValid() or role not in (
            Qt.ItemDataRole.DisplayRole,
            Qt.ItemDataRole.ToolTipRole,
        ):
            return None
        i = self.indices[index.row()]
        src = self.sources[i]
        info = self.lookup.get(src, {})
        title = " — ".join(filter(None, (info.get("artist"), info.get("title"))))
        return f"{i + 1}.  {title or Path(src).name or src}"

    def search(self, text):
        self.timer.stop()
        self.words = search_key(text).split()
        self.beginResetModel()
        self.indices = [] if self.words else range(len(self.sources))
        self.cursor = 0
        if self.words:
            self.timer.start()
        self.endResetModel()
        if self.words:
            self.scan()

    def scan(self):
        # Keep typing and playback responsive even on a cold radio index.
        end = monotonic() + 0.004
        found = []
        while self.cursor < len(self.sources):
            i = self.cursor
            src = self.sources[i]
            text = self.lookup.search.get(src) or self.lookup.search_text(src)
            if all(word in text for word in self.words):
                found.append(i)
            self.cursor += 1
            if self.cursor % 128 == 0 and monotonic() >= end:
                break
        if self.cursor >= len(self.sources):
            self.timer.stop()
        if found:
            n = len(self.indices)
            self.beginInsertRows(QModelIndex(), n, n + len(found) - 1)
            self.indices.extend(found)
            self.endInsertRows()
        elif not self.timer.isActive():
            self.finished.emit()


class JumpDialog(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.player = window
        self.setWindowTitle(window.t("Jump to track"))
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.resize(510, 365)
        layout = box(self, True, 10, 14)
        top = box()
        top.addWidget(label(self.windowTitle(), "brand"))
        top.addStretch()
        self.count = label()
        top.addWidget(self.count)
        layout.addLayout(top)
        self.query = QLineEdit()
        self.query.setPlaceholderText(window.t("Search"))
        self.query.installEventFilter(self)
        layout.addWidget(self.query)
        self.results = QListView()
        self.results.setUniformItemSizes(True)
        self.results.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.model = Matches(window, self)
        self.results.setModel(self.model)
        layout.addWidget(self.results)
        bottom = box()
        bottom.addStretch()
        cancel = QPushButton(window.t("Cancel"))
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        self.play = QPushButton(window.t("Play"))
        self.play.setDefault(True)
        self.play.clicked.connect(self.accept)
        bottom.addWidget(cancel)
        bottom.addWidget(self.play)
        layout.addLayout(bottom)
        self.query.textChanged.connect(self.model.search)
        self.results.activated.connect(self.accept)
        self.model.rowsInserted.connect(self.sync)
        self.model.modelReset.connect(self.sync)
        self.model.finished.connect(self.sync)
        self.sync()
        self.query.setFocus()

    def sync(self):
        n = self.model.rowCount()
        self.play.setEnabled(bool(n))
        self.count.setText(
            f"{n} / {len(self.model.sources)}"
            if n
            else "…"
            if self.model.timer.isActive()
            else self.player.t("No results")
        )
        if n and not self.results.currentIndex().isValid():
            self.results.setCurrentIndex(self.model.index(0))

    def eventFilter(self, obj, event):
        if (
            obj is self.query
            and event.type() == QEvent.Type.KeyPress
            and event.key() in (Qt.Key.Key_Down, Qt.Key.Key_Up)
        ):
            delta = 1 if event.key() == Qt.Key.Key_Down else -1
            row = max(0, min(self.model.rowCount() - 1, self.results.currentIndex().row() + delta))
            self.results.setCurrentIndex(self.model.index(row))
            return True
        return super().eventFilter(obj, event)

    def accept(self):
        row = self.results.currentIndex().row()
        if row < 0 or row >= len(self.model.indices):
            return
        i = self.model.indices[row]
        w = self.player
        if i < len(w.queue) and w.queue[i] == self.model.sources[i]:
            w.shuffle_order.reset()
            w.start(i)
        super().accept()
