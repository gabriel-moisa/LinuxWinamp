"""Non-destructive playlist cleanup and explicit metadata refresh."""

import os
import stat
from copy import deepcopy
from pathlib import Path
from time import time

from PyQt6.QtCore import QAbstractListModel, Qt, QThread
from PyQt6.QtWidgets import QListView, QPushButton

from dialogs import PlayerDialog
from media import TagCache
from player import TrackIndex
from tag_editor import signature
from widgets import box, label

VOLUME_DIRS = ("/media", "/mnt", "/run/media", "/run/user")


def local(src):
    # Imported local media already comes through playlists.normalize().
    return src.startswith("/") and not src.startswith("//")


def directory_id(parent, roots):
    """Treat an inaccessible parent or an empty mount point as unknown."""
    try:
        path = os.path.realpath(parent, strict=True)
        info = os.stat(path)
        if not stat.S_ISDIR(info.st_mode) or not os.access(path, os.R_OK | os.X_OK):
            return None
        for root, identity in roots.items():
            if path == root or path.startswith(root + "/"):
                current = os.stat(root)
                if (current.st_dev, current.st_ino) != (identity["dev"], identity["ino"]):
                    return None
        # A mount point can remain as an empty directory after unplugging a disk.
        for base in VOLUME_DIRS:
            if path == base or path.startswith(base + "/"):
                while path != base and not os.path.ismount(path):
                    path = os.path.dirname(path)
                if path == base:
                    return None
                break
        return info.st_dev, info.st_ino
    except (OSError, ValueError):
        return None


def missing(src):
    try:
        os.lstat(src)
    except FileNotFoundError:
        return True
    except OSError:
        pass
    return False


def candidates(rows, kind, roots, cancelled):
    """Keys are source row numbers, including distinct visits to the same file."""
    first = {}
    folders = {}
    absent = {}
    matches = {}
    for i, src in enumerate(rows):
        if cancelled():
            return None
        if kind == "duplicates":
            # Compare exact paths and URLs. Never contact a station or probe
            # a removable disk merely to count repeated playlist entries.
            original = first.setdefault(src, i)
            if original != i:
                matches[i] = original, None
            continue
        if not local(src):
            continue
        parent = os.path.dirname(src)
        if parent not in folders:
            folders[parent] = directory_id(parent, roots)
        if folders[parent] is None:
            continue
        if src not in absent:
            absent[src] = missing(src)
        if absent[src]:
            matches[i] = None, folders[parent]
    return matches


class Scan(QThread):
    """Read immutable inputs only. The player's worker list handles shutdown."""

    destination = None

    def __init__(self, window, work, done):
        super().__init__(window)
        self.work = work
        self.result = None

        def finish():
            window.workers.remove(self)
            if not window.shutting_down:
                done(self.result)

        window.workers.append(self)
        self.finished.connect(finish)
        self.finished.connect(self.deleteLater)
        self.start(QThread.Priority.LowPriority)

    def run(self):
        try:
            self.result = self.work(self.isInterruptionRequested)
        except (OSError, ValueError, OverflowError):
            self.result = None


class Entries(QAbstractListModel):
    """Virtualize the preview so thousands of rows need no checkbox widgets."""

    def __init__(self, dialog, matches, current):
        super().__init__(dialog)
        self.rows = dialog.snapshot
        self.titles = dialog.titles
        self.matches = matches
        self.indices = list(matches)
        self.current = current
        self.checked = set(matches) - {current}
        self.t = dialog.player.t

    def rowCount(self, parent=None):
        return 0 if parent is not None and parent.isValid() else len(self.indices)

    def flags(self, index):
        return super().flags(index) | Qt.ItemFlag.ItemIsUserCheckable

    def data(self, index, role):
        if not index.isValid():
            return None
        i = self.indices[index.row()]
        if role == Qt.ItemDataRole.CheckStateRole:
            return Qt.CheckState.Checked if i in self.checked else Qt.CheckState.Unchecked
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            text = [f"#{i + 1}"]
            if self.current == i:
                text.append(self.t("Current track"))
            original, _ = self.matches[i]
            if original is not None:
                text.append(self.t("First occurrence") + f" #{original + 1}")
            entry = self.titles.get(str(i))
            if entry and entry[0] == self.rows[i]:
                text.append(entry[1])
            text.append(self.rows[i])
            return "   ·   ".join(text)
        return None

    def setData(self, index, value, role):
        if not index.isValid() or role != Qt.ItemDataRole.CheckStateRole:
            return False
        i = self.indices[index.row()]
        if Qt.CheckState(value) == Qt.CheckState.Checked:
            self.checked.add(i)
        else:
            self.checked.discard(i)
        self.dataChanged.emit(index, index, [role])
        return True

    def select_all(self, checked):
        self.checked = set(self.indices) if checked else set()
        self.dataChanged.emit(self.index(0), self.index(len(self.indices) - 1))


