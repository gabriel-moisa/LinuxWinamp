"""Modern Silver's CONFIG drawer, in its native 354 by 116 coordinate space."""

from functools import partial

from PyQt6.QtCore import QRect, QRectF, Qt
from PyQt6.QtGui import QColor, QFontMetrics, QPainter

import modern_lcd
import modern_vis
import themes
from equalizer import frequencies
from modern import panel_box, sprite
from modern_art import color, contrast
from modern_controls import balance_handle, eq_fader, eq_lamp, pill
from skin import MODERN_WIDTH
from skin_render import band_text
from ui_graphics import display_text, draw_caption, ui_font

# The original drawer is centered, with its top 13 pixels behind the player.
TABS = (
    ("eq", "Equalizer", 24, 78),
    ("options", "Options", 99, 66),
    ("colors", "Color Themes", 162, 96),
)
THEME_ROWS = 6
GAIN_ZERO = 42
GAIN_TRAVEL = 29  # Distance from 0 to either end of the ±12 dB scale.
OPTION_PAGES = (
    ("Drawers", 0),
    ("Menus", 14),
    ("Winshade", 28),
    ("Visualizations", 42),
    ("Misc", 84),
)
OPTION_ROWS = 4


def change(panel, field, value):
    setattr(panel, field, value)
    panel.update()


def frame(panel):
    p = panel.p
    extra = panel.logical_width - MODERN_WIDTH
    for x, sx, width, dest in ((14, 0, 10, 10), (24, 68, 10, 296), (320, 186, 20, 20)):
        sprite(p, "config_tabs", x, 0, sx, 17, width, 106, dw=dest)
    paper = color(p.modern_groups, "Backgrounds", "#d9dbe4")
    ink = contrast(paper, color(p.modern_groups, "TextDark", "#000000"))
    # Tabs overlap by three pixels. Paint the active tab last but keep hit areas distinct.
    for key, name, x, width in sorted(TABS, key=lambda tab: tab[0] == panel.config_tab):
        sx = 79 if key == panel.config_tab else 19
        sprite(p, "config_tabs", x, 95, sx, 112, 15, 19)
        sprite(p, "config_tabs", x + 15, 95, sx + 15, 112, 10, 19, dw=width - 30)
        sprite(p, "config_tabs", x + width - 15, 95, sx + 33, 112, 15, 19)
        pressed = panel.control(
            name, x + 1, 96, width - 3, 15, partial(change, panel, "config_tab", key)
        )
        draw_caption(
            p,
            QRect(x + 11, 99 + int(pressed), width - 22, 10),
            name.upper(),
            ink,
            size=8.5,
            stretch=100,
        )
    close_x = 274 + extra - extra // 2
    sprite(p, "config_tabs", close_x, 100, 139, 117, 41, 15)
    pressed = panel.control("Config", close_x + 5, 102, 31, 12, partial(panel.desk.toggle, "eq"))
    pill(
        p,
        QRect(close_x + 7, 104, 27, 9),
        glyph="chevron-up",
        pressed=pressed,
        hovered=panel.hover == "Config",
    )


def slide(panel, index, pos):
    gain = max(-12, min(12, round((GAIN_ZERO - pos.y()) * 12 / GAIN_TRAVEL, 1)))
    panel.set_gain(index, gain)


def level(panel, gain):
    """The three scale labels set all ten filters, leaving the preamp alone."""
    panel.w.option("eq", [panel.s["eq"][0]] + [gain] * 10)


