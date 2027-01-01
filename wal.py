"""Static Winamp Modern packages. Only explicit graphics and local commands are accepted."""

import re
import stat
import zipfile
import zlib
from dataclasses import dataclass
from functools import partial
from io import BytesIO
from xml.etree import ElementTree

from PyQt6.QtCore import QBuffer, QIODevice, QRect, Qt
from PyQt6.QtGui import QColor, QImage, QImageReader, QPainter

from skin import MODERN_HEIGHT, MODERN_WIDTH
from ui_graphics import ui_font

UNSUPPORTED = "This skin requires scripts or unsupported features."
TOP = 35
HEIGHT = MODERN_HEIGHT - TOP
GRAPHICS = "id x y w h relatx relaty relatw relath alpha image mask"
BUTTON = GRAPHICS + " action downimage hoverimage activeimage"
RULES = {
    "winampabstractionlayer": ("version", "skininfo elements groupdef container"),
    "skininfo": ("", "name version author description"),
    "elements": ("", "bitmap"),
    "bitmap": ("id file x y w h", ""),
    "container": ("id name default_visible", "layout"),
    "layout": ("id w h background", "layer button togglebutton group text"),
    "groupdef": ("id w h", "layer button togglebutton group text"),
    "group": ("id x y w h relatx relaty relatw relath", "layer button togglebutton group text"),
    "layer": (GRAPHICS, ""),
    "button": (BUTTON, ""),
    "togglebutton": (BUTTON, ""),
    "text": ("id x y w h relatx relaty relatw relath display color fontsize align", ""),
}
ACTIONS = {
    "prev": "Previous",
    "previous": "Previous",
    "play": "Play",
    "pause": "Pause",
    "stop": "Stop",
    "next": "Next",
    "eject": "Open files",
    "mute": "Mute",
    "shuffle": "Shuffle",
    "repeat": "Repeat",
    "eq": "Config",
    "playlist": "Queue",
    "library": "Library",
    "vis": "WAL:Visualizations",
}
DISPLAYS = {"songname": "title", "title": "title", "time": "clock"}


class Unsupported(ValueError):
    def __init__(self):
        super().__init__(UNSUPPORTED)


def require(ok):
    if not ok:
        raise ValueError("Invalid skin")


def relative(name):
    name = name.replace("\\", "/").casefold()
    require(name.isprintable() and ":" not in name and len(name) <= 256)
    require(not {"", ".", ".."}.intersection(name.split("/")))
    return name


def contents(path):
    require(path.is_file() and path.stat().st_size <= 8_000_000)
    with path.open("rb") as stream:
        raw = stream.read(8_000_001)
    require(len(raw) <= 8_000_000)
    files = {}
    budget = 12_000_000
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        require(len(archive.infolist()) <= 128)
        for part in archive.infolist():
            require(not stat.S_ISLNK(part.external_attr >> 16))
            require(part.filename == part.orig_filename)
            name = relative(part.filename.removesuffix("/"))
            if part.is_dir():
                continue
            if not name.endswith((".png", ".bmp", ".txt")) and name.split("/")[-1] != "skin.xml":
                raise Unsupported()
            budget -= part.file_size
            require(name not in files and budget >= 0 and part.compress_type in (0, 8))
            limit = 3_000_000 if name.endswith((".png", ".bmp")) else 131072
            require(part.file_size <= limit)
            files[name] = archive.read(part)
    xml = [name for name in files if name.split("/")[-1] == "skin.xml"]
    require(len(xml) == 1)
    root = xml[0].removesuffix("skin.xml")
    require(all(name.startswith(root) for name in files))
    return {name[len(root) :]: data for name, data in files.items()}


def document(data):
    text = data.decode("utf-8-sig")
    require("\x00" not in text)
    # Reject DTDs, entity declarations and processing instructions before XML parsing.
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)|<\?(?!xml\s)", text, re.IGNORECASE):
        raise Unsupported()
    root = ElementTree.fromstring(text)
    require(root.tag.lower() == "winampabstractionlayer")
    for count, node in enumerate(root.iter()):
        require(count < 384)
        node.tag = node.tag.lower()
        attrs = {k.lower(): v for k, v in node.attrib.items()}
        require(len(attrs) == len(node.attrib))
        node.attrib = attrs
        options, children = RULES.get(node.tag, ("", ""))
        if set(attrs).difference(options.split()) or any(
            child.tag.lower() not in children.split() for child in node
        ):
            raise Unsupported()
        if node.tag in RULES and (node.text or "").strip():
            raise Unsupported()
        if (node.tail or "").strip():
            raise Unsupported()
    return root


def number(node, key, default=0, low=-8192, high=8192):
    if key not in node.attrib:
        return default
    value = node.get(key)
    require(re.fullmatch(r"-?\d{1,5}", value) and low <= int(value) <= high)
    return int(value)


