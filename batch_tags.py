"""Per-file previews and transactional tag updates, run by a worker thread."""

import errno
import os
import stat
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path

import tag_editor
from media import TAG_ERRORS, TAG_KEYS, metadata, mutagen, tag_text
from playlists import ext, web

# Path.resolve may raise RuntimeError for a symlink loop on Python 3.12.
_ERRORS = TAG_ERRORS + (RuntimeError,)


@dataclass(slots=True)
class Snapshot:
    src: str
    format: str
    original: tuple | None = None
    values: dict = field(default_factory=dict)
    error: str = ""
    aliases: tuple[str, ...] = ()
    _cover: bytes = b""

    @property
    def has_cover(self):
        return bool(self._cover)


@dataclass(slots=True)
class Result:
    src: str
    status: str
    error: str = ""
    info: dict = field(default_factory=dict)
    aliases: tuple[str, ...] = ()


def _error(err, *, writing=False):
    if isinstance(err, FileExistsError):
        return "File changed"
    if isinstance(err, FileNotFoundError):
        return "File not found"
    if isinstance(err, PermissionError) or getattr(err, "errno", None) == errno.EROFS:
        return "Read-only file"
    if getattr(err, "errno", None) in (errno.ENOSPC, errno.EDQUOT):
        return "Not enough free space"
    if writing and isinstance(err, ValueError):
        return "Invalid tag value"
    return "Could not save tags" if writing else "Could not read tags"


def _digest(artwork):
    # Avoid keeping a full copy of every embedded cover in a large selection.
    return sha256(artwork).digest() if artwork else artwork


def _snapshot(src, seen):
    if web(src):
        return Snapshot(src, "RADIO", error="Streams")
    row = Snapshot(src, ext(src).upper())
    try:
        path = Path(src).resolve(strict=True)
        row.format = ext(path).upper()
        row.original = tag_editor.signature(path)
        identity = row.original[:2]  # device and inode
        if earlier := seen.get(identity):
            earlier.aliases += (src,)
            if earlier.original != row.original:
                earlier.error = "File changed"
            return None
        seen[identity] = row
        info = path.stat()
        if not stat.S_ISREG(info.st_mode) or ext(path) not in tag_editor.EDITABLE:
            row.error = "Unsupported format"
            return row
        audio = mutagen.File(path, easy=True)
        if audio is None:
            row.error = "Could not read tags"
            return row
        # The player's display title falls back to the filename. A missing
        # title in a tag preview must instead remain an actual empty field.
        row.values = {k: tag_text(audio, TAG_KEYS[k]) for k in tag_editor.FIELDS}
        row._cover = _digest(tag_editor.read_front(path))
        if tag_editor.signature(Path(src)) != row.original:
            row.error = "File changed"
        elif info.st_nlink > 1:
            row.error = "Hard-linked file"
        elif (
            not info.st_mode & 0o222
            or not os.access(path, os.W_OK)
            or not path.parent.stat().st_mode & 0o222
            or not os.access(path.parent, os.W_OK | os.X_OK)
        ):
            row.error = "Read-only file"
    except _ERRORS as err:
        row.error = _error(err)
    return row


def preview(sources, *, cancelled=None, progress=None):
    """Read each unique file once, retaining aliases for cache updates."""
    sources = dict.fromkeys(map(str, sources))
    rows, seen = [], {}
    for done, src in enumerate(sources, 1):
        if cancelled and cancelled():
            break
        row = _snapshot(src, seen)
        if row is not None:
            rows.append(row)
        if progress:
            progress(done, len(sources))
    return rows


def changed_fields(row, changes):
    """Only listed fields participate. An explicit empty string clears a tag."""
    return {key: value for key, value in changes.items() if row.values.get(key) != value}


def cover_changed(row, artwork):
    return artwork is not None and _digest(artwork) != row._cover


def _plan(row, changes, digest):
    if row.error:
        return {}, False
    return changed_fields(row, changes), digest is not None and digest != row._cover


def planned_changes(rows, changes, artwork=None):
    """Report each file's effective edits in preview order, hashing the image once."""
    digest = _digest(artwork)
    return [_plan(row, changes, digest) for row in rows]


def _save(row, changes, artwork, digest):
    if row.error:
        return Result(row.src, "failed", row.error)
    try:
        if any(tag_editor.signature(Path(src)) != row.original for src in (row.src, *row.aliases)):
            return Result(row.src, "failed", "File changed")
        fields, replace_cover = _plan(row, changes, digest)
        if not fields and not replace_cover:
            return Result(row.src, "unchanged")
        if any(not isinstance(value, str) for value in fields.values()):
            return Result(row.src, "failed", "Invalid tag value")
        tag_editor.write_tags(
            Path(row.src), fields, row.original, artwork if replace_cover else None
        )
    except _ERRORS as err:
        return Result(row.src, "failed", _error(err, writing=True))
    return Result(row.src, "saved", info=metadata(row.src))


def apply(rows, changes, artwork=None, *, cancelled=None, progress=None):
    """Commit one snapshot at a time. Never refresh a stale signature implicitly."""
    results = []
    digest = _digest(artwork)
    stopped = False
    for done, row in enumerate(rows, 1):
        if not stopped and cancelled and cancelled():
            stopped = True
        result = Result(row.src, "cancelled") if stopped else _save(row, changes, artwork, digest)
        result.aliases = row.aliases
        results.append(result)
        if not stopped and progress:
            progress(done, len(rows))
    return results


def failed_sources(results):
    """Call preview on these paths before asking the user to confirm a retry."""
    return [
        src
        for result in results
        if result.status == "failed"
        for src in (result.src, *result.aliases)
    ]
