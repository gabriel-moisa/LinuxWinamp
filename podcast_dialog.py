"""Subscription refresh, opt-in enclosure downloads and the podcast library."""

from contextlib import ExitStack
from pathlib import Path
from time import monotonic

from PyQt6.QtCore import QLocale, QObject, QSignalBlocker, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHeaderView,
    QInputDialog,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QWidget,
)

import podcasts as pod
from dialogs import PlayerDialog
from playlists import music_folder
from portable import Destination, identity
from widgets import box, label


def _request(url):
    from PyQt6.QtNetwork import QNetworkRequest

    request = QNetworkRequest(QUrl(url))
    request.setTransferTimeout(20000)
    request.setAttribute(
        QNetworkRequest.Attribute.RedirectPolicyAttribute,
        QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy,
    )
    request.setMaximumRedirectsAllowed(5)
    request.setAttribute(
        QNetworkRequest.Attribute.CookieLoadControlAttribute, QNetworkRequest.LoadControl.Manual
    )
    request.setAttribute(
        QNetworkRequest.Attribute.CookieSaveControlAttribute, QNetworkRequest.LoadControl.Manual
    )
    return request


def _status(reply):
    return reply.attribute(reply.request().Attribute.HttpStatusCodeAttribute)


def _ok(reply):
    return _status(reply) == 200 and reply.error() == reply.NetworkError.NoError


