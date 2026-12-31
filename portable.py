"""One-way portable transfers. A preview never creates files or replaces existing ones."""

import io
import os
import re
import shutil
import stat
import tempfile
import unicodedata
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path

from playlists import playlist_stem, publish_copy, web

BLOCK = 256 * 1024
READY = "Ready"
EXISTING = "Already on device"
KEEP = "Keep on device"
COPIED = "Copied"
OFFLINE = "Device disconnected"
READ_ONLY = "Read-only folder"
FULL = "Not enough space"
CONFLICT = "Name conflict"
CANCELLED = "Cancelled"
ERROR = "Transfer failed"


def identity(path):
    info = os.stat(path, follow_symlinks=False)
    if not stat.S_ISDIR(info.st_mode):
        raise NotADirectoryError(path)
    return info.st_dev, info.st_ino


def valid_identity(value):
    return (
        isinstance(value, (tuple, list))
        and len(value) == 2
        and all(type(n) is int and n >= 0 for n in value)
    )


def validate(value):
    """Keep only folder identities, sync choices and filenames we copied ourselves."""
    profiles = {}
    if isinstance(value, dict):
        for path, data in value.items():
            if not (
                isinstance(path, str)
                and path.startswith("/")
                and "\0" not in path
                and isinstance(data, dict)
                and valid_identity(data.get("identity"))
            ):
                continue
            profile = {"identity": list(data["identity"]), "all": data.get("all") is True}
            for field in ("names", "managed"):
                rows = data.get(field)
                profile[field] = (
                    list(
                        dict.fromkeys(
                            name
                            for name in rows
                            if isinstance(name, str)
                            and name
                            and "\0" not in name
                            and (field == "names" or Path(name).name == name and name != "..")
                        )
                    )
                    if isinstance(rows, list)
                    else []
                )
            profiles[path] = profile
    return profiles


def filename(name):
    """One visible component suitable for a FAT volume or a UTF-8 playlist."""
    clean = re.sub(r'[<>:"|?*]', "-", playlist_stem(unicodedata.normalize("NFC", name)))
    return "_" + clean if clean.startswith("#") else clean


class DeviceError(OSError):
    pass


class Cancelled(Exception):
    pass


def check(cancelled):
    if cancelled and cancelled():
        raise Cancelled


