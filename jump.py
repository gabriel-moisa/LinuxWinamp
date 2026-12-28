"""Find a queue entry without opening or reconfiguring the media library."""

import re
from pathlib import Path
from time import monotonic

from PyQt6.QtCore import QAbstractListModel, QEvent, QModelIndex, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut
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
        self.previous = ""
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
        query = search_key(text).strip()
        # Narrow a completed result set only. The previous scan can still
        # be in progress when another character is typed.
        narrow = self.previous and query.startswith(self.previous) and not self.timer.isActive()
        self.timer.stop()
        self.beginResetModel()
        self.candidates = self.indices if narrow else range(len(self.sources))
        self.previous = ""
        self.cursor = 0
        if not query:
            self.indices = range(len(self.sources))
        elif re.fullmatch(r"#[0-9]{1,9}", query):
            i = int(query[1:]) - 1
            self.indices = [i] if 0 <= i < len(self.sources) else []
        else:
            self.indices = []
            self.previous = query if not query.startswith("#") else ""
            self.words = query.split()
            self.timer.start()
        self.endResetModel()
        if self.timer.isActive():
            self.scan()

    def reload(self, queue, query):
        self.previous = ""
        self.sources = queue.copy()
        self.search(query)

    def scan(self):
        # Keep typing and playback responsive even on a cold radio index.
        end = monotonic() + 0.004
        found = []
        while self.cursor < len(self.candidates):
            i = self.candidates[self.cursor]
            src = self.sources[i]
            text = self.lookup.search.get(src) or self.lookup.search_text(src)
            if all(word in text for word in self.words):
                found.append(i)
            self.cursor += 1
            if self.cursor % 128 == 0 and monotonic() >= end:
                break
        if self.cursor >= len(self.candidates):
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
        self.query.setPlaceholderText(f"{window.t('Search')}  ·  #123")
        self.query.setClearButtonEnabled(True)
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
        self.next_up = QPushButton(window.t("Play next"))
        self.next_up.setAutoDefault(False)
        self.next_up.setToolTip("Ctrl+Enter")
        self.next_up.clicked.connect(self.enqueue)
        for key in ("Ctrl+Return", "Ctrl+Enter"):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setAutoRepeat(False)
            shortcut.activated.connect(self.enqueue)
        self.play = QPushButton(window.t("Play"))
        self.play.setObjectName("primary")
        self.play.setDefault(True)
        self.play.clicked.connect(self.accept)
        bottom.addWidget(cancel)
        bottom.addWidget(self.next_up)
        bottom.addWidget(self.play)
        layout.addLayout(bottom)
        self.query.textChanged.connect(self.model.search)
        self.results.activated.connect(self.accept)
        self.model.rowsInserted.connect(self.sync)
        self.model.modelReset.connect(self.sync)
        self.model.finished.connect(self.sync)
        self.results.selectionModel().currentChanged.connect(self.update_actions)
        self.sync()
        if 0 <= window.index < len(self.model.sources):
            self.results.setCurrentIndex(self.model.index(window.index))
        self.query.setFocus()

    def sync(self):
        n = self.model.rowCount()
        self.update_actions()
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

    def update_actions(self):
        row = self.results.currentIndex().row()
        valid = 0 <= row < len(self.model.indices)
        self.play.setEnabled(valid)
        self.next_up.setEnabled(valid and self.model.indices[row] != self.player.index)

    def enqueue(self):
        if self.next_up.isEnabled():
            self.choose(True)

    def accept(self):
        self.choose(False)

    def choose(self, next_up):
        row = self.results.currentIndex().row()
        if row < 0 or row >= len(self.model.indices):
            return
        i = self.model.indices[row]
        w = self.player
        if i >= len(w.queue) or w.queue[i] != self.model.sources[i]:
            self.model.reload(w.queue, self.query.text())
            self.count.setText(w.t("List changed. Try again."))
            return
        if next_up:
            w.enqueue([i], True, queue=True)
            w.show_notice(
                w.t("Play next")
                + " · "
                + self.model.data(self.model.index(row), Qt.ItemDataRole.DisplayRole)
            )
        else:
            w.shuffle_order.reset()
            w.start(i)
        super().accept()
