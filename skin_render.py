"""Resolution-independent details for classic panels."""

import unicodedata

from PyQt6.QtCore import QPointF, QRect, QRectF, Qt, QTextBoundaryFinder
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QPolygonF, QRegion

# Match the supplied Main.bmp artwork, not a particular archive filename.
SILVER = 0xDCCD1C7F
CLASSIFIED = 0x1E4D4982
BASE = 0x470AE1C0
STYLES = (SILVER, CLASSIFIED, BASE)

SILVER_RADIUS = 9
SILVER_INSET = 5
TITLE_Y = 2


def title_buttons(key, width, shaded, silver):
    """Logical hit areas used by both the title painter and mouse handlers."""
    mode = "Restore" if shaded else "Compact mode"
    if silver:
        # Keep five pixels free on either side of the rounded frame.
        right = width - SILVER_INSET
        buttons = {
            "Hide": QRect(right - 11, TITLE_Y, 11, 11),
            mode: QRect(right - 22, TITLE_Y, 11, 11),
        }
        if key == "main":
            buttons["Minimize"] = QRect(right - 33, TITLE_Y, 11, 11)
            buttons["Menu"] = QRect(SILVER_INSET, TITLE_Y, 11, 11)
    else:
        buttons = {
            "Hide": QRect(width - 11, TITLE_Y, 10, 11),
            mode: QRect(width - 22, TITLE_Y, 11, 11),
        }
        if key == "main":
            buttons["Minimize"] = QRect(243, TITLE_Y, 10, 11)
            buttons["Menu"] = QRect(4, TITLE_Y, 12, 11)
    return buttons


def gradient(top, height, *colors):
    brush = QLinearGradient(0, top, 0, top + height)
    for i, c in enumerate(colors):
        brush.setColorAt(i / (len(colors) - 1), QColor(c))
    return brush


def polygon(coords):
    return QPolygonF([QPointF(x, y) for x, y in coords])


def label(p, box, value, size, color, mono=False):
    font = QFont("DejaVu Sans Mono" if mono else "Liberation Sans")
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    font.setBold(True)
    font.setPixelSize(size)
    p.setFont(font)
    p.setPen(QColor(color))
    p.drawText(box, Qt.AlignmentFlag.AlignCenter, value)


def band_text(hz):
    return f"{hz / 1000:g}K" if hz >= 1000 else f"{hz:g}"


def bitmap_bands(p, sheet, style, bands):
    # Some original sheets print different numbers than the actual filter
    # centers. Reuse an unlettered column of each label's background.
    y = 103 if style == SILVER else 101
    height = 7 if style == SILVER else 8
    for i, hz in enumerate(bands):
        x = 76 + i * 18
        box = QRectF(x, y, 16, height)
        p.drawPixmap(box, sheet, QRectF(x, y, 1, height))
        label(p, box, band_text(hz), 6, PAPER)


def graphemes(text):
    """Qt boundaries count UTF-16 units, including both halves of a surrogate pair."""
    text = unicodedata.normalize("NFC", text)
    finder = QTextBoundaryFinder(QTextBoundaryFinder.BoundaryType.Grapheme, text)
    raw = text.encode("utf-16-le", errors="replace")
    start = 0
    while (end := finder.toNextBoundary()) != -1:
        yield raw[2 * start : 2 * end].decode("utf-16-le")
        start = end


class TickerText:
    """Split once per title. A tick only visits the cells that can be displayed."""

    def __init__(self, title, separator, cells=30):
        self.cells = cells
        self.title = title
        self.ascii = title.isascii()
        if self.ascii:
            self.units = title
            self.scrolls = len(title) > cells
        else:
            self.units = list(graphemes(title))
            self.scrolls = len(self.units) > cells or sum(map(self.width, self.units)) > cells
        if self.scrolls:
            self.units += separator

    @staticmethod
    def width(unit):
        wide = unicodedata.east_asian_width(unit[0]) in ("W", "F") or "\ufe0f" in unit
        return 2 if wide else 1

    def page(self, offset):
        if not self.scrolls:
            return self.units if self.ascii else "".join(self.units)
        start = offset % len(self.units)
        if self.ascii:
            chunk = self.units[start : start + self.cells]
            return chunk + self.units[: self.cells - len(chunk)]
        page = []
        room = self.cells
        for i in range(self.cells):
            unit = self.units[(start + i) % len(self.units)]
            room -= self.width(unit)
            if room < 0:
                break
            page.append(unit)
        return "".join(page)


