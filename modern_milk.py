"""A bounded, CPU-rendered subset of the MilkDrop 1 preset format.

The preset authoring manual is linked in docs/winamp/visuals.md. Equations
are a small arithmetic language. Never evaluate preset text as Python.
"""

import ast
import math
import operator
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF, QTransform

W, H = 480, 240
MAX_FILE = 256 * 1024

# Keys used on disk and their runtime names in the expression language.
FIELDS = {
    "fdecay": "decay",
    "nwavemode": "wave_mode",
    "fwavealpha": "wave_a",
    "fwavescale": "wave_scale",
    "fwavesmoothing": "wave_smoothing",
    "fwaveparam": "wave_mystery",
    "badditivewaves": "wave_additive",
    "bwavedots": "wave_dots",
    "bwavethick": "wave_thick",
    "bmaximizewavecolor": "wave_brighten",
    "fvideoechozoom": "echo_zoom",
    "fvideoechoalpha": "echo_alpha",
    "nvideoechoorientation": "echo_orient",
    "fwarpanimspeed": "warp_speed",
    "fwarpscale": "warp_scale",
    "fzoomexponent": "zoomexp",
    "binvert": "invert",
    "bdarken": "darken",
    "bbrighten": "brighten",
    "bmodwavealphabyvolume": "modwavealphabyvolume",
    "fmodwavealphastart": "modwavealphastart",
    "fmodwavealphaend": "modwavealphaend",
}
BASE = {
    "zoom": 1.0,
    "zoomexp": 1.0,
    "rot": 0.0,
    "warp": 0.0,
    "warp_speed": 1.0,
    "warp_scale": 1.0,
    "cx": 0.5,
    "cy": 0.5,
    "dx": 0.0,
    "dy": 0.0,
    "sx": 1.0,
    "sy": 1.0,
    "decay": 0.96,
    "wave_mode": 0.0,
    "wave_x": 0.5,
    "wave_y": 0.5,
    "wave_r": 1.0,
    "wave_g": 1.0,
    "wave_b": 1.0,
    "wave_a": 1.0,
    "wave_mystery": 0.0,
    "wave_scale": 1.0,
    "wave_smoothing": 0.0,
    "wave_additive": 0.0,
    "wave_dots": 0.0,
    "wave_thick": 0.0,
    "wave_brighten": 0.0,
    "echo_zoom": 1.0,
    "echo_alpha": 0.0,
    "echo_orient": 0.0,
    "invert": 0.0,
    "brighten": 0.0,
    "darken": 0.0,
    "modwavealphabyvolume": 0.0,
    "modwavealphastart": 0.0,
    "modwavealphaend": 1.0,
}
for edge in ("ob", "ib"):
    for prop in ("size", "r", "g", "b", "a"):
        BASE[edge + "_" + prop] = 0.0

BINARY = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: math.fmod,
    ast.Pow: math.pow,
    ast.BitAnd: lambda x, y: int(x) & int(y),
    ast.BitOr: lambda x, y: int(x) | int(y),
}
UNARY = {ast.USub: operator.neg, ast.UAdd: operator.pos}
FUNCS = {
    1: {
        "sin": math.sin,
        "cos": math.cos,
        "tan": math.tan,
        "asin": math.asin,
        "acos": math.acos,
        "atan": math.atan,
        "abs": abs,
        "sqrt": math.sqrt,
        "sqr": lambda x: x * x,
        "log": math.log,
        "log10": math.log10,
        "exp": math.exp,
        "int": math.trunc,
        "sign": lambda x: (x > 0) - (x < 0),
        "bnot": lambda x: not x,
    },
    2: {
        "pow": math.pow,
        "min": min,
        "max": max,
        "atan2": math.atan2,
        "above": operator.gt,
        "below": operator.lt,
        "equal": lambda x, y: abs(x - y) < 1e-5,
        "band": lambda x, y: bool(x and y),
        "bor": lambda x, y: bool(x or y),
        "sigmoid": lambda x, y: 1 / (1 + math.exp(-x * y)),
    },
    3: {"choose": lambda x, y, z: y if x else z},
}