def image(data, extension):
    require(data.startswith(b"\x89PNG\r\n\x1a\n" if extension == "png" else b"BM"))
    buffer = QBuffer()
    buffer.setData(data)
    buffer.open(QIODevice.OpenModeFlag.ReadOnly)
    reader = QImageReader(buffer, extension.encode("ascii"))
    reader.setAutoDetectImageFormat(False)
    size = reader.size()
    require(0 < size.width() <= 2048 and 0 < size.height() <= 2048)
    result = reader.read()
    require(not result.isNull() and result.size() == size)
    return result.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)


def bitmaps(root, files):
    images, sprites = {}, {}
    pixels = 12_000_000
    for node in root.findall("elements/bitmap"):
        key = node.get("id", "").casefold()
        name = relative(node.get("file", ""))
        require(key and key not in sprites and name.endswith((".png", ".bmp")))
        if name not in images:
            sheet = image(files[name], name[-3:])
            pixels -= sheet.width() * sheet.height()
            require(pixels >= 0)
            images[name] = sheet
        sheet = images[name]
        x, y = number(node, "x"), number(node, "y")
        w, h = number(node, "w", sheet.width()), number(node, "h", sheet.height())
        pixels -= w * h
        rect = QRect(x, y, w, h)
        require(rect.isValid() and sheet.rect().contains(rect) and pixels >= 0)
        sprites[key] = sheet.copy(rect)
    return sprites


@dataclass(frozen=True)
class Bounds:
    coords: tuple
    relative: tuple

    @classmethod
    def read(cls, node, width, height):
        return cls(
            tuple(number(node, axis, n) for axis, n in zip("xywh", (0, 0, width, height))),
            tuple(number(node, "relat" + axis, 0, 0, 1) for axis in "xywh"),
        )

    def rect(self, parent):
        x, y, w, h = self.coords
        rx, ry, rw, rh = self.relative
        return QRect(
            parent.x() + x + rx * parent.width(),
            parent.y() + y + ry * parent.height(),
            w + rw * parent.width(),
            h + rh * parent.height(),
        )


@dataclass
class Item:
    boxes: tuple
    name: str
    images: dict
    alpha: int = 255
    color: str = ""
    size: int = 0
    align: str = ""


