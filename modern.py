"""Modern Silver. Scalable artwork for the built-in dockable player."""

from functools import partial

from PyQt6.QtCore import QPoint, QPointF, QRect, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen

from skin import VIS_HEIGHT
from skin_render import digit, display_text, gradient, polygon, symbol

FIELDS = (
    ("clock", 11, 33, 56, 23),
    ("spectrum", 157, 33, 83, 23),
    ("title", 10, 58, 232, 15),
    ("seek", 5, 76, 195, 12),
)
INK = "#16263e"
LIGHT = "#e7f3ff"
METAL = ("#ffffff", "#e7e9ef", "#a3a8b7", "#d9dce6", "#f7f8fd")
PILL = ("#ffffff", "#fbfcff", "#d4d7df", "#b2b5c3", "#f4f4fa")


def label(p, rect, text, size=7, color=INK, bold=True):
    p.save()
    font = QFont("Liberation Sans")
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    font.setPixelSize(size)
    font.setBold(bold)
    p.setFont(font)
    p.setPen(QColor(color))
    box = QRectF(rect)
    p.translate(box.center())
    width = p.fontMetrics().horizontalAdvance(text)
    if width > box.width() and width:
        p.scale(box.width() / width, 1)
        box.setWidth(width)
    box.moveCenter(QPointF())
    p.drawText(box, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextDontClip, text)
    p.restore()


def panel_box(p, box, fill, edge, radius=0, thickness=0.7):
    p.setPen(QPen(QColor(edge), thickness) if edge else Qt.PenStyle.NoPen)
    p.setBrush(QColor(fill) if isinstance(fill, str) else fill)
    p.drawRoundedRect(QRectF(box), radius, radius)


def button(p, rect, text, pressed=False, active=False, *, size=7):
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    box = QRectF(rect).adjusted(0.55, 0.7, -0.55, -0.65)
    r = box.height() / 2
    panel_box(p, box.translated(0, 0.6), "#fff", "#fff", r)
    stops = ("#8596b2", "#c5d5ef", "#ffffff") if pressed else PILL
    if active and not pressed:
        stops = ("#f1f8ff", "#b3cef6", "#89a7d6", "#edf5ff")
    panel_box(p, box, gradient(box.y(), box.height(), *stops), "#303849", r)
    p.setPen(QPen(QColor("#5c78aa" if active else "#ffffff"), 0.65))
    p.drawLine(box.topLeft() + QPointF(r, 1.1), box.topRight() + QPointF(-r, 1.1))
    if text:
        label(
            p, box.adjusted(1.7, pressed, -1.7, 0), text, size, "#103776" if active else "#111621"
        )
    p.restore()


