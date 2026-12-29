"""Opt-in folder monitoring. Only a complete, current scan can change the library."""

import errno
import json
import os
import stat
import tempfile
from contextlib import suppress
from itertools import islice
from pathlib import Path
from time import monotonic, time
from uuid import uuid4

from PyQt6.QtCore import QObject, QThread, QTimer, pyqtSignal

from media import AUDIO, VIDEO, TagCache
from player import TrackIndex
from state import valid_text

MEDIA = AUDIO | VIDEO
INDEX = "watch-index.jsonl"


def folder(path):
    path = os.path.realpath(path, strict=True)
    identity = os.stat(path, follow_symlinks=False)
    if not valid_text(path) or not stat.S_ISDIR(identity.st_mode):
        raise NotADirectoryError(path)
    return path, {"dev": identity.st_dev, "ino": identity.st_ino, "token": uuid4().hex}


def stamp(info):
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def observations(index):
    """A missing or invalid observation cache can only start a fresh baseline."""
    try:
        # Decode small blocks so a large JSON document cannot monopolize
        # Python's interpreter lock and stall the Qt thread.
        with index.open("rb") as stream:
            header = json.loads(stream.readline())
            if not isinstance(header, dict) or header.get("version") != 1:
                return {}
            files = {}
            for block in stream:
                chunk = json.loads(block)
                if not isinstance(chunk, dict) or not all(
                    valid_text(path)
                    and isinstance(value, list)
                    and len(value) == 6
                    and isinstance(value[0], str)
                    and all(type(i) is int for i in value[1:])
                    for path, value in chunk.items()
                ):
                    return {}
                files.update(chunk)
            if len(files) == header.get("count"):
                return files
    except (OSError, ValueError, RecursionError):
        pass
    return {}


class Cancelled(Exception):
    pass


