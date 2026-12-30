"""Plan local conversions without writing, then encode one private output at a time."""

import errno
import os
import re
import tempfile
import unicodedata
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import QProcess, QThread, pyqtSignal

from conversion import encoding_args, percentage
from playlists import CONTROL, DRIVE, publish_copy, web
from replaygain import FIELDS as GAIN_FIELDS
from replaygain import gain_key

FORMATS = ("flac", "wav", "mp3", "m4a", "opus")
QUALITIES = {
    "flac": tuple(range(13)),
    "wav": (16, 24, 32),
    "mp3": (64, 96, 128, 160, 192, 224, 256, 320),
    "m4a": (64, 96, 128, 160, 192, 256, 320),
    "opus": (48, 64, 96, 128, 160, 192, 256),
}
_LOSSLESS_RATES = (0, 16000, 22050, 24000, 32000, 44100, 48000, 88200, 96000, 192000)
RATES = {
    "flac": _LOSSLESS_RATES,
    "wav": _LOSSLESS_RATES,
    "mp3": (0, 32000, 44100, 48000),
    "m4a": (0, 32000, 44100, 48000, 88200, 96000),
    "opus": (0, 48000),
}
CHANNELS = (0, 1, 2)
_DEFAULTS = {"flac": 5, "wav": 16, "mp3": 192, "m4a": 192, "opus": 128}
DEFAULT_PROFILE = {"format": "flac", "quality": 5, "rate": 0, "channels": 0}
DEFAULT_PATTERN = "{artist}/{album}/{track} - {title}"
_TOKEN = re.compile(r"\{(artist|album|title|track|filename)\}")
_INVALID = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f]')
_SKIPPED = {"Streams", "File already exists", "Duplicate destination"}


def validate_profile(value):
    """Reject arbitrary FFmpeg options, invalid combinations and JSON booleans."""
    if not isinstance(value, dict) or value.keys() - DEFAULT_PROFILE.keys():
        raise ValueError("Invalid conversion profile")
    fmt = value.get("format")
    if fmt not in FORMATS:
        raise ValueError("Invalid conversion profile")
    result = {**DEFAULT_PROFILE, "quality": _DEFAULTS[fmt], **value}
    for key, allowed in (("quality", QUALITIES[fmt]), ("rate", RATES[fmt]), ("channels", CHANNELS)):
        if type(result[key]) is not int or result[key] not in allowed:
            raise ValueError("Invalid conversion profile")
    return result


