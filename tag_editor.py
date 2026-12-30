"""Transactional file tag editing for supported audio containers."""

import base64
import os
import shutil
import tempfile
from pathlib import Path

from PyQt6.QtCore import QBuffer, QIODevice, Qt, QThread, pyqtSignal
from PyQt6.QtGui import QImageReader

from media import MAX_COVER, TAG_ERRORS, TAG_KEYS, metadata, mutagen, tag_text
from playlists import ext

# Import after media has selected the bundled version of Mutagen.
# isort: split
from mutagen.flac import FLAC, Picture
from mutagen.id3 import APIC
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4, MP4Cover
from mutagen.oggopus import OggOpus
from mutagen.oggvorbis import OggVorbis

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
MP4_FIELDS = {
    "title": "©nam",
    "artist": "©ART",
    "album": "©alb",
    "albumartist": "aART",
    "genre": "©gen",
    "date": "©day",
    "tracknumber": "trkn",
    "discnumber": "disk",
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


def _image_info(data):
    if not isinstance(data, bytes) or not 0 < len(data) <= MAX_COVER:
        raise ValueError("Invalid artwork size")
    # Force the decoder. Never send an arbitrary file to Qt's plugin autodetection.
    if data.startswith(b"\x89PNG\r\n\x1a\n") and data.endswith(b"\0\0\0\0IEND\xaeB\x60\x82"):
        fmt = b"png"
    elif data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9"):
        fmt = b"jpeg"
    else:
        raise ValueError("Expected JPEG or PNG artwork")
    buffer = QBuffer()
    buffer.setData(data)
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer, fmt)
    reader.setAutoDetectImageFormat(False)
    size = reader.size()
    if size.isEmpty() or size.width() * size.height() > 48_000_000:
        raise ValueError("Invalid artwork dimensions")
    if max(size.width(), size.height()) > 512:
        reader.setScaledSize(size.scaled(512, 512, Qt.AspectRatioMode.KeepAspectRatio))
    decoded = reader.read()
    if decoded.isNull():
        raise ValueError("Invalid artwork")
    return "image/" + fmt.decode(), size, 32 if decoded.hasAlphaChannel() else 24


def validate_artwork(data):
    """Reject missing, corrupt and oversized images before accepting an edit."""
    _image_info(data)


def _picture(encoded):
    # Preserve unrecognised comments verbatim when editing a different picture.
    if len(encoded) <= MAX_COVER * 2:
        try:
            return Picture(base64.b64decode(encoded))
        except TAG_ERRORS:
            pass
    return None


def _container(path):
    audio = mutagen.File(path)
    if audio is None or not isinstance(audio, (MP3, MP4, FLAC, OggVorbis, OggOpus)):
        raise ValueError(Path(path).name)
    return audio


def read_front(path):
    """Read only the embedded front, never a back cover or a neighbouring file."""
    audio = _container(path)
    if isinstance(audio, MP4):
        covers = audio.get("covr", [])
        return bytes(covers[0]) if covers and len(covers[0]) <= MAX_COVER else b""
    if isinstance(audio, MP3):
        pictures = audio.tags.getall("APIC") if audio.tags else []
    else:
        pictures = list(getattr(audio, "pictures", ()))
        pictures.extend(_picture(value) for value in audio.get("metadata_block_picture", []))
    for pic in pictures:
        if pic and pic.type == 3 and len(pic.data) <= MAX_COVER:
            return pic.data
    if not isinstance(audio, MP3):
        legacy = audio.get("coverart", [])
        if legacy and len(legacy[0]) <= MAX_COVER * 2:
            data = base64.b64decode(legacy[0])
            if len(data) <= MAX_COVER:
                return data
    return b""


def _assign(audio, key, values):
    if values:
        audio[key] = values
    elif key in audio:
        del audio[key]