def frame(panel):
    p, w, h = panel.p, panel.logical_width, panel.logical_height
    panel.title_buttons()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    panel_box(p, QRectF(0.45, 0.45, w - 0.9, h - 0.9), gradient(0, h, *METAL), "#0d162a", 4.8, 0.9)
    panel_box(p, QRectF(1.5, 1.5, w - 3, h - 3), gradient(10, h - 10, *METAL), "#f5f8ff", 3.9, 0.65)
    p.fillRect(
        QRectF(0.65, 0.5, w - 1.3, 12.5),
        gradient(0, 13, "#95a7c3", "#33496d", "#122643", "#112342", "#425579", "#182439"),
    )
    p.fillRect(QRectF(1, 1, w - 2, 0.7), QColor("#b2bfd4"))
    p.fillRect(QRectF(1, 12.3, w - 2, 0.7), QColor("#050c19"))
    titles = {
        "main": "LINUXWINAMP",
        "eq": "EQUALIZER",
        "playlist": "PLAYLIST EDITOR",
        "thinger": "THINGER",
        "library": "MEDIA LIBRARY",
    }
    text = titles[panel.key]
    if panel.shaded and panel.key in ("main", "playlist"):
        text = panel.desk.title
        label(
            p,
            QRect(22, 0, w - 67, 14),
            p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, w - 64),
            8,
            LIGHT,
        )
    else:
        half = len(text) * 2.95 + 6
        for x, end in [(22, w / 2 - half), (w / 2 + half, w - (42 if panel.key == "main" else 31))]:
            if end > x:
                panel_box(
                    p,
                    QRectF(x, 5, end - x, 3.3),
                    gradient(5, 3.3, "#68788d", "#f0f3ff", "#55627a"),
                    "#0a1326",
                    1.3,
                    0.7,
                )
        box = QRectF(w / 2 - half, 0, 2 * half, 13)
        label(p, box.translated(0, 1), text, 9, "#101a2d")
        label(p, box, text, 9, "#e1e9fa")
    for name, (area, *_) in panel.controls.items():
        b = QRectF(area).adjusted(1.5, 0.6, -1.5, -1.5)
        panel_box(p, b, gradient(2, 9, *PILL), "#0d1426", 1.1)
        mark = {"Hide": "×", "Restore": "+", "Menu": "∿", "Minimize": "–", "Compact mode": "="}[
            name
        ]
        label(p, b.translated(0, 0.55 if panel.down == name else -0.2), mark, 9)
    if panel.w.colors:
        tint = QColor(panel.w.colors[0])
        tint.setAlpha(70)
        p.fillRect(1, 1, w - 2, h - 2, tint)


def draw(panel):
    frame(panel)
    if panel.shaded:
        return
    if panel.key in ("main", "playlist", "library"):
        from modern_menus import draw_bar

        draw_bar(panel)
    if panel.key == "main":
        if panel.expanded:
            draw_drawer(panel)
            # Static controls and their hit areas travel together. The
            # title and menu remain at the top when the display opens.
            fixed = set(panel.controls)
            panel.p.save()
            panel.p.translate(0, VIS_HEIGHT)
            main_face(panel)
            panel.p.restore()
            for name in panel.controls.keys() - fixed:
                panel.controls[name][0].translate(0, VIS_HEIGHT)
        else:
            main_face(panel)
    elif panel.key == "eq":
        import modern_eq

        modern_eq.draw(panel)
    elif panel.key == "playlist":
        import modern_playlist

        modern_playlist.draw(panel)
    elif panel.key == "library":
        panel_box(
            panel.p,
            QRectF(4, 26, panel.logical_width - 8, panel.logical_height - 31),
            panel.desk.colors["normalbg"],
            "#0c172e",
            1,
        )
    else:
        panel_box(panel.p, QRectF(5, 15, 265, 36), "#233f72", "#101623", 3)
        panel.shortcuts()


def led(p, x, y, on):
    p.setPen(QPen(QColor("#68758e"), 0.6))
    p.setBrush(QColor("#347dff" if on else "#adb2bf"))
    p.drawEllipse(QPointF(x, y), 2.1, 2.1)
    p.setPen(QPen(QColor("#faffff" if on else "#e2e4ec"), 1.25))
    p.drawPoint(QPointF(x - 0.4, y - 0.6))


