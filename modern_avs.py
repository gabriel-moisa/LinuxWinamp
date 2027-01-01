"""A native, data-only subset of the Winamp AVS 0.1/0.2 preset format.

Wire format reference: https://github.com/visbot/vis_avs/tree/main/avs/vis_avs
(r_list.cpp, rlib.cpp and the individual effects' save_config methods).
Only the records below have renderers. No plug-in discovery, scripts or assets.
"""

import math
import os
import stat
import struct
import sys
from collections import deque
from dataclasses import dataclass
from functools import lru_cache
from math import cos, sin, tau
from random import Random

from PyQt6.QtCore import QPointF, QRect, Qt
from PyQt6.QtGui import QBrush, QColor, QImage, QPainter, QPen, QPolygonF

from modern_render import draw_trace, feedback_size

WIDTH, HEIGHT = 384, 192
_MAX_BYTES = 1024 * 1024
_MAX_RECORDS = 32
_HEADER = b"Nullsoft AVS Preset 0.2\x1a"
_NAMES = (
    "Simple",
    "Dot Plane",
    "Oscilloscope Star",
    "Fadeout",
    "Blitter Feedback",
    "On Beat Clear",
    "Blur",
    "Bass Spin",
    "Moving Particle",
    "Rotating Blitter",
    "SVP",
    "Color Fade",
    "Contrast",
    "Rotating Stars",
    "Oscilloscope Rings",
    "Movement",
    "Scatter",
    "Dot Grid",
    "Buffer Save",
    "Dot Fountain",
    "Water",
    "Comment",
    "Brightness",
    "Interleave",
    "Grain",
    "Clear Screen",
    "Mirror",
    "Starfield",
    "Text",
    "Bump",
    "Mosaic",
    "Water Bump",
    "AVI",
    "BPM",
    "Picture",
    "Dynamic Distance Modifier",
    "SuperScope",
    "Invert",
    "Unique Tone",
    "Timescope",
    "Set Render Mode",
    "Interferences",
    "Shift",
    "Dynamic Movement",
    "Fast Brightness",
    "Dynamic Color Modifier",
)
# These names were assigned built-in effect numbers by Nullsoft. Treat them
# as numeric records only. No path in a preset is ever opened.
_ALIASES = {
    "Winamp ClearScreen APE v1": 25,
    "Nullsoft MIRROR v1": 26,
    "Winamp Starfield v1": 27,
    "Winamp Mosaic v1": 30,
}

# Earlier versions may omit trailing fields. A None entry must be present.
# Plane and Fountain store five fixed colors, a camera angle and a
# starting rotation in 1/32 degrees after their rotation speed.
_DOTS = (16, 0x1C6B18, 0xFF0A23, 0x2A1D74, 0x9036D9, 0x6B88FF, -20, 0)
_FIELDS = {
    0: (),
    1: _DOTS,
    2: (8, 3),
    3: (None, 0),
    4: (None, 30, 0, 0, 0),
    5: (None, 0, 1),
    6: (None, 0),
    7: (None, None, None, 1),
    9: (None, None, 0, 0, 0, 31, 0, 0),
    13: (),
    14: (8, 0),
    16: (None,),
    17: (8, 128, 128, 3),
    19: _DOTS,
    23: (None, 1, 1, 0, 0, 0, 0, 1, 1, 4),
    24: (None, 0, 0, 100, 0),
    25: (None, None, 0, 0, 0),
    26: (None, None, 0, 0, 4),
    27: (None, None, 0, 0, 6.0, 350, 0, 4.0, 15),
    30: (None, None, 50, 0, 0, 0, 15),
    37: (None,),
    39: (None, None, 2, 0, 2, 576),
    40: (None,),
    44: (None,),
}

# Reject values that could index a missing channel, select an unknown mode,
# or change the amount of work done per frame outside its supported bounds.
_LIMITS = {
    2: {1: (0, 32), 2: (-16, 16)},
    3: {0: (0, 255)},
    4: {0: (0, 256), 1: (0, 256)},
    6: {0: (0, 3)},
    7: {0: (0, 3), 3: (0, 1)},
    9: {0: (0, 256), 1: (0, 64), 4: (0, 8), 5: (0, 256)},
    14: {1: (0, 64), 2: (0, 1)},
    17: {3: (0, 3)},
    23: {1: (0, 128), 2: (0, 128), 7: (0, 128), 8: (0, 128), 9: (0, 64)},
    24: {3: (0, 100)},
    26: {1: (0, 15), 4: (0, 16)},
    27: {5: (0, 4095)},
    39: {4: (0, 2), 5: (0, 576)},
    16: {0: (0, 1)},
    44: {0: (0, 2)},
}


