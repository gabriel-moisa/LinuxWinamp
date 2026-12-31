"""Linked library filters and on-demand inspection of local media streams."""

import json
import os
import sqlite3
import stat
import subprocess
from contextlib import suppress
from time import monotonic, time

from PyQt6.QtCore import QSignalBlocker, QStringListModel, QThread, QTimer, pyqtSignal
from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QWidget

from columns import search_key
from library_meta import MAX_QUERY
from listening import expire_history
from media import AUDIO, VIDEO, web
from smart import evaluate
from smart_dialog import SmartPicker

CONTAINERS = VIDEO | {"m4a", "m4b", "mka"}
FILTERS = {
    "kind": "All media",
    "genre": "All genres",
    "artist": "All artists",
    "album": "All albums",
}


def inspect_streams(src):
    """Inspect a regular local file. Cover images do not turn an album into a video."""
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-protocol_whitelist",
                "file",
                "-max_streams",
                "256",
                "-show_entries",
                "stream=codec_type:stream_disposition=attached_pic",
                "-of",
                "json",
                "-i",
                src,
            ],
            check=True,
            timeout=3,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        streams = json.loads(result.stdout)["streams"]
        if any(
            s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")
            for s in streams
        ):
            return "video"
        if any(s.get("codec_type") == "audio" for s in streams):
            return "audio"
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError):
        pass
    return ""


def local_kind(src, db):
    try:
        item = os.stat(src)
        if not stat.S_ISREG(item.st_mode):
            return ""
    except OSError:
        return ""
    key = (src, item.st_mtime_ns, item.st_ctime_ns, item.st_size)
    if db is not None:
        with suppress(sqlite3.Error, OverflowError, UnicodeError):
            row = db.execute(
                "SELECT kind FROM media_types WHERE path=? AND mtime=? AND ctime=? AND size=?", key
            ).fetchone()
            if row and row[0] in ("audio", "video"):
                return row[0]
    kind = inspect_streams(src)
    if db is not None and kind:
        with suppress(sqlite3.Error, OverflowError, UnicodeError):
            db.execute("INSERT OR REPLACE INTO media_types VALUES(?,?,?,?,?)", (*key, kind))
    return kind


class TypeScan(QThread):
    ready = pyqtSignal(object)

    def __init__(self, path, pending):
        super().__init__()
        self.path = path
        self.pending = pending

    def run(self):
        # A cache lock or a read-only profile must still allow inspection.
        db = None
        with suppress(sqlite3.Error):
            db = sqlite3.connect(self.path, timeout=0.1, isolation_level=None)
            db.execute("""CREATE TABLE IF NOT EXISTS media_types (
                path TEXT PRIMARY KEY, mtime INTEGER, ctime INTEGER, size INTEGER, kind TEXT)""")
        try:
            batch = []
            deadline = monotonic() + 0.2
            for src, entry in self.pending:
                if self.isInterruptionRequested():
                    return
                batch.append((src, entry, local_kind(src, db)))
                if monotonic() >= deadline:
                    self.ready.emit(batch)
                    batch = []
                    deadline = monotonic() + 0.2
            if batch:
                self.ready.emit(batch)
        finally:
            if db is not None:
                db.close()


