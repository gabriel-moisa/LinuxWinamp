"""Manage live requests and named snapshots without changing playback."""

from PyQt6.QtCore import QAbstractListModel, QSignalBlocker, Qt
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import QCheckBox, QComboBox, QInputDialog, QListView, QMessageBox, QPushButton

from dialogs import PlayerDialog
from request_files import RequestFiles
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
        self.missing = parent.files.missing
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
        if 0 <= i < len(self.player.queue):
            src = self.player.queue[i]
            title = self.player.entry_title(i, queue=True)
            if src in self.missing:
                title = f"{self.player.t('Missing')} · {title}"
            if role == Qt.ItemDataRole.ToolTipRole:
                return f"{title}\n{src}"
            return f"[{index.row() + 1}]  {i + 1}.  {title}"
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
        t = player.t
        self.setWindowTitle(t("Requests"))
        layout = box(self, True, 10, 14)
        top = box()
        top.addWidget(label(self.windowTitle(), "brand"))
        top.addStretch()
        self.count = label()
        top.addWidget(self.count)
        layout.addLayout(top)
        fields = box(self.scrollable_fields(), True, 10)
        saved = box()
        fields.addLayout(saved)
        self.saved = self.selector(saved, "Saved requests")
        self.saved.setPlaceholderText(t("Saved requests"))
        self.load = self.button(saved, "Load", self.load_list)
        self.save = self.button(saved, "Save as…", self.save_list)
        self.delete = self.button(saved, "Delete", self.delete_list)
        options = box()
        fields.addLayout(options)
        self.favorite = QCheckBox(t("Favorite"))
        options.addWidget(self.favorite)
        options.addStretch(1)
        options.addWidget(label(t("Load on startup")))
        self.startup = self.selector(options, "Load on startup")
        self.signature = None
        self.saved.currentIndexChanged.connect(self.update_saved)
        self.favorite.clicked.connect(self.toggle_favorite)
        self.startup.currentIndexChanged.connect(self.change_startup)
        self.files = RequestFiles(self, player, self.files_changed)
        self.list = QListView()
        self.list.setAccessibleName(self.windowTitle())
        self.list.setUniformItemSizes(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.model = Pending(player, self)
        self.list.setModel(self.model)
        self.list.selectionModel().currentChanged.connect(self.update_buttons)
        fields.addWidget(self.list, 1)
        row = box()
        fields.addLayout(row)
        self.up = self.button(row, "Move up", lambda: self.shift(-1), "Alt+Up")
        self.down = self.button(row, "Move down", lambda: self.shift(1), "Alt+Down")
        row.addStretch()
        self.locate = self.button(row, "Locate file", self.locate_current)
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
            fields.addWidget(check)
        bottom = box()
        self.message = label()
        bottom.addWidget(self.message)
        bottom.addStretch()
        self.button(bottom, "Close", self.accept).setDefault(True)
        layout.addLayout(bottom)
        self.refresh()
        self.fit_fields()
        self.list.setFocus()

    def selector(self, row, name):
        combo = QComboBox()
        combo.setAccessibleName(self.player.t(name))
        combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        combo.setMinimumContentsLength(16)
        row.addWidget(combo, 1)
        return combo

    def button(self, row, name, action, key=None):
        button = QPushButton(self.player.t(name))
        button.setObjectName("formAction")
        button.setAutoDefault(False)
        button.clicked.connect(action)
        if key:
            button.setToolTip(key)
            shortcut = QShortcut(QKeySequence(key), self.list)
            shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
            shortcut.setAutoRepeat(False)
            shortcut.activated.connect(button.click)
        row.addWidget(button)
        return button

    def option(self, key, value):
        self.player.s[key] = value
        self.player.dirty()

    def refresh_saved(self, selected=None):
        state = self.player.s
        lists = state["request_lists"]
        favorites = state["request_favorites"]
        startup = state["startup_requests"]
        signature = tuple(lists), tuple(favorites), startup
        if self.signature == signature and selected is None:
            return
        self.signature = signature
        selected = selected or self.saved.currentData() or startup
        with QSignalBlocker(self.saved), QSignalBlocker(self.startup):
            self.saved.clear()
            self.startup.clear()
            off = self.player.t("Off")
            self.startup.addItem(off, "")
            pinned = set(favorites)
            for name in [*favorites, *sorted(lists.keys() - pinned, key=str.casefold)]:
                title = f"★  {name}" if name in pinned else name
                self.saved.addItem(title, name)
                self.startup.addItem(f"“{title}”" if title == off else title, name)
            self.saved.setCurrentIndex(max(0, self.saved.findData(selected)))
            self.startup.setCurrentIndex(self.startup.findData(startup))
        self.startup.setEnabled(bool(lists))
        self.startup.setToolTip(startup)
        self.update_saved()

    def update_saved(self):
        name = self.saved.currentData()
        for control in (self.saved, self.load, self.delete, self.favorite):
            control.setEnabled(bool(name))
        self.saved.setToolTip(name or "")
        self.message.clear()
        self.favorite.setChecked(name in self.player.s["request_favorites"])

    def change_startup(self):
        self.option("startup_requests", self.startup.currentData())
        self.startup.setToolTip(self.startup.currentData())

    def toggle_favorite(self, checked):
        name = self.saved.currentData()
        favorites = self.player.s["request_favorites"]
        if checked:
            favorites.append(name)
        else:
            favorites.remove(name)
        self.player.dirty()
        self.refresh_saved(name)

    def confirm(self, key, name):
        buttons = QMessageBox.StandardButton
        return (
            QMessageBox.question(
                self,
                self.windowTitle(),
                f"{self.player.t(key)}\n{name}",
                buttons.Yes | buttons.No,
                buttons.No,
            )
            == buttons.Yes
        )

    def save_list(self):
        # A song may finish while the user is typing a name.
        entries = self.player.requests.snapshot()
        if not entries:
            return
        t = self.player.t
        name, ok = QInputDialog.getText(self, t("Saved requests"), t("Name"))
        if not ok:
            return
        name = name.strip()
        if not name or not name.isprintable():
            self.message.setText(t("Invalid name"))
            return
        lists = self.player.s["request_lists"]
        existing = next((key for key in lists if key.casefold() == name.casefold()), None)
        if existing:
            if not self.confirm("Replace saved requests?", existing):
                return
            name = existing
        lists[name] = entries
        self.player.dirty()
        self.refresh_saved(name)

    def load_list(self):
        entries = self.player.s["request_lists"].get(self.saved.currentData(), [])
        indices = self.player.requests.resolve(entries)
        if indices and self.player.requests.set_pending(indices):
            self.player.requests_changed()
        skipped = len(entries) - len(indices)
        self.message.setText(f"{self.player.t('Skipped')} · {skipped}" if skipped else "")

    def delete_list(self):
        name = self.saved.currentData()
        if not name or not self.confirm("Delete saved requests?", name):
            return
        state = self.player.s
        state["request_lists"].pop(name, None)
        if name in state["request_favorites"]:
            state["request_favorites"].remove(name)
        if state["startup_requests"] == name:
            state["startup_requests"] = ""
        self.player.dirty()
        self.refresh_saved()

    def refresh(self):
        # A request can start playing while this dialog is open. Follow the
        # selected occurrence if it survives, otherwise select its neighbor.
        row = self.list.currentIndex().row()
        previous = self.model.rows[row] if row >= 0 else None
        self.model.reload()
        rows = self.model.rows
        self.files.refresh(self.player.queue[i] for i in rows if 0 <= i < len(self.player.queue))
        if rows:
            row = rows.index(previous) if previous in rows else min(max(row, 0), len(rows) - 1)
            self.list.setCurrentIndex(self.model.index(row))
        self.count.setText(str(len(rows)) if rows else self.player.t("No requests"))
        self.refresh_saved()
        self.update_buttons()

    def update_buttons(self):
        row = self.list.currentIndex().row()
        self.up.setEnabled(row > 0)
        self.down.setEnabled(0 <= row < len(self.model.rows) - 1)
        self.remove.setEnabled(row >= 0)
        self.clear.setEnabled(bool(self.model.rows))
        self.save.setEnabled(bool(self.model.rows))
        self.locate.setEnabled(bool(self.missing_source(row)))

    def files_changed(self):
        if self.model.rows:
            self.model.dataChanged.emit(
                self.model.index(0), self.model.index(len(self.model.rows) - 1)
            )
        self.update_buttons()

    def missing_source(self, row):
        if 0 <= row < len(self.model.rows):
            i = self.model.rows[row]
            if 0 <= i < len(self.player.queue):
                src = self.player.queue[i]
                if src in self.files.missing:
                    return src
        return None

    def locate_current(self):
        row = self.selected_row()
        if row is not None and (src := self.missing_source(row)):
            self.player.locate_file(src)
            self.refresh()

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