def bands(panel, surface, ink):
    """The rail and the pointer use the same zero and ±12 dB positions."""
    p = panel.p
    shadow = themes.blend(surface, "#070a18", 0.8)
    rim = themes.blend(surface, "#ffffff", 0.22)
    tick = themes.blend(surface, ink, 0.53)
    label_bg = color(p.modern_groups, "Backgrounds", "#858c9c")
    label_ink = contrast(label_bg, color(p.modern_groups, "BGOverlayBright", "#ffffff"))
    hover = panel.down or panel.hover
    reading = ""
    for i, hz in enumerate((0, *frequencies(panel.s["eq_layout"]))):
        x = 105 if not i else 157 + (i - 1) * 18
        name = f"{hz:g} Hz" if hz else "Preamp"
        down = panel.control(
            name,
            x - 8,
            3,
            18 if hz else 17,  # Keep the drag strip beside PREAMP clear at fractional zoom.
            78,
            drag=partial(slide, panel, i),
            reset=partial(panel.set_gain, i, 0),
        )
        gain = panel.s["eq"][i]
        y = GAIN_ZERO - gain * GAIN_TRAVEL / 12
        active = hover == name
        short = band_text(hz) if hz else "PREAMP"
        if active:
            reading = f"{short if hz else 'PRE'}  {gain:+.1f} dB"
        # Leave one pixel between labels even at the smallest scale.
        slot = QRect(x - 8, 81, 17, 12) if hz else QRect(97, 81, 51, 12)
        panel_box(p, slot, "#ffbd40" if active else label_bg, None, 1)
        draw_caption(
            p,
            slot.adjusted(1, 0, -1, 0),
            short,
            "#18120a" if active else label_ink,
            size=9,
            stretch=90 if hz else 96,
        )
        panel_box(p, QRectF(x - 2.8, 6, 5.6, 72), shadow, rim, 2.8)
        panel_box(p, QRectF(x - 1.35, 7.5, 2.7, 69), "#080b13", None, 1.35)
        distance = abs(y - GAIN_ZERO)
        if panel.s["enabled"] and distance > 6:
            panel_box(p, QRectF(x - 1, min(GAIN_ZERO, y), 2, distance), "#ffad27", None, 1)
        # One set of ticks between adjacent rails. The center line is longer.
        for db in range(-12, 13, 3):
            width = 5 if db == 0 else 3 if db % 6 == 0 else 1.5
            px = x - 9 if hz else x + 9
            p.fillRect(
                QRectF(px - width / 2, GAIN_ZERO - 0.5 - db * GAIN_TRAVEL / 12, width, 1),
                QColor(ink if db == 0 else tick),
            )
        eq_fader(p, x, y, pressed=down, hovered=active, enabled=panel.s["enabled"])
    for db in (12, 0, -12):
        name = f"{db:+d} dB" if db else "0 dB"
        y = GAIN_ZERO - db * GAIN_TRAVEL // 12
        slot = QRect(117, y - 6, 28, 12)
        panel.control(name, *slot.getRect(), partial(level, panel, db))
        if hover == name:
            panel_box(p, slot, "#ffbd40", None, 3)
        draw_caption(p, slot, name, "#18120a" if hover == name else ink, size=8.5, stretch=94)
    return reading


def change_fade(panel, delta=None):
    current = panel.s["fade"]
    if delta is None:
        value = 0 if current else getattr(panel, "last_fade", 2)
    else:
        value = min(12, max(0, current + delta))
    if current != value:
        if current:
            panel.last_fade = current
        panel.w.option("fade", value)


def balance(panel, ink):
    p = panel.p
    value = panel.s["balance"]
    down = panel.control(
        "Balance",
        18,
        2,
        77,
        21,
        drag=lambda pos: panel.w.option(
            "balance", max(-100, min(100, round((pos.x() - 56) * 100 / 27)))
        ),
        reset=partial(panel.w.option, "balance", 0),
    )
    for x, side in ((22, "L"), (82, "R")):
        draw_caption(p, QRect(x, 2, 8, 9), side, ink, size=8.5)
    if down or panel.hover == "Balance":
        draw_caption(p, QRect(31, 2, 50, 9), f"{value:+d}%", ink, size=8.5)
    else:
        tick = QColor(ink)
        tick.setAlpha(165)
        for i in range(-5, 6):
            h = 6 if i == 0 else 1 + abs(i)
            p.fillRect(QRectF(55 + i * 4.5, 6.5 - h / 2, 2, h), tick)
    x = 56 + value * 0.27
    panel_box(p, QRectF(24, 14, 64, 4), "#101220", "#656c80", 2)
    if value:
        p.fillRect(QRectF(min(x, 56), 15, abs(x - 56), 2), QColor("#ffb430"))
    balance_handle(p, x, pressed=down, hovered=panel.hover == "Balance")