class LibraryBar(QWidget):
    def query_key(self):
        w = self.player
        if w.view == "Playlists" and w.s["playlist"]:
            return "playlist:" + w.s["playlist"]
        if w.view == "Library":
            if self.picker.key:
                return ":".join(self.picker.key)
            if self.values["kind"]:
                return "kind:" + self.values["kind"]
        return w.view

    def restore_query(self):
        w = self.player
        if not w.s["remember_searches"]:
            self.current_query = None
            return
        key = self.query_key()
        if key != self.current_query:
            self.current_query = key
            with QSignalBlocker(w.search):
                w.search.setText(w.s["view_searches"].get(key, ""))

    def remember_query(self, query):
        w = self.player
        if not w.s["remember_searches"]:
            return
        key = self.current_query = self.query_key()
        saved = w.s["view_searches"]
        if len(query) > MAX_QUERY or not query.isprintable():
            query = ""
        if saved.get(key, "") == query:
            return
        if query:
            saved[key] = query
        else:
            saved.pop(key, None)
        w.dirty()

    def expire(self):
        w = self.player
        if not w.shutting_down and expire_history(w.s):
            w.dirty()
            if w.view == "History":
                w.refresh_background()

    def browse(self):
        from album_browser import AlbumBrowser

        dialog = AlbumBrowser(self.player)
        dialog.exec()
        dialog.deleteLater()

    def preferences(self):
        from library_options import LibraryOptions

        dialog = LibraryOptions(self.player)
        dialog.exec()
        dialog.deleteLater()

    def __init__(self, player):
        super().__init__()
        self.player = player
        self.combos = {}
        self.choices = {}
        self.values = dict.fromkeys(FILTERS)
        self.revision = None
        self.levels = {}
        self.scan = None
        self.picker = SmartPicker(self)
        self.current_query = None
        player.search.textChanged.connect(self.remember_query)
        self.expiry = QTimer(self)
        self.expiry.setInterval(60000)
        self.expiry.timeout.connect(self.expire)
        if player.s["history_days"]:
            self.expiry.start()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        for field in FILTERS:
            combo = QComboBox()
            combo.setObjectName("library_" + field)
            combo.setModel(QStringListModel(combo))
            combo.setMinimumWidth(55)
            combo.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            combo.setMaxVisibleItems(12)
            combo.currentIndexChanged.connect(lambda index, key=field: self.select(key, index))
            self.combos[field] = combo
            layout.addWidget(combo, 1)
        self.reset = player.button("rotate-ccw", "Reset", self.clear)
        layout.addWidget(self.reset)

    def filtered(self):
        return bool(self.picker.key) or any(value is not None for value in self.values.values())

    def clear(self):
        self.picker.use(None)

    def select(self, field, index):
        if index < 0:
            return
        self.values[field] = self.choices[field][index]
        # A broader selection resets only the controls to its right.
        fields = list(FILTERS)
        for key in fields[fields.index(field) + 1 :]:
            self.values[key] = None
        self.player.refresh()

    def populate(self, field, choices=None, labels=None):
        t = self.player.t
        combo = self.combos[field]
        title = t(FILTERS[field])
        with QSignalBlocker(combo):
            if choices is not None:
                self.choices[field] = [None, *choices]
                combo.model().setStringList([title, *labels])
                combo.setEnabled(bool(choices))
            selected = self.choices[field].index(self.values[field])
            combo.setCurrentIndex(selected)
        combo.setAccessibleName(title)
        combo.setToolTip(f"{title} · {combo.currentText()}" if selected else title)

    def discover(self, pending):
        if not pending or self.scan:
            return
        job = self.scan = TypeScan(self.player.cache_path, pending)
        job.ready.connect(self.update_types)
        job.finished.connect(self.finished)
        job.finished.connect(job.deleteLater)
        job.start()

    def update_types(self, batch):
        w = self.player
        if w.shutting_down:
            return
        for src, entry, kind in batch:
            # A rescan or a tag edit may have replaced this exact entry.
            if w.lookup.data.get(src) is entry:
                entry["media_kind"] = kind
        self.revision = None
        if w.view == "Library" and self.values["kind"] in ("audio", "video"):
            w.refresh_background()

    def finished(self):
        self.scan = None
        self.revision = None
        if not self.player.shutting_down and self.player.view == "Library":
            self.player.refresh_background()

    def shutdown(self):
        self.picker.timer.stop()
        self.expiry.stop()
        if self.scan:
            self.scan.requestInterruption()
            self.scan.wait()

    def by_kind(self, rows):
        selected = self.values["kind"]
        if selected not in ("audio", "video") and self.scan:
            self.scan.requestInterruption()
        if not selected:
            return range(len(rows))
        pending, matched = [], []
        data = self.player.lookup.data
        for i, src in enumerate(rows):
            if not src.startswith("/") and web(src):
                if selected == "stream":
                    matched.append(i)
                continue
            if selected == "stream":
                continue
            entry = data.get(src)
            if entry is None or entry.get("missing"):
                continue
            # Library paths are already normalized. Avoid constructing a
            # pathlib object per row on the UI thread.
            stem, _, suffix = src.rpartition(".")
            suffix = suffix.lower() if stem and not stem.endswith("/") else ""
            if suffix in CONTAINERS:
                if "media_kind" not in entry:
                    pending.append((src, entry))
                    continue
                kind = entry["media_kind"]
            else:
                kind = "audio" if suffix in AUDIO else ""
            if kind == selected:
                matched.append(i)
        self.discover(pending)
        return matched

    def rebuild(self, rows):
        w = self.player
        self.picker.update_choices()
        spec = self.picker.definition()
        now = int(time())
        revision = (
            w.lookup.search_revision,
            w.s["lang"],
            w.statistics_revision if spec else None,
            now // 60 if self.picker.timer.isActive() else None,
            self.picker.order,
        )
        if self.revision != revision or self.rows != rows:
            self.rows = rows.copy()
            self.revision = revision
            self.levels.clear()
            self.populate(
                "kind", ["audio", "video", "stream"], [w.t("Audio"), w.t("Video"), w.t("Streams")]
            )
        # A change in one field only invalidates the filters to its right.
        # Preserve the input order for playback, even after an in-place sort.
        changed = not self.levels or self.levels["kind"][0] != self.values["kind"]
        if changed:
            self.populate("kind")
            self.combos["kind"].setEnabled(not (spec and spec["media"]))
            indices = self.by_kind(rows)
            if spec:
                indices = evaluate(spec, rows, indices, w.lookup, w.s, now, self.picker.order)
            self.levels["kind"] = (self.values["kind"], indices)
        indices = self.levels["kind"][1]
        data = w.lookup.data
        for field in ("genre", "artist", "album"):
            selected = self.values[field]
            if not changed and self.levels[field][0] == selected:
                indices = self.levels[field][1]
                continue
            choices = set() if changed else None
            matched = []
            if changed or selected is not None:
                for i in indices:
                    entry = data.get(rows[i])
                    value = (entry.get(field) or "").strip() if entry else ""
                    if changed:
                        choices.add(value)
                    if selected is not None and value == selected:
                        matched.append(i)
            if selected is not None:
                # Do not silently broaden an empty view as files change.
                if changed:
                    choices.add(selected)
                indices = matched
            if changed:
                values = sorted(choices, key=lambda value: (search_key(value), value))
                self.populate(field, values, [value or w.t("Unknown") for value in values])
            else:
                self.populate(field)
            self.levels[field] = (selected, indices)
            changed = True
        self.matches = indices if self.filtered() else None
        self.reset.setEnabled(self.filtered())

    def apply(self, rows, query):
        self.rebuild(rows)
        if self.matches is None:
            return self.player.lookup.filter_rows(rows, query)
        visible = self.matches
        if query:
            hits = set(self.player.lookup.filter_rows(rows, query)[0])
            visible = [i for i in visible if i in hits]
        duration = self.player.lookup.durations.get
        return visible, sum(duration(rows[i], 0) for i in visible)