def clamp(n, low=0.0, high=1.0):
    return min(high, max(low, n))


def finite(value):
    return clamp(float(value), -1e6, 1e6) if math.isfinite(value) else 0.0


def _arithmetic(fn, *args):
    try:
        return finite(fn(*(arg() for arg in args)))
    except (ValueError, ArithmeticError):
        return 0.0


def _expression(node, env, depth=0):
    """Build only numeric operations. Resolve variables in the renderer's private table."""
    if depth > 28:
        raise ValueError("MilkDrop expression nesting exceeds 28")
    if isinstance(node, ast.Name):
        return lambda: env.get(node.id, 0.0)
    if isinstance(node, ast.Constant) and type(node.value) in (float, int):
        value = finite(node.value)
        return lambda: value
    if isinstance(node, ast.BinOp) and type(node.op) in BINARY:
        fn, children = BINARY[type(node.op)], (node.left, node.right)
    elif isinstance(node, ast.UnaryOp) and type(node.op) in UNARY:
        fn, children = UNARY[type(node.op)], (node.operand,)
    elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
        fn = FUNCS.get(len(node.args), {}).get(node.func.id)
        if not fn:
            raise ValueError("Unsupported MilkDrop function: " + node.func.id[:60])
        children = node.args
    else:
        raise ValueError("Unsupported MilkDrop expression")
    args = [_expression(child, env, depth + 1) for child in children]
    return lambda: _arithmetic(fn, *args)


def equations(lines, env, limit=768):
    operations = []
    for _, text in sorted(lines):
        for command in text.split(";"):
            command = command.strip()
            if not command:
                continue
            key, sep, expression = command.partition("=")
            key = key.strip()
            if not sep or not re.fullmatch(r"[a-z_]\w{0,62}", key) or len(command) > 512:
                raise ValueError("Invalid MilkDrop assignment")
            expression = re.sub(r"\bif\s*\(", "choose(", expression.strip()).replace("^", "**")
            if not re.fullmatch(r"[a-z0-9_+\-*/&|%.,() \t]+", expression):
                raise ValueError("Unsupported MilkDrop equation")
            try:
                tree = ast.parse(expression, mode="eval")
                limit -= sum(1 for _ in ast.walk(tree))
                if limit < 0:
                    raise ValueError("MilkDrop equation budget exceeded")
                operations.append((key, _expression(tree.body, env)))
            except (SyntaxError, RecursionError, OverflowError) as exc:
                raise ValueError("Invalid MilkDrop equation") from exc
    return operations


@dataclass
class Preset:
    values: dict
    code: dict


def parse(data):
    if len(data) > MAX_FILE or b"\0" in data:
        raise ValueError("Invalid or oversized MilkDrop file")
    text = data.decode("utf-8-sig", errors="replace")
    found = False
    values = {}
    code = {"per_frame_init": [], "per_frame": [], "per_pixel": []}
    for line in text.splitlines():
        line = line.partition("//")[0].strip().lower()
        if not line or line.startswith((";", "#")):
            continue
        if line.startswith("["):
            if line != "[preset00]" or found:
                raise ValueError("Expected one [preset00] section")
            found = True
            continue
        key, eq, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if not eq:
            raise ValueError("Invalid MilkDrop parameter")
        if key.startswith(("warp_", "comp_")) or (key.startswith("psversion") and float(value) > 0):
            raise ValueError("MilkDrop pixel shaders are unsupported")
        if re.fullmatch(r"(?:wavecode|shapecode)_\d+_enabled", key) and float(value):
            raise ValueError("Custom MilkDrop waves and shapes are unsupported")
        match = re.fullmatch(r"(per_frame_init|per_frame|per_pixel)_([0-9]{1,5})", key)
        if match:
            name = match[1]
            code[name].append((int(match[2]), value))
            continue
        if key.startswith("per_"):
            raise ValueError("Unsupported MilkDrop equation block")
        name = FIELDS.get(key, key)
        if name in BASE:
            num = float(value)
            if not math.isfinite(num):
                raise ValueError("Non-finite MilkDrop value")
            values[name] = finite(num)
    if not found or not (values or code["per_frame"]):
        raise ValueError("No supported [preset00] visualization")
    preset = Preset(values, code)
    Renderer(preset)  # Check the whole program before replacing the current effect.
    return preset


