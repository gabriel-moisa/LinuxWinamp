"""Drawing helpers for the bundled Winamp Modern bitmap sheets."""

import json
from functools import lru_cache
from pathlib import Path

from PyQt6.QtCore import QRectF
from PyQt6.QtGui import QColor, QImage, QPixmap

ROOT = Path(__file__).with_name("modern_art")


# These groups come from Winamp Modern++ (MIT, see modern_art/LICENSE).
# Only numeric color adjustments are read. No theme script is evaluated.
_DATA = json.loads((ROOT / "colors.json").read_text(encoding="utf-8"))
SHEETS = _DATA["sheets"]
PROFILES = _DATA["profiles"]


@lru_cache(maxsize=256)
def ramp(boost, adjustment, divisor=1):
    """Lookup table shared by flat Qt colors and tinted bitmap channels."""

    def value(x):
        x /= divisor
        if boost == 1:
            x += 128
        if boost == 2:
            x = 4 * (x + 32)
        return min(255, max(0, round(x * (1 + adjustment / 4096))))

    return bytes(value(x) for x in range(255 * divisor + 1))


def channels(red, green, blue, parameters):
    gray, boost, *adjustments = parameters
    rgb = (red, green, blue)
    if gray == 1:
        gray_channel = bytes(map(max, zip(*rgb)))
        rgb = (gray_channel,) * 3
    elif gray == 2:
        # Do not round the channel mean before the boost and gamma steps.
        sums = list(map(sum, zip(*rgb)))
        return [bytes(map(ramp(boost, adj, 3).__getitem__, sums)) for adj in adjustments]
    return [
        component.translate(ramp(boost, adj))
        for component, adj in zip(rgb, adjustments, strict=True)
    ]


def color(groups, role, base):
    if role not in groups:
        return base
    rgb = QColor(base).getRgb()[:3]
    values = channels(*(bytes([c]) for c in rgb), groups[role])
    return QColor(*(v[0] for v in values)).name()


def luminance(value):
    rgb = QColor(value).getRgbF()[:3]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(bg, text):
    first, second = luminance(bg) + 0.05, luminance(text) + 0.05
    if max(first, second) >= 4.5 * min(first, second):
        return text
    return "#ffffff" if first < 0.229 else "#000000"


def palette(groups):
    return tuple(
        color(groups, role, base)
        for role, base in (
            ("Backgrounds", "#7f8795"),
            ("ListBackground", "#1c3d7d"),
            ("ListText", "#ffffff"),
            ("ListTextCurrent", "#bbd2ff"),
        )
    )


# A custom name can shadow a factory name. Use the actual palette rather
# than accidentally tinting someone's saved theme with the same label.
PALETTES = {palette(groups): groups for groups in PROFILES.values()}


def prepare(p, colors):
    p.modern_groups = PALETTES.get(tuple(colors), {}) if colors else {}
    # Factory profiles have a separate progress color. User palettes supply
    # their own accent, including during a live preview in the color editor.
    p.modern_accent = colors[3] if colors and not p.modern_groups else None


@lru_cache(maxsize=144)
def colored(name, parameters):
    image = pix(name).toImage().convertToFormat(QImage.Format.Format_RGBA8888)
    data = image.bits()
    data.setsize(image.sizeInBytes())
    pixels = bytearray(data)
    for i, channel in enumerate(channels(pixels[::4], pixels[1::4], pixels[2::4], parameters)):
        pixels[i::4] = channel
    data[:] = bytes(pixels)
    return QPixmap.fromImage(image)


@lru_cache(maxsize=128)
def pix(name):
    """Only compiled-in sheet names are used. No external skin code is loaded."""
    sheet = QPixmap(str(ROOT / name.lower()))
    if sheet.isNull():
        raise FileNotFoundError(name)
    return sheet


def blit(p, name, x, y, sx=0, sy=0, width=None, height=None, *, dw=None, dh=None):
    groups = getattr(p, "modern_groups", None)
    sheet = pix(name)
    if groups:
        role = SHEETS.get(name)
        if name == "window/titlebar.png" and sy >= 18:
            role = "TitlebarElements"
        elif sy == 0 and name in ("shade/buttons2.png", "shade/pl_shade.png", "player/display.png"):
            role = "Backgrounds"
        elif (name == "player/display.png" and sy >= 124) or name == "player/displayoverlay.png":
            role = "DisplaySongtickerBG"
        elif name == "player/menubar.png" and sx == 125:
            role = "MenubarText"
        elif (name == "player/ct_background.png" and sx == 318) or (
            name == "player/eq_textoverlay.png" and sy == 0
        ):
            role = "BGOverlayDark"
        if role in groups:
            sheet = colored(name, tuple(groups[role]))
    w = sheet.width() - sx if width is None else width
    h = sheet.height() - sy if height is None else height
    target = QRectF(x, y, w if dw is None else dw, h if dh is None else dh)
    p.drawPixmap(target, sheet, QRectF(sx, sy, w, h))


def library_frame(p, width, height, *, top=18):
    """Draw the shared Library, Station Info and Album Art frame below the title."""
    sheet = "window/mlwindow.png"
    for x, sx, bx, bsx in ((0, 0, 0, 0), (width - 6, 58, width - 20, 44)):
        blit(p, sheet, x, top, sx, 0, 6, 5)
        # Row 17 is a black divider. Keep the straight rail down to the
        # last 45 pixels and take only the lower corners from the sheet.
        blit(p, sheet, x, top + 5, sx, 5, 6, 5, dh=height - top - 50)
        blit(p, sheet, bx, height - 45, bsx, 23, 20, 45)
    blit(p, sheet, 6, top, 20, 0, 10, 5, dw=width - 12)
    blit(p, sheet, 20, height - 10, 30, 58, 10, 10, dw=width - 40)