def display_text(metrics, text):
    """Let Qt shape each script and try installed fallback fonts before substituting."""
    if text.isascii():
        return text
    return "".join(
        ch
        if ch.isascii() or unicodedata.category(ch) in ("Cf", "Mn") or metrics.inFontUcs4(ord(ch))
        else "�"
        for ch in text
    )


def bitmap_ink(skin):
    """Use the skin's own LCD ink for a title outside its sprite alphabet."""
    if hasattr(skin, "lcd_ink"):
        return skin.lcd_ink
    background = skin.sheets["main"].toImage().pixelColor(130, 30).lightness()
    sheet = skin.sheets["text"].toImage()
    ink = max(
        (sheet.pixelColor(x, y) for x in range(130) for y in range(6)),
        key=lambda c: abs(c.lightness() - background),
    )
    if abs(ink.lightness() - background) < 70:
        ink = QColor("#ffffff" if background < 128 else "#000000")
    skin.lcd_ink = ink
    return ink


def lcd(p, style, x, y, text, limit, custom=None):
    p.save()
    color = custom or ("#00f625" if style == BASE else "#ffffff")
    p.setClipRect(QRectF(x, y - 2, limit * 5, 10), Qt.ClipOperation.IntersectClip)
    font = QFont("DejaVu Sans Mono")
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    font.setBold(True)
    font.setPixelSize(8)
    p.setFont(font)
    p.setPen(QColor(color))
    metrics = p.fontMetrics()
    value = display_text(metrics, text.upper())
    width = max(1, metrics.horizontalAdvance(value))
    p.translate(x, y - 2)
    p.scale(min(1, limit * 5 / width), 1)
    p.drawText(QRectF(0, 0, width + 1, 10), Qt.AlignmentFlag.AlignVCenter, value)
    p.restore()


SEGMENTS = ("abcdef", "bc", "abged", "abgcd", "fgbc", "afgcd", "afgecd", "abc", "abcdefg", "abcdfg")
LINES = (
    (1, 0, 8, 0),
    (8, 0, 8, 6),
    (8, 6, 8, 12),
    (1, 12, 8, 12),
    (1, 6, 1, 12),
    (1, 0, 1, 6),
    (1, 6, 8, 6),
)


def digit(p, x, n, style, custom=None):
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(x, 26.5)
    silver = style == SILVER
    p.setBrush(QColor(custom or ("#00ff42" if style == BASE else "#fafcff")))
    p.setPen(Qt.PenStyle.NoPen)
    half = 0.82 if silver else 0.59
    for segment in SEGMENTS[n]:
        x1, y1, x2, y2 = LINES[ord(segment) - 97]
        p.save()
        p.translate(x1, y1)
        if x1 == x2:
            p.rotate(90)
        length = max(y2 - y1, x2 - x1)
        p.drawPolygon(
            polygon(
                (
                    (0.12, 0),
                    (half + 0.1, -half),
                    (length - half - 0.1, -half),
                    (length - 0.12, 0),
                    (length - half - 0.1, half),
                    (half + 0.1, half),
                )
            )
        )
        p.restore()
    p.restore()


def chrome(p, rect, pressed=False, enabled=False):
    radius = rect.height() / 2
    p.setPen(QPen(QColor("#303849"), 0.95))
    colors = (
        ("#132957", "#546da0", "#344b80")
        if enabled
        else ("#fefeff", "#f8fbff", "#c7cbd4", "#eaf0f9")
    )
    if pressed:
        colors = ("#7b8390", "#c1c6d0", "#dee5ee")
    p.setBrush(gradient(rect.top(), rect.height(), *colors))
    p.drawRoundedRect(rect, radius, radius)


def bevel(p, rect, pressed, style):
    colors = ("#e5f1fc", "#b4c7d7") if style == BASE else ("#e6ded5", "#a9a197")
    p.setBrush(gradient(rect.top(), rect.height(), *(colors if pressed else reversed(colors))))
    p.setPen(QPen(QColor("#302d34"), 0.9))
    p.drawRect(rect)
    p.setPen(QPen(QColor("#52515b" if pressed else "#ffffff"), 0.7))
    p.drawLine(rect.topLeft() + QPointF(0.9, 0.9), rect.topRight() + QPointF(-0.9, 0.9))
    p.drawLine(rect.topLeft() + QPointF(0.9, 0.9), rect.bottomLeft() + QPointF(0.9, -0.9))


