"""Media discovery, playlist I/O and two independent GStreamer playback pipelines."""

import json
import math
import os
import re
import sqlite3
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import gi
from PyQt6.QtCore import QObject, QThread, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QImage

ROOT = Path(__file__).resolve().parent
vendor = ROOT / "vendor/usr/lib"
if vendor.exists():  # Local, user-only installation on the development machine
    sys.path.insert(0, str(vendor / "python3/dist-packages"))
    for folder in vendor.glob("*/gstreamer-1.0"):
        os.environ["GST_PLUGIN_PATH_1_0"] = os.pathsep.join(
            filter(None, [str(folder), os.getenv("GST_PLUGIN_PATH_1_0")])
        )
import mutagen

gi.require_version("Gst", "1.0")
from gi.repository import Gst

Gst.init(None)

BANDS = [70, 180, 320, 600, 1000, 3000, 6000, 12000, 14000, 16000]
PRESETS = {
    "Flat": [0] * 11,
    "Rock": [-3, 5, 3, -2, -3, -1, 2, 4, 5, 4, 3],
    "Pop": [-2, -1, 2, 4, 5, 3, 0, -1, -1, 0, 1],
    "Jazz": [-2, 3, 2, 1, 2, -1, -1, 0, 2, 3, 4],
    "Electronic": [-4, 6, 4, 2, 0, -2, 1, 1, 4, 4, 5],
    "Classical": [-2, 3, 2, 1, 0, 0, 0, -1, -3, -3, -4],
    "Bass +": [-5, 7, 5, 3, 1, 0, 0, 0, 0, 0, 0],
    "Podcast": [-3, -5, -3, 1, 3, 4, 4, 2, 0, -2, -3],
}
VIDEO = {"mp4", "mkv", "m4v", "webm", "mpg", "mpeg", "avi", "mov", "wmv", "ogv", "flv", "ts"}
AUDIO = {
    "mp3",
    "ogg",
    "oga",
    "opus",
    "flac",
    "wav",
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
}
LISTS = {"m3u", "m3u8", "pls"}
DEMO = str(ROOT / "demo.mp3")


def web(src):
    return src.lower().startswith(("http://", "https://"))


def ext(src):
    return Path(src).suffix.lstrip(".").lower()


def normalize(src, base=None):
    if web(src):
        return src
    if src.startswith("file:"):
        src = QUrl(src).toLocalFile()
    return str(((base or Path.cwd()) / Path(src).expanduser()).absolute())


def expand(inputs):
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
        elif ext(src) in LISTS:
            raw = Path(src).read_bytes()
            try:
                lines = raw.decode("utf-8-sig").splitlines()
            except UnicodeDecodeError:
                lines = raw.decode("cp1252", errors="replace").splitlines()
            if any(line.startswith("#EXT-X-") for line in lines):
                yield src
                continue
            for line in lines:
                line = line.strip()
                if ext(src) == "pls":
                    if not re.match(r"^file\d+=", line, re.IGNORECASE):
                        continue
                    line = line.partition("=")[2].strip()
                if (
                    line
                    and not line.startswith("#")
                    and (web(line) or "://" not in line or line.startswith("file:"))
                ):
                    if not web(line) and not line.startswith("file:"):
                        line = line.replace(chr(92), "/")
                        # Windows drive letters are unavailable on Linux. Try a portable copy.
                        if re.match(r"^[A-Za-z]:/", line):
                            adjacent = Path(src).parent / Path(line).name
                            if adjacent.is_file():
                                line = str(adjacent)
                    yield normalize(line, Path(src).parent)
        else:
            yield src


def export_list(path, rows):
    lines = ["[playlist]"] if ext(path) == "pls" else ["#EXTM3U"]
    for i, src in enumerate(rows, 1):
        src = src.replace("\n", "").replace("\r", "")
        lines.append(f"File{i}={src}" if ext(path) == "pls" else src)
    if ext(path) == "pls":
        lines.extend([f"NumberOfEntries={len(rows)}", "Version=2"])
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def basic_info(src):
    if web(src):
        try:
            title = urlparse(src).hostname or src
        except ValueError:
            title = src
        return {"title": title, "artist": "", "album": "", "length": 0, "fmt": "RADIO"}
    title, suffix = os.path.splitext(os.path.basename(src))
    return {"title": title, "artist": "", "album": "", "length": 0, "fmt": suffix[1:].upper()}


