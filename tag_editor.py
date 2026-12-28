"""Transactional file tag editing for supported audio containers."""

import os
import shutil
import tempfile
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal

from media import TAG_ERRORS, TAG_KEYS, metadata, mutagen, tag_text
from playlists import ext

EDITABLE = {"mp3", "flac", "m4a", "m4b", "ogg", "oga", "opus"}
FIELDS = {
    "title": "Title",
    "artist": "Artist",
    "album": "Album",
    "albumartist": "Album artist",
    "genre": "Genre",
    "date": "Date",
    "tracknumber": "Track number",
    "discnumber": "Disc number",
}


def signature(path):
    stat = path.stat()
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def matching_value(key, expected, actual):
    if actual == expected:
        return True
    if key in ("tracknumber", "discnumber") and expected and actual:
        return [int(x) for x in expected.split("/")] == [int(x) for x in actual.split("/")]
    return False


def write_tags(path, changes, original):
    """Only replace the original if all requested changes survive a read-back."""
    path = Path(path).resolve(strict=True)
    if not changes:
        return
    if ext(path) not in EDITABLE or not path.is_file() or not os.access(path, os.W_OK):
        raise PermissionError(str(path))
    if signature(path) != original:
        raise FileExistsError(str(path))
    with tempfile.NamedTemporaryFile(
        dir=path.parent, prefix=".linuxwinamp-", suffix=path.suffix, delete=False
    ) as copy:
        temp = Path(copy.name)
    try:
        shutil.copy2(path, temp)
        audio = mutagen.File(temp, easy=True)
        if audio is None:
            raise ValueError(path.name)
        if audio.tags is None:
            audio.add_tags()
        for key, value in changes.items():
            if key not in FIELDS:
                raise ValueError(key)
            if value:
                audio[key] = [value]
            elif key in audio:
                del audio[key]
        audio.save()
        check = mutagen.File(temp, easy=True)
        if check is None:
            raise ValueError(path.name)
        for key, value in changes.items():
            if not matching_value(key, value, tag_text(check, TAG_KEYS[key])):
                raise ValueError(f"{key} · {value}")
        if signature(path) != original:
            raise FileExistsError(str(path))
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


class TagWriter(QThread):
    saved = pyqtSignal(str, dict)
    failed = pyqtSignal(str)

    def __init__(self, src, changes, original):
        super().__init__()
        self.src = src
        self.changes = changes
        self.original = original

    def run(self):
        try:
            write_tags(self.src, self.changes, self.original)
            self.saved.emit(self.src, metadata(self.src))
        except FileExistsError:
            self.failed.emit("File changed")
        except TAG_ERRORS as err:
            self.failed.emit(str(err))
