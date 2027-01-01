"""Media discovery, playlist I/O and two independent GStreamer playback pipelines."""

import base64
import contextlib
import json
import math
import os
import sqlite3
import struct
import sys
import threading
import time
from collections import deque
from pathlib import Path
from urllib.parse import urlparse

import gi
from PyQt6.QtCore import QObject, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QImage

import audio_output
import sound_tools
from equalizer import PRESETS, frequencies
from library_meta import index_fields, valid_fields
from listening import Listening, remembers
from playlists import LISTS, ext, normalize, read_playlist, web
from radio import StreamSession, configure_hls, configure_http
from replaygain import FIELDS as GAIN_FIELDS
from replaygain import OPTIONS as GAIN_OPTIONS
from replaygain import choose_adjustment, comment_gains, usable

gi.require_version("Gst", "1.0")
gi.require_version("GstBase", "1.0")
from gi.repository import GLib, Gst, GstBase


def compatible_bundle(plugins):
    # A checkout copied from a newer desktop may contain newer binary plugins.
    # Let the system discover its own codecs instead of shadowing them.
    try:
        version = (plugins.parent / "VERSION").read_text().strip().split(".")
        return int(version[0]) == Gst.VERSION_MAJOR and int(version[1]) <= Gst.VERSION_MINOR
    except (OSError, ValueError, IndexError):
        return False


ROOT = Path(__file__).resolve().parent
vendor = ROOT / "vendor/usr/lib"
if vendor.exists():
    sys.path.insert(0, str(vendor / "python3/dist-packages"))
plugins = ROOT / "vendor/linxamp-gst/plugins"
if not plugins.is_dir():
    plugins = ROOT / "vendor/linuxwinamp-gst/plugins"
# Old checkouts only extracted libav into the development package tree.
if not plugins.is_dir():
    plugins = ROOT / "vendor/unda-gst/plugins"
local_plugins = [plugins.resolve()] if plugins.is_dir() else list(vendor.glob("*/gstreamer-1.0"))
if plugins.is_dir() and not compatible_bundle(plugins):
    local_plugins = []
if local_plugins:
    os.environ["GST_PLUGIN_PATH_1_0"] = os.pathsep.join(
        filter(None, [*map(str, local_plugins), os.getenv("GST_PLUGIN_PATH_1_0")])
    )
import mutagen
from mutagen.easyid3 import EasyID3
from mutagen.easymp4 import EasyMP4Tags
from mutagen.mp4 import MP4Info

Gst.init(None)

# ASF may contain video. Keep it out of automatic audio-only crossfades.
VIDEO = {
    "mp4",
    "mkv",
    "m4v",
    "webm",
    "mpg",
    "mpeg",
    "m2v",
    "avi",
    "mov",
    "wmv",
    "asf",
    "ogv",
    "flv",
    "ts",
}
TRACKERS = {"mod", "xm", "it", "s3m", "mtm", "669"}
AUDIO = {
    *TRACKERS,
    "mp3",
    "ogg",
    "oga",
    "opus",
    "flac",
    "wav",
    "w64",
    "voc",
    "m4a",
    "m4b",
    "aac",
    "wma",
    "aif",
    "aiff",
    "ape",
    "mp2",
    "ac3",
    "mka",
    "wv",
    "au",
    "snd",
}
DEMO = str(ROOT / "demo.mp3")


def expand(inputs, *, station_names=None):
    for item in inputs:
        src = normalize(item)
        if web(src):
            yield src
        elif not Path(src).exists():
            raise FileNotFoundError(src)
        elif Path(src).is_dir():
            for base, dirs, names in os.walk(src):
                dirs.sort(key=str.casefold)
                for name in sorted(names, key=str.casefold):
                    if ext(name) in AUDIO | VIDEO:
                        yield str(Path(base) / name)
        elif not Path(src).is_file():
            raise ValueError(src)
        elif ext(src) in LISTS:
            yield from read_playlist(src, station_names=station_names)
        else:
            yield src


def basic_info(src):
    if web(src):
        try:
            title = urlparse(src).hostname or src
        except ValueError:
            title = src
        return {"title": title, "artist": "", "album": "", "length": 0, "fmt": "RADIO"}
    title, suffix = os.path.splitext(os.path.basename(src))
    return {"title": title, "artist": "", "album": "", "length": 0, "fmt": suffix[1:].upper()}


TAG_KEYS = {
    "title": ("title", "Title", "TIT2"),
    "artist": ("artist", "Author", "TPE1"),
    "album": ("album", "WM/AlbumTitle", "TALB"),
    "albumartist": ("albumartist", "album_artist", "WM/AlbumArtist", "TPE2"),
    "date": ("date", "year", "WM/Year", "TDRC"),
    "genre": ("genre", "WM/Genre", "TCON"),
    "tracknumber": ("tracknumber", "track", "WM/TrackNumber", "TRCK"),
    "discnumber": ("discnumber", "disc", "WM/PartOfSet", "TPOS"),
}
INFO_KEYS = {
    b"INAM": "title",
    b"IART": "artist",
    b"IPRD": "album",
    b"ICRD": "date",
    b"IGNR": "genre",
    b"ITRK": "tracknumber",
}
MAX_COVER = 16 * 1024 * 1024
TAG_ERRORS = (
    mutagen.MutagenError,
    OSError,
    LookupError,
    TypeError,
    ValueError,
    AttributeError,
    OverflowError,
    struct.error,
    ZeroDivisionError,
)


def wave_info(src):
    """Read RIFF INFO text fields without loading the audio chunk into memory."""
    info = {}
    with open(src, "rb") as f:
        header = f.read(12)
        if header[:4] != b"RIFF" or header[8:] != b"WAVE":
            return info
        end = min(os.fstat(f.fileno()).st_size, int.from_bytes(header[4:8], "little") + 8)
        while f.tell() + 8 <= end:
            part = f.read(8)
            if len(part) < 8:
                break
            size = int.from_bytes(part[4:], "little")
            limit = min(end, f.tell() + size)
            if part[:4] == b"LIST" and limit - f.tell() >= 4 and f.read(4) == b"INFO":
                while f.tell() + 8 <= limit:
                    field = f.read(8)
                    if len(field) < 8:
                        break
                    count = int.from_bytes(field[4:], "little")
                    offset = f.tell()
                    if offset + count > limit:
                        break
                    if field[:4] in INFO_KEYS and count < 65536:
                        raw = f.read(count).rstrip(b"\x00")
                        try:
                            text = raw.decode("utf-8")
                        except UnicodeDecodeError:
                            text = raw.decode("cp1252", errors="replace")
                        if text:
                            info[INFO_KEYS[field[:4]]] = text
                    f.seek(offset + count + count % 2)
            f.seek(limit + size % 2)
    return info


def tag_text(tag, keys):
    for name in keys:
        try:
            values = tag.get(name)
        except (KeyError, ValueError):
            continue
        if not values:
            continue
        values = getattr(values, "text", values)
        if not isinstance(values, (list, tuple)):
            values = [values]
        text = " / ".join(
            dict.fromkeys(str(value).strip() for value in values if str(value).strip())
        )
        if text:
            return text
    return ""