class ReviewDialog(PlayerDialog):
    def __init__(self, player, kind, queue):
        super().__init__(player)
        self.player = player
        self.kind = kind
        self.queue = queue
        self.rows = player.queue if queue else player.collection()
        self.snapshot = self.rows.copy()
        self.titles = deepcopy(player.entry_titles(queue=queue))
        self.closed = False
        self.job = None
        self.finished.connect(self.cancel)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        t = player.t
        title = t("Review duplicates") if kind == "duplicates" else t("Review missing files")
        self.setWindowTitle(title)
        bounds = self.work_area()
        width = min(650, bounds.width() - 24)
        layout = box(self, True, 8 if width < 560 else 12, 16)
        layout.addWidget(label(title, "brand"))
        self.note = label(t("Only checked rows will be removed. Files stay on disk."))
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.list = QListView()
        self.list.setAccessibleName(title)
        self.list.setUniformItemSizes(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        layout.addWidget(self.list, 1)
        self.status = label("")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        buttons = box(gap=8)
        layout.addLayout(buttons)
        self.all = QPushButton(t("Select all"))
        self.none = QPushButton(t("Select none"))
        cancel = QPushButton(t("Cancel"))
        self.remove = QPushButton(t("Remove"))
        self.all.clicked.connect(lambda: self.entries.select_all(True))
        self.none.clicked.connect(lambda: self.entries.select_all(False))
        cancel.clicked.connect(self.reject)
        self.remove.clicked.connect(self.approve)
        for button in (self.all, self.none, cancel, self.remove):
            if button is cancel:
                if width < 560:
                    buttons = box(gap=8)
                    layout.addLayout(buttons)
                buttons.addStretch()
            button.setObjectName("formAction")
            button.setAutoDefault(False)
            buttons.addWidget(button)
        cancel.setDefault(True)
        self.resize(width, min(400, bounds.height() - 72))
        self.scan()

    def cancel(self):
        self.closed = True
        if self.job:
            self.job.requestInterruption()

    def scan(self, approved=None):
        w = self.player
        for widget in (self.list, self.all, self.none, self.remove):
            widget.setEnabled(False)
        self.status.setText(w.t("Scanning") + " …")
        roots = w.s["watched_folders"].copy()
        snapshot, kind = self.snapshot, self.kind

        def finish(matches):
            self.job = None
            if self.closed:
                return
            rows = w.queue if self.queue else w.collection()
            current = w.index if rows is w.queue else None
            if matches is None:
                self.reject()
                w.show_notice(w.t("Scan incomplete"))
            elif (
                rows is not self.rows
                or rows != snapshot
                or w.entry_titles(queue=self.queue) != self.titles
                or roots != w.s["watched_folders"]
                or (
                    approved
                    and (
                        current != self.entries.current
                        or any(matches.get(i) != self.entries.matches[i] for i in approved)
                    )
                )
            ):
                self.reject()
                w.show_notice(w.t("List changed. Try again."))
            elif approved:
                w.remove(sorted(approved), queue=self.queue)
                self.accept()
                w.show_notice(w.t("Removed") + f" · {len(approved)}")
            elif not matches:
                self.reject()
                w.show_notice(w.t("No results"))
            else:
                self.entries = Entries(self, matches, current)
                self.list.setModel(self.entries)
                self.entries.dataChanged.connect(self.update_buttons)
                self.list.setEnabled(True)
                self.list.setFocus()
                self.update_buttons()

        self.job = Scan(w, lambda stop: candidates(snapshot, kind, roots, stop), finish)

    def update_buttons(self):
        entries = self.entries
        selected = len(entries.checked)
        total = len(entries.indices)
        self.remove.setEnabled(bool(selected))
        self.none.setEnabled(bool(selected))
        self.all.setEnabled(selected < total)
        t = self.player.t
        text = f"{selected} / {total}"
        if entries.current in entries.checked:
            text += "   ·   " + t("Removing the current track stops playback.")
        elif entries.current is not None:
            text += "   ·   " + t("Current track") + f" #{entries.current + 1}"
        self.status.setText(text)

    def approve(self):
        if not self.job and self.entries.checked:
            self.scan(self.entries.checked.copy())


def review(window, kind, *, queue=False):
    if kind not in ("missing", "duplicates"):
        raise ValueError(kind)
    if not queue and window.view not in ("Queue", "Playlists"):
        return
    dialog = ReviewDialog(window, kind, queue)
    dialog.open()
    return dialog


def read_tags(paths, cache_path, cancelled):
    prepared = TrackIndex({})
    cache = TagCache(cache_path)
    try:
        for i, src in enumerate(paths):
            if cancelled():
                return None
            if not local(src):
                continue
            try:
                path = Path(src)
                if not path.is_file() or not os.access(src, os.R_OK):
                    continue
                before = signature(path)
                info = cache.read(src, force=True)
                if not info.get("missing") and before == signature(path):
                    prepared[src] = info
            except (OSError, ValueError, OverflowError):
                continue
            if i % 256 == 255:
                cache.flush()
        cache.flush()
    finally:
        cache.close()
    return prepared


def refresh_selected(window, indices, *, queue=False):
    w = window
    rows = w.queue if queue else w.collection()
    snapshot = rows.copy()
    entries = {rows[i]: w.lookup.data.get(rows[i]) for i in indices if 0 <= i < len(rows)}
    if not entries:
        return
    cache_path = w.cache_path

    def finish(prepared):
        if prepared is None:
            return w.show_notice(w.t("Scan incomplete"))
        if rows is not (w.queue if queue else w.collection()) or rows != snapshot:
            return w.show_notice(w.t("List changed. Try again."))
        now = int(time())
        updated = False
        for src in list(prepared):
            old = entries[src]
            if src in w.tag_jobs or w.lookup.data.get(src) is not old:
                del prepared[src]
            elif src in w.library_paths and prepared[src] != old:
                w.update_library_date(src, now)
                updated = True
        if updated:
            w.dirty()
        if prepared:
            w.pending_tags.difference_update(prepared)
            w.lookup.merge_local(prepared)
            w.refresh_background()
        message = w.t("Updated") + f" · {len(prepared)}"
        if len(prepared) < len(entries):
            message += "   ·   " + w.t("Skipped") + f" · {len(entries) - len(prepared)}"
        w.show_notice(message)

    w.show_notice(w.t("Refresh metadata") + " …")
    return Scan(w, lambda stop: read_tags(entries, cache_path, stop), finish)