def crossfade(panel, paper, ink):
    p = panel.p
    seconds = panel.s["fade"]
    down = panel.control("Crossfade", 20, 23, 35, 18, partial(change_fade, panel))
    pill(
        p,
        QRect(23, 25, 21, 14),
        glyph="crossfade",
        pressed=down,
        hovered=panel.hover == "Crossfade",
    )
    eq_lamp(p, 49, 32, bool(seconds))
    panel_box(p, QRectF(55, 25, 37, 14), paper, "#101321", 7)
    for x, delta, glyph in ((55, -1, "chevron-left"), (81, 1, "chevron-right")):
        name = f"{delta:+d} s"
        down = panel.control(name, x, 23, 11, 18, partial(change_fade, panel, delta))
        pill(p, QRectF(x, 25, 11, 14), glyph=glyph, pressed=down, hovered=panel.hover == name)
    digits = QRect(66, 26, 11, 12)
    if seconds < 10:
        digits.adjust(2, 0, 0, 0)
    draw_caption(p, digits, str(seconds), ink, size=9)
    draw_caption(p, QRect(77, 27, 4, 10), "s", ink, size=8)


def equalizer(panel):
    p = panel.p
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    groups = p.modern_groups
    surface = color(groups, "Backgrounds", "#d9dbe4")
    ink = contrast(surface, color(groups, "TextDark", "#192540"))
    paper = color(groups, "Display", "#1c3d7d")
    lit = contrast(paper, color(groups, "DisplayElements", "#f0fbff"))
    reading = bands(panel, surface, ink)
    balance(panel, ink)
    inset = themes.blend(surface, "#0b0e1b", 0.35)
    rim = themes.blend(surface, "#ffffff", 0.19)
    panel_box(p, QRectF(20, 23, 73, 18), inset, rim, 9)
    crossfade(panel, paper, lit)
    panel_box(p, QRectF(20, 42, 73, 51), inset, rim, 8)
    for label, key, y, title in (
        ("EQ on/off", "enabled", 42, "ON" if panel.s["enabled"] else "OFF"),
        ("Auto EQ", "eq_auto", 55, "AUTO"),
    ):
        # The entire row including the lamp toggles the switch.
        down = panel.control(
            label, 20, y, 73, 13, lambda key=key: panel.w.option(key, not panel.s[key])
        )
        pill(
            p,
            QRect(31, y + 1, 37, 12),
            title,
            pressed=down,
            hovered=panel.hover == label,
            size=8.5,
        )
        eq_lamp(p, 75, y + 6.5, panel.s[key])
    presets(panel, reading, paper, lit)


def presets(panel, reading, paper, lit):
    p = panel.p
    down = panel.control("Presets", 20, 68, 73, 26, panel.presets)
    panel_box(p, QRectF(21, 68, 71, 13), paper, "#101321", 3)
    # Fit numeric readings in full. Only preset names can be arbitrarily long.
    if not reading:
        name = panel.w.eq_preset_name() or panel.w.t("Custom")
        z = p.deviceTransform().m11()
        font = ui_font(9 * z, True)
        # Measure at the narrowest acceptable width. draw_caption keeps
        # shorter names at their regular width.
        font.setStretch(70)
        metrics = QFontMetrics(font)
        reading = metrics.elidedText(
            display_text(metrics, name), Qt.TextElideMode.ElideRight, round(66 * z)
        )
    draw_caption(p, QRect(23, 69, 67, 11), reading, lit, size=9, stretch=96)
    pill(
        p,
        QRect(28, 81, 57, 13),
        "PRESETS",
        pressed=down,
        hovered=panel.hover == "Presets",
        size=9,
    )