class Podcasts(QObject):
    changed = pyqtSignal()
    advanced = pyqtSignal(str)

    def __init__(self, player):
        super().__init__(player)
        self.w = player
        self.data = player.s.setdefault("podcasts", {})
        if not self.data:
            self.data.update(pod.validate({}))
        self.feeds = self.data["feeds"]
        self.downloads = self.data["downloads"]
        self.dialog = None
        self.network = None
        self.pending = {}
        self.errors = {}
        self.active = None
        self.closing = False
        self.serial = None
        self.bookmark = 0
        self.sources = {}
        self.index_sources()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_all)
        self.set_interval(self.data["interval"])
        if self.data["launch"]:
            QTimer.singleShot(0, self.refresh_all)

    def show(self):
        if self.dialog is None:
            self.dialog = PodcastDialog(self)
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()
        return self.dialog

    def index_sources(self):
        connected = bool(self.sources)
        self.sources = {
            episode["url"]: pod.key(url, episode)
            for url, feed in self.feeds.items()
            for episode in feed["episodes"]
        }
        for key, row in self.downloads.items():
            self.sources[row["url"]] = key
            if row["path"]:
                self.sources[row["path"]] = key

        if self.sources and not connected:
            self.w.engine.progress.connect(self.progress)
        elif connected and not self.sources:
            self.w.engine.progress.disconnect(self.progress)

    def progress(self, position, duration):
        if not self.sources or self.closing:
            return
        src = self.w.src
        key = self.sources.get(src)
        if not key or not duration:
            return
        progress = self.data["progress"]
        saved = progress.get(key, 0)
        if self.serial != self.w.serial:
            self.serial = self.w.serial
            self.bookmark = pod.resume_at(saved, duration) if position < 4 else 0
            if self.bookmark:
                self.w.engine.seek(self.bookmark)
                return
        if self.bookmark and position < 4:
            # One or more preroll samples may arrive before the seek completes.
            return
        self.bookmark = 0
        current = pod.resume_at(int(position), duration)
        if current == saved:
            return
        if current:
            progress[key] = current
        else:
            progress.pop(key, None)
        if not current or not saved or current // 10 != saved // 10:
            self.w.dirty()
            self.advanced.emit(key)

    def finished(self):
        key = self.sources.get(self.w.src)
        if self.data["progress"].pop(key, None):
            self.w.dirty()
            self.advanced.emit(key)

    def set_interval(self, minutes):
        self.timer.stop()
        self.data["interval"] = minutes
        if minutes:
            self.timer.start(minutes * 60000)

    def get(self, request):
        if self.network is None:
            from PyQt6.QtNetwork import QNetworkAccessManager

            self.network = QNetworkAccessManager(self)
        return self.network.get(request)

    def refresh_all(self):
        if not self.closing:
            for url in self.feeds:
                self.refresh(url)

    def refresh(self, url):
        url = pod.address(url.strip())
        if not url or url in self.pending or self.closing:
            return False
        request = _request(url)
        feed = self.feeds.get(url)
        if feed:
            for name, field in ((b"If-None-Match", "etag"), (b"If-Modified-Since", "modified")):
                if feed[field]:
                    request.setRawHeader(name, feed[field].encode("latin-1", "replace"))
        self.errors = {k: v for k, v in self.errors.items() if k != url and k in self.feeds}
        reply = self.pending[url] = self.get(request)
        reply.setReadBufferSize(pod.MAX_FEED + 1)
        reply.readyRead.connect(lambda: self._limit_feed(reply))
        reply.finished.connect(lambda: self._refreshed(url, reply))
        self.changed.emit()
        return True

    def _limit_feed(self, reply):
        if reply.bytesAvailable() > pod.MAX_FEED:
            reply.setProperty("tooLarge", True)
            reply.abort()

    def _refreshed(self, url, reply):
        reply.deleteLater()
        if self.pending.get(url) is not reply or self.closing:
            return
        del self.pending[url]
        feed = self.feeds.get(url)
        if reply.property("tooLarge"):
            self.errors[url] = "Feed too large"
        elif _ok(reply):
            try:
                title, episodes = pod.parse_feed(bytes(reply.readAll()), reply.url().toString())
            except ValueError as exc:
                self.errors[url] = str(exc)
            else:
                if feed is None:
                    feed = self.feeds[url] = {"alias": "", "latest": 0, "seen": []}
                feed.update(
                    title=title,
                    episodes=episodes,
                    etag=bytes(reply.rawHeader(b"ETag")).decode("latin-1"),
                    modified=bytes(reply.rawHeader(b"Last-Modified")).decode("latin-1"),
                )
                self.index_sources()
                self.queue_latest(url)
                self.w.dirty()
        elif _status(reply) != 304 or not feed:
            self.errors[url] = "Refresh failed"
        self.changed.emit()

    def remove(self, url):
        reply = self.pending.pop(url, None)
        if reply:
            reply.abort()
        self.feeds.pop(url, None)
        self.errors.pop(url, None)
        self.cancel([key for key, row in self.downloads.items() if row["feed"] == url])
        self.index_sources()
        self.w.dirty()
        self.changed.emit()

    def queue_latest(self, url):
        feed = self.feeds[url]
        if feed["latest"]:
            seen = set(feed["seen"])
            self.queue(
                url, [item for item in feed["episodes"][: feed["latest"]] if item["id"] not in seen]
            )

    def queue(self, url, episodes):
        feed = self.feeds[url]
        seen = set(feed["seen"])
        for episode in episodes:
            key = pod.key(url, episode)
            if key not in self.downloads:
                self.downloads[key] = {
                    **episode,
                    "feed": url,
                    "show": feed["alias"] or feed["title"],
                    "status": pod.QUEUED,
                    "path": "",
                    "done": 0,
                }
            if episode["id"] not in seen:
                feed["seen"].append(episode["id"])
                seen.add(episode["id"])
        self.w.dirty()
        self.changed.emit()
        self.start_next()

    def retry(self, keys):
        for key in keys:
            row = self.downloads[key]
            if row["status"] in (pod.FAILED, pod.INTERRUPTED, pod.CANCELLED):
                row.update(status=pod.QUEUED, done=0)
        self.w.dirty()
        self.changed.emit()
        self.start_next()

    def cancel(self, keys):
        for key in keys:
            if self.downloads[key]["status"] == pod.QUEUED:
                self.downloads[key]["status"] = pod.CANCELLED
        if self.active and self.active.key in keys:
            self.active.abort(pod.CANCELLED)
        self.w.dirty()
        self.changed.emit()

    def forget(self, keys):
        for key in keys:
            if self.downloads[key]["status"] not in (pod.QUEUED, pod.ACTIVE):
                del self.downloads[key]
        self.index_sources()
        self.w.dirty()
        self.changed.emit()

    def folder(self):
        if self.data["folder"]:
            return Destination(self.data["folder"], self.data["identity"])
        folder = music_folder() / "Podcasts"
        folder.mkdir(exist_ok=True, mode=0o700)
        return Destination(folder, identity(folder))

    def start_next(self):
        if self.active or self.closing:
            return
        for key, row in self.downloads.items():
            if row["status"] == pod.QUEUED:
                self.active = Download(self, key, row)
                self.active.start()
                return

    def play(self, entries, *, enqueue=False):
        rows, titles = [], {}
        w = self.w
        offset = len(w.queue) if enqueue else 0
        for url, item in entries:
            saved = self.downloads.get(pod.key(url, item))
            path = saved["path"] if saved else ""
            src = path if path and Path(path).is_file() else item["url"]
            feed = self.feeds.get(url)
            show = (feed["alias"] or feed["title"]) if feed else item["show"]
            titles[str(offset + len(rows))] = [src, f"{show} — {item['title']}"]
            rows.append(src)
        if not rows:
            return
        if not enqueue:
            w.play_rows(rows, 0, titles=titles)
            return
        w.queue.extend(rows)
        w.set_entry_titles("", {**w.entry_titles(queue=True), **titles})
        if not offset:
            w.shuffle_order.reset()
            w.track_changed()
        else:
            w.shuffle_order.appended(offset, len(rows))
        w.refresh()
        w.dirty()

    def shutdown(self):
        self.closing = True
        self.timer.stop()
        if self.dialog:
            self.dialog.close()
        for reply in list(self.pending.values()):
            reply.abort()
        self.pending.clear()
        if self.active:
            self.active.abort(pod.INTERRUPTED)
        for row in self.downloads.values():
            if row["status"] == pod.QUEUED:
                row["status"] = pod.INTERRUPTED