class Face:
    def __init__(self, root, sprites):
        self.author = (root.findtext("skininfo/author") or "").strip()[:256]
        self.description = (root.findtext("skininfo/description") or "").strip()[:2048]
        self.sprites = sprites
        self.mask_budget = 4_000_000
        self.groups = {}
        self.items = []
        self.buttons = {}
        self.displays = {}
        self.count = 0
        for group in root.findall("groupdef"):
            key = group.get("id", "").casefold()
            require(key and key not in self.groups and len(group))
            self.groups[key] = group
        containers = root.findall("container")
        if len(containers) != 1 or containers[0].get("id", "main").lower() != "main":
            raise Unsupported()
        container = containers[0]
        if len(container) != 1 or container[0].get("id", "normal").lower() != "normal":
            raise Unsupported()
        layout = container[0]
        self.width = number(layout, "w", MODERN_WIDTH, 64, 2048)
        self.height = number(layout, "h", HEIGHT, 16, 1024)
        if background := layout.get("background"):
            self.items.append(Item((), "", {"image": sprites[background.casefold()]}))
        self.walk(layout, ())
        require(self.items)
        self.relative = any(any(box.relative) for item in self.items for box in item.boxes)
        self.last = None
        # The host can stretch horizontally. Reject geometry that would
        # hide a command outside its parent at either end of the range.
        self.place(4096)
        self.place(MODERN_WIDTH)
        del self.groups, self.sprites

    def walk(self, node, parents):
        require(len(parents) <= 8)
        for child in node:
            self.count += 1
            require(self.count <= 256)
            if child.tag == "group":
                group = child if len(child) else self.groups[child.get("id", "").casefold()]
                default_w = number(group, "w", self.width)
                default_h = number(group, "h", self.height)
                bounds = Bounds.read(child, default_w, default_h)
                self.walk(group, (*parents, bounds))
            elif child.tag == "text":
                self.text(child, parents)
            else:
                self.graphic(child, parents)

    def text(self, node, parents):
        name = DISPLAYS.get(node.get("display", "").lower())
        if not name or name in self.displays:
            raise Unsupported()
        color = node.get("color", "#ffffff")
        if re.fullmatch(r"\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}", color):
            channels = list(map(int, color.split(",")))
            require(max(channels) <= 255)
            color = QColor(*channels).name()
        align = node.get("align", "left").lower()
        require(re.fullmatch(r"#[a-fA-F0-9]{6}", color) and align in ("left", "center", "right"))
        size = number(node, "fontsize", 13, 5, 48)
        item = Item(
            (*parents, Bounds.read(node, self.width, 16)),
            name,
            {},
            color=color,
            size=size,
            align=align,
        )
        self.items.append(item)
        self.displays[name] = item

    def graphic(self, node, parents):
        images = {
            key: self.sprites[node.get(key).casefold()]
            for key in ("image", "downimage", "hoverimage", "activeimage")
            if key in node.attrib
        }
        base = images["image"]
        if mask := node.get("mask"):
            stencil = self.sprites[mask.casefold()]
            for key, source in images.items():
                self.mask_budget -= source.width() * source.height()
                require(self.mask_budget >= 0)
                target = images[key] = source.copy()
                with QPainter(target) as painter:
                    painter.setCompositionMode(
                        QPainter.CompositionMode.CompositionMode_DestinationIn
                    )
                    painter.drawImage(target.rect(), stencil)
        alpha = number(node, "alpha", 255, 1, 255)
        name = ""
        if node.tag != "layer":
            name = ACTIONS.get(node.get("action", "").lower())
            if not name or name in self.buttons:
                raise Unsupported()
            self.buttons[name] = images["image"]
        bounds = Bounds.read(node, base.width(), base.height())
        self.items.append(Item((*parents, bounds), name, images, alpha))

    def place(self, width):
        if self.last == width:
            return self.placed
        span = round(self.width * width / MODERN_WIDTH) if self.relative else self.width
        placed = []
        for item in self.items:
            rect = QRect(0, 0, span, self.height)
            for box in item.boxes:
                child = box.rect(rect)
                require(child.isValid() and rect.contains(child))
                rect = child
            x = round(rect.x() * width / span)
            y = round(rect.y() * HEIGHT / self.height)
            dx = round((rect.right() + 1) * width / span) - x
            dy = round((rect.bottom() + 1) * HEIGHT / self.height) - y
            placed.append((item, QRect(x, TOP + y, max(1, dx), max(1, dy))))
        self.last, self.placed = width, placed
        return placed

    def hit(self, name, pos, rect):
        image = self.buttons.get(name)
        if image is None:
            return True
        x = (pos.x() - rect.x()) * image.width() // rect.width()
        y = (pos.y() - rect.y()) * image.height() // rect.height()
        return image.pixelColor(x, y).alpha() > 0

    def fields(self, panel):
        shift = panel.logical_height - MODERN_HEIGHT if panel.expanded else 0
        return [
            (item.name, *rect.translated(0, shift).getRect())
            for item, rect in self.place(panel.logical_width)
            if not item.images
        ]

    def live(self, panel, field):
        p = panel.p
        for item, rect in self.place(panel.logical_width):
            if item.name != field:
                continue
            value = panel.w.elapsed.text() if field == "clock" else panel.desk.title
            p.setFont(ui_font(item.size * HEIGHT / self.height))
            p.setPen(QColor(item.color))
            flags = {
                "left": Qt.AlignmentFlag.AlignLeft,
                "center": Qt.AlignmentFlag.AlignHCenter,
                "right": Qt.AlignmentFlag.AlignRight,
            }
            value = p.fontMetrics().elidedText(value, Qt.TextElideMode.ElideRight, rect.width())
            p.drawText(rect, flags[item.align] | Qt.AlignmentFlag.AlignVCenter, value)
            return

    def draw(self, panel):
        p, w, s = panel.p, panel.w, panel.s
        actions = {
            "Previous": partial(w.step, -1),
            "Next": partial(w.step, 1),
            "Play": w.play_from_key,
            "Pause": w.toggle,
            "Stop": w.engine.stop,
            "Mute": lambda: w.option("mute", not s["mute"]),
            "Shuffle": w.shuffle_click,
            "Repeat": w.cycle,
            "Open files": partial(w.files, True),
            "Queue": partial(panel.desk.toggle, "playlist"),
            "Library": partial(panel.desk.toggle, "library"),
            "Config": partial(panel.desk.toggle, "eq"),
            "WAL:Visualizations": panel.toggle_drawer,
        }
        active = {
            "Play": w.engine.state == "Playing",
            "Pause": w.engine.state == "Paused",
            "Stop": w.engine.state == "Stopped",
            "Mute": s["mute"],
            "Shuffle": s["shuffle"],
            "Repeat": s["repeat"] != "None",
            "Queue": "playlist" in s["skin_panels"],
            "Library": "library" in s["skin_panels"],
            "Config": "eq" in s["skin_panels"],
            "WAL:Visualizations": panel.expanded,
        }
        p.save()
        p.setClipRect(QRect(0, TOP, panel.logical_width, HEIGHT), Qt.ClipOperation.IntersectClip)
        for item, rect in self.place(panel.logical_width):
            if not item.images:
                continue
            name, pictures = item.name, item.images
            key = "image"
            if name:
                down = panel.control(name, *rect.getRect(), actions[name])
                if down and "downimage" in pictures:
                    key = "downimage"
                elif panel.hover == name and "hoverimage" in pictures:
                    key = "hoverimage"
                elif active.get(name) and "activeimage" in pictures:
                    key = "activeimage"
            p.setOpacity(item.alpha / 255)
            p.drawImage(rect, pictures[key])
        p.restore()


def load(path):
    """Read only archive members in memory. Never resolve a skin URI or run skin code."""
    try:
        files = contents(path)
        root = document(files["skin.xml"])
        return Face(root, bitmaps(root, files))
    except Unsupported:
        raise
    except (
        OSError,
        KeyError,
        ValueError,
        RuntimeError,
        EOFError,
        zipfile.BadZipFile,
        zlib.error,
        ElementTree.ParseError,
    ) as error:
        raise ValueError("Invalid skin") from error
