"""Find a queue entry without opening or reconfiguring the media library."""

import re
from bisect import bisect_left
from time import monotonic

from PyQt6.QtCore import QAbstractListModel, QEvent, QModelIndex, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import QLineEdit, QPushButton, QTableView

from dialogs import PlayerDialog
from player import search_key
from request_dialog import show_requests
from widgets import TrackTable, box, label


class Matches(QAbstractListModel):
    batch_ready = pyqtSignal()

    def __init__(self, window, parent):
        super().__init__(parent)
        self.player = window
        self.sources = window.queue.copy()
        self.lookup = window.lookup
        self.indices = range(len(self.sources))
        self.previous = ""
        self.revision = self.lookup.search_revision
        self.timer = QTimer(self)
        self.timer.setInterval(1)
        self.timer.timeout.connect(self.scan)

    def rowCount(self, parent=None):
        return 0 if parent is not None and parent.isValid() else len(self.indices)

    def data(self, index, role):
        if (
            not index.isValid()
            or index.row() >= len(self.indices)
            or role not in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole)
        ):
            return None
        i = self.indices[index.row()]
        if i >= len(self.player.queue) or self.player.queue[i] != self.sources[i]:
            return None
        number = self.player.requests.number(i)
        badge = f"[{number}]  " if number else ""
        return f"{badge}{i + 1}.  {self.player.entry_title(i, queue=True)}"

    def search(self, text):
        query = search_key(text).strip()
        # Narrow a completed result set only. The previous scan can still
        # be in progress when another character is typed.
        # Metadata can arrive between two keystrokes while a library is loading.
        narrow = (
            self.previous
            and query.startswith(self.previous)
            and not self.timer.isActive()
            and self.revision == self.lookup.search_revision
        )
        self.revision = self.lookup.search_revision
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
            # Check the longest word first. Most rows fail this single check.
            self.first, *self.rest = sorted(query.split(), key=len, reverse=True)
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
        sources, candidates = self.sources, self.candidates
        cached, build = self.lookup.search.get, self.lookup.search_text
        titles = self.player.entry_titles(queue=True)
        first, rest = self.first, self.rest
        found = []
        while self.cursor < len(candidates):
            stop = min(self.cursor + 128, len(candidates))
            for i in candidates[self.cursor : stop]:
                src = sources[i]
                text = cached(src) or build(src)
                # Overrides belong to one occurrence. Never cache one against
                # the source shared by every other copy of the same track.
                if titles and str(i) in titles:
                    text += " " + search_key(self.player.entry_override(i, queue=True))
                if first not in text:
                    continue
                for word in rest:
                    if word not in text:
                        break
                else:
                    found.append(i)
            self.cursor = stop
            if monotonic() >= end:
                break
        if self.cursor >= len(self.candidates):
            self.timer.stop()
        if found:
            n = len(self.indices)
            self.beginInsertRows(QModelIndex(), n, n + len(found) - 1)
            self.indices.extend(found)
            self.endInsertRows()
        if found or not self.timer.isActive():
            self.batch_ready.emit()