class FolderScan(QThread):
    progress = pyqtSignal(int)

    def __init__(self, player, approved):
        super().__init__(player)
        self.roots = player.s["watched_folders"].copy()
        self.members = frozenset(player.library_paths)
        self.entries = player.lookup.data.copy()
        self.cache_path = player.cache_path
        self.index = self.cache_path.with_name(INDEX)
        self.approved = frozenset(approved)
        self.changes = TrackIndex({})
        self.added = {}
        self.updated = []
        self.missing = []
        self.pending = None
        self.failure = ""
        self.complete = False
        self.total = 0

    def check(self):
        if self.isInterruptionRequested():
            raise Cancelled

    @staticmethod
    def identify(path, identity):
        current = os.stat(path, follow_symlinks=False)
        if (
            not stat.S_ISDIR(current.st_mode)
            or identity["dev"] != current.st_dev
            or identity["ino"] != current.st_ino
            or os.path.realpath(path, strict=True) != path
        ):
            raise OSError(errno.ENODEV, os.strerror(errno.ENODEV), path)

    def walk(self, root, owner):
        self.identify(root, owner)
        stack = [root]
        while stack:
            self.check()
            current = stack.pop()
            details = os.stat(current, follow_symlinks=False)
            inode = (details.st_dev, details.st_ino)
            if not stat.S_ISDIR(details.st_mode) or details.st_dev != owner["dev"]:
                raise OSError(errno.ENODEV, os.strerror(errno.ENODEV), current)
            if inode in self.seen:
                self.skip.add(current)
                continue
            self.seen.add(inode)
            self.directories[current] = stamp(details)
            subdirs = []
            with os.scandir(current) as listing:
                ordered = []
                for item in listing:
                    self.check()
                    ordered.append(item)
                ordered.sort(key=lambda item: (item.name.casefold(), item.name))
                for item in ordered:
                    self.check()
                    path = item.path
                    if path in self.roots:
                        # An explicitly nested watch checks its own mount and identity.
                        continue
                    if item.is_symlink() or path == str(self.cache_path.parent):
                        self.skip.add(path)
                        continue
                    if item.is_dir(follow_symlinks=False):
                        if item.stat(follow_symlinks=False).st_dev != owner["dev"]:
                            self.skip.add(path)
                        else:
                            subdirs.append(path)
                        continue
                    if os.path.splitext(item.name)[1][1:].lower() not in MEDIA:
                        continue
                    info = item.stat(follow_symlinks=False)
                    if not stat.S_ISREG(info.st_mode) or info.st_dev != owner["dev"]:
                        self.skip.add(path)
                        continue
                    if not valid_text(path) or not os.access(path, os.R_OK):
                        raise PermissionError(errno.EACCES, os.strerror(errno.EACCES), path)
                    yield path, [owner["token"], *stamp(info)]
            stack.extend(reversed(subdirs))

    def observe(self, path, key, cache):
        self.files[path] = key
        self.total += 1
        before = self.previous.get(path)
        added = path not in self.members
        old = self.entries.get(path)
        changed = before is not None and before[1:] != key[1:]
        if not (added or changed or before is None or old is None or old.get("missing")):
            return
        tags = cache.read(path, force=changed)
        if tags.get("missing") or stamp(os.stat(path, follow_symlinks=False)) != key[1:]:
            raise OSError(errno.ESTALE, os.strerror(errno.ESTALE), path)
        if old is not None:
            old = old.copy()
            old.pop("media_kind", None)
            changed |= tags != old
        if added or changed or old is None:
            self.changes[path] = tags
        if added:
            self.added[path] = {"added": self.when, "updated": self.when}
        elif changed:
            self.updated.append(path)
        if len(cache.pending) >= 256:
            cache.flush()

    def disappeared(self):
        owners = {item["token"]: root for root, item in self.roots.items()}
        for path, key in self.previous.items():
            self.check()
            if path in self.files or path not in self.members:
                continue
            root = owners.get(key[0])
            if (
                not root
                or path.startswith("//")
                or not path.startswith(root.rstrip("/") + "/")
                or os.path.normpath(path) != path
            ):
                continue
            # A skipped link, another mount, or a separately watched child can
            # never establish that a previous entry disappeared.
            parent = path
            while parent != root:
                if parent in self.skip or parent in self.roots:
                    break
                parent = os.path.dirname(parent)
            else:
                try:
                    os.stat(path, follow_symlinks=False)
                except FileNotFoundError:
                    self.missing.append(path)
                    self.files[path] = key
        self.missing.sort(key=str.casefold)
        if self.approved and self.approved.issubset(self.missing):
            for path in self.approved:
                self.files.pop(path, None)

    def prepare_index(self):
        if self.previous == self.files:
            return
        self.index.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", prefix=".watch-", dir=self.index.parent, delete=False
        ) as file:
            self.pending = Path(file.name)
            file.write(json.dumps({"version": 1, "count": len(self.files)}) + "\n")
            entries = iter(self.files.items())
            while chunk := dict(islice(entries, 1024)):
                self.check()
                file.write(json.dumps(chunk, separators=(",", ":")) + "\n")

    def run(self):
        cache = TagCache(self.cache_path)
        self.directories = {}
        self.seen = set()
        self.skip = set()
        self.files = {}
        self.when = int(time())
        try:
            self.previous = observations(self.index)
            deadline = monotonic() + 0.25
            for root, owner in self.roots.items():
                for path, key in self.walk(root, owner):
                    self.check()
                    self.observe(path, key, cache)
                    if monotonic() >= deadline:
                        self.progress.emit(self.total)
                        deadline = monotonic() + 0.25
            cache.flush()
            self.disappeared()
            self.check()
            self.prepare_index()
            # Check directory and mount identities again after the slow work.
            for path, before in self.directories.items():
                self.check()
                if stamp(os.stat(path, follow_symlinks=False)) != before:
                    raise OSError(errno.ESTALE, os.strerror(errno.ESTALE), path)
            for root, owner in self.roots.items():
                self.identify(root, owner)
            self.check()
            self.complete = True
        except Cancelled:
            pass
        except (OSError, ValueError, OverflowError) as error:
            self.failure = str(error)
        finally:
            cache.close()
            self.previous = self.files = self.directories = self.seen = self.skip = None

    def discard(self):
        if self.pending is not None:
            with suppress(OSError):
                self.pending.unlink()
            self.pending = None