@dataclass(frozen=True)
class Effect:
    kind: int
    values: tuple
    colors: tuple = ()


@dataclass(frozen=True)
class Preset:
    clear: bool
    effects: tuple[Effect, ...]


def _effect(kind, payload):
    """Decode bounded little-endian records, including variable-length palettes."""
    invalid = "Invalid AVS " + _NAMES[kind] + " settings"
    if len(payload) % 4 or len(payload) > 4 * 24:
        raise ValueError(invalid)
    fields = list(struct.unpack(f"<{len(payload) // 4}i", payload))
    colors = ()
    if kind in (0, 2, 13, 14, 17):
        index = 0 if kind in (13, 17) else 1
        if len(fields) <= index:
            raise ValueError(invalid)
        count = fields.pop(index)
        if not 0 <= count <= 16 or len(fields) < index + count:
            raise ValueError(invalid)
        colors = tuple(value & 0xFFFFFF for value in fields[index : index + count])
        del fields[index : index + count]
        if index:
            flags = fields.pop(0)
            if flags & ~127 or (flags >> 2 & 3) == 3 or (flags >> 4 & 3) == 3:
                raise ValueError(invalid)
    defaults = _FIELDS[kind]
    if len(fields) > len(defaults) or None in defaults[len(fields) :]:
        raise ValueError(invalid)
    fields += defaults[len(fields) :]
    if kind in (0, 2, 14):
        fields.insert(0, flags)
    if any(not low <= fields[i] <= high for i, (low, high) in _LIMITS.get(kind, {}).items()):
        raise ValueError(invalid)
    if kind == 27:
        for i in (4, 7):
            if len(payload) >= (i + 1) * 4:
                (speed,) = struct.unpack_from("<f", payload, i * 4)
                if not math.isfinite(speed) or abs(speed) > 100:
                    raise ValueError(invalid)
                fields[i] = speed
    if kind == 40 and fields[0] & 0x80000000:
        blend = fields[0] & 255
        if blend not in (0, 1, 2, 3, 6, 7, 9):
            raise ValueError(f"Unsupported AVS line blend {blend}")
    return Effect(kind, tuple(fields), colors)


def _parse(data):
    pos = len(_HEADER)
    if data[:pos] not in (_HEADER, b"Nullsoft AVS Preset 0.1\x1a") or len(data) <= pos:
        raise ValueError("Expected a binary Nullsoft AVS 0.1 or 0.2 preset")
    clear = data[pos]
    pos += 1
    if clear not in (0, 1):
        raise ValueError("Unsupported AVS root effect list settings")
    effects, unsupported = [], []
    records = 0
    while pos < len(data):
        records += 1
        if records > _MAX_RECORDS:
            raise ValueError(f"AVS preset exceeds {_MAX_RECORDS} components")
        if len(data) - pos < 8:
            raise ValueError("Truncated AVS component header")
        (kind,) = struct.unpack_from("<i", data, pos)
        pos += 4
        if kind >= 16384:
            if len(data) - pos < 36:
                raise ValueError("Truncated AVS plug-in header")
            name = data[pos : pos + 32].split(b"\0", 1)[0].decode("ascii", "replace")
            name = "".join(c if c.isprintable() and c not in "<>&" else "?" for c in name)
            pos += 32
            kind = _ALIASES.get(name, kind)
        elif kind == -2:
            name = "nested Effect List"
        else:
            name = _NAMES[kind] if 0 <= kind < len(_NAMES) else f"effect #{kind}"
        (size,) = struct.unpack_from("<I", data, pos)
        pos += 4
        if size > len(data) - pos:
            raise ValueError(f"Truncated AVS component — {name}")
        if kind == 21:
            # Comment is inert and may contain arbitrary non-UTF8 text.
            pass
        elif kind not in _FIELDS:
            unsupported.append("APE " + name if kind >= 16384 else name)
        else:
            effects.append(_effect(kind, data[pos : pos + size]))
        pos += size
    if unsupported:
        raise ValueError("Unsupported AVS components — " + ", ".join(dict.fromkeys(unsupported)))
    if not effects:
        raise ValueError("AVS preset has no effects")
    return Preset(bool(clear), tuple(effects))