class Download:
    """Write bounded chunks, then commit a successful HTTP response exactly once."""

    def __init__(self, manager, key, row):
        self.manager = manager
        self.key = key
        self.row = row
        self.stack = ExitStack()
        self.reply = None
        self.last = 0
        self.result = ""

    def start(self):
        try:
            self.device = self.stack.enter_context(self.manager.folder())
            free, writable = self.device.space()
            if not writable or free < self.row["length"]:
                raise OSError
            self.name = pod.download_name(self.row)
            stem, suffix = Path(self.name).stem, Path(self.name).suffix
            for number in range(2, 10002):
                if (
                    not (self.device.root / self.name).exists()
                    and not (self.device.root / self.name).is_symlink()
                ):
                    break
                self.name = f"{stem} ({number}){suffix}"
            self.out = self.stack.enter_context(self.device.stage(self.name))
        except OSError:
            self.complete(pod.FAILED)
            return
        self.row["status"] = pod.ACTIVE
        request = _request(self.row["url"])
        request.setRawHeader(b"Accept-Encoding", b"identity")
        self.reply = self.manager.get(request)
        self.reply.setReadBufferSize(512 * 1024)
        self.reply.readyRead.connect(self.read)
        self.reply.finished.connect(self.finished)
        self.manager.changed.emit()

    def read(self):
        if self.result:
            return
        if _status(self.reply) != 200:
            self.reply.readAll()
            return
        try:
            self.device.verify()
            length = self.reply.header(self.reply.request().KnownHeaders.ContentLengthHeader)
            if isinstance(length, int) and length > 0:
                self.row["length"] = length
            self.out.write(bytes(self.reply.readAll()))
            self.row["done"] = self.out.tell()
            now = monotonic()
            if now - self.last >= 0.1:
                self.last = now
                self.manager.advanced.emit(self.key)
        except OSError:
            self.abort(pod.FAILED)

    def abort(self, status):
        self.result = status
        if self.reply and self.reply.isRunning():
            self.reply.abort()
        elif self.manager.active is self:
            self.complete(status)

    def finished(self):
        if not self.result and _ok(self.reply) and self.reply.bytesAvailable():
            self.read()
        if self.manager.active is not self:
            return
        length = self.reply.header(self.reply.request().KnownHeaders.ContentLengthHeader)
        success = (
            _ok(self.reply) and self.row["done"] and (length is None or self.row["done"] == length)
        )
        self.complete(self.result or (pod.COMPLETE if success else pod.FAILED))

    def complete(self, status):
        if self.reply:
            self.reply.deleteLater()
        try:
            if status == pod.COMPLETE:
                self.stack.close()
                self.row["path"] = str(self.device.path / self.name)
            else:
                self.stack.__exit__(OSError, OSError(), None)
        except OSError:
            status = pod.FAILED
        self.row["status"] = status
        self.manager.active = None
        self.manager.index_sources()
        self.manager.w.dirty()
        self.manager.changed.emit()
        if not self.manager.closing:
            QTimer.singleShot(0, self.manager.start_next)