def slider(p, x, y, width, pos, grip, pressed):
    """The input range starts and ends at the centre of the grip."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    bar = QRectF(x, y - 1.6, width, 3.2)
    panel_box(p, bar.translated(0, 0.8), "#fff", "#fff", 1.6)
    panel_box(p, bar, gradient(y - 2, 4, "#121c32", "#56627c", "#dbe0ef"), "#818da3", 1.6)
    if pos is not None:
        travel = max(0, min(pos, 1)) * (width - grip)
        p.fillRect(QRectF(x + 1, y - 0.45, travel + grip / 2, 1.3), QColor("#688bcc"))
        knob = QRectF(x + travel, y - 3.1, grip, 6.2)
        panel_box(p, knob.translated(0, 1.1), "#888e9c", None, 3)
        panel_box(p, knob, gradient(y - 3, 6, *(METAL if pressed else PILL)), "#273045", 3)
    p.restore()


def config_button(panel):
    """Both arrows control the existing EQ panel, including when it floats."""
    main = panel.key == "main"
    area = QRect(218, 92, 29, 20) if main else QRect(239, 98, 23, 12)
    pressed = panel.control("Config", *area.getRect(), partial(panel.desk.toggle, "eq"))
    opened = "eq" in panel.s["skin_panels"]
    p = panel.p
    if main:
        label(p, QRect(218, 94, 29, 9), "CONFIG", 6)
    box = QRect(220, 103, 25, 8) if main else area.adjusted(0, 1, 0, -1)
    button(p, box, "", pressed, opened and main)
    p.save()
    p.translate(QRectF(box).center())
    if opened:
        p.scale(1, -1)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(INK))
    p.drawPolygon(polygon(((-3, -1.5), (3, -1.5), (0, 1.5))))
    p.restore()


def transport(panel):
    w, p = panel.w, panel.p
    for i, (name, fn) in enumerate(
        (
            ("Previous", lambda: w.step(-1)),
            ("Play", w.play_from_key),
            ("Pause", w.toggle),
            ("Stop", w.engine.stop),
            ("Next", lambda: w.step(1)),
        )
    ):
        x = 14 + i * 22
        size = 20 if i == 1 else 17
        pressed = panel.control(name, x - 10, 90, 21, 21, fn)
        box = QRectF(x - size / 2, 100 - size / 2, size, size)
        p.save()
        p.setPen(QPen(QColor("#f9fbff"), 0.9))
        p.setBrush(gradient(89, 22, "#343b4e", "#a4acc0", "#fff"))
        p.drawEllipse(box.adjusted(-1.3, -1.3, 1.3, 1.3))
        p.setPen(QPen(QColor("#1a2030"), 0.8))
        p.setBrush(gradient(box.y(), size, *(METAL[::-1] if pressed else PILL)))
        p.drawEllipse(box)
        p.translate(x, 101 if pressed else 100)
        p.setPen(Qt.PenStyle.NoPen)
        active = (i, w.engine.state) in ((1, "Playing"), (2, "Paused"))
        p.setBrush(QColor("#1b5bca" if active or pressed else "#0a1120"))
        if i == 1:
            p.scale(1.33, 1.33)
        symbol(p, i)
        p.restore()
    area = QRect(118, 95, 16, 15)
    pressed = panel.control("Mute", *area.getRect(), lambda: w.option("mute", not panel.s["mute"]))
    button(p, area, "", pressed, panel.s["mute"])
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(INK))
    p.drawPolygon(
        polygon(((121, 101), (123, 101), (125.5, 98.5), (125.5, 106.5), (123, 104), (121, 104)))
    )
    if panel.s["mute"]:
        label(p, QRect(126, 97, 6, 10), "×", 8, "#a22937")
    else:
        p.setPen(QPen(QColor(INK), 0.9))
        for r in (2, 3.6):
            p.drawArc(QRectF(126 - r, 102.5 - r, 2 * r, 2 * r), -55 * 16, 110 * 16)
    pressed = panel.control(
        "Volume",
        135,
        92,
        81,
        18,
        drag=lambda pos: w.set_volume(round(100 * (pos.x() - 141) / 68)),
        reset=lambda: w.option("mute", not panel.s["mute"]),
    )
    for i in range(10):
        p.setPen(QPen(QColor("#a3aabc"), 0.55))
        p.setBrush(QColor("#f9faff"))
        p.drawEllipse(QPointF(139 + 7.8 * i, 96.8 - i * 0.15), 1 + i * 0.12, 1 + i * 0.12)
    slider(p, 135, 103.3, 80, 0 if panel.s["mute"] else panel.s["volume"] / 100, 12, pressed)
    config_button(panel)
    panel.control("Skins", 248, 90, 17, 18, w.skins_menu)
    p.setPen(QPen(QColor("#62350b"), 0.65))
    p.setBrush(gradient(90, 17, "#ffd35d", "#ff9407", "#ea6110"))
    p.drawPolygon(polygon(((263, 91), (251, 99), (255.5, 100), (250, 107), (263, 98), (258.6, 97))))


def main_face(panel):
    p, w, s = panel.p, panel.w, panel.s
    blue = w.colors[1] if w.colors else "#1e427e"
    light = w.colors[2] if w.colors else LIGHT
    p.fillRect(
        QRectF(2, 25, 271, 89),
        gradient(
            25,
            89,
            "#d4d7e2",
            "#fbfbff",
            "#f9faff",
            "#bec1cf",
            "#ffffff",
            "#b4b8c5",
            "#f9faff",
            "#9b9fad",
        ),
    )
    box = QRectF(5.5, 28, 239, 46.8)
    panel_box(
        p, box.adjusted(-1, -0.8, 1, 1.2), gradient(27, 50, "#393e52", "#f9fbff"), "#ffffff", 6
    )
    screen = gradient(28, 47, "#16315f", "#3d619c", "#214687", "#162848", "#0d1832")
    panel_box(p, box, blue if w.colors else screen, "#0b1122", 5.5, 1.3)
    panel_box(p, box.adjusted(1.3, 1.3, -1.3, -1.3), QColor(0, 0, 0, 0), "#6985ae", 4.3, 0.75)
    p.save()
    p.setPen(QPen(QColor(224, 235, 255, 36), 0.5, Qt.PenStyle.DotLine))
    for y in range(32, 73, 2):
        p.drawLine(10, y, 240, y)
    p.restore()
    p.fillRect(QRectF(8, 56.5, 234, 0.65), QColor("#07152d"))
    p.fillRect(QRectF(8, 57.2, 234, 0.5), QColor("#8aa7cd"))
    info = w.now_info()
    rate = info.get("rate")
    for x, title, value, units in (
        (69, "KBPS", info.get("bitrate"), 22),
        (114, "kHz", round(rate / 1000) if rate else 0, 14),
    ):
        label(p, QRect(x, 34, 19, 10), title, 6, light)
        if value:
            panel_box(p, QRectF(x + 20, 35, units, 8), light, None, 1.4)
            label(p, QRect(x + 20, 34, units, 10), str(value), 7, blue)
    channels = info.get("channels")
    if channels:
        panel_box(p, QRectF(70, 46, 41, 7.5), light, None, 1.4)
        label(
            p,
            QRect(70, 45, 41, 9),
            "MONO" if channels == 1 else "STEREO" if channels == 2 else f"{channels} CH",
            6,
            blue,
        )
    panel.control("Equalizer", 117, 44, 32, 11, partial(panel.desk.toggle, "eq"))
    label(p, QRect(117, 44, 21, 11), "EQ", 8, light)
    led(p, 142, 49.5, "eq" in s["skin_panels"])
    panel.control("Remaining time", 10, 32, 57, 24, w.toggle_time)
    panel.control("Search", 9, 58, 233, 15, w.jump)
    panel.control("Waveform" if not s["waveform"] else "Spectrum", 155, 32, 86, 24, w.toggle_visual)
    area = QRect(246, 26, 26, 11)
    pressed = panel.control("Visualizations", *area.getRect(), panel.toggle_drawer)
    button(
        p,
        area,
        "▲" if panel.expanded else "VIDEO" if w.video_seen else "VIS",
        pressed,
        panel.expanded,
        size=6,
    )
    for name, y, text, fn, active in (
        ("Repeat", 40, "↪", w.cycle, s["repeat"] != "None"),
        ("Shuffle", 58, "123", w.shuffle_click, s["shuffle"]),
    ):
        pressed = panel.control(name, 246, y, 26, 14, fn)
        button(p, QRect(246, y, 19, 14), text, pressed, active, size=10 if name == "Repeat" else 7)
        led(p, 268, y + 6.5, active)
    if w.engine.duration:
        panel.control("Jump to time", 5, 76, 195, 12, drag=panel.seek, click=panel.seek_end)
    for x, key, text, fn, active in (
        (201, "Open files", "", lambda: w.files(True), False),
        (
            224,
            "Queue",
            "PL",
            partial(panel.desk.toggle, "playlist"),
            "playlist" in s["skin_panels"],
        ),
        (
            247,
            "Library",
            "ML",
            partial(panel.desk.toggle, "library"),
            "library" in s["skin_panels"],
        ),
    ):
        pressed = panel.control(key, x, 76, 22, 13, fn)
        button(p, QRect(x, 76, 22, 13), text, pressed, active, size=8)
        if not text:
            p.save()
            p.translate(x + 11, 82)
            p.scale(0.9, 0.85)
            p.setBrush(QColor(INK))
            p.setPen(Qt.PenStyle.NoPen)
            symbol(p, 5)
            p.restore()
    transport(panel)


def clock_face(panel, color):
    p = panel.p
    w = panel.w
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor(color))
    p.setPen(Qt.PenStyle.NoPen)
    if w.engine.state == "Playing":
        p.drawPolygon(polygon(((12, 40), (12, 48), (18, 44))))
    elif w.engine.state == "Paused":
        for x in (12, 15):
            p.drawRect(QRectF(x, 41, 2, 6))
    else:
        p.drawRect(QRectF(12, 41, 5, 5))
    value = w.elapsed.text() or "0:00"
    width = sum(10 if c.isdigit() else 4 if c == ":" else 6 for c in value)
    p.translate(20 + (45 - min(45, width)) / 2, 38)
    p.scale(min(1, 45 / width), 1)
    x = 0
    for ch in value:
        if ch == ":":
            for y in (3, 8):
                p.drawRect(QRectF(x + 1, y, 1.55, 1.55))
            x += 4
        elif ch.isdecimal():
            p.save()
            p.translate(0, -26.5)
            digit(p, x, int(ch), panel.skin.artwork, color)
            p.restore()
            x += 10
        else:
            p.drawRect(QRectF(x, 5.5, 4, 1))
            x += 6
    p.restore()


def analyzer(p, scope, area, color):
    p.save()
    p.translate(area.topLeft())
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    w, h = area.width(), area.height()
    p.setPen(QPen(QColor(216, 231, 255, 65), 0.5, Qt.PenStyle.DotLine))
    for i in range(0, w, 3):
        p.drawLine(i, 0, i, h)
    p.setPen(QPen(QColor(color), 0.9))
    if scope.waveform:
        if scope.live and len(scope.wave):
            p.drawPolyline(
                polygon(
                    (i, h * (0.5 - 0.46 * scope.wave[i * len(scope.wave) // w] / 32768))
                    for i in range(w)
                )
            )
        else:
            p.drawLine(0, h // 2, w, h // 2)
    else:
        bars = min(48, w // 3)
        step = w / bars
        for i in range(bars):
            a = i * len(scope.data) // bars
            b = (i + 1) * len(scope.data) // bars
            high = max(scope.data[a:b], default=0) if scope.live else 0
            height = max(0.8, high * h)
            p.fillRect(QRectF(i * step, h - height, step - 0.9, height), QColor(color))
        for y in range(h - 2, 0, -2):
            p.fillRect(QRectF(0, y, w, 0.55), QColor(14, 32, 68, 155))
    p.restore()


def fields(expanded):
    if not expanded:
        return FIELDS
    return (
        ("drawer", 5, 42, 265, 122),
        *((name, x, y + VIS_HEIGHT, w, h) for name, x, y, w, h in FIELDS),
    )


def draw_drawer(panel):
    p, w = panel.p, panel.w
    p.fillRect(2, 25, 271, VIS_HEIGHT, gradient(25, VIS_HEIGHT, *METAL))
    panel_box(p, QRectF(4, 41, 267, 124), "#050a14", "#353e53", 1)
    if w.video_seen:
        name = "Detach" if w.inline_video else "Dock"
        action = w.show_video if w.inline_video else w.embed_video
        area = QRect(6, 27, 83, 12)
        pressed = panel.control(name, *area.getRect(), action)
        button(p, area, w.t(name) + " · " + w.t("Video"), pressed)
    else:
        for i, name in enumerate(("Previous", "Next")):
            area = QRect(6 + 42 * i, 27, 41, 12)
            pressed = panel.control(
                "Drawer:" + name, *area.getRect(), partial(w.step, 1 if i else -1)
            )
            button(p, area, w.t(name), pressed)
    if w.inline_video:
        area = QRect(94, 27, 128, 12)
        pressed = panel.control("Drawer:Video", *area.getRect(), w.video_menu)
        button(p, area, w.t("Video") + "   ▾", pressed)
        panel.control("Full screen", 5, 42, 265, 122, w.fullscreen_video)
    else:
        for i, name in enumerate(("Spectrum", "Waveform")):
            area = QRect(94 + 66 * i, 27, 62, 12)
            active = bool(i) == w.scope.waveform
            pressed = panel.control(
                "Drawer:" + name, *area.getRect(), None if active else w.toggle_visual
            )
            button(p, area, w.t(name), pressed, active)
    area = QRect(234, 27, 35, 12)
    pressed = panel.control("Drawer:Hide", *area.getRect(), panel.toggle_drawer)
    button(p, area, "▲", pressed)


def live_drawer(panel):
    p, w = panel.p, panel.w
    box = QRect(5, 42, 265, 122)
    if w.inline_video:
        image = w.video.frame
        if not image.isNull():
            target = QRect(
                QPoint(), image.size().scaled(box.size(), Qt.AspectRatioMode.KeepAspectRatio)
            )
            target.moveCenter(box.center())
            p.drawImage(target, image)
        return
    p.fillRect(box, gradient(42, 122, "#071427", "#112b54", "#030a1c"))
    if w.scope.waveform:
        analyzer(p, w.scope, box, "#98e6ff")
    else:
        # Meter heights follow the live audio bins. Keep a quiet baseline
        # on silence, with finer divisions than the small LCD meter.
        bands = w.scope.data
        step = 259 / len(bands)
        fill = gradient(45, 115, "#fff8c7", "#54ddff", "#508aff", "#314dce")
        for i, level in enumerate(bands):
            height = 3 + round(111 * level / 3) * 3 if w.scope.live else 3
            p.fillRect(QRectF(8 + i * step, 160 - height, step - 1, height), fill)
        for y in range(46, 160, 3):
            p.fillRect(6, y, 263, 1, QColor(8, 21, 54, 170))


def live_field(panel, field):
    p = panel.p
    w = panel.w
    if field == "drawer":
        live_drawer(panel)
        return
    if panel.expanded:
        p.translate(0, VIS_HEIGHT)
    color = w.colors[2] if w.colors else LIGHT
    if field == "seek":
        e = w.engine
        pressed = panel.down == "Jump to time"
        pos = (panel.preview if pressed else e.position / e.duration) if e.duration else None
        slider(p, 6, 82, 193, pos, 21, pressed)
    elif field == "clock":
        clock_face(panel, color)
    elif field == "spectrum":
        analyzer(p, w.scope, QRect(158, 34, 81, 20), color)
    elif field == "title":
        text = panel.ticker_text().page(panel.desk.offset).upper()
        font = QFont("DejaVu Sans Mono")
        font.setPixelSize(10)
        font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        p.setFont(font)
        p.setPen(QColor(color))
        metrics = p.fontMetrics()
        text = display_text(metrics, text)
        width = max(metrics.horizontalAdvance(text), 1)
        p.translate(12, 58)
        p.scale(min(1, 227 / width), 1)
        p.drawText(QRectF(0, 0, width + 2, 14), Qt.AlignmentFlag.AlignVCenter, text)