def caption(p, rect, text, ink, *, fit=False, bold=False):
    p.save()
    p.setPen(QColor(ink))
    transform = p.deviceTransform()
    sx, sy = transform.m11(), transform.m22()
    rect = transform.mapRect(QRectF(rect)).toRect()
    p.translate(-transform.dx() / sx, -transform.dy() / sy)
    p.scale(1 / sx, 1 / sy)
    font = ui_font(10 * sy, bold)
    p.setFont(font)
    # Keep translated settings readable in the fixed bitmap inset. User-defined
    # theme names may be arbitrarily long.
    if fit:
        # Hinting rounds each glyph's advance separately. A proportional
        # stretch alone can still cut the last word off a translated option.
        available = rect.width() - 1
        stretch = 100
        for _ in range(3):
            width = p.fontMetrics().horizontalAdvance(text)
            if width <= available:
                break
            stretch = max(1, int(stretch * available / width))
            font.setStretch(stretch)
            p.setFont(font)
        else:
            width = p.fontMetrics().horizontalAdvance(text)
            if width > available:
                p.translate(rect.topLeft())
                p.scale(available / width, 1)
                rect = QRect(0, 0, width + 1, rect.height())
    else:
        text = p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, rect.width())
    p.drawText(rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, text)
    p.restore()


def option_rows(panel, page):
    desk, w = panel.desk, panel.w
    if page in ("Drawers", "Menus"):
        switches = (
            (
                ("skin_keep_size", "Keep size when docking"),
                ("skin_easy_move", "Drag from blank areas"),
                ("skin_dim_titles", "Dim inactive titles"),
            )
            if page == "Drawers"
            else (
                ("skin_show_shortcuts", "Always show shortcut bar"),
                ("skin_show_tips", "Show tooltips"),
                ("skin_track_number", "Show track number in title"),
                ("skin_press_menus", "Open playlist menus on press"),
            )
        )
        for key, label in switches:
            yield label, panel.s[key], partial(desk.change, key, not panel.s[key])
        if page == "Drawers":
            yield "Align panels", panel.s["skin_aligned"], desk.align_panels
    elif page == "Winshade":
        for key in ("main", "playlist", "library", "thinger"):
            yield desk.names[key], key in panel.s["skin_shaded"], partial(desk.shade, key)
    elif page == "Visualizations":
        main = desk.panels["main"]
        yield "Beat", panel.s["modern_beat"], partial(modern_lcd.toggle, main, "modern_beat")
        yield "Detach", bool(main.visual_window), partial(modern_vis.detach, main)
        yield "LCD", None, partial(modern_lcd.menu, main, panel.window())
        yield "Drawer:Settings", None, partial(modern_vis.settings, main)
    else:
        yield "Waveform", panel.s["waveform"], w.toggle_visual
        yield "Remaining time", panel.s["remaining_time"], w.toggle_time
        yield "Frequency bands", None, w.eq_dialog
        yield "Settings", None, w.preferences


def scroll_options(panel, delta):
    top = min(len(OPTION_PAGES) - OPTION_ROWS, max(0, getattr(panel, "option_top", 0) + delta))
    page = getattr(panel, "config_page", OPTION_PAGES[0][0])
    visible = OPTION_PAGES[top : top + OPTION_ROWS]
    if page not in dict(visible):
        panel.config_page = visible[-1 if delta > 0 else 0][0]
    change(panel, "option_top", top)


