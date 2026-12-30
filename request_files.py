"""Monitor local sources only while their requests are on screen."""

from PyQt6.QtCore import QObject, QTimer

import playlist_review


class RequestFiles(QObject):
    """Share a stable set of confirmed missing paths with the requests model."""

    def __init__(self, dialog, player, changed):
        super().__init__(dialog)
        self.player = player
        self.changed = changed
        self.missing = set()
        self.paths = frozenset()
        self.job = None
        self.closed = False
        # Poll after each scan. Watching paths through QFileSystemWatcher
        # would probe potentially unavailable shares on the GUI thread.
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(2000)
        self.timer.timeout.connect(self.scan)
        dialog.finished.connect(self.stop)
        dialog.destroyed.connect(self.stop)

    def stop(self):
        if self.closed:
            return
        self.closed = True
        self.timer.stop()
        if self.job and not self.player.shutting_down:
            self.job.requestInterruption()

    def refresh(self, sources):
        if self.closed or self.player.shutting_down:
            return
        paths = frozenset(src for src in sources if playlist_review.local(src) and "\0" not in src)
        if paths == self.paths:
            return
        self.paths = paths
        self.timer.stop()
        if self.job:
            self.job.requestInterruption()
        else:
            self.scan()
        self.publish(self.missing & paths)

    def publish(self, missing):
        if missing != self.missing:
            self.missing.clear()
            self.missing.update(missing)
            self.changed()

    def scan(self):
        if self.closed or self.job or not self.paths or self.player.shutting_down:
            return
        paths = self.paths
        roots = self.player.s["watched_folders"].copy()

        def check(cancelled):
            rows = tuple(paths)
            matches = playlist_review.candidates(rows, "missing", roots, cancelled)
            return {rows[i] for i in matches or ()}

        def finish(missing):
            self.job = None
            if self.closed:
                return
            # A running scan may have outlived a removal, relink or mount change.
            if paths is not self.paths or roots != self.player.s["watched_folders"]:
                self.scan()
                return
            self.timer.start()
            self.publish(missing or set())

        self.job = playlist_review.Scan(self.player, check, finish)