def load(path):
    """Read one bounded, local regular file, even if the path changes during open."""

    def check(info):
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("AVS presets must be regular files")
        if info.st_size > _MAX_BYTES:
            raise ValueError("AVS preset exceeds 1 MiB")

    check(os.stat(path))
    with open(
        path, "rb", opener=lambda name, flags: os.open(name, flags | os.O_NONBLOCK | os.O_NOCTTY)
    ) as file:
        check(os.fstat(file.fileno()))
        data = file.read(_MAX_BYTES + 1)
    if len(data) > _MAX_BYTES:
        raise ValueError("AVS preset exceeds 1 MiB")
    return _parse(data)


def _example(*records, clear=False):
    """Write our own numbered components in the legacy Winamp wire format."""
    raw = bytearray(_HEADER)
    raw.append(clear)
    for kind, *values in records:
        payload = b"".join(
            struct.pack("<f", v) if isinstance(v, float) else struct.pack("<I", v & 0xFFFFFFFF)
            for v in values
        )
        raw.extend(struct.pack("<II", kind, len(payload)))
        raw.extend(payload)
    return bytes(raw)


EXAMPLES = {
    "Cobalt Halo": _example(
        (3, 7, 0x01031B),
        (9, 29, 30, 0, 1, 4, 27, 1, 1),
        (6, 2, 1),
        (40, 0x80010001),
        (14, 40, 3, 0x20ECFF, 0x906AFF, 0x1265FF, 22, 1),
        (14, 40, 2, 0xF9FFFF, 0x40BFFF, 15, 0),
    ),
    "Solar Flares": _example(
        (3, 10, 0x100008),
        (9, 29, 34, 0, 0, 0, 25, 1, 1),
        (6, 1, 1),
        (40, 0x80010001),
        (2, 40, 3, 0xFF4511, 0xFFC52D, 0xEC166B, 15, 6),
        (2, 40, 2, 0xFFF9E8, 0xFFAF52, 10, -4),
    ),
    "Stereo Glass": _example(
        (3, 9, 0x06021A),
        (4, 29, 26, 0, 1, 1),
        (6, 2, 1),
        (40, 0x80010001),
        (0, 2, 3, 0x0F78FF, 0x00F3E2, 0xB0FEFF),
        (0, 22, 3, 0xFA288C, 0x974DFF, 0xFF8A78),
        (0, 106, 1, 0xFFF9E4),
    ),
    "Twin Suns": _example(
        (3, 8, 0x04031A),
        (4, 30, 25, 0, 1, 1),
        (6, 1, 1),
        (7, 3, 0xFF7034, 0x1CB6FF, 1),
        (40, 0x80010001),
        (14, 0, 2, 0xFF9A2D, 0xEC1640, 14, 1),
        (14, 20, 2, 0x46FBFC, 0x7B4FED, 14, 1),
    ),
    "Prism Peaks": _example(
        (25, 1, 0x030618, 0, 0, 0),
        (0, 8, 2, 0x273779, 0x3141B2),
        (40, 0x80010001),
        (0, 9, 3, 0x2FEFFF, 0xF832BF, 0xF4C8FF),
        (26, 1, 5, 0, 0, 4),
        (0, 42, 1, 0xFFFFFF),
    ),
    "Star Trails": _example(
        (3, 9, 0x000317),
        (9, 30, 31, 0, 0, 0, 25, 1, 1),
        (27, 1, 0x7CA3FF, 1, 0, 5.0, 440, 1, 12.0, 10),
        (40, 0x80010001),
        (13, 3, 0xFFC060, 0xFA6DF7, 0x84E7FD),
        (14, 40, 2, 0x31B6FF, 0xF3F4FF, 9, 0),
    ),
    "Tidal Grid": _example(
        (3, 26, 0x04091F),
        (6, 2, 1),
        (23, 1, 0, 1, 0x000315, 0, 1, 1, 0, 5, 6),
        (1, 13, 0x1944A2, 0x2FB9FF, 0x81FFFF, 0xFAC563, 0xFF6AC2, -26, 480),
    ),
    "Fireflies": _example(
        (3, 20, 0x0B0618),
        (6, 2, 1),
        (24, 1, 0, 1, 12, 0),
        (19, -12, 0x8416AD, 0xFD447A, 0xFF8545, 0xFFE88B, 0xFFF9E5, -12, 0),
    ),
}
PRESETS = {name: _parse(raw) for name, raw in EXAMPLES.items()}