def mp4_bitrate(src, duration):
    """Average encoded kbps for the first audio track, even with no declared rate."""
    # Match MP4Info's track choice. Counting the whole file would include covers,
    # tags, other streams and container overhead. Never load the media payload.
    with contextlib.suppress(*TAG_ERRORS), open(src, "rb") as stream:
        atoms = mutagen.mp4.Atoms(stream)
        if b"moof" in atoms:
            return 0  # Fragmented media can put additional samples outside stsz.
        for track in atoms[b"moov"].findall(b"trak"):
            handler = track[b"mdia", b"hdlr"]
            if not 12 <= handler.datalength <= 4096:
                return 0
            ok, data = handler.read(stream)
            if not ok:
                return 0
            if data[8:12] != b"soun":
                continue
            table = track[b"mdia", b"minf", b"stbl", b"stsz"]
            if not 12 <= table.datalength <= 16 * 1024 * 1024:
                return 0
            ok, data = table.read(stream)
            if not ok:
                return 0
            flags, size, count = struct.unpack_from(">III", data)
            if flags or len(data) != 12 + (0 if size else 4 * count):
                return 0
            total = (
                size * count
                if size
                else sum(n for (n,) in struct.iter_unpack(">I", memoryview(data)[12:]))
            )
            if 0 < total <= os.fstat(stream.fileno()).st_size:
                return round(total * 8 / duration / 1000)
            return 0
    return 0


def metadata(src):
    data = basic_info(src)
    if web(src):
        return data
    if not Path(src).is_file():
        data["missing"] = True
        return data
    try:
        tag = mutagen.File(src, easy=True)
        data.update(index_fields(src, tag))
        if tag is not None:
            duration = getattr(tag.info, "length", 0)
            rate = getattr(tag.info, "sample_rate", 0)
            if data["fmt"] == "OPUS":
                rate = 48000
            data.update(
                length=duration if duration and math.isfinite(duration) and duration > 0 else 0,
                rate=rate,
                bitrate=round((getattr(tag.info, "bitrate", 0) or 0) / 1000),
                channels=getattr(tag.info, "channels", 0),
            )
            if not data["bitrate"] and data["length"] and isinstance(tag.info, MP4Info):
                data["bitrate"] = mp4_bitrate(src, data["length"])
            if data["fmt"] == "WAV":
                data.update(wave_info(src))
            elif data["fmt"] in ("WMA", "WMV", "ASF", "FLAC", "OGG", "OGA", "OPUS"):
                data["replaygain"] = comment_gains(tag)
            elif isinstance(tag.tags, (EasyID3, EasyMP4Tags)):
                # Easy tags hide the original TXXX and iTunes freeform keys.
                # Reuse the parsed container instead of reading large covers twice.
                raw = getattr(tag.tags, "_EasyID3__id3", None)
                if raw is None:
                    raw = getattr(tag.tags, "_EasyMP4Tags__mp4", None)
                if raw is not None:
                    data["replaygain"] = comment_gains(raw)
            # Easy tags already map all supported fields. Looking up raw aliases
            # for every absent field triggers an expensive wildcard search.
            easy = isinstance(tag.tags, (EasyID3, EasyMP4Tags))
            for field, keys in TAG_KEYS.items():
                text = tag_text(tag, keys[:1] if easy else keys)
                if text:
                    data[field] = text
    except TAG_ERRORS:
        return data  # Some playable containers have no readable tags.
    return data


def embedded_art(audio):
    if audio is None:
        return None
    pictures = list(getattr(audio, "pictures", ()))
    if getattr(audio.tags, "getall", None):
        pictures.extend(audio.tags.getall("APIC"))
    if "covr" in audio:
        for picture in audio["covr"]:
            if picture and len(picture) <= MAX_COVER:
                return bytes(picture)
    if "metadata_block_picture" in audio:
        from mutagen.flac import Picture

        for encoded in audio["metadata_block_picture"]:
            if len(encoded) <= MAX_COVER * 2:
                with contextlib.suppress(mutagen.MutagenError, ValueError):
                    pictures.append(Picture(base64.b64decode(encoded)))
    if pictures:
        # Prefer an explicit front cover over a booklet or back cover.
        for pic in sorted(pictures, key=lambda p: p.type != 3):
            if pic.data and len(pic.data) <= MAX_COVER:
                return pic.data
    if "coverart" in audio:
        encoded = audio["coverart"][0]
        if len(encoded) <= MAX_COVER * 2:
            return base64.b64decode(encoded)
    return None


def cover(src):
    if not src or web(src) or not Path(src).is_file():
        return None
    with contextlib.suppress(*TAG_ERRORS):
        data = embedded_art(mutagen.File(src))
        if data and len(data) <= MAX_COVER:
            return data
    location = Path(src)
    for name in (location.stem, "cover", "Cover", "folder", "Folder", "front", "Front"):
        for suffix in (".jpg", ".png", ".jpeg", ".JPG", ".PNG"):
            file = location.parent / (name + suffix)
            with contextlib.suppress(OSError):
                if file.is_file() and file.stat().st_size <= MAX_COVER:
                    with file.open("rb") as stream:
                        data = stream.read(MAX_COVER + 1)
                    if data and len(data) <= MAX_COVER:
                        return data
    return None


CACHE_VERSION = 5


def cached_tags(record):
    if isinstance(record, dict):
        version = record.get("version")
        tags = record.get("tags")
        if version == CACHE_VERSION:
            return tags
        # The only change since v4 was the MP4 audio bitrate fallback.
        # Let the normal scanner repair zeroes without reindexing every track.
        if (
            version == 4
            and isinstance(tags, dict)
            and (tags.get("bitrate") or tags.get("fmt") not in ("M4A", "M4B", "MP4", "M4V", "MOV"))
        ):
            return tags
    return None


