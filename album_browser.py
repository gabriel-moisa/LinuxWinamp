"""Browse the current Library results by album, with disk reads only for visible covers."""

import os
import re
from collections import OrderedDict
from dataclasses import dataclass, field

from PyQt6.QtCore import QAbstractTableModel, QRect, QSize, QStringListModel, Qt
from PyQt6.QtGui import QColor, QPen, QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListView,
    QSplitter,
    QStyle,
    QStyledItemDelegate,
    QTableView,
    QVBoxLayout,
    QWidget,
)

import modern_covers
from columns import search_key
from dialogs import PlayerDialog
from library_meta import format_title
from player import clock
from widgets import ArtworkRequest, Elided

NUMBER = re.compile(r"\s*([0-9]{1,9})(?![0-9])")


def ordinal(info, key, fallback):
    match = NUMBER.match(info.get(key, ""))
    return int(match[1]) if match else fallback


@dataclass
class Album:
    artist: str
    title: str
    tracks: list = field(default_factory=list)
    codecs: set = field(default_factory=set)

    def matches(self, query):
        return query in search_key(" ".join((self.artist, self.title, *self.codecs)))


def albums(sources, lookup, unknown):
    """Use album artist for compilations. Keep untagged folders separate."""
    grouped = {}
    for src in sources:
        if not os.path.isabs(src):
            continue
        tags = lookup.get(src)
        if not tags or tags.get("media_kind") == "video":
            continue
        artist = (tags.get("albumartist") or "").strip() or tags["artist"].strip()
        title = tags["album"].strip()
        folder = os.path.dirname(src) if not (title and artist) else ""
        key = (artist.casefold(), title.casefold(), folder)
        if key not in grouped:
            grouped[key] = Album(artist or unknown, title or os.path.basename(folder) or unknown)
        album = grouped[key]
        album.tracks.append(src)
        if codec := tags.get("codec"):
            album.codecs.add(codec)

    def order(src):
        info = lookup[src]
        return ordinal(info, "discnumber", 1), ordinal(info, "tracknumber", 10**9)

    for album in grouped.values():
        album.tracks.sort(key=order)
    return sorted(grouped.values(), key=lambda a: (search_key(a.artist), search_key(a.title)))


