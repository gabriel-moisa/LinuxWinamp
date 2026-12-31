"""Read the bitmap sheets of a classic Winamp skin without unpacking it."""

import os
import re
import unicodedata
import zipfile
import zlib
from functools import lru_cache
from itertools import pairwise
from pathlib import Path

from PyQt6.QtCore import QBuffer, QIODevice, QPoint
from PyQt6.QtGui import QColor, QImageReader, QPixmap, QPolygon, QRegion

import profiles

# A stable profile identifier. It is never resolved as a filesystem path.
MODERN = ":modern-silver"
MODERN_NAME = "Modern Silver"
MODERN_WIDTH = 354
MODERN_HEIGHT = 164
MODERN_TITLE = 18
VIS_HEIGHT = 208
SKIN_EXTENSIONS = (".wsz", ".wal")
SKIN_FILTER = "Winamp (*.wsz *.WSZ *.wal *.WAL)"


def modern_path(path):
    return path == MODERN or bool(path and str(path).lower().endswith(".wal"))


SHEETS = {
    "main": (275, 116),
    "titlebar": (302, 56),
    "cbuttons": (136, 36),
    # Some Classic skins draw the handle into the track, or omit it.
    "posbar": (248, 5),
    "volume": (65, 418),
    "shufrep": (46, 85),
    "numbers": (99, 13),
    "text": (150, 12),
    "playpaus": (27, 9),
    "monoster": (56, 24),
    "pledit": (178, 110),
    "eqmain": (275, 294),
}
EXTRAS = {"balance", "nums_ex", "eq_ex", "eqmain_iso", "gen"}
COLORS = {"normal": "#00ff00", "current": "#ffffff", "normalbg": "#000000", "selectedbg": "#0000c6"}


def directory(settings=None):
    if settings and (folder := settings.get("skin_folder")):
        try:
            path = Path(folder)
            if path.is_absolute() and path.is_dir() and os.access(path, os.R_OK | os.X_OK):
                return path
        except (OSError, ValueError):
            pass
    return profiles.directory("XDG_DATA_HOME") / "skins"


def candidate(path):
    """Keep broken WAL files from obscuring the Classic list on a rescan."""
    try:
        suffix = path.suffix.lower()
        if suffix not in SKIN_EXTENSIONS or not path.is_file():
            return False
        # Inspect the directory only. XML and bitmaps are validated on open.
        return suffix == ".wsz" or (path.stat().st_size <= 8_000_000 and zipfile.is_zipfile(path))
    except (OSError, ValueError):
        return False


def installed(settings=None):
    try:
        return sorted(
            (p for p in directory(settings).glob("*") if candidate(p)),
            key=lambda p: p.name.lower(),
        )
    except OSError:
        return []


def installed_groups(settings=None):
    """List preferred filenames first, then the remaining installed skins."""
    paths = installed(settings)
    order = directory(settings) / "order.txt"
    try:
        if not order.is_file() or order.stat().st_size > 1_000_000:
            return [], paths
        names = order.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError):
        return [], paths
    # Match installed names only. A stale preference cannot load an external path.
    remaining = {path.name: path for path in paths}
    # Follow a renamed favorite without rewriting the user's order file.
    copies = (settings or {}).get("skin_copies", {})
    renamed = {}
    for path in paths:
        if record := copies.get(str(path)):
            try:
                details = path.lstat()
            except OSError:
                continue
            if record[:2] == [details.st_dev, details.st_ino]:
                renamed[record[-1]] = path.name
    first = []
    for name in names:
        key = name if name in remaining else renamed.get(name)
        if key in remaining:
            first.append(remaining.pop(key))
    return first, list(remaining.values())


def region(text, name):
    """Combine the visible polygons. A missing or malformed mode stays rectangular."""
    text = re.sub(r";[^\r\n]*", "", text.removeprefix("\ufeff"))
    match = re.search(r"(?im)^[ \t]*\[" + re.escape(name) + r"\]([^\[]*)", text)
    if not match:
        return None
    # A long point list can wrap after a comma.
    section = re.sub(r",[ \t]*\r?\n[ \t]*(?=[+-]?\d)", ",", match[1].lower())
    entries = dict(re.findall(r"(?m)^[ \t]*(numpoints|pointlist)[ \t]*=(.*)", section))

    def values(k):
        fields = re.split(r"[,\s]+", entries.get(k, "").strip(" \t\r\n,"))
        if not all(re.fullmatch(r"[+-]?[0-9]{1,4}", n) for n in fields):
            return []
        return [int(n) for n in fields]

    counts, coords = values("numpoints"), values("pointlist")
    if (
        not counts
        or len(counts) > 128
        or min(counts) < 3
        or len(coords) > 4096
        or 2 * sum(counts) != len(coords)
        or any(abs(v) > 1024 for v in coords)
    ):
        return None
    points = [QPoint(x, y) for x, y in zip(coords[::2], coords[1::2])]
    bounds = QRegion(0, 0, 275, 14 if name.lower() in ("windowshade", "equalizerws") else 116)
    result = QRegion()
    for count in counts:
        result |= QRegion(QPolygon(points[:count])) & bounds
        del points[:count]
    return result if not result.isEmpty() else None


