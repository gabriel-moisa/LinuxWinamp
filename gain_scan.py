"""ReplayGain 2.0 preview and explicitly selected, transactional tag updates."""

import math
import os
import shutil
import subprocess
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from selectors import EVENT_READ, DefaultSelector

import batch_tags
import tag_editor
from media import TAG_ERRORS, metadata
from playlists import ext
from replaygain import comment_gains, gain_key, usable

# media selects the bundled Mutagen before importing the individual formats.
# isort: split
from mutagen.id3 import TXXX
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4
from mutagen.oggopus import OggOpus

_TARGET = -18.0
_ERRORS = TAG_ERRORS + (RuntimeError,)
# astats sees even the final incomplete 100 ms buffer, which has no R128
# metadata. Its peak in dB also has more precision than r128.sample_peak.
_FILTER = (
    "ebur128=metadata=1,"
    "astats=metadata=1:reset=0:measure_perchannel=none:measure_overall=Peak_level,"
    "ametadata=mode=print:file=-"
)


@dataclass(slots=True)
class Row:
    src: str
    original: tuple | None
    aliases: tuple
    album: str
    artist: str
    group: tuple
    error: str
    track_gain: float | None = None
    track_peak: float | None = None
    album_gain: float | None = None
    album_peak: float | None = None


class _Cancelled(Exception):
    pass


def _check(cancelled):
    if cancelled and cancelled():
        raise _Cancelled


def _lines(process, cancelled):
    """Read incrementally, allowing cancellation even while the decoder is silent."""
    with DefaultSelector() as selector:
        selector.register(process.stdout, EVENT_READ)
        tail = b""
        while True:
            _check(cancelled)
            if not selector.select(0.1):
                continue
            block = os.read(process.stdout.fileno(), 65536)
            if not block:
                if tail:
                    yield tail
                return
            *lines, tail = (tail + block).split(b"\n")
            yield from lines


def _measure(path, cancelled):
    # Only local demuxers for the supported audio sources are allowed. Never
    # pass through playlist inputs or automatically follow a network URL.
    command = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-filter_threads",
        "1",
        "-protocol_whitelist",
        "file",
        "-format_whitelist",
        "mp3,flac,ogg,mov,wav",
        "-i",
        str(path),
        "-map",
        "0:a:0",
        "-af",
        _FILTER,
        "-f",
        "null",
        "-",
    ]
    blocks = Counter()
    peak_db = -math.inf
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        try:
            for line in _lines(process, cancelled):
                if line.startswith(b"lavfi.r128.M="):
                    level = float(line.split(b"=")[1])
                    if -70 < level < 100:
                        blocks[level] += 1
                elif line.startswith(b"lavfi.astats.Overall.Peak_level="):
                    peak_db = max(peak_db, float(line.split(b"=")[1]))
            if process.wait():
                raise ValueError("Decoding failed")
        finally:
            if process.poll() is None:
                process.kill()
    return blocks, 10 ** (peak_db / 20)


def _gain(blocks):
    # EBU Tech 3343: 400 ms windows at 100 ms steps. _measure applies the
    # absolute gate. Pool energies across tracks before the relative -10 LU
    # gate so that long tracks keep their weight and silence stays excluded.
    energy = [(10 ** (level / 10), count) for level, count in blocks.items()]
    threshold = math.fsum(e * n for e, n in energy) / blocks.total() / 10
    total = math.fsum(e * n for e, n in energy if e > threshold)
    count = sum(n for e, n in energy if e > threshold)
    return round(_TARGET - 10 * math.log10(total / count), 2)


def _row(snapshot):
    if (
        snapshot.error == "Unsupported format"
        and snapshot.format == "WAV"
        and Path(snapshot.src).is_file()
    ):
        # RIFF files can be measured safely. Our editor deliberately does
        # not rewrite their mixed INFO and ID3 metadata.
        snapshot.values = metadata(snapshot.src)
    artist = snapshot.values.get("albumartist") or snapshot.values.get("artist", "")
    album = snapshot.values.get("album", "")
    key = (artist.strip().casefold(), album.strip().casefold())
    if not key[1]:
        key = (str(Path(snapshot.src).absolute().parent),)
    return Row(
        snapshot.src, snapshot.original, snapshot.aliases, album, artist, key, snapshot.error
    )


def _unchanged(row):
    if any(tag_editor.signature(Path(src)) != row.original for src in (row.src, *row.aliases)):
        raise FileExistsError(row.src)