class Sleeves(QStyledItemDelegate):
    """Virtualize the cover grid. Qt's offscreen layout requests never trigger I/O."""

    def __init__(self, browser):
        super().__init__(browser.grid)
        self.browser = browser
        self.cache = OrderedDict()
        self.pending = {}
        self.blank = QPixmap()
        browser.finished.connect(self.cancel)

    def cancel(self):
        for job in self.pending.values():
            job.cancelled = True
        self.pending.clear()

    def cover(self, album):
        src = album.tracks[0]
        if src in self.cache:
            self.cache.move_to_end(src)
            return self.cache[src]
        if src not in self.pending and len(self.pending) < 4:
            self.request(album.tracks[:3])
        return self.blank

    def request(self, tracks, pos=0):
        w = self.browser.player
        if w.shutting_down:
            return
        job = ArtworkRequest(tracks[pos], False)
        job.tracks, job.pos = tracks, pos
        self.pending[tracks[0]] = job
        job.ready.connect(self.ready)
        w.art_pool.start(job.run, -2)

    def ready(self, image, preview):
        job = self.sender()
        if not job or job.cancelled or self.browser.player.shutting_down:
            return
        src = job.tracks[0]
        if self.pending.get(src) is not job:
            return
        del self.pending[src]
        if image.isNull() and job.pos + 1 < len(job.tracks):
            self.request(job.tracks, job.pos + 1)
            return
        if not image.isNull() and max(image.width(), image.height()) > 224:
            image = image.scaled(
                224,
                224,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        self.cache[src] = QPixmap.fromImage(image)
        if len(self.cache) > 96:
            self.cache.popitem(last=False)
        self.browser.grid.viewport().update()

    def sizeHint(self, option, index):
        return self.browser.grid.gridSize()

    def paint(self, painter, option, index):
        album = self.browser.matches[index.row()]
        colors = self.browser.player.c
        painter.save()
        rect = option.rect.adjusted(3, 3, -3, -3)
        if option.state & (QStyle.StateFlag.State_Selected | QStyle.StateFlag.State_MouseOver):
            painter.setBrush(QColor(colors["card"]))
            active = option.state & QStyle.StateFlag.State_Selected
            painter.setPen(
                QPen(QColor(colors["accent"] if active else colors["muted"]), 2 if active else 1)
            )
            painter.drawRoundedRect(rect, 5, 5)
        image = QRect(rect.center().x() - 55, rect.top() + 6, 112, 112)
        modern_covers.paint(painter, image, self.cover(album), self.browser.player.colors)
        y = image.bottom() + 4
        for line, color in ((album.title, "text"), (album.artist, "muted")):
            painter.setPen(QColor(colors[color]))
            box = QRect(rect.x() + 3, y, rect.width() - 6, option.fontMetrics.height())
            text = option.fontMetrics.elidedText(line, Qt.TextElideMode.ElideRight, box.width())
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
            y += box.height()
        painter.restore()


class Tracks(QAbstractTableModel):
    def __init__(self, browser):
        super().__init__(browser)
        self.player = w = browser.player
        self.headers = [w.t(text) for text in ("#", "Title", "Time", "Codec", "Artist", "Bitrate")]
        self.sources = []

    def replace(self, sources):
        self.beginResetModel()
        self.sources = sources
        self.endResetModel()

    def rowCount(self, parent):
        return 0 if parent.isValid() else len(self.sources)

    def columnCount(self, parent):
        return 0 if parent.isValid() else len(self.headers)

    def headerData(self, section, orientation, role):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return self.headers[section]

    def data(self, index, role):
        if not index.isValid() or index.row() >= len(self.sources):
            return
        src = self.sources[index.row()]
        if role == Qt.ItemDataRole.ToolTipRole:
            return src
        if role != Qt.ItemDataRole.DisplayRole:
            return
        info = self.player.lookup.get(src) or {}
        col = index.column()
        if col == 0:
            track = ordinal(info, "tracknumber", 0) or "—"
            disc = ordinal(info, "discnumber", 0)
            return f"{disc}.{track}" if disc else str(track)
        if col == 1:
            return (
                format_title(self.player.s, src, info) or info.get("title") or os.path.basename(src)
            )
        if col == 2:
            return clock(info["length"]) if info.get("length") else "—"
        if col == 5:
            return f"{info['bitrate']} kbps" if info.get("bitrate") else "—"
        return info.get("codec" if col == 3 else "artist", "")


def search_field(label):
    box = QLineEdit()
    box.setAccessibleName(label)
    box.setPlaceholderText(label)
    box.setClearButtonEnabled(True)
    return box


class AlbumBrowser(PlayerDialog):
    def __init__(self, player):
        super().__init__(player)
        self.player = w = player
        t = w.t
        self.setWindowTitle(t("Browse album covers"))
        layout = QVBoxLayout(self)
        split = QSplitter()
        layout.addWidget(split)
        left, right = QWidget(), QWidget()
        split.addWidget(left)
        split.addWidget(right)
        split.setChildrenCollapsible(False)
        a, b = QVBoxLayout(left), QVBoxLayout(right)
        for side in (a, b):
            side.setContentsMargins(0, 0, 0, 0)
        self.search = search_field(t("Album, artist or codec"))
        self.search.textChanged.connect(self.filter)
        a.addWidget(self.search)
        self.grid = QListView()
        self.grid.setAccessibleName(t("Albums"))
        self.grid.setViewMode(QListView.ViewMode.IconMode)
        self.grid.setMovement(QListView.Movement.Static)
        self.grid.setResizeMode(QListView.ResizeMode.Adjust)
        self.grid.setGridSize(QSize(139, 134 + 2 * self.grid.fontMetrics().height()))
        self.grid.setUniformItemSizes(True)
        self.grid.setMinimumWidth(163)
        self.grid.setMouseTracking(True)
        self.grid.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.grid.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.grid.setModel(QStringListModel(self.grid))
        self.sleeves = Sleeves(self)
        self.grid.setItemDelegate(self.sleeves)
        self.grid.selectionModel().currentChanged.connect(self.select)
        self.grid.activated.connect(lambda: self.refine.setFocus())
        self.search.returnPressed.connect(self.grid.setFocus)
        a.addWidget(self.grid)
        self.refine = search_field(t("Search within album"))
        self.refine.textChanged.connect(self.filter_tracks)
        b.addWidget(self.refine)
        self.name = Elided("accent")
        b.addWidget(self.name)
        self.tracks = Tracks(self)
        self.table = QTableView()
        self.table.setAccessibleName(t("Tracks"))
        self.table.setModel(self.tracks)
        self.table.verticalHeader().hide()
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.activated.connect(lambda index: self.play(index.row()))
        self.refine.returnPressed.connect(self.table.setFocus)
        for i, size in enumerate((46, 150, 66, 75, 110, 85)):
            self.table.setColumnWidth(i, size)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setMinimumSectionSize(40)
        b.addWidget(self.table)
        self.total = QLabel()
        self.count = QLabel()
        a.addWidget(self.total)
        b.addWidget(self.count)
        buttons = QDialogButtonBox()
        self.play_button = buttons.addButton(t("Play"), QDialogButtonBox.ButtonRole.ActionRole)
        self.play_button.setObjectName("primary")
        self.play_button.clicked.connect(lambda: self.play(0))
        self.add = buttons.addButton(t("Add to queue"), QDialogButtonBox.ButtonRole.ActionRole)
        self.add.clicked.connect(self.enqueue)
        buttons.addButton(t("Close"), QDialogButtonBox.ButtonRole.RejectRole)
        for button in buttons.buttons():
            button.setAutoDefault(False)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.resize(QSize(1000, 630).boundedTo(self.work_area().size() - QSize(24, 72)))
        split.setSizes([460, 500])
        self.reload()
        w.table.model().modelReset.connect(self.reload)
        self.search.setFocus()

    def reload(self):
        w = self.player
        if w.view != "Library" or w.shutting_down:
            self.reject()
            return
        rows = w.s["library"]
        self.all = albums((rows[i] for i in w.visible), w.lookup.data, w.t("Unknown"))
        self.filter()

    def filter(self):
        text = search_key(self.search.text().strip())
        old = getattr(self, "current", None)
        self.matches = [album for album in self.all if not text or album.matches(text)]
        self.grid.model().setStringList([f"{a.title} — {a.artist}" for a in self.matches])
        self.total.setText(f"{self.player.t('Albums')} · {len(self.matches)} / {len(self.all)}")
        if self.matches:
            which = next(
                (i for i, a in enumerate(self.matches) if old and a.tracks[0] == old.tracks[0]), 0
            )
            self.grid.setCurrentIndex(self.grid.model().index(which))
        else:
            self.select()

    def select(self, index=None):
        self.current = self.matches[index.row()] if index and index.isValid() else None
        self.refine.setEnabled(bool(self.current))
        self.filter_tracks()

    def filter_tracks(self):
        w = self.player
        sources = []
        if self.current:
            album = self.current
            self.name.show_text(f"{album.title} — {album.artist}")
            query = search_key(self.refine.text().strip())
            sources = [
                src for src in album.tracks if not query or query in w.lookup.search.get(src, "")
            ]
        else:
            self.name.show_text(w.t("No results"))
        self.tracks.replace(sources)
        if sources:
            self.table.setCurrentIndex(self.tracks.index(0, 1))
        duration = sum(w.lookup.durations.get(src, 0) for src in sources)
        self.count.setText(f"{w.t('Tracks')} · {len(sources)}  /  {clock(duration)}")
        self.play_button.setEnabled(bool(sources))
        self.add.setEnabled(bool(sources))

    def play(self, row):
        if 0 <= row < len(self.tracks.sources):
            self.player.play_rows(self.tracks.sources.copy(), row)
            self.accept()

    def enqueue(self):
        w = self.player
        rows = {src: i for i, src in enumerate(w.s["library"])}
        if self.tracks.sources and all(src in rows for src in self.tracks.sources):
            w.enqueue([rows[src] for src in self.tracks.sources])
            self.accept()