class WatchController(QObject):
    changed = pyqtSignal()

    def __init__(self, player):
        super().__init__(player)
        self.player = player
        self.worker = None
        self.cancelled = False
        self.missing = []
        self.pending_approval = frozenset()
        self.status = ""
        self._detail = ""
        self.counts = ()
        self.reviewing = False
        self.interval = QTimer(self)
        self.interval.timeout.connect(self.request)
        self.deferred = QTimer(self)
        self.deferred.setSingleShot(True)
        self.deferred.timeout.connect(self.start)
        self.schedule()
        if self.roots and player.s["watch_startup"]:
            self.deferred.start(0)

    @property
    def roots(self):
        return self.player.s["watched_folders"]

    @property
    def busy(self):
        return self.worker is not None or self.deferred.isActive()

    def schedule(self):
        self.interval.stop()
        minutes = self.player.s["watch_minutes"]
        if self.roots and minutes and not self.player.shutting_down:
            self.interval.start(minutes * 60000)

    def preferences(self, startup, minutes):
        self.player.s.update(watch_startup=startup, watch_minutes=minutes)
        self.player.dirty()
        self.schedule()

    def configure(self, old, new):
        """Add, reauthorize or stop watching a directory. Keep every library item."""
        if old is not None and old not in self.roots:
            return False
        if new:
            path, identity = folder(new)
            if path != old and path in self.roots:
                return False
        self.cancel()
        if old is not None:
            del self.roots[old]
        if new:
            self.roots[path] = identity
        if not self.roots:
            with suppress(OSError):
                self.player.cache_path.with_name(INDEX).unlink()
        self.player.dirty()
        self.missing = []
        self.schedule()
        self.message("")
        return True

    @property
    def detail(self):
        if self.counts:
            return " · ".join(f"{self.player.t(key)} {value}" for key, value in self.counts)
        return self._detail

    def message(self, status, detail="", *, counts=()):
        self.status, self._detail, self.counts = status, detail, counts
        self.changed.emit()

    def progress(self, count):
        if not self.cancelled and self.sender() is self.worker:
            self.message("Scanning", str(count))

    def request(self, approved=()):
        if self.busy or self.reviewing or not self.roots or self.player.shutting_down:
            return False
        approved = frozenset(approved)
        if approved and not approved.issubset(self.missing):
            return False
        self.pending_approval = approved
        self.cancelled = False
        self.start()
        return True

    def start(self):
        w = self.player
        if w.shutting_down or self.worker or not self.roots:
            return
        if w.restorer or w.workers or w.tag_jobs:
            self.deferred.start(300)
            self.message("Waiting for library")
            return
        self.cancelled = False
        worker = self.worker = FolderScan(w, self.pending_approval)
        self.pending_approval = frozenset()
        self.missing = []
        worker.progress.connect(self.progress)
        worker.finished.connect(self.finished)
        worker.finished.connect(worker.deleteLater)
        self.message("Scanning")
        worker.start(QThread.Priority.LowPriority)

    def cancel(self):
        self.deferred.stop()
        self.pending_approval = frozenset()
        if self.worker:
            self.cancelled = True
            self.worker.requestInterruption()
        self.message("Scan cancelled")

    def finished(self):
        w = self.player
        job = self.worker
        if job is None or self.sender() is not job:
            return
        self.worker = None
        try:
            if w.shutting_down or self.cancelled:
                return self.message("Scan cancelled")
            if not job.complete:
                self.message("Scan incomplete", job.failure)
                w.show_notice(w.t("Watched folders") + " · " + w.t("Scan incomplete"))
                return
            if (
                job.roots != self.roots
                or job.members != w.library_paths
                or w.tag_jobs
                or w.workers
                or any(w.lookup.data.get(path) is not job.entries.get(path) for path in job.changes)
            ):
                return self.message("List changed. Try again.")
            if job.pending:
                try:
                    job.pending.replace(job.index)
                    job.pending = None
                except OSError as error:
                    return self.message("Scan incomplete", str(error))
            self.apply(job)
        finally:
            job.discard()

    def apply(self, job):
        w = self.player
        rows = w.s["library"]
        w.lookup.merge_local(job.changes)
        if job.added:
            stats = w.s["statistics"]
            # A play can qualify while the worker is indexing the same path.
            for path in stats.keys() & job.added.keys():
                job.added[path].update(stats[path], updated=job.when)
            stats.update(job.added)
            w.statistics_revision += 1
            rows.extend(job.added)
            w.library_paths.update(job.added)
        for path in job.updated:
            w.update_library_date(path, job.when)
        # Recheck the whole approval against a fresh, complete scan. If one
        # track has reappeared, the user must review the revised set.
        stale = not job.approved.issubset(job.missing)
        remove = frozenset() if stale else job.approved
        if remove:
            w.forget_library_dates(remove)
            rows[:] = [path for path in rows if path not in remove]
            w.library_paths.difference_update(remove)
        self.missing = [path for path in job.missing if path not in remove]
        for path in job.missing:
            info = w.lookup.data.get(path)
            if info and not info.get("missing"):
                w.index_entry(path, {**info, "missing": True})
        if job.changes or remove:
            w.dirty()
        if w.src in job.changes:
            w.show_track()
        if job.changes or job.missing:
            w.refresh_background()
        counts = (
            ("Added", len(job.added)),
            ("Updated", len(job.updated)),
            ("Missing", len(self.missing)),
            ("Removed", len(remove)),
        )
        self.message(
            "List changed. Try again." if stale else "Scan complete",
            counts=counts,
        )
        if any(value for _, value in counts):
            w.show_notice(w.t("Watched folders") + " · " + self.detail)

    def shutdown(self):
        self.interval.stop()
        self.deferred.stop()
        if self.worker:
            self.cancelled = True
            self.worker.requestInterruption()
            self.worker.wait()
            self.worker.discard()
            self.worker = None
