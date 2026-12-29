"""Reorder one-off requests without editing the playlist or changing playback."""

from PyQt6.QtCore import QAbstractListModel, Qt
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import QCheckBox, QListView, QPushButton

from dialogs import PlayerDialog
from widgets import box, label


def show_requests(w):
    dialog = getattr(w, "request_dialog", None)
    if dialog is None:
        dialog = w.request_dialog = RequestDialog(w)
        dialog.finished.connect(lambda: setattr(w, "request_dialog", None))
        dialog.open()
    else:
        dialog.raise_()
        dialog.activateWindow()
    return dialog


class Pending(QAbstractListModel):
    def __init__(self, player, parent):
        super().__init__(parent)
        self.player = player
        self.rows = []

    def rowCount(self, parent=None):
        return 0 if parent is not None and parent.isValid() else len(self.rows)

    def data(self, index, role):
        if (
            not index.isValid()
            or index.row() >= len(self.rows)
            or role not in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole)
        ):
            return None
        i = self.rows[index.row()]
        if i < len(self.player.queue):
            return f"[{index.row() + 1}]  {i + 1}.  {self.player.entry_title(i, queue=True)}"
        return None

    def reload(self):
        self.beginResetModel()
        self.rows = self.player.requests.pending.copy()
        self.endResetModel()


class RequestDialog(PlayerDialog):
    def __init__(self, player):
        super().__init__(player.jump_dialog or player)
        self.player = player
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setProperty("settingsFields", True)
        self.resize(490, 395)
        t = player.t
        self.setWindowTitle(t("Requests"))
        layout = box(self, True, 10, 14)
        top = box()
        top.addWidget(label(self.windowTitle(), "brand"))
        top.addStretch()
        self.count = label()
        top.addWidget(self.count)
        layout.addLayout(top)
        self.list = QListView()
        self.list.setAccessibleName(self.windowTitle())
        self.list.setUniformItemSizes(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.model = Pending(player, self)
        self.list.setModel(self.model)
        self.list.selectionModel().currentChanged.connect(self.update_buttons)
        layout.addWidget(self.list)
        row = box()
        layout.addLayout(row)
        self.up = self.button(row, "Move up", lambda: self.shift(-1), "Alt+Up")
        self.down = self.button(row, "Move down", lambda: self.shift(1), "Alt+Down")
        row.addStretch()
        self.remove = self.button(row, "Remove", self.remove_current, "Delete")
        self.clear = self.button(row, "Clear", self.clear_all)
        for key, text in (
            ("request_q", "Use Q for requests instead of Play next"),
            ("request_middle", "Middle-click to toggle requests"),
            ("request_keep", "Keep matching requests when replacing the playlist"),
        ):
            check = QCheckBox(t(text))
            check.setObjectName(key)
            check.setChecked(player.s[key])
            check.toggled.connect(lambda value, name=key: self.option(name, value))
            layout.addWidget(check)
        bottom = box()
        bottom.addStretch()
        self.button(bottom, "Close", self.accept).setDefault(True)
        layout.addLayout(bottom)
        self.refresh()
        self.list.setFocus()

    def button(self, row, name, action, key=None):
        button = QPushButton(self.player.t(name))
        button.setObjectName("formAction")
        button.setAutoDefault(False)
        button.clicked.connect(action)
        if key:
            button.setToolTip(key)
            shortcut = QShortcut(QKeySequence(key), button)
            shortcut.setAutoRepeat(False)
            shortcut.activated.connect(button.click)
        row.addWidget(button)
        return button

    def option(self, key, value):
        self.player.s[key] = value
        self.player.dirty()

    def refresh(self):
        # A request can start playing while this dialog is open. Follow the
        # selected occurrence if it survives, otherwise select its neighbor.
        row = self.list.currentIndex().row()
        previous = self.model.rows[row] if row >= 0 else None
        self.model.reload()
        rows = self.model.rows
        if rows:
            row = rows.index(previous) if previous in rows else min(max(row, 0), len(rows) - 1)
            self.list.setCurrentIndex(self.model.index(row))
        self.count.setText(str(len(rows)) if rows else self.player.t("No requests"))
        self.update_buttons()

    def update_buttons(self):
        row = self.list.currentIndex().row()
        self.up.setEnabled(row > 0)
        self.down.setEnabled(0 <= row < len(self.model.rows) - 1)
        self.remove.setEnabled(row >= 0)
        self.clear.setEnabled(bool(self.model.rows))

    def selected_row(self):
        row = self.list.currentIndex().row()
        if self.model.rows != self.player.requests.pending:
            self.refresh()
            return None
        return row if 0 <= row < len(self.model.rows) else None

    def shift(self, delta):
        row = self.selected_row()
        if row is not None and self.player.requests.move(row, delta):
            self.player.requests_changed()

    def remove_current(self):
        row = self.selected_row()
        if row is not None and self.player.requests.remove([self.model.rows[row]]):
            self.player.requests_changed()

    def clear_all(self):
        self.player.requests.clear()
        self.player.requests_changed()