class JumpDialog(PlayerDialog):
    def __init__(self, window):
        super().__init__(window)
        self.player = window
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.resize(560, 365)
        layout = box(self, True, 10, 14)
        top = box()
        self.heading = label("", "brand")
        top.addWidget(self.heading)
        top.addStretch()
        self.count = label()
        top.addWidget(self.count)
        self.manage = QPushButton()
        self.manage.setAutoDefault(False)
        self.manage.clicked.connect(lambda: show_requests(self.player))
        top.addWidget(self.manage)
        layout.addLayout(top)
        self.query = QLineEdit()
        self.query.setClearButtonEnabled(True)
        layout.addWidget(self.query)
        # A single fixed-height column goes straight to the current track.
        # QListView asks Python about every preceding row during layout.
        self.results = TrackTable()
        self.results.setObjectName("jumpResults")
        self.results.setSelectionMode(QTableView.SelectionMode.SingleSelection)
        self.results.horizontalHeader().hide()
        self.results.horizontalHeader().setStretchLastSection(True)
        self.results.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.model = Matches(window, self)
        self.results.setModel(self.model)
        self.query.installEventFilter(self)
        self.results.installEventFilter(self)
        self.viewport = self.results.viewport()
        self.viewport.installEventFilter(self)
        layout.addWidget(self.results)
        bottom = box()
        self.reveal = QPushButton()
        self.reveal.setAutoDefault(False)
        self.reveal.clicked.connect(self.show_in_playlist)
        bottom.addWidget(self.reveal)
        self.request = QPushButton()
        self.request.setAutoDefault(False)
        self.request.clicked.connect(self.toggle_request)
        bottom.addWidget(self.request)
        bottom.addStretch()
        self.cancel = QPushButton()
        self.cancel.setAutoDefault(False)
        self.cancel.clicked.connect(self.reject)
        self.next_up = QPushButton()
        self.next_up.setAutoDefault(False)
        self.next_up.setToolTip("Ctrl+Enter")
        self.next_up.clicked.connect(self.enqueue)
        for key in ("Ctrl+Return", "Ctrl+Enter"):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setAutoRepeat(False)
            shortcut.activated.connect(self.enqueue)
        self.play = QPushButton()
        self.play.setObjectName("primary")
        self.play.setDefault(True)
        self.play.clicked.connect(self.accept)
        bottom.addWidget(self.cancel)
        bottom.addWidget(self.next_up)
        bottom.addWidget(self.play)
        layout.addLayout(bottom)
        self.pending_action = None
        self.restore_index = None
        self.query.textChanged.connect(self.search)
        self.results.activated.connect(self.accept)
        self.model.modelReset.connect(self.sync)
        self.model.batch_ready.connect(self.sync)
        self.results.selectionModel().currentChanged.connect(self.update_actions)
        self.translate_controls()
        self.sync()
        if 0 <= window.index < len(self.model.sources):
            self.results.setCurrentIndex(self.model.index(window.index))
        self.query.setFocus()

    def translate_controls(self):
        t = self.player.t
        self.setWindowTitle(t("Jump to track"))
        self.heading.setText(self.windowTitle())
        self.query.setAccessibleName(t("Search"))
        self.query.setPlaceholderText(f"{t('Search')}  ·  #123")
        self.results.setAccessibleName(t("Queue"))
        self.cancel.setText(t("Cancel"))
        self.reveal.setText(t("Show in playlist"))
        # Reserve both labels before the window manager positions this dialog.
        # Growing it on the first request can push Play past the right edge.
        self.request.setText(t("Remove request"))
        self.request.setMinimumWidth(self.request.sizeHint().width())
        self.request.setToolTip(t("Alt+click"))
        self.next_up.setText(t("Play next"))
        self.play.setText(t("Play"))
        self.refresh_requests()
        if not self.model.rowCount() and not self.model.timer.isActive():
            self.count.setText(t("No results"))

    def search(self, text):
        self.pending_action = None
        self.restore_index = None
        self.model.search(text)

    def refresh_requests(self):
        total = len(self.player.requests.pending)
        self.manage.setText(self.player.t("Requests") + (f" ({total})" if total else ""))
        self.results.viewport().update()
        self.update_actions()

    def refresh_queue(self):
        model, queue = self.model, self.player.queue
        changed = model.sources != queue
        if not changed:
            if model.revision == model.lookup.search_revision:
                return
            if not self.query.text().strip():
                model.revision = model.lookup.search_revision
                self.results.viewport().update()
                return
        row = self.results.currentIndex().row()
        if 0 <= row < len(model.indices):
            self.restore_index = model.indices[row]
        if changed:
            # Never apply a pending Enter to a different queue. Preserve an
            # exact occurrence when the scanner only appended more entries.
            self.pending_action = None
            i = self.restore_index
            if i is not None and (i >= len(queue) or queue[i] != model.sources[i]):
                self.restore_index = None
        model.reload(queue, self.query.text())

    def done(self, result):
        self.pending_action = None
        self.model.timer.stop()
        super().done(result)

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
        if self.restore_index is not None:
            row = bisect_left(self.model.indices, self.restore_index)
            if row < n and self.model.indices[row] == self.restore_index:
                self.results.setCurrentIndex(self.model.index(row))
            if row < n or not self.model.timer.isActive():
                self.restore_index = None
        if n and self.restore_index is None and not self.results.currentIndex().isValid():
            self.results.setCurrentIndex(self.model.index(0))

        if self.pending_action and (n or not self.model.timer.isActive()):
            action = self.pending_action
            self.pending_action = None
            if n:
                action()

    def eventFilter(self, obj, event):
        if (
            obj is self.viewport
            and event.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick)
            and self.player.request_click(event)
        ):
            index = self.results.indexAt(event.position().toPoint())
            if index.isValid() and event.type() == QEvent.Type.MouseButtonPress:
                self.results.setCurrentIndex(index)
                self.toggle_request()
            return True
        if (
            obj is self.results
            and event.type() == QEvent.Type.KeyPress
            and event.key() == Qt.Key.Key_Q
            and event.modifiers() == Qt.KeyboardModifier.NoModifier
        ):
            if not event.isAutoRepeat():
                if self.player.s["request_q"]:
                    self.toggle_request()
                else:
                    self.enqueue()
            return True
        if obj is not self.query or event.type() != QEvent.Type.KeyPress:
            return super().eventFilter(obj, event)
        key = event.key()
        if (
            key in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
            and event.modifiers()
            in (Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.KeypadModifier)
            and not self.model.rowCount()
            and self.model.timer.isActive()
        ):
            # Enter can arrive before the first match in a large, cold catalog.
            self.pending_action = self.accept
            return True
        if key in (Qt.Key.Key_Down, Qt.Key.Key_Up, Qt.Key.Key_PageDown, Qt.Key.Key_PageUp):
            delta = 1 if key in (Qt.Key.Key_Down, Qt.Key.Key_PageDown) else -1
            if key in (Qt.Key.Key_PageDown, Qt.Key.Key_PageUp):
                height = max(1, self.results.verticalHeader().defaultSectionSize())
                delta *= max(1, self.results.viewport().height() // height - 1)
            row = max(0, min(self.model.rowCount() - 1, self.results.currentIndex().row() + delta))
            self.results.setCurrentIndex(self.model.index(row))
            return True
        return super().eventFilter(obj, event)

    def update_actions(self):
        row = self.results.currentIndex().row()
        valid = 0 <= row < len(self.model.indices)
        if valid:
            self.restore_index = None
        self.play.setEnabled(valid)
        self.reveal.setEnabled(valid)
        self.request.setEnabled(valid)
        requested = valid and self.player.requests.number(self.model.indices[row])
        self.request.setText(self.player.t("Remove request" if requested else "Request"))
        self.next_up.setEnabled(valid and self.model.indices[row] != self.player.index)

    def enqueue(self):
        if self.next_up.isEnabled():
            self.choose(True)
        elif not self.model.rowCount() and self.model.timer.isActive():
            self.pending_action = self.enqueue

    def accept(self):
        self.choose(False)

    def selected_index(self):
        row = self.results.currentIndex().row()
        if row < 0 or row >= len(self.model.indices):
            return None
        i = self.model.indices[row]
        w = self.player
        if i >= len(w.queue) or w.queue[i] != self.model.sources[i]:
            self.model.reload(w.queue, self.query.text())
            self.count.setText(w.t("List changed. Try again."))
            return None
        return i

    def toggle_request(self):
        i = self.selected_index()
        if i is not None:
            self.player.toggle_requests([i])

    def show_in_playlist(self):
        i = self.selected_index()
        if i is not None:
            super().accept()
            self.player.reveal_queue_row(i)

    def choose(self, next_up):
        i = self.selected_index()
        if i is None:
            return
        w = self.player
        if next_up:
            title = self.results.currentIndex().data()
            w.enqueue([i], True, queue=True)
            w.show_notice(w.t("Play next") + " · " + title)
        else:
            w.shuffle_order.reset()
            w.start(i)
        super().accept()
