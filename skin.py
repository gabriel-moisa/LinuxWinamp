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


def directory():
    base = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
    current = base / "linuxwinamp/skins"
    legacy = base / "unda/skins"
    return legacy if not current.exists() and legacy.is_dir() else current


def installed():
    return sorted(
        (p for p in directory().glob("*") if p.suffix.lower() == ".wsz" and p.is_file()),
        key=lambda p: p.name.lower(),
    )


def installed_groups():
    """List preferred filenames first, then the remaining installed skins."""
    paths = installed()
    order = directory() / "order.txt"
    try:
        if not order.is_file():
            return [], paths
        names = order.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError):
        return [], paths
    # Match installed names only. A stale preference cannot load an external path.
    remaining = {path.name: path for path in paths}
    first = [remaining.pop(name) for name in names if name in remaining]
    return first, list(remaining.values())


def region(text, name):
    """The polygons in REGION.TXT are combined by union."""
    match = re.search(r"(?im)^\[" + name + r"\]([^\[]*)", text)
    if not match:
        return None
    entries = dict(re.findall(r"(?im)^(numpoints|pointlist)\s*=([^;\r\n]+)", match[1].lower()))

    def values(k):
        return [int(n) for n in re.findall(r"\b\d{1,4}\b", entries.get(k, ""))]

    counts, coords = values("numpoints"), values("pointlist")
    if len(counts) > 128 or len(coords) > 4096 or 2 * sum(counts) != len(coords):
        return None
    points = [QPoint(x, y) for x, y in zip(coords[::2], coords[1::2])]
    result = QRegion()
    for count in counts:
        result |= QRegion(QPolygon(points[:count]))
        del points[:count]
    return result if not result.isEmpty() else None


class Skin:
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
                            raise ValueError(name)
                        buffer = QBuffer()
                        buffer.setData(data)
                        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
                        reader = QImageReader(buffer, b"bmp")
                        reader.setAutoDetectImageFormat(False)
                        size = reader.size()
                        width, height = SHEETS.get(key, (1, 1))
                        # A single blank pixel asks the player to leave MAIN.BMP visible.
                        if key in ("posbar", "playpaus") and size.width() == size.height() == 1:
                            width = height = 1
                        if not width <= size.width() <= 1024 or not height <= size.height() <= 1024:
                            raise ValueError(name)
                        image = reader.read()
                        if image.isNull():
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
        if "gen" in self.sheets:
            sheet = self.sheets["gen"].toImage()
            if sheet.height() >= 96 and sheet.width() >= 155:
                # The separator colour at the start of the alphabet marks each glyph.
                boundaries = [
                    x for x in range(sheet.width()) if sheet.pixel(x, 88) == sheet.pixel(0, 88)
                ]
                boundaries.append(sheet.width())
                for i, (start, end) in enumerate(pairwise(boundaries)):
                    self.letters[chr(65 + i)] = (start + 1, end - start - 1)
        self.regions = {
            key: region(texts.get("region.txt", ""), name)
            for key, name in (("main", "Normal"), ("eq", "Equalizer"))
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
    return [
        GLYPHS.get(ch, (15, 12))
        for ch in unicodedata.normalize("NFKD", text.lower())
        if not unicodedata.combining(ch)
    ]