def square_knob(p, x, y, pressed, style):
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    bevel(p, QRectF(x, y, 10, 10), pressed, style)
    p.setPen(QPen(QColor("#222530"), 0.8))
    for offset in (3.4, 5, 6.6):
        p.drawLine(QPointF(x + 3, y + offset), QPointF(x + 7, y + offset))
    p.restore()


def transport(p, i, x, y, pressed, style):
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(x + (11.5 if i < 5 else 11), y + (9 if i < 5 else 8))
    if style == SILVER:
        if i in (0, 4):
            p.scale(0.88, 0.88)
        if i == 5:
            p.scale(0.82, 0.82)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(gradient(-10.5, 21, "#384253", "#8891a2", "#dbe1ef"))
        p.drawEllipse(QRectF(-10.5, -10.5, 21, 21))
        chrome(p, QRectF(-8.6, -8.6, 17.2, 17.2), pressed)
    else:
        bevel(
            p,
            QRectF(-10.6, -8.2, 21.2, 16.4) if i < 5 else QRectF(-9.8, -7, 19.6, 14),
            pressed,
            style,
        )
        p.scale(1.3, 1.3)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor({SILVER: "#10141b", CLASSIFIED: "#494443", BASE: "#516578"}[style]))
    if pressed:
        p.translate(0.4, 0.6)
    symbol(p, i)
    p.restore()


def symbol(p, i):
    if i in (0, 4):
        if i == 0:
            p.scale(-1, 1)
        for start in (-4, 0):
            p.drawPolygon(polygon(((start, -3.3), (start, 3.3), (start + 3.4, 0))))
        p.drawRect(QRectF(3.6, -3.3, 1.1, 6.6))
    elif i == 1:
        p.drawPolygon(polygon(((-2.6, -3.8), (-2.6, 3.8), (3.9, 0))))
    elif i == 2:
        for bar in (-2.5, 0.65):
            p.drawRect(QRectF(bar, -3.3, 1.85, 6.6))
    elif i == 3:
        p.drawRect(QRectF(-2.9, -2.9, 5.8, 5.8))
    else:
        p.drawPolygon(polygon(((-4, 1), (4, 1), (0, -3))))
        p.drawRect(QRectF(-4, 2, 8, 1.5))


def knob(p, x, y, w, h, pressed):
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    chrome(p, QRectF(x, y, w, h), pressed)
    p.restore()


NAVY = "#131a31"
DARK = "#111019"
PAPER = "#eef3ff"
GOLD = "#ffda45"
BLUE = "#214482"