def metadata(src):
    data = basic_info(src)
    if web(src):
        return data
    try:
        tag = mutagen.File(src, easy=True)
        if tag is not None:
            for field in ("title", "artist", "album", "genre"):
                data[field] = str(tag.get(field, [data.get(field, "")])[0])
            data.update(
                length=tag.info.length,
                rate=getattr(tag.info, "sample_rate", 0),
                bitrate=round(getattr(tag.info, "bitrate", 0) / 1000),
                channels=getattr(tag.info, "channels", 0),
            )
    except (mutagen.MutagenError, OSError, LookupError, TypeError, ValueError, AttributeError):
        return data  # Some playable containers have no readable tags.
    return data


def cover(src):
    if not src or web(src):
        return
    try:
        media = mutagen.File(src)
        if getattr(media, "pictures", None):
            return media.pictures[0].data
        if media and getattr(media.tags, "getall", None) and media.tags.getall("APIC"):
            return media.tags.getall("APIC")[0].data
        if media and "covr" in media:
            return bytes(media["covr"][0])
        for name in ["cover.jpg", "folder.jpg", "cover.png", "Folder.jpg"]:
            f = Path(src).parent / name
            if f.is_file() and f.stat().st_size < 12000000:
                return f.read_bytes()
    except (mutagen.MutagenError, OSError, LookupError, TypeError, ValueError, AttributeError):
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

    def read(self, src):
        if web(src) or self.db is None:
            return metadata(src)
        try:
            stat = os.stat(src)
        except OSError:
            return basic_info(src)
        key = (src, stat.st_mtime_ns, stat.st_size)
        try:
            row = self.db.execute(
                "SELECT data FROM tags WHERE path=? AND mtime=? AND size=?", key
            ).fetchone()
            if row:
                try:
                    cached = json.loads(row[0])
                except (ValueError, TypeError):
                    cached = None
                if (
                    isinstance(cached, dict)
                    and all(
                        isinstance(cached.get(k), str) for k in ("title", "artist", "album", "fmt")
                    )
                    and isinstance(cached.get("length"), (int, float))
                    and math.isfinite(cached["length"])
                    and cached["length"] >= 0
                ):
                    return cached
        except (sqlite3.Error, OverflowError, UnicodeError):
            return metadata(src)
        info = metadata(src)
        self.pending.append((*key, json.dumps(info)))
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
    batch = pyqtSignal(list)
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
                    for src in [item] if self.restore else expand([item]):
                        if self.isInterruptionRequested():
                            return
                        batch.append((src, cache.read(src)))
                        if len(batch) >= 256:
                            self.batch.emit(batch)
                            batch = []
                            cache.flush()
                except (OSError, ValueError) as err:
                    self.failed.emit(str(err))
            if batch:
                self.batch.emit(batch)
            cache.flush()
        finally:
            cache.close()


class Deck:
    def __init__(self, src, settings):
        self.src = src
        self.pipe = Gst.ElementFactory.make("playbin")
        sink = "fakesink sync=true" if os.getenv("UNDA_TEST_SINK") else "autoaudiosink"
        self.audio = Gst.parse_bin_from_description(
            "audioconvert ! audioresample ! audio/x-raw,format=F32LE,channels=2,rate=48000 ! "
            "volume name=pre ! equalizer-nbands name=eq num-bands=10 ! "
            "audiopanorama method=simple name=pan ! audiodynamic threshold=0.98 ratio=0 ! "
            "spectrum bands=256 threshold=-80 interval=40000000 ! tee name=tee "
            "tee. ! queue max-size-time=90000000 ! audioconvert ! audioresample ! " + sink + " "
            "tee. ! queue max-size-time=90000000 ! audioconvert ! "
            "audio/x-raw,format=S16LE,channels=1 ! appsink name=wave wait-on-eos=false sync=true async=false drop=true max-buffers=1",
            True,
        )
        self.wave = self.audio.get_by_name("wave")
        self.video = Gst.ElementFactory.make("appsink")
        self.video.props.caps = Gst.Caps.from_string(
            "video/x-raw,format=BGRA,pixel-aspect-ratio=1/1"
        )
        self.video.props.drop = True
        self.video.props.wait_on_eos = False
        self.video.props.max_buffers = 1
        self.pipe.props.video_sink = self.video
        self.pipe.props.audio_sink = self.audio
        self.pipe.props.uri = src if web(src) else Path(src).as_uri()
        self.bus = self.pipe.get_bus()
        self.bands = [self.audio.get_by_name("eq").get_child_by_index(i) for i in range(10)]
        for band, hz in zip(self.bands, BANDS):
            band.props.freq = hz
            band.props.bandwidth = min(hz * 0.75, 2400)
        self.configure(settings)

    def configure(self, s):
        values = s["eq"] if s["enabled"] else PRESETS["Flat"]
        for band, gain in zip(self.bands, values[1:]):
            band.props.gain = gain
        self.audio.get_by_name("pre").props.volume = 10 ** (values[0] / 20)
        self.audio.get_by_name("pan").props.panorama = s["balance"] / 100

    def close(self):
        self.pipe.set_state(Gst.State.NULL)