def _set_front(audio, data, info):
    if data:
        mime, size, depth = info
        if audio.tags is None:
            audio.add_tags()
    if isinstance(audio, MP3):
        if audio.tags is None:
            return
        for frame in audio.tags.getall("APIC"):
            if frame.type == 3:
                del audio.tags[frame.HashKey]
        if data:
            # ID3 indexes APIC by description, not picture type. A blank
            # description can already belong to a back cover.
            desc = ""
            number = 1
            while "APIC:" + desc in audio.tags:
                desc = f"Front {number}"
                number += 1
            audio.tags.add(APIC(encoding=3, mime=mime, type=3, desc=desc, data=data))
    elif isinstance(audio, MP4):
        # MP4 has no picture types. Only the first covr atom is the front.
        covers = audio.get("covr", [])[1:]
        if data:
            fmt = MP4Cover.FORMAT_PNG if mime == "image/png" else MP4Cover.FORMAT_JPEG
            covers.insert(0, MP4Cover(data, imageformat=fmt))
        _assign(audio, "covr", covers)
    else:
        if data:
            pic = Picture()
            pic.type, pic.mime, pic.data = 3, mime, data
            pic.width, pic.height, pic.depth = size.width(), size.height(), depth
        blocks = [
            item
            for item in audio.get("metadata_block_picture", [])
            if getattr(_picture(item), "type", None) != 3
        ]
        # Migrate the first legacy COVERART only when it is the active front.
        # Further replacements must not consume the remaining legacy images.
        typed = len(blocks) != len(audio.get("metadata_block_picture", [])) or any(
            item.type == 3 for item in getattr(audio, "pictures", ())
        )
        if not typed and "coverart" in audio:
            for key in ("coverart", "coverartmime"):
                _assign(audio, key, audio.get(key, [])[1:])
        if isinstance(audio, FLAC):
            keep = [item for item in audio.pictures if item.type != 3]
            audio.clear_pictures()
            for item in ([pic] if data else []) + keep:
                audio.add_picture(item)
        elif data:
            blocks.insert(0, base64.b64encode(pic.write()).decode("ascii"))
        _assign(audio, "metadata_block_picture", blocks)


def _protected_tags(audio, changes):
    """Snapshot all unedited tags and the expected images for read-back."""
    if isinstance(audio, MP3):
        edited = {TAG_KEYS[key][-1] for key in changes}
        return {
            key: (v.type, v.mime, v.desc, v.data) if isinstance(v, APIC) else repr(v)
            for key, v in (audio.tags or {}).items()
            if key not in edited
        }
    if isinstance(audio, MP4):
        edited = {MP4_FIELDS[key] for key in changes}
        return {
            key: [(v.imageformat, v) for v in values] if key == "covr" else values
            for key, values in (audio.tags or {}).items()
            if key not in edited
        }
    pictures = [pic.write() for pic in getattr(audio, "pictures", ())]
    return pictures, {key: audio[key] for key in audio if key.lower() not in changes}


def write_tags(path, changes, original, artwork=None):
    """Only replace the original if all requested changes survive a read-back."""
    source = Path(path)
    path = source.resolve(strict=True)
    if not changes and artwork is None:
        return
    stat = path.stat()
    if (
        ext(path) not in EDITABLE
        or not path.is_file()
        or stat.st_nlink != 1
        or not stat.st_mode & 0o222
        or not os.access(path, os.W_OK)
        or not path.parent.stat().st_mode & 0o222
        or not os.access(path.parent, os.W_OK | os.X_OK)
    ):
        raise PermissionError(str(path))
    if signature(path) != original:
        raise FileExistsError(str(path))
    for key in changes:
        if key not in FIELDS:
            raise ValueError(key)
    if artwork is not None and not isinstance(artwork, bytes):
        raise ValueError("Expected artwork bytes")
    info = _image_info(artwork) if artwork else None
    with tempfile.NamedTemporaryFile(
        dir=path.parent, prefix=".linuxwinamp-", suffix=path.suffix, delete=False
    ) as copy:
        temp = Path(copy.name)
    try:
        shutil.copy2(path, temp)
        audio = _container(temp)
        before = _protected_tags(audio, changes) if artwork == b"" and not changes else None
        if artwork is not None:
            _set_front(audio, artwork, info)
        protected = _protected_tags(audio, changes)
        if protected == before:
            return
        if artwork is not None:
            audio.save()
        if changes:
            audio = mutagen.File(temp, easy=True)
            if audio is None:
                raise ValueError(path.name)
            if audio.tags is None:
                audio.add_tags()
            for key, value in changes.items():
                _assign(audio, key, [value] if value else [])
            audio.save()
            check = mutagen.File(temp, easy=True)
            if check is None:
                raise ValueError(path.name)
            for key, value in changes.items():
                if not matching_value(key, value, tag_text(check, TAG_KEYS[key])):
                    raise ValueError(f"{key} · {value}")
        if _protected_tags(_container(temp), changes) != protected:
            raise ValueError("Tag verification failed")
        if source.resolve(strict=True) != path or signature(path) != original:
            raise FileExistsError(str(path))
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


class TagWriter(QThread):
    saved = pyqtSignal(str, dict)
    failed = pyqtSignal(str)

    def __init__(self, src, changes, original, artwork=None):
        super().__init__()
        self.src = src
        self.changes = changes
        self.original = original
        self.artwork = artwork

    def run(self):
        try:
            write_tags(self.src, self.changes, self.original, self.artwork)
            self.saved.emit(self.src, metadata(self.src))
        except FileExistsError:
            self.failed.emit("File changed")
        except TAG_ERRORS as err:
            self.failed.emit(str(err))