def load(path):
    if not Path(path).is_file():
        raise ValueError("Expected a regular .milk file")
    with open(path, "rb", opener=lambda name, flags: os.open(name, flags | os.O_NONBLOCK)) as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise ValueError("Expected a regular .milk file")
        return parse(f.read(MAX_FILE + 1))


def _quad(x, y, w, h):
    return QPolygonF([QPointF(x, y), QPointF(x + w, y), QPointF(x + w, y + h), QPointF(x, y + h)])


def _texture_point(v):
    x, y = v["x"], v["y"]
    dx, dy = (x - v["cx"]) * W, (y - v["cy"]) * H
    spin = v["rot"]
    c, s = math.cos(spin), math.sin(spin)
    # Per-pixel equations can overwrite the normalized mesh radius.
    # Keep both powers finite, including for a negative or oversized radius.
    exponent = clamp(v["zoomexp"], 0.1, 4) ** (2 * clamp(v["rad"]) - 1)
    zoom = clamp(v["zoom"], 0.5, 2) ** exponent
    a = clamp(v["warp"], -12, 12) * 1.6
    t = v["time"] * v["warp_speed"]
    wave = clamp(v["warp_scale"], 0.1, 9)
    u = clamp(v["cx"], -2, 3) * W + (dx * c - dy * s) / (zoom * clamp(v["sx"], 0.25, 4))
    z = clamp(v["cy"], -2, 3) * H + (dx * s + dy * c) / (zoom * clamp(v["sy"], 0.25, 4))
    return QPointF(
        clamp(u - v["dx"] * W + a * math.sin(7 * y / wave + t), -W, 2 * W),
        clamp(z - v["dy"] * H + a * math.cos(9 * x / wave - t), -H, 2 * H),
    )