class Engine(QObject):
    finished = pyqtSignal()
    error = pyqtSignal(str)
    changed = pyqtSignal()
    progress = pyqtSignal(float, float)
    seeked = pyqtSignal(float)
    visual = pyqtSignal(list, object)
    frame = pyqtSignal(QImage)
    stream = pyqtSignal(str)

    def __init__(self, settings):
        super().__init__()
        self.s = settings
        self.current = self.outgoing = None
        self.position = self.duration = 0
        self.state = "Stopped"
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)

    def start(self, src, fade=0):
        self.drop_old()
        if self.current:
            if fade:
                self.outgoing = self.current
            else:
                self.current.close()
        self.current = Deck(src, self.s)
        self.position = self.duration = 0
        self.fade = fade
        self.began = time.monotonic()
        self.volume()
        self.set_state("Playing")
        self.timer.start(25)

    def drop_old(self):
        if self.outgoing:
            self.outgoing.close()
            self.outgoing = None

    def volume(self):
        if self.current:
            v = 0 if self.s["mute"] else self.s["volume"] / 100
            t = min(1, (time.monotonic() - self.began) / self.fade) if self.outgoing else 1
            self.current.pipe.props.volume = v * t
            if self.outgoing:
                self.outgoing.pipe.props.volume = v * (1 - t)
                if t >= 1:
                    self.drop_old()

    def set_state(self, state):
        if not self.current:
            return
        if state == "Paused":
            self.drop_old()
            self.volume()
        self.state = state
        self.current.pipe.set_state(Gst.State.PLAYING if state == "Playing" else Gst.State.PAUSED)
        self.changed.emit()

    def stop(self):
        self.timer.stop()
        self.drop_old()
        if self.current:
            self.current.close()
        self.current = None
        self.position = self.duration = 0
        self.state = "Stopped"
        self.changed.emit()

    def seek(self, seconds):
        if self.current and self.duration:
            self.drop_old()
            self.volume()
            seconds = max(0, min(self.duration, seconds))
            if self.current.pipe.seek_simple(
                Gst.Format.TIME,
                Gst.SeekFlags.FLUSH | Gst.SeekFlags.ACCURATE,
                int(seconds * Gst.SECOND),
            ):
                self.position = seconds
                self.seeked.emit(seconds)

    def tick(self):
        d = self.current
        if not d:
            return
        if self.outgoing:
            self.volume()
        spectrum = None
        while (msg := d.bus.pop()) is not None:
            if msg.type == Gst.MessageType.ERROR:
                err, _ = msg.parse_error()
                self.stop()
                self.error.emit(err.message)
                return
            if msg.type == Gst.MessageType.EOS:
                self.stop()
                self.finished.emit()
                return
            if msg.type == Gst.MessageType.TAG and web(d.src):
                ok, title = msg.parse_tag().get_string("title")
                if ok:
                    self.stream.emit(title)
            if msg.type == Gst.MessageType.ELEMENT:
                st = msg.get_structure()
                if st and st.get_name() == "spectrum":
                    # GI without python3-gst does not expose GstValueList.
                    spectrum = st.to_string().split("{", 1)[1].split("}", 1)[0]
        if spectrum:
            sample = d.wave.emit("try-pull-sample", 0)
            wave = []
            if sample:
                buf = sample.get_buffer()
                wave = memoryview(buf.extract_dup(0, buf.get_size())).cast("h")
            self.visual.emit([float(n) for n in spectrum.split(",")], wave)
        sample = d.video.emit("try-pull-sample", 0)
        if sample:
            caps = sample.get_caps().get_structure(0)
            w, h = caps.get_value("width"), caps.get_value("height")
            buf = sample.get_buffer()
            data = buf.extract_dup(0, buf.get_size())
            self.frame.emit(QImage(data, w, h, w * 4, QImage.Format.Format_RGB32).copy())
        ok, dur = d.pipe.query_duration(Gst.Format.TIME)
        if ok and dur > 0:
            self.duration = dur / Gst.SECOND
        ok, pos = d.pipe.query_position(Gst.Format.TIME)
        if ok and pos >= 0:
            self.position = pos / Gst.SECOND
            self.progress.emit(self.position, self.duration)