def _channels(data, waveform):
    """Provide left, right and mid channels for either mono or stereo input."""

    def normalized(samples):
        if waveform:
            return tuple(v / 32768 for v in samples) or (0.0,)
        return tuple(max(0.0, min(1.0, v)) for v in samples) or (0.0,)

    if len(data) == 2 and hasattr(data[0], "__len__"):
        left, right = map(normalized, data)
        return left, right, tuple((a + b) * 0.5 for a, b in zip(left, right))
    return (normalized(data),) * 3


def _color(rgb):
    return QColor.fromRgb(rgb & 0xFFFFFF)


def _cycle(colors, frames):
    phase = frames / 64
    i = int(phase)
    a, b = colors[i % len(colors)], colors[(i + 1) % len(colors)]
    return QColor(
        *(
            round((a >> shift & 255) * (1 - phase % 1) + (b >> shift & 255) * (phase % 1))
            for shift in (16, 8, 0)
        )
    )


_CM = QPainter.CompositionMode
_BLEND = {
    1: _CM.CompositionMode_Plus,
    2: _CM.CompositionMode_Lighten,
    6: _CM.CompositionMode_Multiply,
    9: _CM.CompositionMode_Darken,
}
_SMOOTH = Qt.TransformationMode.SmoothTransformation


def _blend(p, mode):
    kind = mode & 255
    p.setCompositionMode(_BLEND.get(kind, _CM.CompositionMode_SourceOver))
    p.setOpacity(0.5 if kind == 3 else ((mode >> 8) & 255) / 255 if kind == 7 else 1)


@lru_cache(maxsize=256)
def _ramp(amount, goal):
    return bytes(max(goal, v - amount) if v >= goal else min(goal, v + amount) for v in range(256))


def _fade(frame, amount, rgb):
    # AVS fade is a fixed channel step toward a target, not multiplication.
    bits = frame.bits()
    bits.setsize(frame.sizeInBytes())
    pixels = bytearray(bits)
    for index in range(3):
        offset = index if sys.byteorder == "little" else 3 - index
        pixels[offset::4] = pixels[offset::4].translate(_ramp(amount, (rgb >> (index * 8)) & 255))
    bits[:] = pixels


def _mirror(frame, mask, state, transition):
    w, h = frame.width(), frame.height()
    cx, cy = w // 2, h // 2
    for bit, horizontal, source in (
        (4, True, QRect(0, 0, cx, h)),
        (8, True, QRect(w - cx, 0, cx, h)),
        (1, False, QRect(0, 0, w, cy)),
        (2, False, QRect(0, h - cy, w, cy)),
    ):
        target = float(bool(mask & bit))
        value = state.get(bit, target)
        value += min(transition, max(-transition, target - value))
        state[bit] = value
        if not value or source.isEmpty():
            continue
        # The two halves never overlap, even on odd-sized screens. Mirror
        # directly into the opposite half without two UHD-sized scratch copies.
        with QPainter(frame) as p:
            p.setOpacity(value)
            if horizontal:
                p.translate(w, 0)
                p.scale(-1, 1)
            else:
                p.translate(0, h)
                p.scale(1, -1)
            p.drawImage(source, frame, source)


def _line(p, flags, samples):
    w, cy = p.device().width(), p.device().height() / 2
    position = flags >> 4 & 3
    kind = flags & 3
    if kind & 2:
        base = (cy / 2, 1.5 * cy, cy)[position]
        scale = cy / 2
    else:
        base = (cy, cy, 1.5 * cy)[position]
        scale = cy if position == 1 else -cy
    points = QPolygonF(
        [
            QPointF(i * (w - 1) / max(1, len(samples) - 1), base + v * scale)
            for i, v in enumerate(samples)
        ]
    )
    if flags & 64:
        p.drawPoints(points)
    elif kind in (0, 3):
        points.append(QPointF(w, base))
        points.append(QPointF(0, base))
        p.setBrush(p.pen().color())
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(points)
    else:
        draw_trace(p, points)


