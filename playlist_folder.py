"""Preview nested playlists without staging anything until the user approves."""

import os
import stat
from pathlib import Path

from PyQt6.QtCore import QAbstractListModel, Qt, QThread
from PyQt6.QtWidgets import QListView, QProgressBar, QPushButton

import state
from dialogs import PlayerDialog
from playlist_review import Scan
from playlists import LISTS, ext, read_playlist
from widgets import Elided, box, label


def scan(folder, cancelled):
    """Keep local paths and station names per file so unchecked lists leave no trace."""
    found = []
    skipped = 0

    def inaccessible(_):
        nonlocal skipped
        skipped += 1

    def order(name):
        return name.casefold(), name

    for directory, children, files in os.walk(folder, onerror=inaccessible):
        if cancelled():
            return None
        children.sort(key=order)
        for filename in sorted(files, key=order):
            if cancelled():
                return None
            if ext(filename) not in LISTS:
                continue
            path = Path(directory) / filename
            stations = {}
            rows = []
            try:
                # Skip non-UTF-8 paths before one name can break the entire
                # JSON batch. Never open devices, links or blocking FIFOs.
                if (
                    not path.stem.strip()
                    or not state.valid_text(str(path))
                    or not stat.S_ISREG(path.lstat().st_mode)
                ):
                    skipped += 1
                    continue
                for src in read_playlist(path, station_names=stations):
                    if cancelled():
                        return None
                    rows.append(src)
                    if len(rows) % 256 == 0:
                        QThread.usleep(0)
            except (OSError, ValueError, OverflowError):
                skipped += 1
                continue
            if rows:
                found.append((path.relative_to(folder), rows, stations))
            else:
                skipped += 1
    return found, skipped


class FolderImport(QThread):
    """Stage only the approved snapshots, even if a source changes during preview."""

    def __init__(self, selection):
        super().__init__()
        self.selection = selection
        self.result = None
        self.error = ""

    def run(self):
        incoming = {"playlists": {}, "station_names": {}}
        try:
            for path, rows, stations in self.selection:
                state.add_named_list(incoming["playlists"], path.stem.strip(), rows)
                incoming["station_names"].update(stations)
            self.result = state.stage_incoming(incoming)
        except (OSError, ValueError, OverflowError) as err:
            self.error = str(err)


class Playlists(QAbstractListModel):
    """One checkable row per source, without creating a widget for each file."""

    def __init__(self, dialog, files):
        super().__init__(dialog)
        self.files = files
        self.checked = set(range(len(files)))
        self.tracks = dialog.player.t("Tracks")

    def rowCount(self, parent=None):
        return 0 if parent is not None and parent.isValid() else len(self.files)

    def flags(self, index):
        return super().flags(index) | Qt.ItemFlag.ItemIsUserCheckable

    def data(self, index, role):
        if not index.isValid():
            return None
        i = index.row()
        if role == Qt.ItemDataRole.CheckStateRole:
            return Qt.CheckState.Checked if i in self.checked else Qt.CheckState.Unchecked
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            path, rows, _ = self.files[i]
            return f"{self.tracks} {len(rows)}   ·   {path}"
        return None

    def setData(self, index, value, role):
        if not index.isValid() or role != Qt.ItemDataRole.CheckStateRole:
            return False
        if Qt.CheckState(value) == Qt.CheckState.Checked:
            self.checked.add(index.row())
        else:
            self.checked.discard(index.row())
        self.dataChanged.emit(index, index, [role])
        return True

    def select_all(self, checked):
        self.checked = set(range(len(self.files))) if checked else set()
        self.dataChanged.emit(self.index(0), self.index(len(self.files) - 1))


class FolderPreview(PlayerDialog):
    def __init__(self, player, folder):
        super().__init__(player)
        self.player = player
        self.closed = False
        self.finished.connect(self.cancel_scan)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        t = player.t
        title = t("Import playlist folder")
        self.setWindowTitle(title)
        bounds = self.work_area()
        width = min(650, bounds.width() - 24)
        layout = box(self, True, 8, 16)
        heading = label(title, "brand")
        heading.setWordWrap(True)
        layout.addWidget(heading)
        path = Elided("minor")
        path.show_text(str(folder))
        layout.addWidget(path)
        self.list = QListView()
        self.list.setAccessibleName(t("Playlists"))
        self.list.setUniformItemSizes(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        layout.addWidget(self.list, 1)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setAccessibleName(t("Scanning playlists"))
        layout.addWidget(self.progress)
        self.status = label(t("Scanning playlists") + " …")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        buttons = box(gap=8)
        layout.addLayout(buttons)
        self.all = QPushButton(t("Select all"))
        self.none = QPushButton(t("Select none"))
        cancel = QPushButton(t("Cancel"))
        self.confirm = QPushButton(t("Import playlists"))
        self.all.clicked.connect(lambda: self.entries.select_all(True))
        self.none.clicked.connect(lambda: self.entries.select_all(False))
        cancel.clicked.connect(self.reject)
        self.confirm.clicked.connect(self.approve)
        for button in (self.all, self.none, cancel, self.confirm):
            if button is cancel:
                if width < 560:
                    buttons = box(gap=8)
                    layout.addLayout(buttons)
                buttons.addStretch()
            button.setObjectName("formAction")
            button.setAutoDefault(False)
            buttons.addWidget(button)
        cancel.setDefault(True)
        for widget in (self.list, self.all, self.none, self.confirm):
            widget.setEnabled(False)
        self.resize(width, min(440, bounds.height() - 72))
        self.job = Scan(player, lambda stop: scan(folder, stop), self.ready)

    def cancel_scan(self):
        self.closed = True
        if self.job:
            self.job.requestInterruption()

    def ready(self, result):
        self.job = None
        if self.closed:
            return
        self.progress.hide()
        if result is None:
            self.status.setText(self.player.t("Scan incomplete"))
            return
        files, self.skipped = result
        self.entries = Playlists(self, files)
        self.list.setModel(self.entries)
        self.entries.dataChanged.connect(self.update_buttons)
        if files:
            self.list.setEnabled(True)
            self.list.setFocus()
        self.update_buttons()

    def update_buttons(self):
        total = len(self.entries.files)
        selected = len(self.entries.checked)
        self.all.setEnabled(selected < total)
        self.none.setEnabled(bool(selected))
        self.confirm.setEnabled(bool(selected))
        t = self.player.t
        text = (
            f"{t('Playlists')} {selected} / {total}" if total else t("No readable playlists found")
        )
        self.status.setText(f"{text}   ·   {t('Skipped')} {self.skipped}")

    def approve(self):
        if self.closed or not self.confirm.isEnabled():
            return
        if self.player.import_job:
            self.status.setText(self.player.t("Importing playlists"))
            return
        selected = [self.entries.files[i] for i in sorted(self.entries.checked)]
        self.player.start_playlist_import(FolderImport(selected))
        self.accept()