def options(panel):
    p = panel.p
    for sy in (0, 100):
        sprite(p, "options_bg", 19, 0, 0, sy, 314, 93)
    for sx in (571, 21):
        sprite(p, "options_elements", 33, 6, sx, 6, 291, 85)
    paper = color(p.modern_groups, "Display", "#1c3d7d")
    accent = color(p.modern_groups, "DisplayElements", "#ffffff")
    ink = contrast(paper, accent)
    page = getattr(panel, "config_page", "Drawers")
    top = getattr(panel, "option_top", 0)
    for name, y, sy, delta in (("Scroll up", 10, 0, -1), ("Scroll down", 76, 66, 1)):
        if not 0 <= top + delta <= len(OPTION_PAGES) - OPTION_ROWS:
            continue
        down = panel.control(name, 36, y, 69, 9, partial(scroll_options, panel, delta))
        sx = 0 if down else 80 if name == panel.hover else 160
        sprite(p, "options_scrollbuttons", 36, y, sx, sy, 69, 9)
    for row, (name, sy) in enumerate(OPTION_PAGES[top : top + OPTION_ROWS]):
        y = 20 + row * 14
        pressed = panel.control(name, 36, y, 77, 14, partial(change, panel, "config_page", name))
        sx = 0 if page == name or pressed else 90 if panel.hover == name else 180
        # Reuse the arrow, dotted divider and empty portion of the original
        # backplate without the pre-rendered lettering in the middle.
        sprite(p, "options_buttons", 36, y, sx, sy, 3, 13, dw=69)
        sprite(p, "options_buttons", 105, y, sx + 69, sy, 8, 13)
        sprite(p, "options_buttons", 36, y + 13, sx, sy + 13, 77, 1)
        title = "VIS BUTTON" if name == "Visualizations" else name.upper()
        tint = contrast(accent, paper) if sx == 0 else ink
        caption(p, QRect(41, y, 63, 13), title, tint, fit=True, bold=True)
    for row, (name, active, action) in enumerate(option_rows(panel, page)):
        y = 16 + row * 16
        down = panel.control(name, 126, y, 136 if active is None else 181, 14, action)
        if active is None:
            label = panel.w.t(name)
            if name == "LCD":
                label = "LCD · " + panel.w.t("Settings")
            elif name == "Drawer:Settings":
                label = panel.describe_control("Visualizations")
            pill(
                p,
                QRect(126, y, 136, 14),
                label + "…",
                pressed=down,
                hovered=panel.hover == name,
                size=10,
            )
        else:
            label = panel.describe_control(name) if name == "Beat" else panel.w.t(name)
            if name == "Detach":
                label += " · " + panel.describe_control("Visualizations")
            sprite(p, "options_buttons2", 126, y, 0, 100 if active else 80, 181, 13)
            caption(p, QRect(140, y, 167, 13), label, contrast(paper, "#ffffff"), fit=True)


def theme_names(panel):
    return ["", *themes.available(panel.s)]


def scroll_themes(panel, delta):
    limit = max(0, len(theme_names(panel)) - THEME_ROWS)
    change(panel, "theme_top", min(limit, max(0, getattr(panel, "theme_top", 0) + delta)))


def select_theme(panel, name, apply=False):
    if apply:
        panel.w.set_colors(name)
    panel.theme_base = panel.s["color_theme"]
    panel.theme_choice = name
    row = theme_names(panel).index(name)
    top = getattr(panel, "theme_top", 0)
    change(panel, "theme_top", min(row, max(top, row - THEME_ROWS + 1)))


def step_theme(panel, delta):
    names = theme_names(panel)
    index = names.index(panel.theme_choice)
    select_theme(panel, names[(index + delta) % len(names)], True)