class TagCache:
    """Disposable metadata index. Only the scanner thread owns its connection."""

    def __init__(self, path):
        self.db = None
        self.pending = []
        try:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            self.db = sqlite3.connect(path, timeout=0.15)
            self.db.execute("""CREATE TABLE IF NOT EXISTS tags (
                path TEXT PRIMARY KEY, mtime INTEGER, size INTEGER, data TEXT)""")
        except (OSError, sqlite3.Error):
            self.close()

    def read(self, src, *, force=False):
        if web(src) or self.db is None:
            return metadata(src)
        try:
            stat = os.stat(src)
        except OSError:
            return {**basic_info(src), "missing": True}
        key = (src, stat.st_mtime_ns, stat.st_size)
        try:
            row = (
                None
                if force
                else self.db.execute(
                    "SELECT data FROM tags WHERE path=? AND mtime=? AND size=?", key
                ).fetchone()
            )
            if row:
                try:
                    cached = cached_tags(json.loads(row[0]))
                except (ValueError, TypeError, RecursionError):
                    cached = None
                if (
                    isinstance(cached, dict)
                    and valid_fields(cached)
                    and all(
                        isinstance(cached.get(k), str) for k in ("title", "artist", "album", "fmt")
                    )
                    and all(isinstance(cached.get(k, ""), str) for k in TAG_KEYS)
                    and all(
                        type(cached.get(k, 0)) in (int, float)
                        and math.isfinite(cached.get(k, 0))
                        and cached.get(k, 0) >= 0
                        for k in ("length", "rate", "bitrate", "channels")
                    )
                    and "length" in cached
                    and isinstance(cached.get("replaygain", {}), dict)
                    and all(usable(k, v) for k, v in cached.get("replaygain", {}).items())
                ):
                    return cached
        except (sqlite3.Error, OverflowError, UnicodeError):
            return metadata(src)
        info = metadata(src)
        self.pending.append((*key, json.dumps({"version": CACHE_VERSION, "tags": info})))
        return info

    def flush(self):
        if self.pending and self.db is not None:
            try:
                with self.db:
                    self.db.executemany("INSERT OR REPLACE INTO tags VALUES(?,?,?,?)", self.pending)
            except sqlite3.Error:
                self.close()
            self.pending.clear()

    def close(self):
        if self.db is not None:
            self.db.close()
            self.db = None


class Scanner(QThread):
    # Hand over each batch once, without a Python -> QVariant -> Python copy.
    batch = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, items, cache_path, *, restore=False):
        super().__init__()
        self.items = items
        self.cache_path = cache_path
        self.restore = restore

    def run(self):
        cache = TagCache(self.cache_path)
        batch = []
        try:
            for item in self.items:
                try:
                    # Saved rows are already expanded, including any moved/missing files.
                    names = {}
                    sources = [item] if self.restore else expand([item], station_names=names)
                    for src in sources:
                        if self.isInterruptionRequested():
                            return
                        # A named stream needs neither a tag lookup nor a
                        # fallback title parsed from its URL.
                        info = {"station_name": names[src]} if src in names else cache.read(src)
                        batch.append((src, info))
                        if len(batch) >= (512 if names else 256):
                            self.batch.emit(batch)
                            batch = []
                            cache.flush()
                            if names:
                                # Stream rows have no file I/O. Give Qt a chance
                                # to paint and process input between bursts.
                                self.msleep(1)
                except (OSError, ValueError) as err:
                    self.failed.emit(str(err))
            if batch:
                self.batch.emit(batch)
            cache.flush()
        finally:
            cache.close()


# GstPlayFlags.TEXT, exposed as a bit in playbin's flags property.
PLAY_TEXT = 1 << 2


def hls_available():
    return bool(Gst.ElementFactory.find("hlsdemux2") and Gst.ElementFactory.find("playbin3"))


def hls_playlist(src):
    path = src.partition("?")[0].partition("#")[0] if web(src) else src
    return path.lower().endswith((".m3u8", ".m3u"))


def has_time_window(pipe):
    """A finite seek window without a total duration identifies live HLS."""
    query = Gst.Query.new_seeking(Gst.Format.TIME)
    if not pipe.query(query):
        return False
    _, seekable, start, end = query.parse_seeking()
    return seekable and 0 <= start < end


def transfer_interrupted(network, error, source):
    if not isinstance(source, Gst.Element):
        return False
    factory = source.get_factory()
    name = factory.get_name() if factory else ""
    failed = error.matches(Gst.StreamError.quark(), Gst.StreamError.FAILED)
    if name == "souphttpsrc":
        # A connection closed before the first byte can surface as a generic
        # stream failure. Never treat a decoder or output error this way.
        return failed and not network.http_status and not network.started
    return (
        network.hls_live
        and name in ("hlsdemux", "hlsdemux2")
        and (failed or error.matches(Gst.ResourceError.quark(), Gst.ResourceError.NOT_FOUND))
    )


VISUAL_MS = 40


def index_flac_start(_pipe, element):
    """Provide the time-zero seek point omitted by flacparse on indexed FLACs."""
    if (
        not isinstance(element, GstBase.BaseParse)
        or element.get_factory().get_name() != "flacparse"
    ):
        return

    # Without this point, a seek before the first nonzero SEEKTABLE entry
    # can land at byte zero. A sync-like pattern in metadata then trips
    # flacparse (GStreamer 1.28). Inspect only block headers in the buffers
    # the parser already pulls, even when a cover spans multiple reads.
    offset = 0
    last = False

    def first_frame(pad, probe):
        nonlocal offset, last
        buf = probe.get_buffer()
        if buf.offset > offset:
            return Gst.PadProbeReturn.REMOVE
        end = buf.offset + buf.get_size()
        if not offset:
            if end < 4 or buf.extract_dup(0, 4) != b"fLaC":
                return Gst.PadProbeReturn.REMOVE
            offset = 4
        while offset + 4 <= end:
            header = buf.extract_dup(offset - buf.offset, 4)
            if last:
                if header[0] == 0xFF and header[1] in (0xF8, 0xF9):
                    pad.get_parent_element().add_index_entry(offset, 0, True, True)
                return Gst.PadProbeReturn.REMOVE
            # One last-block bit, seven type bits and a 24-bit payload size.
            last = bool(header[0] & 0x80)
            offset += 4 + int.from_bytes(header[1:], "big")
        return Gst.PadProbeReturn.OK

    element.get_static_pad("sink").add_probe(Gst.PadProbeType.BUFFER, first_frame)