def _radial(p, kind, fields, samples, frames):
    w, h = p.device().width(), p.device().height()
    cx, cy = w / 2, h / 2
    flags, size, option = fields
    x = (cx * 0.5, cx * 1.5, cx)[flags >> 4 & 3]
    radius = min(h, w) * max(0, min(size, 64)) / 32
    if kind == 14:
        points = QPolygonF()
        for i in range(80):
            value = samples[min(i, 80 - i) * (len(samples) - 1) // 40]
            value = value if option else (value + 1) * 0.5
            r = (0.1 + 0.9 * value) * radius
            angle = -i * tau / 80
            points.append(QPointF(x + cos(angle) * r, cy + sin(angle) * r))
        points.append(points[0])
        draw_trace(p, points)
    else:
        for spoke in range(5):
            angle = spoke * tau / 5 + frames * 0.01 * option
            c, s = cos(angle), sin(angle)
            points = QPolygonF()
            for i in range(64):
                along = i / 64 * radius
                across = samples[(64 * spoke + i) * len(samples) // 320] * (radius + along * 7) / 8
                points.append(QPointF(x + c * along - s * across, cy + s * along + c * across))
            draw_trace(p, points)


def _feedback(frame, effect, beat, state):
    fields = effect.values
    if effect.kind == 4:
        scale, alternate, blend, pulse, smooth = fields
        angle = 0
    else:
        scale, rotation, blend, reverse, speed, alternate, pulse, smooth = fields
        if beat and reverse:
            state["direction"] = -state.get("direction", 1)
        direction = state.get("direction", 1)
        rate = state.get("rate", 1)
        state["rate"] = rate = rate + (direction - rate) * min(1, (max(0, speed) + 1) / 16)
        angle = (32 - rotation) * rate
    value = alternate if beat and pulse else state.get("scale", scale)
    state["scale"] = value + min(3, max(-3, scale - value))
    zoom = 64 / max(32, 32 + value) if effect.kind == 4 else 31 / max(1, value)
    zoom = min(4, max(0.4, zoom))
    w, h = frame.width(), frame.height()
    cx, cy = w / 2, h / 2
    old = QImage(frame)
    with QPainter(frame) as p:
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, bool(smooth))
        p.setOpacity(0.5 if blend else 1)
        p.translate(cx, cy)
        p.rotate(angle)
        p.scale(zoom, zoom)
        p.translate(-cx, -cy)
        if effect.kind == 4:
            p.drawImage(0, 0, old)
        else:
            p.fillRect(-w * 2, -h * 3, w * 5, h * 7, QBrush(old))


def _weight(w, h):
    # Grow strokes more slowly than the canvas so fine lines stay distinct.
    return max(1, math.sqrt(min(w / WIDTH, h / HEIGHT)))


def _stars(p, fields, state, beat, dt):
    w, h = p.device().width(), p.device().height()
    cx, cy = w / 2, h / 2
    _, rgb, add, average, speed, count, pulse, burst, duration = fields
    if "stars" not in state:
        rng = Random(31)
        state["stars"] = [
            (rng.uniform(-1, 1), rng.uniform(-1, 1), rng.random())
            for _ in range(min(512, max(0, count * WIDTH * HEIGHT // (512 * 384))))
        ]
    if beat and pulse:
        state["burst"] = max(1, duration)
    left = state.get("burst", 0)
    if left:
        speed += (burst - speed) * left / max(duration, 1)
        state["burst"] -= 1
    state["travel"] = travel = (state.get("travel", 0) + dt * speed * 0.06) % 1
    groups = [QPolygonF() for _ in range(8)]
    for x, y, z in state["stars"]:
        depth = max(0.001, (z - travel) % 1)
        groups[min(7, int(depth * 8))].append(
            QPointF(cx * (1 + x * 0.48 / depth), cy * (1 + y * 0.48 / depth))
        )
    _blend(p, 1 if add else 3 if average else 0)
    for i, group in enumerate(groups):
        shade = _color(rgb)
        shade.setAlpha(255 - i * 25)
        p.setPen(QPen(shade, _weight(w, h) * (1 if i > 2 else 1.6), cap=Qt.PenCapStyle.RoundCap))
        p.drawPoints(group)


def _interleave(p, values, state, beat, dt):
    _, x, y, rgb, add, avg, pulse, bx, by, duration = values
    w, h = p.device().width(), p.device().height()
    if pulse:
        target = (x, y)
        if beat:
            state["size"] = (bx, by)
        decay = (0.875 + duration / 512) ** (dt * 25)
        state["size"] = tuple(
            new + (old - new) * decay
            for old, new in zip(state.get("size", target), target, strict=True)
        )
        x, y = map(int, state["size"])
    if not x and not y:
        return
    # Draw the crosshatch as a repeated tile, never in per-pixel Python loops.
    tile = QImage(max(1, x * 2), max(1, y * 2), QImage.Format.Format_ARGB32_Premultiplied)
    tile.fill(Qt.GlobalColor.transparent)
    with QPainter(tile) as brush:
        color = _color(rgb)
        if x:
            brush.fillRect(0, 0, x, tile.height(), color)
        if y:
            brush.fillRect(0, 0, tile.width(), y, color)
    _blend(p, 1 if add else 3 if avg else 0)
    p.setBrushOrigin(-(w % max(1, x) // 2), -(h % max(1, y) // 2))
    p.fillRect(p.device().rect(), QBrush(tile))


def _grain(image, values, state, rng):
    _, add, avg, density, static = values
    if not density:
        return
    # A reusable monochrome noise texture keeps cost independent of resolution.
    if "mask" not in state:
        edge = 256 * density // 100
        untouched = 0 if add else 255
        lookup = bytes(i * 255 // edge if i < edge else untouched for i in range(256))
        data = rng.randbytes(128 * 128).translate(lookup)
        state["mask"] = QBrush(QImage(data, 128, 128, QImage.Format.Format_Grayscale8).copy())
    target = image.copy() if add else image
    with QPainter(target) as p:
        p.setCompositionMode(_CM.CompositionMode_Multiply)
        if avg and not add:
            p.setOpacity(0.5)
        if not static:
            p.setBrushOrigin(rng.randrange(128), rng.randrange(128))
        p.fillRect(target.rect(), state["mask"])
    if add:
        with QPainter(image) as p:
            _blend(p, 1)
            p.drawImage(0, 0, target)


def _dots(p, kind, values, state, samples, beat, dt):
    """Project a rolling spectrum surface or ballistic rings of waveform dots."""
    width, height = p.device().width(), p.device().height()
    size = min(width, height * 1.65)
    if "history" not in state:
        state["history"] = deque(maxlen=32)
        state["colors"] = [_cycle(values[1:6], i * 8) for i in range(32)]
        state["rotation"] = math.radians(values[7] / 32)
    rows = state["history"]
    step = dt * 25
    state["rotation"] += math.radians(values[0] / 5) * step
    turn, tilt = state["rotation"], math.radians(values[6])
    a, b = cos(turn), sin(turn)
    c, d = cos(tilt), sin(tilt)
    plane = kind == 1
    columns = 32
    levels = tuple(abs(samples[i * len(samples) // columns]) for i in range(columns))
    rows.appendleft((levels, beat))
    groups = [QPolygonF() for _ in range(32)]
    for j, (row, burst) in enumerate(rows):
        age = j / 32
        for i, value in enumerate(row):
            u = i / columns
            if plane:
                x, z = (u - 0.5) * 1.6, (age - 0.5) * 1.4
                y = 0.31 * (value - 0.18)
            else:
                radius = 0.035 + (0.42 + value * 0.46) * age
                x, z = radius * cos(u * tau), radius * sin(u * tau)
                y = -0.29 + age * (1.55 + 1.05 * value + 0.3 * burst - 2.45 * age)
            depth = x * b + z * a
            scale = size * 0.56 / (1.3 + 0.42 * (depth * c + y * d))
            color = min(31, int((value + 0.15 * burst) * (1 - 0.65 * age) * 42))
            groups[color].append(
                QPointF(
                    width * 0.5 + (x * a - z * b) * scale,
                    height * 0.5 - (y * c - depth * d) * scale,
                )
            )
    weight = _weight(width, height)
    for i, group in enumerate(groups):
        if group:
            p.setPen(QPen(state["colors"][i], (1.3 + i / 22) * weight, cap=Qt.PenCapStyle.RoundCap))
            p.drawPoints(group)


class Renderer:
    """One independent feedback surface per preset. No timer or source of audio."""

    def __init__(self, preset):
        self.preset = preset
        self.image = QImage(WIDTH, HEIGHT, QImage.Format.Format_RGB32)
        self.image.fill(Qt.GlobalColor.black)
        self.source = self.image
        self.filters = 0
        for effect in preset.effects:
            if effect.kind not in (3, 4, 6, 9, 24):
                break
            self.filters += 1
        self.states = [{} for _ in preset.effects]
        self.frames = 0
        self.elapsed = 0
        self.beats = 0
        self.last_beat = -1
        self.energy = 0
        self.rng = Random(72)

    def resize(self, width, height):
        """Keep the original paused frame and the preset's accumulated state."""
        width, height = max(1, round(width)), max(1, round(height))
        if (width, height) != (self.image.width(), self.image.height()):
            self.image = self.source.scaled(width, height, transformMode=_SMOOTH)
        return QImage(self.image)

    def render(self, wave, bands, dt):
        dt = max(0, min(0.1, dt))
        if not dt and self.frames:
            return QImage(self.image)
        waves = _channels(wave, True)
        spectra = _channels(bands, False)
        bass = max(spectra[2][:8])
        beat = bass > max(0.16, 1.23 * self.energy) and self.elapsed - self.last_beat > 0.17
        self.energy += (bass - self.energy) * min(1, dt * 4)
        if beat:
            self.beats += 1
            self.last_beat = self.elapsed
        self.elapsed += dt
        # Blur, fade and zoom the trailing image on a smaller surface. Restore
        # the full canvas before drawing any new audio samples or geometry.
        w, h = self.image.width(), self.image.height()
        if self.filters:
            self.image = self.image.scaled(*feedback_size(w, h), transformMode=_SMOOTH)
        if self.preset.clear:
            self.image.fill(Qt.GlobalColor.black)
        self.line_mode = 0
        for i, effect in enumerate(self.preset.effects, 1):
            self._apply(effect, self.states[i - 1], waves, spectra, beat, dt)
            if i == self.filters:
                self.image = self.image.scaled(w, h, transformMode=_SMOOTH)
        self.source = self.image
        self.frames += dt * 25
        return QImage(self.image)

    def _apply(self, effect, state, waves, spectra, beat, dt):
        kind, values, colors = effect.kind, effect.values, effect.colors
        if kind in (0, 2, 13, 14, 17) and not colors:
            return
        if kind in (6, 7, 23, 24, 25, 26, 27, 30, 37, 39) and not values[0]:
            return
        image = self.image
        w, h = image.width(), image.height()
        cx, cy = w / 2, h / 2
        if kind == 40:
            if values[0] & 0x80000000:
                self.line_mode = values[0]
            return
        if kind == 3:
            _fade(image, values[0], values[1])
            return
        if kind in (4, 9):
            _feedback(image, effect, beat, state)
            return
        if kind == 24:
            _grain(image, values, state, self.rng)
            return
        if kind == 16:
            if values[0]:
                source = image.copy()
                with QPainter(image) as p:
                    for y in range(0, h, 4):
                        p.drawImage(self.rng.randint(-3, 3), y, source, 0, y, w, 4)
            return
        if kind == 37:
            image.invertPixels()
            return
        if kind == 26:
            _, mask, randomize, smooth, delay = values
            if randomize and beat:
                state["mask"] = self.rng.randrange(16) & mask
            transition = dt * 25 / (16 * max(delay, 1)) if smooth else 1
            _mirror(image, state.get("mask", 0) if randomize else mask, state, transition)
            return
        if kind in (6, 30):
            if kind == 6:
                ratio, opacity = {1: (0.5, 0.65), 2: (0.5, 0.33), 3: (0.33, 0.88)}[values[0]]
                source = image.scaled(
                    max(1, round(w * ratio)),
                    max(1, round(h * ratio)),
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    _SMOOTH,
                )
            else:
                _, quality, alt, add, avg, pulse, duration = values
                if pulse and beat:
                    state["end"] = self.frames + duration
                pixels = max(1, min(100, alt if self.frames < state.get("end", 0) else quality))
                if pixels == 100:
                    return
                source = image.scaled(pixels, pixels)
                opacity = 0.5 if avg else 1
            with QPainter(image) as p:
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, kind == 6)
                if kind == 30 and add:
                    p.setCompositionMode(_CM.CompositionMode_Plus)
                p.setOpacity(opacity)
                p.drawImage(image.rect(), source)
            return
        if kind == 44:
            if values[0] == 0:
                source = QImage(image)
                with QPainter(image) as p:
                    _blend(p, 1)
                    p.drawImage(0, 0, source)
            elif values[0] == 1:
                with QPainter(image) as p:
                    p.fillRect(image.rect(), QColor(0, 0, 0, 128))
            return
        with QPainter(image) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            _blend(p, self.line_mode)
            width = max(1, min(8, self.line_mode >> 16 & 255)) * _weight(w, h)
            if colors:
                color = _cycle(colors, self.frames)
                p.setPen(
                    QPen(color, width, cap=Qt.PenCapStyle.RoundCap, join=Qt.PenJoinStyle.RoundJoin)
                )
            if kind in (0, 2, 14):
                flags = values[0]
                spectrum = kind == 0 and not flags & 2 or kind == 14 and values[2]
                samples = (spectra if spectrum else waves)[flags >> 2 & 3]
                if kind == 0:
                    _line(p, flags, samples)
                else:
                    _radial(p, kind, values, samples, self.frames)
            elif kind in (1, 19):
                _dots(p, kind, values, state, (spectra if kind == 1 else waves)[2], beat, dt)
            elif kind == 23:
                _interleave(p, values, state, beat, dt)
            elif kind == 5:
                rgb, average, every = values
                if beat and every and self.beats % every == 0:
                    _blend(p, 3 if average else 0)
                    p.fillRect(image.rect(), _color(rgb))
            elif kind == 25:
                _, rgb, blend, avg, first = values
                if not first or not self.frames:
                    if blend != 2:
                        _blend(p, 1 if blend else 3 if avg else 0)
                    p.fillRect(image.rect(), _color(rgb))
            elif kind == 13:
                angle = self.frames * 0.1
                for sign, channel in zip((-1, 1), spectra[:2], strict=True):
                    x = cx + sign * cos(angle) * w / 4
                    y = cy + sign * sin(angle) * h / 4
                    level = 0.15 + max(channel[:10])
                    p.drawPolyline(
                        QPolygonF(
                            [
                                QPointF(
                                    x + cos(i * tau * 0.4 - angle) * level * w / 8,
                                    y + sin(i * tau * 0.4 - angle) * level * h / 8,
                                )
                                for i in range(6)
                            ]
                        )
                    )
            elif kind == 7:
                sides, left, right, fill = values
                for i, channel in enumerate(spectra[:2]):
                    if not sides & (1 << i):
                        continue
                    sign = 2 * i - 1
                    x = cx + sign * cx / 2
                    level = max(channel[:8])
                    angle = state.get(i, 0) + sign * (0.06 + 0.45 * level) * dt * 25
                    previous = state.get(i, angle - 0.1)
                    state[i] = angle
                    color = _color((left, right)[i])
                    p.setPen(
                        QPen(
                            color,
                            width,
                            cap=Qt.PenCapStyle.RoundCap,
                            join=Qt.PenJoinStyle.RoundJoin,
                        )
                    )
                    if fill:
                        p.setBrush(color)
                    length = min(cx, cy) * level
                    for radius in (-length, length):
                        p.drawPolygon(
                            QPolygonF(
                                [
                                    QPointF(x, cy),
                                    QPointF(
                                        x + radius * cos(previous), cy + radius * sin(previous)
                                    ),
                                    QPointF(x + radius * cos(angle), cy + radius * sin(angle)),
                                ]
                            )
                        )
            elif kind == 17:
                spacing, dx, dy, blend = values
                spacing = max(2, min(spacing, WIDTH))
                _blend(p, (0, 1, 3, self.line_mode)[blend])
                dot = QImage(spacing, spacing, QImage.Format.Format_ARGB32_Premultiplied)
                dot.fill(Qt.GlobalColor.transparent)
                dot.setPixelColor(0, 0, color)
                p.setBrushOrigin(
                    int(dx * self.frames / 256) % spacing, int(dy * self.frames / 256) % spacing
                )
                p.fillRect(image.rect(), QBrush(dot))
            elif kind == 27:
                _stars(p, values, state, beat, dt)
            elif kind == 39:
                _, rgb, blend, avg, channel, nbands = values
                if blend != 2:
                    _blend(p, 1 if blend else 3 if avg else 0)
                column = QImage(1, h, QImage.Format.Format_RGB32)
                source = spectra[channel]
                for i in range(h):
                    value = source[i * nbands * len(source) // (h * 576)]
                    column.setPixel(
                        0,
                        i,
                        0xFF000000
                        | sum(int((rgb >> shift & 255) * value) << shift for shift in (16, 8, 0)),
                    )
                x = state.get("x", 0) % w
                p.drawImage(x, 0, column)
                state["x"] = (x + 1) % w