def validate_pattern(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 512:
        raise ValueError("Invalid filename pattern")
    value = value.strip()
    literal = _TOKEN.sub("", value)
    if (
        CONTROL.search(value)
        or DRIVE.match(value)
        or any(c in literal for c in "{}\\")
        or value.startswith("~")
        or any(not part.strip(" .") for part in value.split("/"))
    ):
        raise ValueError("Invalid filename pattern")
    return value


def _component(value):
    # A slash in a tag never becomes a path separator. Leave room for the suffix.
    name = _INVALID.sub("-", unicodedata.normalize("NFC", value)).strip(" .")
    return name.encode("utf-8")[:220].decode("utf-8", "ignore").rstrip(" .") or "Unknown"


def _relative(source, info, pattern, fmt):
    track = str(info.get("tracknumber") or "").split("/")[0].strip()
    values = {
        "filename": source.stem,
        "artist": info.get("artist") or "Unknown",
        "album": info.get("album") or "Unknown",
        "title": info.get("title") or source.stem,
        "track": track.zfill(2) if track.isdecimal() else track,
    }
    parts = []
    for template in pattern.split("/"):
        part = _TOKEN.sub(lambda m: str(values[m[1]]), template)
        if not track and template.startswith("{track}"):
            part = part.lstrip(" .-_")
        parts.append(_component(part))
    return Path(*parts[:-1], parts[-1] + "." + fmt)


@dataclass(slots=True)
class Plan:
    src: str
    path: str
    profile: dict
    original: tuple | None = None
    error: str = ""


@dataclass(slots=True)
class Result:
    src: str
    path: str
    status: str
    error: str = ""
    warnings: tuple[str, ...] = ()
    details: str = ""


def _can_be_directory(path):
    while not path.exists():
        if path.is_symlink() or path.parent == path:
            return False
        path = path.parent
    return path.is_dir()


def _root(folder):
    try:
        path = Path.home() / "Music" if folder is None else Path(folder).expanduser()
        if path.is_absolute():
            path = path.resolve()
            if _can_be_directory(path):
                return path
    except (OSError, RuntimeError, TypeError, ValueError):
        pass
    raise ValueError("Invalid destination folder")


def preview(
    sources,
    root=None,
    pattern=DEFAULT_PATTERN,
    profile=None,
    *,
    lookup=None,
    cancelled=None,
    progress=None,
):
    """Return one row per selected occurrence, including blocked output names."""
    from media import metadata
    from tag_editor import signature

    profile = validate_profile(DEFAULT_PROFILE if profile is None else profile)
    root = _root(root)
    pattern = validate_pattern(pattern)
    sources = list(map(str, sources))
    rows, seen = [], set()
    for done, src in enumerate(sources, 1):
        if cancelled and cancelled():
            break
        row = Plan(src, "", profile.copy())
        rows.append(row)
        try:
            if web(src):
                row.error = "Streams"
            elif not Path(src).is_file():
                row.error = "File not found"
            else:
                source = Path(src)
                row.original = signature(source)
                info = (lookup or {}).get(src) or metadata(src)
                dest = root / _relative(source, info, pattern, profile["format"])
                row.path = str(dest)
                key = row.path.casefold()
                if signature(source) != row.original:
                    row.error = "File changed"
                elif dest.parent.resolve() != dest.parent or not _can_be_directory(dest.parent):
                    row.error = "Invalid destination folder"
                elif os.path.lexists(dest):
                    row.error = "File already exists"
                elif key in seen:
                    row.error = "Duplicate destination"
                else:
                    seen.add(key)
        except (OSError, RuntimeError, ValueError):
            row.error = "Invalid destination folder"
        if progress:
            progress(done, len(sources))
    return rows


def _options(profile, fields):
    fmt, quality = profile["format"], profile["quality"]
    codecs = {
        "flac": "flac",
        "wav": f"pcm_s{quality}le",
        "mp3": "libmp3lame",
        "m4a": "aac",
        "opus": "libopus",
    }
    # Never carry stale loudness tags, chapters or cover video streams through
    # FFmpeg's automatic metadata mapping. Restore known text and artwork below.
    args = [
        "-map_metadata",
        "-1",
        "-map_metadata:s:a",
        "-1",
        "-map_chapters",
        "-1",
        "-c:a",
        codecs[fmt],
    ]
    if fmt == "flac":
        args += ["-compression_level", str(quality)]
    elif fmt != "wav":
        args += ["-b:a", f"{quality}k"]
    if profile["rate"]:
        args += ["-ar", str(profile["rate"])]
    if profile["channels"]:
        args += ["-ac", str(profile["channels"])]
    names = {"albumartist": "album_artist", "tracknumber": "track", "discnumber": "disc"}
    for key, value in fields.items():
        if "\x00" not in value and len(value.encode()) <= 8192:
            args += ["-metadata", f"{names.get(key, key)}={value}"]
    return args


def _source(src, warnings):
    from media import TAG_ERRORS, TAG_KEYS, embedded_art, metadata, mutagen
    from tag_editor import EDITABLE, FIELDS, MP4_FIELDS, read_front

    info = metadata(src)
    fields = {k: info[k] for k in FIELDS if info.get(k)}
    cover = None
    gain = bool(info.get("replaygain"))
    try:
        raw = mutagen.File(src)
        if raw is not None:
            known = {key.lower() for names in TAG_KEYS.values() for key in names}
            known.update(k.lower() for k in MP4_FIELDS.values())
            known.update(
                (
                    "encoder",
                    "tsse",
                    "©too",
                    "metadata_block_picture",
                    "coverart",
                    "coverartmime",
                    "covr",
                )
            )
            keys = {key.lower() for key in raw}
            gains = {
                key
                for key in keys
                if gain_key(key) in GAIN_FIELDS or key.startswith(("rva2:", "itunnorm"))
            }
            gain = gain or bool(gains)
            if any(not key.startswith("apic:") for key in keys - known - gains):
                warnings.append("Some tags were not preserved")
            if info["fmt"].lower() in EDITABLE:
                # The player's filename fallback is for display, not a title tag.
                if not keys.intersection(("title", "tit2", "©nam")):
                    fields.pop("title", None)
                cover = read_front(src)
            else:
                cover = embedded_art(raw)
    except TAG_ERRORS:
        if "Some tags were not preserved" not in warnings:
            warnings.append("Some tags were not preserved")
    if gain:
        warnings.append("ReplayGain removed")
    return info["length"], fields, cover


def _verify(output, profile, fields, cover, warnings):
    from media import TAG_ERRORS, metadata
    from tag_editor import matching_value, signature, write_tags

    info = metadata(str(output))
    if (
        not info.get("length")
        or info.get("replaygain")
        or any(profile[key] and profile[key] != info.get(key) for key in ("rate", "channels"))
    ):
        raise ValueError("Invalid audio output")
    try:
        matches = all(matching_value(k, v, info.get(k)) for k, v in fields.items())
    except ValueError:
        matches = False
    if not matches and "Some tags were not preserved" not in warnings:
        warnings.append("Some tags were not preserved")
    if cover:
        if profile["format"] != "wav":
            try:
                write_tags(output, {}, signature(output), cover)
                return
            except OSError:
                raise
            except TAG_ERRORS:
                pass
        warnings.append("Front cover not preserved")


@contextmanager
def _directory(folder):
    """Pin each directory as we descend, never following a newly inserted symlink."""
    flags = os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open("/", flags)
    try:
        for part in folder.parts[1:]:
            try:
                child = os.open(part, flags, dir_fd=fd)
            except FileNotFoundError:
                os.mkdir(part, mode=0o700, dir_fd=fd)
                child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield Path("/proc/self/fd") / str(fd)
    finally:
        os.close(fd)


class BatchConversion(QThread):
    """Sequential local encodes. Only publish a verified, complete file."""

    progress = pyqtSignal(int, int)
    result = pyqtSignal(object)

    def __init__(self, rows, parent=None):
        super().__init__(parent)
        self.rows = list(rows)
        self.results = []
        self.cancelled = False

    def cancel(self):
        self.cancelled = True
        self.requestInterruption()

    def _stopped(self):
        return self.cancelled or self.isInterruptionRequested()

    def _encode(self, index, src, output, options, seconds):
        process = QProcess()
        process.setWorkingDirectory(str(output.parent))
        process.start("ffmpeg", encoding_args(src, output.name, options))
        if not process.waitForStarted():
            raise FileNotFoundError(errno.ENOENT, process.errorString(), "ffmpeg")
        while process.state() != QProcess.ProcessState.NotRunning:
            if self._stopped():
                process.kill()
                process.waitForFinished()
                return
            process.waitForFinished(75)
            while process.canReadLine():
                value = percentage(bytes(process.readLine()), seconds)
                if value is not None:
                    self.progress.emit(index, value)
        if process.exitCode() or process.exitStatus() != QProcess.ExitStatus.NormalExit:
            error = bytes(process.readAllStandardError())[-4096:].decode(errors="replace").strip()
            if os.strerror(errno.ENOSPC) in error:
                raise OSError(errno.ENOSPC, error)
            raise ValueError(error or process.errorString())

    def _convert(self, index, row):
        from tag_editor import signature

        def outcome(status, error="", warnings=()):
            return Result(row.src, row.path, status, error, tuple(warnings))

        if self._stopped():
            return outcome("cancelled")
        if row.error:
            return outcome("skipped" if row.error in _SKIPPED else "failed", row.error)
        src = Path(row.src).absolute()
        dest = Path(row.path)
        if not dest.is_absolute() or ".." in dest.parts:
            return outcome("failed", "Invalid destination folder")
        if signature(src) != row.original:
            return outcome("failed", "File changed")
        profile = validate_profile(row.profile)
        if dest.suffix != "." + profile["format"]:
            return outcome("failed", "Invalid conversion profile")
        warnings = []
        with _directory(dest.parent) as folder:
            target = folder / dest.name
            if os.path.lexists(target):
                return outcome("skipped", "File already exists")
            with tempfile.TemporaryDirectory(prefix=".linuxwinamp-", dir=folder) as temp:
                output = Path(temp) / ("audio." + profile["format"])
                seconds, fields, cover = _source(str(src), warnings)
                self.progress.emit(index, 0)
                self._encode(index, src, output, _options(profile, fields), seconds)
                if self._stopped():
                    return outcome("cancelled")
                _verify(output, profile, fields, cover, warnings)
                if self._stopped():
                    return outcome("cancelled")
                if signature(src) != row.original:
                    return outcome("failed", "File changed")
                if folder.resolve() != dest.parent:
                    return outcome("failed", "Invalid destination folder")
                publish_copy(output, target)
        self.progress.emit(index, 100)
        return outcome("saved", warnings=warnings)

    def run(self):
        from media import TAG_ERRORS

        for index, row in enumerate(self.rows):
            try:
                result = self._convert(index, row)
            except FileExistsError:
                result = Result(row.src, row.path, "skipped", "File already exists")
            except TAG_ERRORS + (RuntimeError,) as err:
                error = "Conversion failed"
                if isinstance(err, FileNotFoundError):
                    error = "FFmpeg not found" if err.filename == "ffmpeg" else "File not found"
                elif isinstance(err, NotADirectoryError):
                    error = "Invalid destination folder"
                elif isinstance(err, PermissionError) or getattr(err, "errno", None) == errno.EROFS:
                    error = "Read-only file"
                elif getattr(err, "errno", None) in (errno.ENOSPC, errno.EDQUOT):
                    error = "Not enough free space"
                result = Result(row.src, row.path, "failed", error, details=str(err))
            self.results.append(result)
            self.result.emit(result)