def scan(sources, *, album=False, cancelled=None, progress=None):
    """Analyze the selection without writing. An interrupted group is never offered."""
    snapshots = batch_tags.preview(sources, cancelled=cancelled)
    if cancelled and cancelled():
        return []
    rows = [_row(s) for s in snapshots]
    available = shutil.which("ffmpeg")
    groups = defaultdict(list)
    for row in rows:
        groups[row.group].append(row)
    done = 0
    try:
        for group in groups.values():
            combined = Counter()
            for row in group:
                _check(cancelled)
                wave = (
                    row.error == "Unsupported format"
                    and ext(row.src) == "wav"
                    and Path(row.src).is_file()
                )
                measurable = wave or row.error in ("", "Read-only file", "Hard-linked file")
                if measurable and not available:
                    row.error = "FFmpeg is required"
                elif measurable:
                    try:
                        _unchanged(row)
                        blocks, peak = _measure(Path(row.src).resolve(strict=True), cancelled)
                        _unchanged(row)
                        if not blocks or not usable("replaygain-track-peak", peak):
                            row.error = "No measurable audio"
                        else:
                            row.track_gain = _gain(blocks)
                            row.track_peak = peak
                            if album:
                                combined.update(blocks)
                    except FileExistsError:
                        row.error = "File changed"
                    except FileNotFoundError:
                        row.error = (
                            "FFmpeg is required" if not shutil.which("ffmpeg") else "File not found"
                        )
                    except _ERRORS:
                        row.error = "Analysis failed"
                done += 1
                if progress:
                    progress(done, len(rows))
            if album:
                if any(r.track_gain is None for r in group):
                    for row in group:
                        row.error = row.error or "Album incomplete"
                else:
                    value = _gain(combined)
                    peak = max(r.track_peak for r in group)
                    for row in group:
                        row.album_gain, row.album_peak = value, peak
        _check(cancelled)
    except _Cancelled:
        return []
    return rows


def _set_gains(audio, row):
    """Write standard comment names, ID3 TXXX, iTunes atoms or Opus Q7.8."""
    if audio.tags is None:
        audio.add_tags()
    before = comment_gains(audio.tags)
    reference = before.get("replaygain-reference-level", 89)
    changes = {}
    replace = set()
    for scope, gain, peak in (
        ("track", row.track_gain, row.track_peak),
        ("album", row.album_gain, row.album_peak),
    ):
        if gain is None and scope == "album":
            continue
        key = f"replaygain-{scope}-gain"
        top = f"replaygain-{scope}-peak"
        r128 = f"r128-{scope}-gain"
        if not usable(key, gain) or not usable(top, peak):
            raise ValueError("Invalid measurement")
        replace.update((key, top, r128))
        if isinstance(audio, OggOpus):
            # RFC 7845 §5.2.1: Q7.8 at -23 LUFS, no competing ReplayGain
            # comments. FFmpeg has already applied the Opus header gain.
            value = round((gain - 5) * 256)
            if not -32768 <= value <= 32767:
                raise ValueError("Invalid R128 gain")
            changes[r128] = str(value)
        else:
            # Preserve a custom reference, including its effect on album tags
            # when only the track is being updated.
            value = gain + reference - 89
            if not usable(key, value):
                raise ValueError("Invalid gain")
            changes[key] = f"{value:+.2f} dB"
            changes[top] = f"{peak:.8f}"
    for key in list(audio.tags.keys()):
        if gain_key(key) in replace:
            del audio.tags[key]
    for key, text in changes.items():
        name = key.upper().replace("-", "_")
        if isinstance(audio, MP3):
            audio.tags.add(TXXX(encoding=3, desc=name, text=[text]))
        elif isinstance(audio, MP4):
            audio["----:com.apple.iTunes:" + name.lower()] = [text.encode("ascii")]
        else:
            audio[name] = [text]


def _write(row, cancelled):
    source = Path(row.src)
    _unchanged(row)
    path = source.resolve(strict=True)
    stat = path.stat()
    if stat.st_nlink != 1 or ext(path) not in tag_editor.EDITABLE or not path.is_file():
        raise FileExistsError(row.src)
    if (
        not stat.st_mode & 0o222
        or not os.access(path, os.W_OK)
        or not path.parent.stat().st_mode & 0o222
        or not os.access(path.parent, os.W_OK | os.X_OK)
    ):
        raise PermissionError(row.src)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=path.parent, prefix=".linuxwinamp-", suffix=path.suffix, delete=False
        ) as copy:
            temp = Path(copy.name)
            with path.open("rb") as stream:
                while data := stream.read(1024 * 1024):
                    _check(cancelled)
                    copy.write(data)
        shutil.copystat(path, temp)
        audio = tag_editor._container(temp)
        previous = tag_editor._protected_tags(audio, {})
        _set_gains(audio, row)
        expected = tag_editor._protected_tags(audio, {})
        if expected == previous:
            _unchanged(row)
            return "unchanged"
        audio.save()
        if tag_editor._protected_tags(tag_editor._container(temp), {}) != expected:
            raise ValueError("Tag verification failed")
        _check(cancelled)
        _unchanged(row)
        if source.resolve(strict=True) != path:
            raise FileExistsError(row.src)
        os.replace(temp, path)
        return "saved"
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def save(rows, *, cancelled=None, progress=None):
    """Commit only approved rows. Every completed file is separately verified."""
    results = []
    stopped = False
    for done, row in enumerate(rows, 1):
        result = batch_tags.Result(row.src, "failed", row.error, aliases=row.aliases)
        try:
            if stopped:
                raise _Cancelled
            _check(cancelled)
            if not row.error:
                result.status = _write(row, cancelled)
                if result.status == "saved":
                    result.info = metadata(row.src)
        except _Cancelled:
            stopped = True
            result.status = "cancelled"
        except _ERRORS as err:
            result.error = batch_tags._error(err, writing=True)
        results.append(result)
        if not stopped and progress:
            progress(done, len(rows))
    return results