class Skin:
    wal = None

    def part(self, name, x, y, width, height):
        # Isolate sprites before interpolating to avoid bleeding from adjacent frames.
        key = (name, x, y, width, height)
        if key not in self.parts:
            self.parts[key] = self.sheets[name].copy(x, y, width, height)
        return self.parts[key]

    def __init__(self, path):
        self.path = str(path)
        self.sheets = {}
        self.parts = {}
        if modern_path(self.path):
            if self.path != MODERN:
                from wal import load

                self.wal = load(Path(path))
            self.artwork = MODERN
            self.font = "Liberation Sans"
            self.colors = {
                "normal": QColor("#ffffff"),
                "current": QColor("#bbd2ff"),
                "normalbg": QColor("#1c3d7d"),
                "selectedbg": QColor("#6788c9"),
            }
            self.palette = [QColor.fromRgb(162 + i * 4, 195 + i * 2, 255) for i in range(23)]
            self.regions = {}
            return
        texts = {}
        try:
            if Path(path).stat().st_size > 8_000_000 or not Path(path).is_file():
                raise ValueError(path)
            budget = 12_000_000
            with zipfile.ZipFile(path) as archive:
                for entry in archive.infolist():
                    name = entry.filename.replace("\\", "/").rsplit("/", 1)[-1].lower()
                    key = name.removesuffix(".bmp")
                    bitmap = name.endswith(".bmp") and (key in SHEETS or key in EXTRAS)
                    if not bitmap and name not in ("pledit.txt", "viscolor.txt", "region.txt"):
                        continue
                    budget -= entry.file_size
                    if (
                        budget < 0
                        or entry.file_size > (2_000_000 if bitmap else 65536)
                        or entry.compress_type not in (0, 8)
                    ):
                        raise ValueError(name)
                    data = archive.read(entry)
                    if bitmap:
                        if data[:2] != b"BM":
                            if key == "gen":
                                continue
                            raise ValueError(name)
                        buffer = QBuffer()
                        buffer.setData(data)
                        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
                        reader = QImageReader(buffer, b"bmp")
                        reader.setAutoDetectImageFormat(False)
                        size = reader.size()
                        width, height = SHEETS.get(key, (1, 1))
                        if key == "gen" and (size.width() < 155 or size.height() < 86):
                            # The title corners and the bottom tile must all fit.
                            # The alphabet below the frame is optional.
                            continue
                        # A single blank pixel asks the player to leave MAIN.BMP visible.
                        if key in ("posbar", "playpaus") and size.width() == size.height() == 1:
                            width = height = 1
                        if not width <= size.width() <= 1024 or not height <= size.height() <= 1024:
                            raise ValueError(name)
                        image = reader.read()
                        if image.isNull():
                            if key == "gen":
                                continue
                            raise ValueError(name)
                        if key == "main":
                            self.artwork = entry.CRC
                        self.sheets[key] = QPixmap.fromImage(image)
                    else:
                        encoding = (
                            "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "latin1"
                        )
                        texts[name] = data.decode(encoding, errors="replace")
        except (OSError, zipfile.BadZipFile, RuntimeError, EOFError, zlib.error) as error:
            raise ValueError(path) from error
        # NUMS_EX starts with the same ten digits and blank as NUMBERS.
        digits = self.sheets.get("nums_ex")
        if digits is not None and digits.width() >= 99 and digits.height() >= 13:
            self.sheets.setdefault("numbers", digits)
        if not SHEETS.keys() <= self.sheets.keys():
            raise ValueError(sorted(SHEETS.keys() - self.sheets.keys()))
        config = {
            k.lower(): v.strip()
            for k, v in re.findall(r"(?m)^(\w+)\s*=([^\r\n]+)", texts.get("pledit.txt", ""))
        }
        self.font = config.get("font", "Arial")[:60]
        self.colors = {}
        for key, default in COLORS.items():
            # Some 2.x skins omit the # on individual PLEDIT entries.
            match = re.fullmatch(r"#?([0-9a-fA-F]{6})", config.get(key, ""))
            self.colors[key] = QColor("#" + match[1] if match else default)
        self.palette = [
            QColor(*map(int, rgb))
            for rgb in re.findall(
                r"(?m)^\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})", texts.get("viscolor.txt", "")
            )
            if max(map(int, rgb)) <= 255
        ]
        if len(self.palette) < 23:
            self.palette = [self.colors["normal"]] * 23
        self.letters = {}
        self.gen_close = False
        if "gen" in self.sheets:
            sheet = self.sheets["gen"].toImage()
            # Some sheets leave the close sprite blank. Supply a visible
            # button for that case rather than an invisible click target.
            self.gen_close = any(
                sheet.pixel(x, y) != sheet.pixel(144, 3)
                for x in range(144, 153)
                for y in range(3, 12)
            )
            if sheet.height() >= 96:
                # The separator colour at the start of the alphabet marks each glyph.
                boundaries = [
                    x for x in range(sheet.width()) if sheet.pixel(x, 88) == sheet.pixel(0, 88)
                ]
                boundaries.append(sheet.width())
                for i, (start, end) in enumerate(pairwise(boundaries[:27])):
                    if not 1 <= end - start - 1 <= 25:
                        self.letters.clear()
                        break
                    self.letters[chr(65 + i)] = (start + 1, end - start - 1)
        self.regions = {
            key: region(texts.get("region.txt", ""), name)
            for key, name in (
                ("main", "Normal"),
                ("main_shade", "WindowShade"),
                ("eq", "Equalizer"),
                ("eq_shade", "EqualizerWS"),
            )
        }


GLYPHS = {
    ch: (i * 5, row * 6)
    for row, line in enumerate(
        ('abcdefghijklmnopqrstuvwxyz"@   ', "0123456789….:()-'!_+\\/[]^&%,=$#")
    )
    for i, ch in enumerate(line)
}


GLYPHS["*"] = (20, 12)
GLYPHS["−"] = GLYPHS["-"]


@lru_cache(maxsize=256)
def glyphs(text):
    """Only use the bitmap alphabet if it represents the whole string."""
    try:
        return tuple(GLYPHS[ch] for ch in unicodedata.normalize("NFC", text).lower())
    except KeyError:
        return None