class Destination:
    """Pin writes and temporary-file cleanup to the originally selected directory."""

    def __init__(self, path, expected):
        self.path = Path(path)
        self.expected = tuple(expected)

    def verify(self):
        try:
            if identity(self.path) == self.expected:
                return
        except OSError:
            pass
        raise DeviceError(OFFLINE)

    def __enter__(self):
        self.verify()
        self.fd = os.open(self.path, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
        # publish_copy can safely use a directory FD even if another drive
        # subsequently appears at the same path or the folder is renamed.
        self.root = Path(f"/proc/self/fd/{self.fd}")
        st = os.fstat(self.fd)
        if (st.st_dev, st.st_ino) != self.expected:
            os.close(self.fd)
            raise DeviceError(OFFLINE)
        return self

    def __exit__(self, *exc):
        os.close(self.fd)

    def space(self):
        self.verify()
        st = os.fstat(self.fd)
        free = shutil.disk_usage(self.root).free
        writable = bool(st.st_mode & 0o222 and os.access(self.root, os.W_OK | os.X_OK))
        return free, writable

    @contextmanager
    def stage(self, name):
        """Publish only a complete file, even if cancellation arrives after the last block."""
        if not name or Path(name).name != name or name == "..":
            raise ValueError("Invalid filename")
        self.verify()
        path = self.root / name
        if os.path.lexists(path):
            raise FileExistsError(name)
        with tempfile.NamedTemporaryFile(dir=self.root, prefix=".linxamp-", delete=False) as out:
            staged = Path(out.name)
            try:
                yield out
                out.flush()
                os.fsync(out.fileno())
                out.close()
                self.verify()
                publish_copy(staged, path)
            finally:
                staged.unlink(missing_ok=True)


@dataclass(frozen=True)
class Item:
    name: str
    source: str = ""
    size: int = 0
    status: str = READY
    signature: tuple = ()
    contents: bytes | None = None
    members: tuple = ()


@dataclass(frozen=True)
class Plan:
    path: str
    identity: tuple
    items: tuple
    free: int

    @property
    def pending(self):
        return sum(item.size for item in self.items if item.status == READY)


def _signature(info):
    if not stat.S_ISREG(info.st_mode):
        raise OSError("Not a regular file")
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


@contextmanager
def _reader(item):
    if item.contents is not None:
        yield io.BytesIO(item.contents)
        return
    # A FIFO substituted after preview must never block the transfer worker.
    fd = os.open(item.source, os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as src:
        if _signature(os.fstat(src.fileno())) != item.signature:
            raise DeviceError("Source changed")
        yield src
        if _signature(os.stat(item.source)) != item.signature:
            raise DeviceError("Source changed")


def _same(item, path, cancelled):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != item.size:
        return False
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as other, _reader(item) as src:
        while True:
            check(cancelled)
            block = src.read(BLOCK)
            if block != other.read(BLOCK):
                return False
            if not block:
                return True


def _media(src):
    if web(src):
        return Item(src, src, status="Streams")
    path = Path(src)
    # Preserve ordinary media extensions, never raw line breaks or separators.
    if re.fullmatch(r"\.[a-zA-Z0-9]{1,12}", path.suffix):
        name = filename(path.stem) + path.suffix
    else:
        name = filename(path.name)
    try:
        if path.is_absolute():
            sig = _signature(path.stat())
            return Item(name, src, sig[2], signature=sig)
    except (ValueError, OSError):
        pass
    return Item(name, src, status="Missing")


def _key(name):
    return unicodedata.normalize("NFC", name).casefold()


def preview(path, expected, sources=(), playlists=None, *, managed=(), cancelled=None):
    """Compute one stable, deduplicated plan. All I/O runs on the caller's worker."""
    playlists = playlists or {}
    with Destination(path, expected) as device:
        existing = {_key(n): n for n in os.listdir(device.fd)}
        media = {}
        for group in (sources, *playlists.values()):
            for src in group:
                check(cancelled)
                if src not in media:
                    media[src] = _media(src)
        rows = list(media.values())
        for title, tracks in playlists.items():
            names = tuple(media[s].name for s in tracks)
            content = ("#EXTM3U\n" + "".join(n + "\n" for n in names)).encode("utf-8")
            rows.append(
                Item(filename(title) + ".m3u8", size=len(content), contents=content, members=names)
            )
        taken = set()
        duplicates = set()
        for row in rows:
            key = _key(row.name)
            if key in taken:
                duplicates.add(key)
            taken.add(key)
        free, writable = device.space()
        results = []
        available = set()
        for item in rows:
            check(cancelled)
            key = _key(item.name)
            status = item.status
            if status == READY:
                if any(name not in available for name in item.members):
                    status = "Playlist incomplete"
                elif key in duplicates:
                    status = CONFLICT
                elif key in existing:
                    try:
                        same = existing[key] == item.name and _same(
                            item, device.root / item.name, cancelled
                        )
                    except OSError:
                        same = False
                    status = EXISTING if same else CONFLICT
                elif not writable:
                    status = READ_ONLY
            if status in (READY, EXISTING):
                available.add(item.name)
            results.append(replace(item, status=status))
        # Unselected, previously copied files are informational. Never remove them.
        for name in managed:
            if _key(name) not in taken and existing.get(_key(name)) == name:
                results.append(Item(name, status=KEEP))
        device.verify()
        if sum(row.size for row in results if row.status == READY) > free:
            results = [replace(row, status=FULL) if row.status == READY else row for row in results]
    return Plan(str(path), tuple(expected), tuple(results), free)


def transfer(plan, *, cancelled=None, progress=None):
    """Copy the approved additions only. The caller must preview again before retrying."""
    results = list(plan.items)
    completed = set()
    stop = ""
    free = plan.free
    needed = {name for row in plan.items if row.status == READY for name in row.members}
    with Destination(plan.path, plan.identity) as device:
        existing = {_key(n) for n in os.listdir(device.fd)}
        for i, item in enumerate(plan.items):
            if item.status == EXISTING and item.name in needed and not stop:
                try:
                    if _same(item, device.root / item.name, cancelled):
                        completed.add(item.name)
                    else:
                        results[i] = replace(item, status=CONFLICT)
                except Cancelled:
                    stop = CANCELLED
                except OSError:
                    results[i] = replace(item, status=CONFLICT)
            if item.status != READY:
                continue
            status = stop
            if not status:
                try:
                    check(cancelled)
                    free, writable = device.space()
                    if _key(item.name) in existing:
                        raise FileExistsError(item.name)
                    if not writable or free < item.size:
                        raise DeviceError(FULL if writable else READ_ONLY)
                    if any(
                        name not in completed
                        or not (device.root / name).is_file()
                        or (device.root / name).is_symlink()
                        for name in item.members
                    ):
                        raise DeviceError("Playlist incomplete")
                    with device.stage(item.name) as out, _reader(item) as src:
                        while True:
                            check(cancelled)
                            block = src.read(BLOCK)
                            if not block:
                                break
                            device.verify()
                            out.write(block)
                            if progress:
                                progress(i, out.tell())
                        if out.tell() != item.size:
                            raise DeviceError("Source changed")
                    completed.add(item.name)
                    free -= item.size
                    status = COPIED
                except Cancelled:
                    status = stop = CANCELLED
                except DeviceError as exc:
                    status = str(exc)
                    if status in (OFFLINE, READ_ONLY, FULL):
                        stop = status
                except FileExistsError:
                    status = CONFLICT
                except OSError:
                    status = ERROR
            results[i] = replace(item, status=status)
    return replace(plan, items=tuple(results), free=max(0, free))