class VectorSkin:
    """Paint in classic logical coordinates, transformed once by the panel."""

    def __init__(self, p, style, down, colors=None):
        self.p = p
        self.style = style
        self.down = down
        self.silver = style == SILVER
        self.base = style == BASE
        self.ink = "#445369" if self.base else "#19191c"
        self.colors = colors
        self.screen = colors[1] if colors else BLUE if self.silver else "#000000"
        self.light = colors[3] if colors else "#00fd29" if self.base else PAPER
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

    def box(self, x, y, w, h, fill, edge=None, r=0):
        p = self.p
        p.setPen(QPen(QColor(edge), 0.7) if edge else Qt.PenStyle.NoPen)
        if isinstance(fill, tuple):
            fill = gradient(y, h, *fill)
        p.setBrush(QColor(fill) if isinstance(fill, str) else fill)
        p.drawRoundedRect(QRectF(x, y, w, h), r, r)

    def line(self, x, y, u, v, color, width=0.7):
        self.p.setPen(QPen(QColor(color), width))
        self.p.drawLine(QPointF(x, y), QPointF(u, v))

    def face(self, x, y, w, h, key, title="", on=False, led=False, size=7):
        rect = QRectF(x, y, w, h)
        pressed = self.down == key
        if self.silver:
            self.box(x - 1, y - 1, w + 2, h + 2, ("#525968", "#f9fbff"), r=h / 2 + 1)
            chrome(self.p, rect, pressed, on)
        else:
            bevel(self.p, rect, pressed, self.style)
            if led:
                self.box(
                    x + 2.5, y + h / 2 - 1.6, 3, 2.4, "#62ff33" if on else "#265d20", "#515554"
                )
                rect.adjust(5, 0, 0, 0)
        if title:
            label(
                self.p,
                rect.translated(0, 0.5 if pressed else 0),
                title,
                size,
                PAPER if on and self.silver else self.ink,
            )

    def frame(self, key, w, h, shaded, *, floating=False):
        main = key == "main"
        eq = key == "eq"
        buttons = title_buttons(key, w, shaded, self.silver)
        left = 22 if floating and self.silver else 7
        if self.silver:
            right = min(rect.left() for name, rect in buttons.items() if name != "Menu") - 3
        else:
            right = w - (32 if main else 23)
        title = {
            "main": "LinuxWinamp",
            "eq": "EQUALIZER",
            "thinger": "THINGER",
            "library": "MEDIA LIBRARY",
            "playlist": "PLAYLIST" if self.silver or self.base else "PLAYLIST EDITOR",
        }[key]
        if self.silver:
            self.box(
                0.5,
                0.5,
                w - 1,
                h - 1,
                ("#bbc2cf", "#fbfcff", "#b4bbc8", "#70798b"),
                NAVY,
                min(SILVER_RADIUS, h / 2),
            )
            if eq and not shaded:
                self.box(8, 16, w - 16, h - 20, ("#fafbfc", "#c2c7d1", "#e4e6ec"), NAVY, 6)
                self.box(20, 4, 62, 15, ("#c5cad6", "#fafbfd"), r=6)
                label(self.p, QRectF(21, 5, 60, 11), title, 8, NAVY)
                self.windows(buttons)
                return
            self.box(
                0.5,
                0.5,
                w - 1,
                13 if shaded else 16,
                ("#647799", "#26395e", "#101e3b", "#324970"),
                NAVY,
            )
        else:
            self.box(0.5, 0.5, w - 1, h - 1, ("#646478", "#32313e", DARK), DARK)
            self.box(2, 2, w - 4, h - 4, ("#3e3d4c", "#171620"), "#9493a1")
            if not shaded:
                self.box(
                    6,
                    14,
                    w - 12,
                    h - 20,
                    ("#27273c", "#393959", "#19192b")
                    if self.base
                    else ("#686979", "#89899a", "#545461"),
                    "#14131f",
                )
                self.line(6, 14, w - 6, 14, "#afb0c1")
                self.line(6, 14, 6, h - 6, "#9f9faf")
            self.box(
                2, 2, w - 4, 11, ("#41415b", "#282739") if self.base else ("#454453", "#1a1924")
            )
        if shaded and key in ("main", "eq", "playlist"):
            start = 19 if main else 21 if floating and self.silver else 4
            end = right if self.silver else w - (38 if main else 29)
            self.box(start, 2, end - start, 10, self.screen, r=2)
            if key != "playlist":
                label(
                    self.p,
                    QRectF(20 if main else start + 2, 1, 67 if main else 54 - start, 12),
                    "LinuxWinamp" if main else "EQ",
                    8,
                    PAPER,
                )
        else:
            length = len(title) * 5.95 + 5
            cx = w / 2
            rail = (
                ("#8d9aad", "#ffffff", "#7c8aa4")
                if self.silver
                else ("#ffe895", "#88632a", "#fff3b5")
            )
            for a, b in (
                (20 if main else left, cx - length / 2),
                (cx + length / 2, right),
            ):
                self.box(a, 5, b - a, 4.6, rail, DARK, 0.9)
            rect = QRectF(cx - length / 2, 1, length, 12)
            label(self.p, rect.translated(0.6, 0.7), title, 9, DARK)
            label(self.p, rect, title, 9, PAPER)
        self.windows(buttons)

    def windows(self, buttons):
        for name, rect in buttons.items():
            x = rect.x() + (1 if self.silver or name in ("Minimize", "Hide") else 2)
            color = GOLD if self.base else self.ink
            if not self.base:
                self.box(
                    x,
                    3,
                    8.5,
                    8.5,
                    ("#7b7981", "#eae6e1")
                    if self.down == name
                    else ("#ffffff", "#8a92a4")
                    if self.silver
                    else ("#e4ddd2", "#968e83"),
                    DARK,
                    2 if self.silver else 1,
                )
            if name == "Hide":
                self.line(x + 2, 5, x + 6.5, 9.5, color, 1.1)
                self.line(x + 2, 9.5, x + 6.5, 5, color, 1.1)
            elif name == "Menu":
                self.line(x + 1.5, 7, x + 3.5, 5, color, 1.2)
                self.line(x + 3.5, 5, x + 5.5, 9, color, 1.2)
                self.line(x + 5.5, 9, x + 7.5, 7, color, 1.2)
            else:
                self.line(
                    x + 2,
                    9 if name == "Minimize" else 6,
                    x + 6.5,
                    9 if name == "Minimize" else 6,
                    color,
                    1.6,
                )
                if name == "Restore":
                    self.line(x + 2, 9, x + 6.5, 9, color)

    def mini(self, i, x, y, pressed):
        p = self.p
        p.save()
        p.translate(x + 4.5, y + 4.2)
        if not (self.silver or self.base):
            bevel(p, QRectF(-4.7, -3.9, 9.4, 7.8), pressed, self.style)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(
            QColor(
                self.light
                if self.colors and self.silver
                else "#42edac"
                if pressed
                else PAPER
                if self.silver
                else "#ffdf8c"
                if self.base
                else DARK
            )
        )
        p.scale(0.77, 0.77)
        symbol(p, i)
        p.restore()

    def slider(self, x, y, w, position, pressed, seek=False):
        if self.silver:
            self.box(x, y + 3, w, 4, ("#252933", "#e1e9fa"), "#e4ecfc", 2)
            if position is not None:
                self.box(x + 1, y + 4, position + 4, 2, "#7da9ef", r=1)
                knob(self.p, x + position + 0.5, y + 1, 27 if seek else 13, 8, pressed)
            return
        color = (
            ("#201e2f", "#0f0f1d")
            if seek
            else ("#6d5123", "#f1bd45")
            if self.base and x < 170
            else ("#125b14", "#29bd27")
            if self.base
            else ("#131318", "#49474a")
        )
        self.box(
            x, y if seek else y + 2, w, 10 if seek else 6, color, "#757584", 0 if seek else 2.8
        )
        if position is None:
            return
        x += position
        if seek:
            self.box(
                x + 0.5,
                y + 0.5,
                27,
                9,
                ("#efdc8d", "#886639") if self.base else ("#e1d7c8", "#888071"),
                DARK,
            )
            self.line(x + 4, y + 3, x + 24, y + 3, PAPER)
            self.line(x + 4, y + 4, x + 24, y + 4, "#726453")
        else:
            bevel(self.p, QRectF(x, y, 13, 10), pressed, self.style)
            for dx in (4.5, 6.5, 8.5):
                self.line(x + dx, y + 2, x + dx, y + 8, self.ink)

    def screen_fill(self):
        if self.colors:
            return QColor(self.screen)
        return (
            gradient(20, 50, "#10274a", "#305397", "#173973")
            if self.silver
            else QColor(self.screen)
        )

    def display(self, state, channels, remain, show_bar=True):
        if self.silver:
            self.box(5, 20, 265, 50, self.screen_fill(), PAPER, 8)
            self.box(102, 55, 167, 18, ("#fafafa", "#a4adbf"), r=9)
            self.box(6, 84, 263, 29, ("#c2c7d2", "#8b94a7", "#60697b", "#4b5262"), r=9)
            self.line(131, 89, 131, 105, "#cad3df")
            self.box(158, 86, 111, 27, ("#fcfdff", "#bdc3cf", "#ecedf2"), r=12)
            self.box(165, 88, 74, 18, ("#7b8191", "#b8bdca", "#eef1f7"), r=9)
            for x in (197, 232):
                self.box(x - 3, 92, 6, 6, ("#727888", "#f4f6fb"), r=3)
                self.box(x - 1.6, 93.4, 3.2, 3.2, "#bdc9db", r=1.6)
        else:
            self.box(10, 21, 255 if not self.base else 94, 45, self.screen, "#9b98a6")
            self.box(101, 54, 166, 14, "#818291" if not self.base else "#31314a", r=7)
            if self.base:
                for x, y, w in ((108, 23, 157), (108, 40, 20), (153, 40, 15)):
                    self.box(x, y, w, 12, self.screen, "#5b5b69")
            else:
                self.box(15, 86, 117, 21, "#272632", "#a19faa")
        text = self.colors[2] if self.colors else PAPER
        dim = self.colors[0] if self.colors else "#748cb2" if self.silver else "#706f77"
        for i, c in enumerate("OAIDV" if show_bar else ""):
            label(
                self.p, QRectF(10, 21 + 9 * i, 8, 9), c, 6, "#8e9bb8" if self.silver else "#51505c"
            )
        p = self.p
        p.save()
        p.translate(28, 32)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#a3ffa4" if self.style == CLASSIFIED else self.light))
        symbol(p, {"Playing": 1, "Paused": 2}.get(state, 3))
        p.restore()
        for y in (30, 34):
            self.box(72, y, 2, 1.5, self.light)
        if remain:
            self.box(38, 32, 6, 1.5, self.light)
        for x, name in ((129, "kbps"), (168, "kHz")):
            label(
                p, QRectF(x, 40, 19, 12), name, 7, text if self.colors and not self.base else PAPER
            )
        for x, name, on in ((211, "MONO", channels == 1), (239, "STEREO", channels >= 2)):
            label(
                p,
                QRectF(x, 40, 27, 12),
                name,
                6,
                self.light if on else dim,
            )
        p.save()
        p.translate(256, 96)
        if self.style == CLASSIFIED:
            p.rotate(-45)
            self.box(-9, -7, 18, 14, ("#fff8e6", "#858178", "#f5eede"), DARK, 1)
            p.rotate(45)
        else:
            p.scale(0.74, 0.74)
        p.translate(-256, -96)
        p.setPen(QPen(QColor("#854725"), 1))
        p.setBrush(gradient(85, 21, "#fff198", "#fd7c07", "#ffca22"))
        p.drawPolygon(polygon(((247, 98), (262, 85), (260, 93), (265, 93), (246, 107), (252, 98))))
        p.restore()

    def spectrum(self, scope, colors):
        if scope.waveform:
            count = min(len(scope.wave), max(76, round(76 * self.p.deviceTransform().m11())))
            if count > 1:
                self.p.setPen(QPen(colors[20], 0.85))
                self.p.drawPolyline(
                    polygon(
                        (
                            24 + 75 * i / (count - 1),
                            51 - 7 * scope.wave[i * len(scope.wave) // count] / 32768,
                        )
                        for i in range(count)
                    )
                )
            return
        bars = QLinearGradient(0, 43, 0, 59)
        for i in range(16):
            bars.setColorAt(i / 15, colors[i + 2])
        for i in range(19):
            height = 16 * max(scope.data[i * 48 // 19 : (i + 1) * 48 // 19])
            if height > 0:
                self.box(24 + 4 * i, 59 - height, 3, height, bars, r=0.35)

    def curve(self, gains):
        color = "#7390b6" if self.silver else GOLD if self.base else "#eea1c8"
        self.p.setPen(QPen(QColor(color), 0.95))
        self.p.drawPolyline(
            polygon((86 + i * 112 / 9, 26 - gain * 0.75) for i, gain in enumerate(gains))
        )

    def equalizer(self, settings, hz_values):
        if self.silver:
            self.box(12, 103, 245, 7, "#858fa0")
        for x, w, title, key, button in (
            (15, 23, "ON", "enabled", "Equalizer"),
            (40, 31, "AUTO", "eq_auto", "Auto EQ"),
            (217, 44, "PRESETS", None, "Presets"),
        ):
            self.face(x, 18.5, w, 11, button, title, settings.get(key), bool(key))
        if self.style == CLASSIFIED:
            self.box(84, 17, 117, 19, "black", "#b8b8c5")
        grid = "#c8ced9" if self.silver else "#67677d" if self.base else "#107808"
        for x in range(88, 200, 12):
            self.line(x, 17, x, 36, grid)
        if self.silver:
            for y in range(18, 36, 2):
                self.line(86, y, 199, y, grid, 0.4)
        y = 26 - settings["eq"][0] * 0.75
        self.line(86, y, 199, y, "#6782ad" if self.silver else GOLD if self.base else "#c881ad")
        for y, title in ((39, "+12 dB"), (69, "0 dB"), (98, "−12 dB")):
            label(self.p, QRectF(40, y - 4, 29, 8), title, 6, "#353c49" if self.silver else GOLD)
        for i, hz in enumerate((0, *hz_values)):
            x = 27.5 if not i else 84.5 + (i - 1) * 18
            value = "PREAMP" if not hz else band_text(hz)
            label(self.p, QRectF(x - 15, 102, 30, 9), value, 6, PAPER)
            for dx in (-9, 9):
                for j in range(0, 61, 30 if self.base else 2):
                    tick = 4.8 if j % 30 == 0 else 1.5
                    self.line(
                        x + dx - tick / 2,
                        39 + j,
                        x + dx + tick / 2,
                        39 + j,
                        "#4e5565" if self.silver else "#d7d4da",
                        0.9 if tick > 2 else 0.48,
                    )
            width = 5 if self.base else 8
            track = QLinearGradient(x - width / 2, 0, x + width / 2, 0)
            for pos, c in zip(
                (0, 0.45, 1),
                (
                    ("#263248", "#8892a2", "#dbe0e6")
                    if self.silver
                    else ("#877000", "#fbeb36", "#cda303")
                    if self.base
                    else ("#1e1e21", "#47474a", "#696972")
                ),
            ):
                track.setColorAt(pos, QColor(c))
            self.box(
                x - width / 2, 37, width, 65, track, "#afb2bc" if not self.base else DARK, width / 2
            )
            if self.silver:
                self.line(x, 45, x, 95, NAVY, 1)

    def playlist(self, w, h):
        p = self.p
        self.box(10, 18, w - 15, h - 54, DARK, "#afadbd")
        self.box(w - 16, 19, 10, h - 56, "#26273e" if self.base else "#5d6072", DARK)
        for j, sign in enumerate((-1, 1)):
            p.setPen(QPen(QColor(NAVY), 0.6))
            p.setBrush(QColor(PAPER if self.silver else "#a5a1a0"))
            y = h - 30 + sign * 3
            p.drawPolygon(
                polygon(((w - 16, y - sign * 2), (w - 6, y - sign * 2), (w - 11, y + sign * 2)))
            )
        self.playlist_display(w, h)
        for key, x, title in (
            ("Add", 14, "ADD" if self.base else "Add"),
            ("Remove", 43, "REM" if self.base else "Del"),
            ("Select all", 72, "SEL" if self.base else "Sel"),
            ("Menu", 101, "Misc"),
            ("Playlists", w - 43, "LIST" if self.base else "List"),
        ):
            if self.silver:
                self.face(x, h - 27, 21, 14, key)
                self.list_icon(x + 10.5, h - 20, key)
            else:
                self.face(x, h - 30, 22, 18, key, title, size=7 if self.base else 8)

    def playlist_display(self, w, h):
        x = w - 146
        if self.silver:
            self.box(x - 2, h - 34, 98, 30, ("#122a56", "#305ba6", BLUE), PAPER, 6)
        else:
            self.box(x, h - 31, 93, 11, "black", "#686a7c")
            self.box(x + 62, h - 17, 31, 10, "black", "#686a7c")

    def list_icon(self, x, y, key):
        if key in ("Add", "Remove"):
            self.box(x - 4, y - 4, 8, 8, DARK, r=2)
            self.line(x - 2.6, y, x + 2.6, y, "white", 1.3)
            if key == "Add":
                self.line(x, y - 2.6, x, y + 2.6, "white", 1.3)
        elif key == "Select all":
            for j in (-3, -1, 1, 3):
                self.line(x - 3, y + j, x + 3, y + j, DARK, 1)
        elif key == "Menu":
            for j in (0, 45, 90, 135):
                self.p.save()
                self.p.translate(x, y)
                self.p.rotate(j)
                self.line(-4, 0, 4, 0, DARK)
                self.p.restore()
        else:
            self.box(x - 4, y - 3, 8, 6, PAPER, DARK)
            self.line(x - 4, y - 4, x - 0.5, y - 4, DARK, 1.3)

    def scroll_thumb(self, x, y, pressed):
        if self.silver:
            self.box(x, y, 7, 17, ("#ffffff", "#9da5b3", "#f6f7fb"), NAVY, 1)
            for i in range(3, 16, 3):
                self.line(x + 1, y + i, x + 6, y + i, NAVY)
        elif self.base:
            self.box(x, y, 7, 17, ("#928247", "#ffe293", "#75602d"), PAPER)
            self.line(x + 2, y + 2, x + 2, y + 15, DARK)
        else:
            bevel(self.p, QRectF(x, y, 7, 17), pressed, self.style)


def bitmap_brand(p, skin, key, width, shaded):
    """Cover the text baked into a bitmap title strip without touching its controls."""
    style = skin.artwork
    if key == "main":
        title = "LinuxWinamp"
        cx = 53 if shaded else width / 2
        span = 68 if shaded else 80
    elif style == BASE and key in ("eq", "playlist") and not shaded:
        title = "EQUALIZER" if key == "eq" else "PLAYLIST"
        cx = width / 2
        span = 111
    else:
        return
    p.save()
    rect = QRectF(cx - span / 2, 1.5, span, 11.5)
    if not shaded and key == "main" and style in STYLES:
        # Sample the original bevel right beside the logo, including the
        # last row of its drop shadow on the silver title bar.
        sample = 110 if style == SILVER else 114
        h = 16 if style == SILVER else 14
        p.drawPixmap(QRectF(rect.x(), 0, span, h), skin.sheets["main"], QRectF(sample, 0, 1, h))
        if style == SILVER:
            rect.translate(0, 1.5)
    else:
        colors = (
            ("#485b7b", "#122448", "#2e4669")
            if style == SILVER
            else ("#484657", "#252534", "#36364b")
        )
        p.fillRect(rect, gradient(1, 12, *colors))
    size = 8 if shaded else 9
    label(p, rect.translated(0.6, 0.6), title, size, DARK)
    label(p, rect, title, size, PAPER)
    p.restore()


def frame_tint(p, key, w, h, shaded, color):
    """Tint the chrome once, excluding the text and visualization surfaces."""
    p.save()
    region = QRegion(0, 0, w + 1, h + 1)
    if not shaded:
        for x, y, width, height in {
            "main": ((20, 23, 81, 38), (108, 23, 157, 13), (108, 40, 157, 12)),
            "eq": ((86, 17, 113, 19),),
            "playlist": ((12, 20, w - 32, h - 58), (w - 147, h - 33, 96, 28)),
            "library": ((10, 18, w - 18, h - 29),),
            "thinger": ((10, 18, w - 18, h - 29),),
        }.get(key, ()):
            region -= QRegion(x, y, width, height)
    p.setClipRegion(region, Qt.ClipOperation.IntersectClip)
    shade = QColor(color)
    shade.setAlpha(190)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Overlay)
    p.fillRect(0, 0, w + 1, h + 1, shade)
    shade.setAlpha(47)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceAtop)
    p.fillRect(0, 0, w + 1, h + 1, shade)
    p.restore()


def custom_display(p, colors, state, remain):
    p.save()
    _, bg, _, accent = colors
    for rect in ((20, 23, 81, 38), (108, 23, 157, 13), (108, 40, 19, 12), (153, 40, 15, 12)):
        p.fillRect(*rect, QColor(bg))
    for y in (30, 34):
        p.fillRect(72, y, 2, 2, QColor(accent))
    if remain:
        p.fillRect(38, 32, 6, 2, QColor(accent))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(accent))
    p.translate(28, 32)
    symbol(p, {"Playing": 1, "Paused": 2}.get(state, 3))
    p.restore()


def display_inset(p, x, y, width, height, color, radius):
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(color))
    p.drawRoundedRect(QRectF(x, y, width, height), radius, radius)
    p.restore()


def custom_curve(p, ui, gains):
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setClipRect(86, 17, 113, 19)
    p.fillRect(86, 17, 113, 19, QColor(ui["bg"]))
    p.setPen(QPen(QColor(ui["border"]), 0.5))
    for i in range(10):
        x = 86 + i * 112 / 9
        p.drawLine(QPointF(x, 17), QPointF(x, 36))
    for y in (21, 26, 31):
        p.drawLine(86, y, 199, y)
    p.setPen(QPen(QColor(ui["muted"]), 0.65))
    y = 26 - gains[0] * 0.75
    p.drawLine(QPointF(86, y), QPointF(199, y))
    p.setPen(QPen(QColor(ui["accent"]), 1.15))
    p.drawPolyline(
        polygon((86 + i * 112 / 9, 26 - gain * 0.75) for i, gain in enumerate(gains[1:]))
    )
    p.restore()