class Deck:
    def __init__(self, src, settings, gain_tags=None, *, adaptive=False, rate=48000):
        self.src = src
        self.album = None
        self.album_handler = self.veto_probe = None
        self.mono = False
        options = sound_tools.validated(settings.get("dsp"))
        self.rate = int(options["rate"] or rate)
        pcm = options["format"]
        output_caps = (
            f"audio/x-raw,format={pcm},rate={self.rate} ! "
            if pcm != "Auto"
            else (f"audio/x-raw,rate={self.rate} ! " if options["rate"] else "")
        )
        limit = 0.98 * 10 ** (options["limit"] / 20)
        # hlsdemux2 requires a streams-aware pipeline. Ordinary files keep
        # playbin's track selectors and paused subtitle switching.
        self.adaptive = adaptive
        self.pipe = Gst.ElementFactory.make("playbin3" if adaptive else "playbin")
        output = settings.get("audio_output", "")
        sink = audio_output.description(output)
        self.audio = Gst.parse_bin_from_description(
            f"audioconvert ! audioresample ! audio/x-raw,format=F32LE,channels=2,rate={self.rate} ! "
            "audioamplify name=normalizer clipping-method=none ! "
            "audioamplify name=pre clipping-method=none ! equalizer-nbands name=eq num-bands=10 ! "
            "audiopanorama method=simple name=pan ! audioconvert name=mixer ! "
            f"audio/x-raw,format=F32LE,channels=2 ! {sound_tools.effects(options)}"
            f"audiodynamic threshold={limit} ratio=0 ! "
            "audioamplify name=master amplification=0 ! "
            # 257 frequency bins give a power-of-two (512 sample) FFT.
            f"spectrum name=analyzer bands=257 threshold=-80 interval={VISUAL_MS * Gst.MSECOND} ! "
            "audioconvert ! audioresample ! " + output_caps + sink,
            True,
        )
        sound_tools.set_bands(self.audio, options, self.rate)
        audio_output.configure_buffer(self.audio, settings.get("output_buffer", 0))
        if output:
            audio_output.route(self.audio, output)
        # Playbin takes ownership of a child exposing a volume property.
        # Keep both gains private, with the master after the limiter so the
        # user's volume, mute and fades always bound the outgoing samples.
        self.master = self.audio.get_by_name("master")
        self.pre = self.audio.get_by_name("pre")
        self.normalizer = self.audio.get_by_name("normalizer")
        self.gain_lock = threading.Lock()
        self.gain_tags = dict(gain_tags or {})
        self.adjustment = None
        self.wave_pad = self.master.get_static_pad("src")
        self.wave_probe = None
        self.wave = deque(maxlen=1)
        self.wave_tail = None
        # A FLAC decoder can send three spectrum messages in one audio buffer.
        self.spectra = deque(maxlen=3)
        self.analyzer = self.audio.get_by_name("analyzer")
        self.video = Gst.ElementFactory.make("appsink")
        self.video.props.caps = Gst.Caps.from_string(
            "video/x-raw,format=BGRA,pixel-aspect-ratio=1/1"
        )
        self.video.props.drop = True
        self.video.props.wait_on_eos = False
        self.video.props.max_buffers = 1
        self.balance_video = Gst.ElementFactory.make("videobalance")
        if self.balance_video:
            self.pipe.props.video_filter = self.balance_video
        if settings.get("software_video") and not adaptive:
            self.pipe.props.flags = int(self.pipe.props.flags) | 0x1000
        self.adjust_video(settings)
        self.pipe.props.video_sink = self.video
        self.pipe.props.audio_sink = self.audio
        self.pending_streams = {}
        if web(src):
            self.pipe.connect("source-setup", configure_http)
            if adaptive:
                self.pipe.connect("element-setup", configure_hls, settings)
        elif ext(src) == "flac":
            self.pipe.connect("element-setup", index_flac_start)
        self.pipe.props.uri = src if web(src) else Path(src).absolute().as_uri()
        self.bus = self.pipe.get_bus()
        self.error_watch = None
        self.bands = [self.audio.get_by_name("eq").get_child_by_index(i) for i in range(10)]
        # Peaks produce the specified dB change at both ends of the bank.
        for band in self.bands:
            band.props.type = "peak"
        self.layout = None
        self.configure(settings)
        # Process tags on their way to the gain stage so the first sample
        # gets the same adjustment as the rest of the track.
        self.gain_pad = self.normalizer.get_static_pad("sink")
        self.gain_probe = self.gain_pad.add_probe(
            Gst.PadProbeType.EVENT_DOWNSTREAM, self.gain_event
        )

    def adjust_video(self, s):
        if self.pipe.find_property("av-offset"):
            self.pipe.props.av_offset = s.get("av_ms", 0) * Gst.MSECOND
        if self.balance_video:
            for name, default in (("brightness", 0), ("contrast", 100), ("saturation", 100)):
                self.balance_video.set_property(name, s.get(name, default) / 100)

    def visuals(self, mode, stereo=False):
        # GStreamer's spectrum still runs FFTs with messages disabled. At
        # 48 kHz, each 20 ms window fits one 512-sample FFT, versus three
        # per 40 ms. Reset the window between modes so a partial reading
        # without magnitudes never reaches the display.
        analyzer = self.analyzer.props
        if mode in ("spectrum", "preset"):
            analyzer.message_magnitude = True
            analyzer.interval = VISUAL_MS * Gst.MSECOND
            analyzer.post_messages = True
        else:
            analyzer.post_messages = False
            analyzer.interval = 20 * Gst.MSECOND
            analyzer.message_magnitude = False
        needs_buffer = mode in ("waveform", "preset") or stereo
        if needs_buffer and not self.wave_probe:
            self.wave_probe = self.wave_pad.add_probe(Gst.PadProbeType.BUFFER, self.capture_wave)
        elif not needs_buffer and self.wave_probe:
            self.wave_pad.remove_probe(self.wave_probe)
            self.wave_probe = None
        self.clear_visuals()

    def clear_visuals(self):
        self.spectra.clear()
        self.wave.clear()
        self.wave_tail = None

    def spectrum(self, sequential):
        if not sequential:
            # Video and transitions follow the faster transport clock.
            frame = self.spectra.pop()
            self.spectra.clear()
        else:
            frame = self.spectra.popleft()
        # GI without python3-gst does not expose GstValueList.
        values = frame.get_structure().to_string().partition("{")[2].partition("}")[0]
        return list(map(float, values.split(","))) if values else []

    def capture_wave(self, _pad, info):
        # Keep only the newest stereo buffer. Skip sample conversion entirely
        # while the waveform is hidden, paused or waiting for the next paint.
        self.wave.append(info.get_buffer())
        return Gst.PadProbeReturn.OK

    def visual_samples(self):
        if self.wave:
            buf, offset = self.wave.pop(), 0
        elif self.wave_tail:
            buf, offset = self.wave_tail
        else:
            return []
        # The master supplies interleaved F32 stereo. Draw one interval
        # at a time from longer buffers until the decoder supplies a newer one.
        remaining = (buf.get_size() - offset) // 8 * 8
        size = min(remaining, self.rate * VISUAL_MS // 1000 * 8)
        self.wave_tail = (buf, offset + size) if remaining > size else None
        if not size:
            return []
        return memoryview(buf.extract_dup(offset, size)).cast("f")

    def waveform(self, values=None):
        if values is None:
            values = self.visual_samples()
        step = 2 * max(1, len(values) // 1024)
        return [(values[i] + values[i + 1]) * 16384 for i in range(0, len(values), step)]

    @staticmethod
    def stereo_wave(values):
        # A preset uses the same post-fader buffer as the meters and scope.
        # Sample at most 512 points on each channel, including short tails.
        step = 2 * max(1, (len(values) + 1023) // 1024)
        return tuple(
            [int(max(-32768, min(32767, v * 32768))) for v in values[i::step]] for i in (0, 1)
        )

    @staticmethod
    def stereo_peaks(values):
        # Measure the two post-fader channels before the oscilloscope mixes
        # them to mono. A phase-inverted pair must still drive both meters.
        return tuple(min(1.0, max(map(abs, values[i::2]), default=0.0)) for i in (0, 1))

    def stream_count(self, kind):
        return 0 if self.adaptive else self.pipe.get_property("n-" + kind)

    def stream_names(self, kind):
        names = []
        codec = Gst.TAG_AUDIO_CODEC if kind == "audio" else Gst.TAG_SUBTITLE_CODEC
        for i in range(self.stream_count(kind)):
            tags = self.pipe.emit(f"get-{kind}-tags", i)
            parts = [str(i + 1)]
            if tags:
                for key in ("language-code", "title", codec):
                    if tags.get_tag_size(key):
                        value = tags.get_string(key)[1]
                        if value:
                            text = " ".join(value.split())[:72]
                            parts.append(text.upper() if key == "language-code" else text)
            names.append(" · ".join(parts))
        return names

    def selected_stream(self, kind):
        if self.adaptive:
            return -1
        if kind in self.pending_streams:
            return self.pending_streams[kind]
        if kind == "text" and not self.pipe.props.flags & PLAY_TEXT:
            return -1
        return self.pipe.get_property("current-" + kind)

    def request_stream(self, kind, index):
        if kind not in ("audio", "text"):
            return False
        count = self.stream_count(kind)
        first = -1 if kind == "text" else 0
        if not count or not first <= index < count:
            return False
        self.pending_streams[kind] = index
        return True

    def apply_streams(self):
        # A seek on a paused playbin can block during a subtitle switch.
        # Wait for playback and let the next cue arrive without forcing a seek.
        for kind, index in self.pending_streams.items():
            if index >= self.pipe.get_property("n-" + kind):
                continue
            if kind == "text":
                flags = int(self.pipe.props.flags)
                if bool(flags & PLAY_TEXT) != (index >= 0):
                    self.pipe.props.flags = flags & ~PLAY_TEXT if index < 0 else flags | PLAY_TEXT
            if index >= 0:
                self.pipe.set_property("current-" + kind, index)
        self.pending_streams.clear()

    def queue_album(self, album):
        self.album = album
        self.album_handler = self.pipe.connect("about-to-finish", album.queue_next)

    def album_boundary(self):
        if not self.album.started:
            self.album.started = True
            return
        track = self.album.boundary()
        if track:
            # Switch ReplayGain before even the first buffer of this stream.
            with self.gain_lock:
                self.gain_tags = track.gains.copy()
                self.apply_gain()
        elif not self.veto_probe:
            # This URI was queued before a stop-after request or queue edit.
            # Block its samples until Qt handles the ordinary end-of-track.
            self.veto_probe = self.gain_pad.add_probe(
                Gst.PadProbeType.BUFFER, lambda *_: Gst.PadProbeReturn.DROP
            )
        event = Gst.Structure.new_empty("linxamp-album-boundary")
        self.bus.post(Gst.Message.new_application(self.pipe, event))

    def gain_event(self, _pad, info):
        event = info.get_event()
        if self.album and event.type == Gst.EventType.STREAM_START:
            self.album_boundary()
        if event.type == Gst.EventType.TAG:
            tags = event.parse_tag()
            update = {}
            for i in range(tags.n_tags()):
                key = tags.nth_tag_name(i)
                if key in GAIN_FIELDS:
                    value = tags.get_value_index(key, 0)
                    if usable(key, value):
                        update[key] = value
            if update:
                with self.gain_lock:
                    self.gain_tags.update(update)
                    self.apply_gain()
        return Gst.PadProbeReturn.OK

    def apply_gain(self):
        value = choose_adjustment(self.gain_tags, self.gain_options)
        if value != self.adjustment:
            self.normalizer.props.amplification = 10 ** (value.applied / 20)
            self.adjustment = value

    def configure(self, s):
        with self.gain_lock:
            self.gain_options = {key: s[key] for key in GAIN_OPTIONS}
            self.apply_gain()
        if self.layout != s["eq_layout"]:
            self.layout = s["eq_layout"]
            for band, hz in zip(self.bands, frequencies(self.layout), strict=True):
                band.props.freq = hz
                band.props.bandwidth = (
                    hz / math.sqrt(2) if self.layout == "ISO" else min(hz * 0.75, 2400)
                )
        values = s["eq"] if s["enabled"] else PRESETS["Flat"]
        for band, gain in zip(self.bands, values[1:]):
            band.props.gain = gain
        self.pre.props.amplification = 10 ** (values[0] / 20)
        self.audio.get_by_name("pan").props.panorama = s["balance"] / 100
        if self.mono != s.get("mono", False):
            self.mono = s["mono"]
            audio_output.set_mono(self.audio.get_by_name("mixer"), self.mono)

    def watch_errors(self, signal):
        # Older HLS demuxers keep making requests until their first error is
        # handled. Wake the GUI immediately even when the player is hidden.
        self.bus.enable_sync_message_emission()
        self.error_watch = self.bus.connect("sync-message::error", lambda bus, _: signal.emit(bus))

    def close(self):
        if self.error_watch is not None:
            self.bus.disconnect(self.error_watch)
            self.bus.disable_sync_message_emission()
            self.error_watch = None
        if self.album_handler:
            self.album.cancelled = True
            self.pipe.disconnect(self.album_handler)
            self.album_handler = None
        self.pipe.set_state(Gst.State.NULL)
        if self.veto_probe:
            self.gain_pad.remove_probe(self.veto_probe)
            self.veto_probe = None
        self.visuals(None)
        if self.gain_probe:
            self.gain_pad.remove_probe(self.gain_probe)
            self.gain_probe = None


def input_error(err, source, deck):
    """Missing media and missing devices can both report RESOURCE_NOT_FOUND."""
    if source is None or source in (deck.audio, deck.video) or source.has_as_ancestor(deck.audio):
        return False
    return any(
        err.matches(Gst.ResourceError.quark(), code)
        for code in (
            Gst.ResourceError.NOT_FOUND,
            Gst.ResourceError.OPEN_READ,
            Gst.ResourceError.READ,
            Gst.ResourceError.NOT_AUTHORIZED,
        )
    ) or any(
        err.matches(Gst.StreamError.quark(), code)
        for code in (
            Gst.StreamError.TYPE_NOT_FOUND,
            Gst.StreamError.WRONG_TYPE,
            Gst.StreamError.CODEC_NOT_FOUND,
            Gst.StreamError.DECODE,
            Gst.StreamError.DEMUX,
            Gst.StreamError.FORMAT,
        )
    )


class Engine(QObject):
    ACTIVE_MS = 25
    BACKGROUND_MS = 125
    PAUSED_MS = 200

    stopped = pyqtSignal()
    output_changed = pyqtSignal()
    output_notice = pyqtSignal(str)
    finished = pyqtSignal()
    advanced = pyqtSignal(int)
    unplayable = pyqtSignal(str)
    error = pyqtSignal(str)
    changed = pyqtSignal()
    progress = pyqtSignal(float, float)
    counted = pyqtSignal(str)
    seeked = pyqtSignal(float)
    visual = pyqtSignal(list, object)
    levels = pyqtSignal(float, float)
    stereo_frame = pyqtSignal(object)
    frame = pyqtSignal(QImage)
    stream = pyqtSignal()
    hls_error = pyqtSignal(object)

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.s = settings
        self.current = self.outgoing = None
        self.listening = self.outgoing_listening = None
        self.fade_paused_at = None
        self.visual_mode = None
        self.stereo_meter = False
        self.next_wave = 0
        self.video_visible = True
        self.network = None
        self.stop_after = False
        self.fade_out_at = None
        self.position = self.duration = 0
        self.state = "Stopped"
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.outputs = audio_output.Outputs()
        self.output_closed = False
        self.destroyed.connect(self.outputs.close)
        self.route_timer = QTimer(self)
        self.route_timer.setSingleShot(True)
        self.route_timer.timeout.connect(self.finish_route)
        self.output_timer = QTimer(self)
        self.output_timer.setInterval(500)
        self.output_timer.timeout.connect(self.check_output)
        if settings.get("audio_output") and not audio_output.testing():
            QTimer.singleShot(0, self.restore_output)
        self.hls_error.connect(self.handle_hls_error, Qt.ConnectionType.QueuedConnection)

    def output_devices(self):
        return {} if self.output_closed else self.outputs.devices()

    def finish_route(self):
        self.set_output(self.s.get("audio_output", ""))

    def set_output(self, name):
        """Move both halves of a crossfade without touching playback state."""
        if self.output_closed or not isinstance(name, str) or audio_output.testing():
            return False
        decks = [deck for deck in (self.current, self.outgoing) if deck]
        available = not name or name in self.outputs.devices(watch=True)
        # pulsesink may have a server-side stream before preroll completes.
        # Moving it during negotiation can strand the streaming thread.
        self.route_timer.stop()
        if any(deck.pipe.get_state(0)[0] == Gst.StateChangeReturn.ASYNC for deck in decks):
            self.route_timer.start(50)
            decks = []
        if not available or not all(audio_output.route(deck.audio, name) for deck in decks):
            for deck in decks:
                audio_output.route(deck.audio, "")
            name, available = "", False
        if name:
            self.output_timer.start()
        else:
            self.output_timer.stop()
            self.outputs.close()
        if self.s.get("audio_output", "") != name:
            self.s["audio_output"] = name
            self.output_changed.emit()
        if not available:
            self.output_notice.emit(audio_output.UNAVAILABLE)
        return available

    def restore_output(self):
        if (
            not self.output_closed
            and self.s.get("audio_output")
            and not self.output_timer.isActive()
        ):
            self.set_output(self.s["audio_output"])

    def close_output(self):
        """Stop the device monitor at shutdown. Preserve the next launch's selection."""
        self.output_closed = True
        self.route_timer.stop()
        self.output_timer.stop()
        self.outputs.close()

    def check_output(self):
        if self.outputs.missing(self.s.get("audio_output", "")):
            self.set_output("")
            self.output_notice.emit(audio_output.UNAVAILABLE)

    def handle_hls_error(self, bus):
        if self.current and self.current.bus == bus:
            self.tick()

    def set_visual_mode(self, mode, stereo=False):
        if (self.visual_mode, self.stereo_meter) != (mode, stereo):
            self.visual_mode = mode
            self.stereo_meter = stereo
            if self.current:
                self.current.visuals(mode, stereo)
                if (mode or stereo) and self.state == "Playing":
                    self.poll_every(self.ACTIVE_MS)

    def set_video_visible(self, visible):
        self.video_visible = visible
        if visible and self.current and self.state == "Playing":
            self.poll_every(self.ACTIVE_MS)

    def poll_every(self, milliseconds):
        # Changing a live QTimer restarts it. Avoid delaying the next tick
        # when several UI events request the same cadence.
        if self.timer.interval() != milliseconds:
            self.timer.setTimerType(
                Qt.TimerType.PreciseTimer if milliseconds == VISUAL_MS else Qt.TimerType.CoarseTimer
            )
            self.timer.setInterval(milliseconds)

    def update_cadence(self):
        if self.state == "Paused" and not self.seek_pending:
            interval = self.PAUSED_MS
        elif (
            not (self.video_visible and self.has_video)
            and not self.outgoing
            and self.fade_out_at is None
            and not self.seek_pending
            and self.position > 0.25
            and (not self.duration or self.duration - self.position > self.s["fade"] + 0.5)
        ):
            # Audio keeps its own GStreamer clock. Follow the analyzer's
            # 40 ms frames when visible, and poll more slowly in the background.
            interval = VISUAL_MS if self.visual_mode or self.stereo_meter else self.BACKGROUND_MS
        else:
            interval = self.ACTIVE_MS
        self.poll_every(interval)

    def start(self, src, fade=0, *, reconnect=False, gain_tags=None, automatic=False, album=None):
        if reconnect:
            self.network.begin()
        else:
            self.automatic = automatic
            self.network = StreamSession(src) if web(src) else None
            self.adaptive = hls_playlist(src) and hls_available()
            # GStreamer 1.24's hlsdemux2 rejects file:// manifests. The
            # original demuxer supports them through the ordinary playbin.
            if self.adaptive and not web(src) and Gst.version()[:2] < (1, 28):
                self.adaptive = not Gst.ElementFactory.find("hlsdemux")
        self.stop_after = False
        self.fade_out_at = None
        self.drop_old()
        if self.current:
            if fade:
                self.outgoing = self.current
                if self.outgoing.album:
                    self.outgoing.album.cancelled = True
                self.outgoing_listening = self.listening
                self.outgoing.visuals(None)
            else:
                self.current.close()
        if not reconnect:
            self.listening = Listening(src, self.s)
        self.load_deck(src, gain_tags, rate=album.rate if album else 48000)
        if album:
            self.current.queue_album(album)
            self.duration = album.duration
        self.fade = fade
        self.began = time.monotonic()
        self.volume()
        self.set_state("Playing")
        self.timer.start(self.ACTIVE_MS)

    def load_deck(self, src, gain_tags, *, rate=48000):
        self.restore_output()
        self.check_output()
        self.current = Deck(src, self.s, gain_tags, adaptive=self.adaptive, rate=rate)
        if self.listening:
            self.listening.restart(None if self.network else time.monotonic())
        if self.adaptive and self.network:
            self.current.watch_errors(self.hls_error)
        self.current.visuals(self.visual_mode, self.stereo_meter)
        self.video_visible = True  # Always discover the first frame of a new source.
        self.has_video = False
        self.next_duration = 0
        self.last_adjustment = self.current.adjustment
        self.position = self.duration = 0
        self.seek_pending = False
        self.album_seek = None

    def retry_hls(self, deck, structure):
        # Some station URLs have no extension or redirect to a manifest.
        # Retry only on an explicit missing HLS decoder, at most once.
        if self.adaptive or self.fade_out_at is not None or not structure.has_field("detail"):
            return False
        detail = structure.get_value("detail")
        if not isinstance(detail, Gst.Caps) or not detail.get_size():
            return False
        if detail.get_structure(0).get_name() != "application/x-hls" or not hls_available():
            return False
        self.adaptive = True
        deck.close()
        self.current = None
        try:
            self.load_deck(deck.src, deck.gain_tags)
            self.set_state(self.state)
        except (GLib.Error, ValueError, TypeError, AttributeError, RuntimeError, OSError) as err:
            self.stop()
            self.error.emit(str(err))
        return True

    def drop_old(self):
        if self.outgoing:
            self.outgoing.close()
            self.outgoing = None
            self.outgoing_listening = None
            self.fade_paused_at = None

    def restrict_history(self):
        for clock in (self.listening, self.outgoing_listening):
            if clock and not remembers(self.s, clock.src):
                clock.finished = True

    def measure_outgoing(self):
        clock = self.outgoing_listening
        if self.outgoing and clock and not clock.finished and self.state == "Playing":
            ok, pos = self.outgoing.pipe.query_position(Gst.Format.TIME)
            if (
                ok
                and pos >= 0
                and clock.advance(time.monotonic(), pos / Gst.SECOND, clock.duration)
            ):
                self.counted.emit(clock.src)

    def fade_stop(self, seconds=1.2):
        if (
            not self.current
            or self.state != "Playing"
            or seconds <= 0
            or self.fade_out_at is not None
        ):
            self.stop()
            return
        self.fade_out_at = time.monotonic()
        self.fade_out_seconds = seconds
        self.poll_every(self.ACTIVE_MS)
        self.changed.emit()

    def volume(self):
        if self.current:
            v = 0 if self.s["mute"] else self.s["volume"] / 100
            if self.fade_out_at is not None:
                v *= max(0, 1 - (time.monotonic() - self.fade_out_at) / self.fade_out_seconds)
            if not self.outgoing:
                self.current.master.props.amplification = v
                return
            now = self.fade_paused_at if self.fade_paused_at is not None else time.monotonic()
            t = min(1, (now - self.began) / self.fade)
            if self.s.get("dsp", {}).get("equal_power"):
                self.current.master.props.amplification = v * math.sin(t * math.pi / 2)
                self.outgoing.master.props.amplification = v * math.cos(t * math.pi / 2)
            else:
                self.current.master.props.amplification = v * t
                self.outgoing.master.props.amplification = v * (1 - t)
            if t >= 1:
                self.drop_old()

    def set_state(self, state):
        if state != self.state and state == "Paused":
            for clock in (self.listening, self.outgoing_listening):
                if clock:
                    clock.restart()
        if not self.current:
            if self.network and self.network.retry_at is not None:
                self.state = state
                if state == "Paused":
                    self.timer.stop()
                else:
                    self.timer.start(self.ACTIVE_MS)
                self.changed.emit()
            return
        self.fade_out_at = None
        target = Gst.State.PLAYING if state == "Playing" else Gst.State.PAUSED
        if self.outgoing and state != self.state:
            # Freeze the mix as well as both playback clocks. Repeated MPRIS
            # Pause or Play commands must not move the transition.
            if state == "Paused":
                self.fade_paused_at = time.monotonic()
            elif self.fade_paused_at is not None:
                self.began += time.monotonic() - self.fade_paused_at
                self.fade_paused_at = None
            self.outgoing.pipe.set_state(target)
        self.volume()
        if self.network and self.state == "Paused" and state == "Playing":
            self.network.resume()
        self.state = state
        if self.album_seek is None:
            self.current.pipe.set_state(target)
        if state == "Playing":
            self.poll_every(self.ACTIVE_MS)
        else:
            self.current.clear_visuals()
        self.changed.emit()

    def stop(self, *, advancing=False):
        self.network = None
        self.listening = None
        self.stop_after = False
        self.fade_out_at = None
        self.timer.stop()
        self.drop_old()
        if self.current:
            self.current.close()
        self.current = None
        self.position = self.duration = 0
        self.state = "Stopped"
        if not advancing:
            self.stopped.emit()
        self.changed.emit()

    def seek(self, seconds):
        if self.current and self.duration:
            seconds = max(0, min(self.duration, seconds))
            if self.current.album or self.album_seek is not None:
                # The playbin URI can already be the NEXT track. Preroll the
                # audible file alone, then seek before unpausing its output.
                if self.current.album:
                    deck, duration = self.current, self.duration
                    deck.close()
                    self.current = None
                    try:
                        self.load_deck(deck.src, deck.gain_tags, rate=deck.rate)
                    except (
                        GLib.Error,
                        ValueError,
                        TypeError,
                        AttributeError,
                        RuntimeError,
                        OSError,
                    ) as err:
                        self.stop()
                        self.error.emit(str(err))
                        return
                    self.duration = duration
                    self.volume()
                    self.current.pipe.set_state(Gst.State.PAUSED)
                self.album_seek = self.position = seconds
                self.seek_pending = True
                self.poll_every(self.ACTIVE_MS)
                return
            if self.current.pipe.seek_simple(
                Gst.Format.TIME,
                Gst.SeekFlags.FLUSH | Gst.SeekFlags.ACCURATE,
                int(seconds * Gst.SECOND),
            ):
                self.position = seconds
                self.seek_pending = True
                if self.listening:
                    self.listening.restart()
                self.current.clear_visuals()
                self.poll_every(self.ACTIVE_MS)
                self.drop_old()
                stopping = self.fade_out_at is not None
                self.fade_out_at = None
                self.volume()
                if stopping:
                    self.changed.emit()
                self.seeked.emit(seconds)

    def reconnect(self, **reason):
        if not (
            self.network
            and self.s["reconnect"]
            and not self.stop_after
            and self.fade_out_at is None
            and self.network.schedule(**reason)
        ):
            return False
        self.current.close()
        self.current = None
        self.position = self.duration = 0
        self.poll_retry()
        self.changed.emit()
        return True

    def poll_retry(self):
        # A coarse timer may wake early. Recheck the deadline before starting
        # the request and keep settings changes responsive during long waits.
        remaining = self.network.retry_at - time.monotonic()
        self.poll_every(max(self.ACTIVE_MS, min(250, math.ceil(remaining * 1000))))

    def playback_error(self, detail, *, source_error):
        network = self.network
        skip = (
            self.automatic
            and source_error
            and self.state == "Playing"
            and self.position == 0
            and not self.stop_after
            and self.fade_out_at is None
            and (
                not network or (not network.ever_started and network.src in self.s["station_names"])
            )
        )
        self.stop(advancing=skip)
        if skip:
            self.unplayable.emit(detail)
        else:
            self.error.emit(detail)

    def show_visual(self, deck):
        if self.state != "Playing":
            return
        timed = self.timer.interval() == VISUAL_MS
        if self.visual_mode in ("spectrum", "preset") and deck.spectra:
            self.visual.emit(deck.spectrum(timed), [])
        if self.visual_mode in ("waveform", "preset") or self.stereo_meter:
            now = time.monotonic()
            if not timed and now < self.next_wave:
                return
            # During video and fades the transport polls faster than the scope.
            period = VISUAL_MS / 1000
            if timed or now - self.next_wave > period:
                self.next_wave = now
            self.next_wave += period
            if samples := deck.visual_samples():
                if self.stereo_meter:
                    self.levels.emit(*deck.stereo_peaks(samples))
                if self.visual_mode == "waveform":
                    self.visual.emit([], deck.waveform(samples))
                elif self.visual_mode == "preset":
                    self.stereo_frame.emit(deck.stereo_wave(samples))

    def advance_album(self, deck, track):
        deck.src = track.src
        self.automatic = True
        self.listening = Listening(track.src, self.s)
        self.listening.restart(time.monotonic())
        self.position = 0
        self.duration = track.duration
        self.advanced.emit(track.index)
        if deck is self.current:
            deck.album.refill()
            self.changed.emit()
            self.progress.emit(0, self.duration)

    def tick(self):
        d = self.current
        network = self.network
        if not d:
            if network and self.state == "Playing" and network.retry_at is not None:
                if not self.s["reconnect"] or self.stop_after:
                    self.stop()
                elif time.monotonic() >= network.retry_at:
                    try:
                        self.start(network.src, reconnect=True)
                    except (
                        GLib.Error,
                        ValueError,
                        TypeError,
                        AttributeError,
                        RuntimeError,
                        OSError,
                    ) as err:
                        self.stop()
                        self.error.emit(str(err))
                else:
                    self.poll_retry()
            return
        if (
            self.fade_out_at is not None
            and time.monotonic() - self.fade_out_at >= self.fade_out_seconds
        ):
            self.stop()
            return
        if self.outgoing:
            self.measure_outgoing()
        if self.outgoing and self.outgoing.bus.pop_filtered(
            Gst.MessageType.ERROR | Gst.MessageType.EOS
        ):
            self.drop_old()
            self.volume()
        elif self.outgoing or self.fade_out_at is not None:
            self.volume()
        stream_changed = False
        while (msg := d.bus.pop()) is not None:
            if msg.type == Gst.MessageType.ERROR:
                err, _ = msg.parse_error()
                interrupted = network and transfer_interrupted(network, err, msg.src)
                source_error = interrupted or input_error(err, msg.src, d)
                if (
                    network
                    and source_error
                    and self.reconnect(
                        network_error=interrupted
                        or any(
                            err.matches(Gst.ResourceError.quark(), code)
                            for code in (Gst.ResourceError.OPEN_READ, Gst.ResourceError.READ)
                        )
                    )
                ):
                    return
                prefix = (
                    f"HTTP {network.http_status} · "
                    if network and network.http_status >= 400
                    else ""
                )
                self.playback_error(prefix + err.message, source_error=source_error)
                return
            boundary = (
                d.album
                and msg.type == Gst.MessageType.APPLICATION
                and msg.has_name("linxamp-album-boundary")
            )
            if msg.type == Gst.MessageType.EOS or boundary:
                if network and self.reconnect(disconnected=True):
                    return
                if (
                    not network
                    and self.state == "Playing"
                    and not self.seek_pending
                    and self.listening
                    and self.listening.advance(time.monotonic(), self.duration, self.duration)
                ):
                    self.counted.emit(self.listening.src)
                if boundary:
                    track = d.album.boundaries.popleft()
                    if track and d.album.valid(track, at_boundary=True):
                        self.poll_every(self.ACTIVE_MS)
                        self.advance_album(d, track)
                        # Position queries can still refer to the outgoing
                        # buffer until its last samples reach the clock.
                        return
                advance = self.fade_out_at is None and not self.stop_after
                interrupted = network and network.live and self.s["reconnect"] and advance
                self.stop(advancing=advance and not interrupted)
                if interrupted:
                    self.error.emit("Stream disconnected")
                elif advance:
                    self.finished.emit()
                return
            if msg.type in (Gst.MessageType.DURATION_CHANGED, Gst.MessageType.ASYNC_DONE):
                self.next_duration = 0
            if network and msg.type == Gst.MessageType.TAG:
                stream_changed |= network.read_tags(msg.parse_tag())
            if network and msg.type == Gst.MessageType.BUFFERING:
                network.buffering(msg.parse_buffering())
            if msg.type == Gst.MessageType.ELEMENT:
                st = msg.get_structure()
                if st and st.get_name() == "missing-plugin" and self.retry_hls(d, st):
                    return
                if network and st and st.get_name() == "http-headers":
                    stream_changed |= network.headers(st)
                if (
                    self.visual_mode in ("spectrum", "preset")
                    and st
                    and st.get_name() == "spectrum"
                ):
                    d.spectra.append(msg)
        if stream_changed:
            self.stream.emit()
        if d.adjustment != self.last_adjustment:
            self.last_adjustment = d.adjustment
            self.changed.emit()
        self.show_visual(d)
        if self.seek_pending:
            # During preroll, decoders can report the end of their buffered
            # data instead of the playback position. Don't start a fade there.
            if d.pipe.get_state(0)[0] == Gst.StateChangeReturn.ASYNC:
                return
            self.seek_pending = False
            if self.album_seek is not None:
                seconds, self.album_seek = self.album_seek, None
                self.seek(seconds)
                if self.state == "Playing":
                    d.pipe.set_state(Gst.State.PLAYING)
                return
        if d.pending_streams and self.state == "Playing":
            d.apply_streams()
        sample = None
        if self.video_visible:
            sample = d.video.emit(
                "try-pull-preroll" if self.state == "Paused" else "try-pull-sample", 0
            )
        if sample:
            self.has_video = True
            caps = sample.get_caps().get_structure(0)
            w, h = caps.get_value("width"), caps.get_value("height")
            buf = sample.get_buffer()
            data = buf.extract_dup(0, buf.get_size())
            self.frame.emit(QImage(data, w, h, w * 4, QImage.Format.Format_RGB32).copy())
        now = time.monotonic()
        # Once the next URI has been queued, querying playbin can return its
        # duration early. Album playback already has the lengths from tags.
        if not d.album and now >= self.next_duration:
            ok, dur = d.pipe.query_duration(Gst.Format.TIME)
            if ok and dur > 0:
                self.duration = dur / Gst.SECOND
            if network and (self.adaptive or network.manifest):
                if self.duration:
                    network.hls_live = False
                elif not network.hls_live:
                    network.hls_live = has_time_window(d.pipe)
            # Duration normally changes only on a bus notification. Also
            # retry late headers and refresh live manifests periodically.
            self.next_duration = now + (5 if self.duration and not network else 1)
        ok, pos = d.pipe.query_position(Gst.Format.TIME)
        if network and self.state == "Playing":
            position = pos / Gst.SECOND if ok and pos >= 0 else self.position
            if network.progress(position, self.position):
                self.changed.emit()
            if network.timed_out and self.fade_out_at is None:
                # Some live sources play without exposing a clock position.
                if (not ok or pos < 0) and d.pipe.get_state(0)[1] == Gst.State.PLAYING:
                    network.resume()
                else:
                    if not self.reconnect(network_error=True):
                        self.playback_error("Stream timed out", source_error=True)
                    return
        if ok and pos >= 0:
            self.position = pos / Gst.SECOND
            if (
                self.state == "Playing"
                and self.listening
                and self.listening.advance(now, self.position, self.duration)
            ):
                self.counted.emit(self.listening.src)
            self.progress.emit(self.position, self.duration)
        # A progress handler can synchronously switch to the next track.
        if self.current is d:
            self.update_cadence()