class Renderer:
    def __init__(self, preset):
        self.base = BASE | preset.values
        self.env = {}
        self.vertex = {}
        self.init = equations(preset.code["per_frame_init"], self.env)
        self.frame = equations(preset.code["per_frame"], self.env)
        self.mesh = equations(preset.code["per_pixel"], self.vertex, 112)
        self.previous = QImage()
        self.frame_no = 0
        self.time = 0.0
        self.avg = [0.1, 0.1, 0.1]

    def _values(self, bands, dt):
        v = self.env
        v.update(self.base)
        self.time += dt
        v.update(
            time=self.time,
            frame=self.frame_no,
            fps=1 / max(0.001, dt),
            progress=0.0,
            meshx=12.0,
            meshy=6.0,
            pixelsx=W,
            pixelsy=H,
            aspectx=1.0,
            aspecty=H / W,
        )
        for i, (name, lo, hi) in enumerate((("bass", 0, 10), ("mid", 10, 30), ("treb", 30, 48))):
            level = sum(bands[lo:hi]) / (hi - lo)
            self.avg[i] += clamp(dt * 2) * (level - self.avg[i])
            v[name] = level / max(0.08, self.avg[i])
            att = name + "_att"
            v[att] = v.get(att, 0) + clamp(dt * 6) * (v[name] - v.get(att, 0))
        if not self.frame_no:
            for name, fn in self.init:
                v[name] = fn()
        for name, fn in self.frame:
            v[name] = fn()
        self.frame_no += 1
        return v

    def _feedback(self, p, v):
        if self.previous.isNull():
            return
        p.save()
        p.setOpacity(clamp(v["decay"]))
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        # Inverse-map a small shared vertex mesh onto the previous frame.
        cols, rows = (12, 6) if self.mesh or v["warp"] or v["zoomexp"] != 1 else (1, 1)
        w, h = W // cols, H // rows
        last = []
        for j in range(rows + 1):
            row = []
            y = j / rows
            for i in range(cols + 1):
                x = i / cols
                self.vertex.clear()
                self.vertex.update(v)
                self.vertex.update(
                    x=x,
                    y=y,
                    rad=math.hypot(x - 0.5, y - 0.5) * math.sqrt(2),
                    ang=math.atan2(y - 0.5, x - 0.5) % math.tau,
                )
                for key, fn in self.mesh:
                    self.vertex[key] = fn()
                row.append(_texture_point(self.vertex))
                if i and j:
                    src = QPolygonF([last[i - 1], last[i], row[i], row[i - 1]])
                    dest = _quad((i - 1) * w, (j - 1) * h, w, h)
                    transform = QTransform()
                    if QTransform.quadToQuad(src, dest, transform):
                        p.save()
                        p.setClipRect((i - 1) * w, (j - 1) * h, w, h)
                        p.setTransform(transform)
                        p.drawImage(0, 0, self.previous)
                        p.restore()
            last = row
        p.restore()
        if v["echo_alpha"] > 0:
            p.save()
            p.setOpacity(clamp(v["echo_alpha"]))
            p.translate(W / 2, H / 2)
            z = clamp(v["echo_zoom"], 0.2, 4)
            flip = int(v["echo_orient"])
            p.scale(-z if flip & 1 else z, -z if flip & 2 else z)
            p.drawImage(-W // 2, -H // 2, self.previous)
            p.restore()

    def _wave(self, p, v, wave):
        mode = int(v["wave_mode"]) % 8
        scale = clamp(v["wave_scale"], 0, 20)
        thick = bool(v["wave_thick"])
        rgb = [clamp(v["wave_" + c]) for c in "rgb"]
        if v["wave_brighten"] and max(rgb):
            factor = max(rgb)
            rgb = [c / factor for c in rgb]
        alpha = v["wave_a"]
        if v["modwavealphabyvolume"]:
            lo, hi = v["modwavealphastart"], v["modwavealphaend"]
            alpha *= clamp((v["bass"] - lo) / max(0.001, hi - lo))
        x = W * clamp(v["wave_x"], -0.5, 1.5)
        y = H * (1 - clamp(v["wave_y"], -0.5, 1.5))
        mystery = clamp(v["wave_mystery"], -2, 2)
        smoothing = clamp(v["wave_smoothing"], 0, 0.98)
        lines = [QPolygonF(), QPolygonF()]
        left, right = wave
        n = min(len(left), len(right))
        a = b = 0.0
        count = 256
        for i in range(count):
            u = i / (count - 1)
            if n:
                k = int((n - 1) * u)
                a = a * smoothing + (1 - smoothing) * left[k] / 32768
                b = b * smoothing + (1 - smoothing) * right[k] / 32768
            if mode in (6, 7):
                angle = mystery * math.pi / 2
                t = (u - 0.5) * W * 1.25
                values = (
                    (a * scale * H * 0.34 - H * 0.09, b * scale * H * 0.34 + H * 0.09)
                    if mode == 7
                    else ((a + b) * scale * H * 0.2,)
                )
                for line, d in zip(lines, values):
                    line.append(
                        QPointF(
                            x + t * math.cos(angle) - d * math.sin(angle),
                            y + t * math.sin(angle) + d * math.cos(angle),
                        )
                    )
            elif mode in (2, 3):
                lines[0].append(QPointF(x + a * scale * H * 0.4, y + b * scale * H * 0.4))
            elif mode == 4:
                lines[0].append(QPointF(W * u, y + H * (a + b) * scale * 0.2))
            else:
                angle = u * math.tau + v["time"] * 0.32
                radius = 0.23 + 0.11 * mystery + scale * (a + b) * 0.09
                if mode == 1:
                    angle += b * scale
                    radius += 0.23 * (u - 0.5)
                if mode == 5:
                    angle += a * scale * 0.9
                    radius += 0.09 * math.sin(3 * angle + v["time"])
                lines[0].append(
                    QPointF(x + H * radius * math.cos(angle), y + H * radius * math.sin(angle))
                )
        if mode == 0:
            lines[0].append(lines[0][0])
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if v["wave_additive"]:
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        for line in lines:
            if line.isEmpty():
                continue
            for width, opacity in ((6, 0.09), (2.3 if thick else 1.15, 1)):
                pen = QPen(QColor.fromRgbF(*rgb, clamp(alpha * opacity)), width)
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                p.setPen(pen)
                if v["wave_dots"]:
                    p.drawPoints(line)
                else:
                    p.drawPolyline(line)
        p.restore()

    def render(self, wave, bands, dt):
        v = self._values(bands, clamp(dt, 0.0, 0.1))
        frame = QImage(W, H, QImage.Format.Format_RGB32)
        frame.fill(Qt.GlobalColor.black)
        with QPainter(frame) as p:
            self._feedback(p, v)
            self._wave(p, v, wave)
            inset = 0.0
            for edge in ("ob_", "ib_"):
                size = H * clamp(v[edge + "size"], 0, 0.22)
                if size and v[edge + "a"] > 0:
                    p.setPen(QPen(QColor.fromRgbF(*(clamp(v[edge + c]) for c in "rgba")), size))
                    margin = inset + size * 0.5
                    p.drawRect(QRectF(margin, margin, W - 2 * margin, H - 2 * margin))
                inset += size
            for key, composition in (
                ("brighten", QPainter.CompositionMode.CompositionMode_Screen),
                ("darken", QPainter.CompositionMode.CompositionMode_Multiply),
            ):
                if v[key]:
                    p.setCompositionMode(composition)
                    p.drawImage(0, 0, frame.copy())
        if v["invert"]:
            frame.invertPixels()
        self.previous = frame
        return frame


# Original presets. The exact same files can be exported from the drawer.
EXAMPLES = {
    "Northern Lights": b"""[preset00]
fDecay=0.965
zoom=1.037
rot=0.011
warp=0.55
nWaveMode=7
fWaveScale=2.1
bAdditiveWaves=1
fWaveSmoothing=0.48
per_frame_1=wave_r=.29+.26*sin(time*1.7);wave_g=.69+.27*sin(time*.8);wave_b=.85+.14*cos(time);
per_frame_2=wave_mystery=.33*sin(time*.53); wave_y=.5+.09*sin(time*1.7);
per_pixel_1=rot=rot+.014*sin(ang*3+time)*rad;
""",
    "Solar Flare": b"""[preset00]
fDecay=0.943
nWaveMode=0
fWaveScale=2.6
fWaveParam=-0.3
wave_r=1
wave_g=0.55
wave_b=0.05
zoom=1.046
rot=-0.024
bAdditiveWaves=1
fVideoEchoZoom=1.12
fVideoEchoAlpha=0.21
nVideoEchoOrientation=1
per_frame_1=wave_g=.56+.35*sin(time*2.7);wave_b=.18+.15*cos(time);
per_frame_2=wave_mystery=-.35+.1*bass_att;wave_x=.5+.14*sin(time*.8);
per_pixel_1=zoom=zoom+.02*sin(5*ang+time*2)*rad;
""",
    "Orchid": b"""[preset00]
fDecay=0.96
nWaveMode=5
fWaveScale=1.85
warp=0.45
bWaveThick=1
bAdditiveWaves=1
fVideoEchoZoom=0.91
fVideoEchoAlpha=0.23
nVideoEchoOrientation=3
per_frame_1=wave_r=.61+.34*sin(time);wave_g=.17+.13*mid;wave_b=.8+.2*cos(time);
per_frame_2=rot=.039*sin(time*.66);zoom=1.015+.025*treb_att;
""",
}
PRESETS = {name: parse(data) for name, data in EXAMPLES.items()}