def _size(n):
    return QLocale().formattedDataSize(n)


class PodcastDialog(PlayerDialog):
    def __init__(self, manager):
        super().__init__(manager.w)
        self.manager = manager
        self.new_feed = ""
        self.t = manager.w.t
        self.setObjectName("podcastLibrary")
        self.setProperty("settingsFields", True)
        self.setWindowTitle(self.t("Podcasts"))
        layout = box(self, True, 10, 14)
        body = box(self.scrollable_fields(), True, 8)
        row = box()
        body.addLayout(row)
        self.subscriptions = QComboBox()
        self.subscriptions.setAccessibleName(self.t("Subscriptions"))
        self.subscriptions.setMinimumContentsLength(14)
        self.subscriptions.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.subscriptions.currentIndexChanged.connect(self.render)
        row.addWidget(self.subscriptions, 1)
        self.button(row, "Subscribe…", self.subscribe)
        self.rename = self.button(row, "Rename", self.rename_feed)
        self.remove = self.button(row, "Remove", self.remove_feed)
        self.refresh = self.button(row, "Refresh", lambda: manager.refresh(self.url))
        self.tabs = QTabWidget()
        self.tabs.setObjectName("podcastTabs")
        body.addWidget(self.tabs, 1)
        episodes = QWidget()
        self.tabs.addTab(episodes, self.t("Episodes"))
        panel = box(episodes, True, 8, 8)
        self.episodes = self.table(panel, ("Episode", "Published", "Resume", "Status"))
        self.episodes.itemDoubleClicked.connect(lambda *_: self.play(False))
        row = box()
        panel.addLayout(row)
        self.play_episode = self.button(row, "Play", lambda: self.play(False))
        self.enqueue = self.button(row, "Enqueue", lambda: self.play(True))
        self.download = self.button(row, "Download", self.download_selected)
        row.addStretch()
        self.latest = QComboBox()
        self.latest.setAccessibleName(self.t("Auto-download"))
        self.latest.addItem(self.t("Manual only"), 0)
        for amount in pod.LATEST[1:]:
            self.latest.addItem(f"{self.t('Download latest')} · {amount}", amount)
        self.latest.activated.connect(self.auto_download)
        row.addWidget(self.latest)
        transfers = QWidget()
        self.tabs.addTab(transfers, self.t("Downloads"))
        panel = box(transfers, True, 8, 8)
        self.history = self.table(panel, ("Episode", "Podcast", "Progress", "Status"))
        self.history.itemDoubleClicked.connect(lambda *_: self.play(False))
        row = box()
        panel.addLayout(row)
        self.play_file = self.button(row, "Play", lambda: self.play(False))
        self.add_file = self.button(row, "Enqueue", lambda: self.play(True))
        self.reveal = self.button(row, "Open folder", self.reveal_file)
        row.addStretch()
        self.cancel = self.button(row, "Cancel", lambda: manager.cancel(self.keys()))
        self.retry = self.button(row, "Retry", lambda: manager.retry(self.keys()))
        self.forget = self.button(row, "Remove from history", lambda: manager.forget(self.keys()))
        self.forget.setToolTip(self.t("Files stay on disk."))
        panel.addWidget(label(self.t("Removing a history entry keeps the downloaded file.")))
        row = box()
        body.addLayout(row)
        self.launch = QCheckBox(self.t("Refresh on startup"))
        self.launch.setChecked(manager.data["launch"])
        self.launch.clicked.connect(self.options)
        row.addWidget(self.launch)
        self.interval = QComboBox()
        self.interval.setAccessibleName(self.t("Refresh interval"))
        for title, value in zip(
            ("Manual refresh", "Every hour", "Every 6 hours", "Daily"), pod.INTERVALS, strict=True
        ):
            self.interval.addItem(self.t(title), value)
        self.interval.setCurrentIndex(self.interval.findData(manager.data["interval"]))
        self.interval.activated.connect(self.options)
        row.addWidget(self.interval)
        row.addStretch()
        self.button(row, "Refresh all", manager.refresh_all)
        self.folder = self.button(row, "Download folder…", self.choose_folder)
        self.status = label()
        self.status.setWordWrap(True)
        body.addWidget(self.status)
        row = box()
        layout.addLayout(row)
        row.addStretch()
        self.button(row, "Close", self.close)
        manager.changed.connect(self.render)
        manager.advanced.connect(self.update_progress)
        self.render()
        self.resize(750, 475)

    def table(self, layout, columns):
        table = QTreeWidget()
        table.setObjectName("transferRows")
        table.setRootIsDecorated(False)
        table.setUniformRowHeights(True)
        table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        table.setHeaderLabels([self.t(k) for k in columns])
        table.header().setStretchLastSection(False)
        table.header().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        table.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        # A long publisher name or date must not squeeze the episode title out.
        table.header().setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        table.setColumnWidth(1, 150)
        table.itemSelectionChanged.connect(self.controls)
        layout.addWidget(table, 1)
        return table

    def button(self, row, name, action):
        button = QPushButton(self.t(name))
        button.setAutoDefault(False)
        button.clicked.connect(action)
        row.addWidget(button)
        return button

    @property
    def url(self):
        return self.subscriptions.currentData()

    def subscribe(self):
        url, ok = QInputDialog.getText(self, self.windowTitle(), self.t("Podcast feed URL"))
        if ok:
            url = pod.address(url.strip())
            if not url:
                self.status.setText(self.t("Invalid podcast feed"))
            elif url in self.manager.feeds:
                self.subscriptions.setCurrentIndex(self.subscriptions.findData(url))
            else:
                self.new_feed = url
                self.manager.refresh(url)
            self.tabs.setCurrentIndex(0)

    def rename_feed(self):
        url = self.url
        feed = self.manager.feeds[url]
        alias, ok = QInputDialog.getText(
            self, self.windowTitle(), self.t("Rename"), text=feed["alias"] or feed["title"]
        )
        if ok and url in self.manager.feeds:
            feed["alias"] = alias.strip()[:1024]
            self.manager.w.dirty()
            self.render()

    def remove_feed(self):
        url = self.url
        if (
            QMessageBox.question(
                self,
                self.windowTitle(),
                self.t("Remove this subscription and keep downloaded files?"),
            )
            == QMessageBox.StandardButton.Yes
        ):
            self.manager.remove(url)

    def choose_folder(self):
        path = QFileDialog.getExistingDirectory(
            self,
            self.t("Download folder"),
            self.manager.data["folder"] or str(Path.home() / "Music"),
        )
        if path:
            try:
                expected = identity(path)
                with Destination(path, expected) as device:
                    if not device.space()[1]:
                        raise PermissionError
            except OSError:
                self.status.setText(self.t("Folder unavailable"))
                return
            self.manager.data.update(folder=path, identity=list(expected))
            self.manager.w.dirty()
            self.render()

    def options(self):
        self.manager.data["launch"] = self.launch.isChecked()
        self.manager.set_interval(self.interval.currentData())
        self.manager.w.dirty()

    def auto_download(self):
        self.manager.feeds[self.url]["latest"] = self.latest.currentData()
        self.manager.w.dirty()
        self.manager.queue_latest(self.url)

    def keys(self):
        return [item.data(0, Qt.ItemDataRole.UserRole) for item in self.history.selectedItems()]

    def selected(self):
        wanted = {item.data(0, Qt.ItemDataRole.UserRole) for item in self.episodes.selectedItems()}
        return [
            row
            for row in self.manager.feeds.get(self.url, {}).get("episodes", ())
            if pod.key(self.url, row) in wanted
        ]

    def download_selected(self):
        self.manager.queue(self.url, self.selected())
        self.tabs.setCurrentIndex(1)

    def play(self, enqueue):
        if self.tabs.currentIndex():
            entries = [
                (row["feed"], row)
                for key in self.keys()
                if (row := self.manager.downloads[key])["status"] == pod.COMPLETE
            ]
            missing = [row for _, row in entries if not Path(row["path"]).is_file()]
            if missing:
                # A Downloads action must not silently open the network stream.
                for row in missing:
                    row.update(status=pod.FAILED, path="", done=0)
                self.manager.index_sources()
                self.manager.w.dirty()
                self.render()
                self.status.setText(self.t("File missing"))
                return
        else:
            entries = [(self.url, row) for row in self.selected()]
        self.manager.play(entries, enqueue=enqueue)

    def reveal_file(self):
        path = Path(self.manager.downloads[self.keys()[0]]["path"])
        if path.is_file():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))
        else:
            self.status.setText(self.t("File missing"))

    def controls(self):
        manager = self.manager
        selected = self.selected()
        self.play_episode.setEnabled(bool(selected))
        self.enqueue.setEnabled(bool(selected))
        self.download.setEnabled(
            any(pod.key(self.url, row) not in manager.downloads for row in selected)
        )
        keys = self.keys()
        states = {manager.downloads[k]["status"] for k in keys}
        self.play_file.setEnabled(states == {pod.COMPLETE})
        self.add_file.setEnabled(states == {pod.COMPLETE})
        self.reveal.setEnabled(states == {pod.COMPLETE} and len(keys) == 1)
        self.cancel.setEnabled(bool(states & {pod.ACTIVE, pod.QUEUED}))
        self.retry.setEnabled(bool(states & {pod.FAILED, pod.INTERRUPTED, pod.CANCELLED}))
        self.forget.setEnabled(bool(states) and not states.intersection((pod.ACTIVE, pod.QUEUED)))

    def update_progress(self, key):
        row = self.manager.downloads.get(key)
        if key in self.files and row:
            total = f" / {_size(row['length'])}" if row["length"] else ""
            self.files[key].setText(2, _size(row["done"]) + total)
        if key in self.items:
            secs = self.manager.data["progress"].get(key, 0)
            self.items[key].setText(2, f"{secs // 60}:{secs % 60:02}" if secs else "")

    def fill(self, table, entries):
        selected = {i.data(0, Qt.ItemDataRole.UserRole) for i in table.selectedItems()}
        scroll = table.verticalScrollBar().value()
        rows = {}
        with QSignalBlocker(table):
            table.clear()
            for key, row, extra in entries:
                status = self.manager.downloads.get(key, {}).get("status", "")
                item = QTreeWidgetItem(table, [row["title"], extra, "", self.t(status)])
                item.setData(0, Qt.ItemDataRole.UserRole, key)
                item.setToolTip(0, row["title"] + "\n" + (row.get("path") or row["url"]))
                item.setToolTip(1, extra)
                item.setSelected(key in selected)
                rows[key] = item
            table.verticalScrollBar().setValue(scroll)
        return rows

    def render(self):
        manager = self.manager
        current = self.url
        if self.new_feed and self.new_feed not in manager.pending:
            if self.new_feed in manager.feeds:
                current = self.new_feed
            self.new_feed = ""
        with QSignalBlocker(self.subscriptions):
            self.subscriptions.clear()
            for url, feed in manager.feeds.items():
                self.subscriptions.addItem(feed["alias"] or feed["title"], url)
            if current in manager.feeds:
                self.subscriptions.setCurrentIndex(self.subscriptions.findData(current))
        self.subscriptions.setToolTip(self.url or "")
        feed = manager.feeds.get(self.url, {})
        for button in (self.rename, self.remove, self.latest):
            button.setEnabled(bool(feed))
        self.latest.setCurrentIndex(self.latest.findData(feed.get("latest", 0)))
        self.refresh.setEnabled(bool(feed) and self.url not in manager.pending)
        self.folder.setToolTip(manager.data["folder"] or str(Path.home() / "Music" / "Podcasts"))
        self.items = self.fill(
            self.episodes,
            ((pod.key(self.url, row), row, row["date"]) for row in feed.get("episodes", ())),
        )
        self.files = self.fill(
            self.history, ((key, row, row["show"]) for key, row in manager.downloads.items())
        )
        for key in self.items.keys() | self.files.keys():
            self.update_progress(key)
        message = ""
        if manager.pending:
            message = self.t("Refreshing…")
        elif manager.errors:
            url = self.url if self.url in manager.errors else next(reversed(manager.errors))
            message = f"{self.t(manager.errors[url])} · {QUrl(url).host()}"
        elif not feed:
            message = self.t("Subscribe using a podcast feed URL.")
        elif not self.items:
            message = self.t("No playable episodes")
        self.status.setText(message)
        self.controls()