def colors(panel):
    p = panel.p
    sprite(p, "ct_background", 22, 1, 0, 0, 306, 90)
    ink = contrast(
        color(p.modern_groups, "Backgrounds", "#d9dbe4"),
        color(p.modern_groups, "BGOverlayDark", "#7f8795"),
    )
    draw_caption(p, QRect(250, 19, 72, 14), "COLOR", ink, size=17, stretch=116)
    draw_caption(p, QRect(267, 33, 55, 10), "THEMES", ink, size=11, stretch=113)
    colors = themes.available(panel.s)
    names = ["", *colors]
    current = panel.s["color_theme"]
    if getattr(panel, "theme_base", None) != current or panel.theme_choice not in names:
        panel.theme_base = panel.theme_choice = current if current in names else ""
        panel.theme_top = max(0, names.index(panel.theme_choice) - THEME_ROWS + 1)
    limit = max(0, len(names) - THEME_ROWS)
    top = panel.theme_top = min(panel.theme_top, limit)
    palette = panel.desk.colors
    p.fillRect(28, 6, 204, 80, palette["normalbg"])
    normal = contrast(palette["normalbg"], palette["normal"])
    selected = contrast(palette["selectedbg"], palette["normal"])
    playing = contrast(palette["normalbg"], palette["current"])
    for row, name in enumerate(names[top : top + THEME_ROWS]):
        y = 7 + row * 13
        title = name or "Default · " + panel.w.t("Original colors")
        panel.control(
            "Theme: " + name if name else "Original colors",
            28,
            y,
            191,
            13,
            partial(select_theme, panel, name),
            reset=partial(select_theme, panel, name, True),
        )
        ink = playing if name == current else normal
        if name == panel.theme_choice:
            p.fillRect(28, y, 191, 13, palette["selectedbg"])
            ink = selected
        caption(p, QRect(32, y, 166, 13), title, ink)
        if name:
            for i, swatch in enumerate(colors[name]):
                p.fillRect(200 + i * 4, y + 3, 4, 7, QColor(swatch))
    if limit:
        for y, delta in ((6, -1), (73, 1)):
            pressed = panel.control(
                "Scroll up" if delta < 0 else "Scroll down",
                219,
                y,
                13,
                13,
                partial(scroll_themes, panel, delta),
            )
            pill(
                p,
                QRect(219, y, 13, 13),
                glyph="chevron-up" if delta < 0 else "chevron-down",
                pressed=pressed,
            )
        p.fillRect(220, 19, 11, 54, QColor("#8991a4"))
        height = max(9, round(54 * THEME_ROWS / len(names)))
        travel = 54 - height
        panel.control(
            "Scroll",
            219,
            19,
            13,
            54,
            drag=lambda pos: change(
                panel,
                "theme_top",
                min(limit, max(0, round((pos.y() - 19 - height / 2) * limit / travel))),
            ),
        )
        panel_box(
            p, QRect(220, 19 + round(top * travel / limit), 11, height), "#ebedf5", "#33394a", 3
        )
    custom = QRect(269, 49, 50, 14)
    down = panel.control("Custom", *custom.getRect(), partial(themes.edit, panel.w))
    pill(
        p, custom, panel.w.t("Custom") + "…", pressed=down, hovered=panel.hover == "Custom", size=8
    )
    for name, x, sx, width, action in (
        ("Drawer:Previous", 239, 0, 12, partial(step_theme, panel, -1)),
        ("Drawer:Next", 251, 22, 11, partial(step_theme, panel, 1)),
        ("Switch", 272, 43, 48, lambda: select_theme(panel, panel.theme_choice, True)),
    ):
        pressed = panel.control(name, x, 73, width, 13, action)
        if name == "Switch":
            pill(p, QRect(x, 73, width, 13), name, pressed=pressed, hovered=panel.hover == name)
        else:
            sprite(p, "button_ct_switch", x, 73, sx, 20 if pressed else 0, width, 13)


def draw(panel):
    p = panel.p
    p.save()
    panel.config_tab = getattr(panel, "config_tab", "eq")
    frame(panel)
    {"eq": equalizer, "options": options, "colors": colors}[panel.config_tab](panel)
    p.restore()
