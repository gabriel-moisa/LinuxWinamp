"""Modern Silver's CONFIG drawer, in its native 354 by 116 coordinate space."""

from functools import partial

from PyQt6.QtCore import QPoint, QRect, Qt
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import QToolTip

import modern_lcd
import modern_vis
import themes
from equalizer import frequencies
from modern import button, panel_box, sprite
from modern_art import contrast
from skin import MODERN_WIDTH

# The original drawer is centered, with its top 13 pixels behind the player.
TABS = (
    ("eq", "Equalizer", 24, 78),
    ("options", "Options", 99, 66),
    ("colors", "Color Themes", 162, 96),
)
THEME_ROWS = 6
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
    # Tabs overlap by three pixels. Paint the active tab last but keep hit areas distinct.
    for key, name, x, width in sorted(TABS, key=lambda tab: tab[0] == panel.config_tab):
        sx = 79 if key == panel.config_tab else 19
        sprite(p, "config_tabs", x, 95, sx, 112, 15, 19)
        sprite(p, "config_tabs", x + 15, 95, sx + 15, 112, 10, 19, dw=width - 30)
        sprite(p, "config_tabs", x + width - 15, 95, sx + 33, 112, 15, 19)
        pressed = panel.control(
            name, x + 1, 96, width - 3, 15, partial(change, panel, "config_tab", key)
        )
        for i, char in enumerate(name.upper()):
            if char != " ":
                sprite(
                    p,
                    "smallfont",
                    x + 11 + i * 6,
                    101 + int(pressed),
                    6 * (ord(char) - ord("A")),
                    0,
                    6,
                    8,
                )
    close_x = 274 + extra - extra // 2
    sprite(p, "config_tabs", close_x, 100, 139, 117, 41, 15)
    pressed = panel.control("Config", close_x + 5, 102, 31, 12, partial(panel.desk.toggle, "eq"))
    sprite(p, "button_config_drawer", close_x + 8, 105, 50 if pressed else 0, 20, 25, 7)


def slide(panel, index, pos):
    gain = max(-12, min(12, round((42 - pos.y()) * 12 / 29, 1)))
    panel.set_gain(index, gain)
    if panel.s["skin_show_tips"]:
        # Drag coordinates are drawer-local even with the detached title bar.
        offset = panel.controls["Preamp"][0].topLeft() - QPoint(99, 3)
        point = panel.mapToGlobal((pos + offset) * panel.scale)
        QToolTip.showText(point, f"{gain:+.1f} dB", panel)


def level(panel, gain):
    """The three scale labels set all ten filters, leaving the preamp alone."""
    panel.w.option("eq", [panel.s["eq"][0]] + [gain] * 10)


def bands(panel):
    p = panel.p
    layout = panel.s["eq_layout"]
    sprite(p, "eq_bg", 17, 2)
    sprite(p, "eq_textoverlay", 17, 2, 0, 0, 318, 76)
    sprite(p, "eq_textoverlay", 17, 84, 0, 82, 318, 7)
    sprite(p, "eq_labels", 152, 84, 0, 5 if layout == "ISO" else 0, 174, 5)
    for i, hz in enumerate((0, *frequencies(layout))):
        x = 99 if not i else 151 + (i - 1) * 18
        name = f"{hz:g} Hz" if hz else "Preamp"
        down = panel.control(
            name, x, 3, 13, 80, drag=partial(slide, panel, i), reset=partial(panel.set_gain, i, 0)
        )
        y = 31 - round(panel.s["eq"][i] * 29 / 12)
        sprite(p, "button_eq", x, y, 18 if down else 0, 0, 13, 23)
    for db in (12, 0, -12):
        name = f"{db:+d} dB" if db else "0 dB"
        panel.control(name, 121, 8 + (12 - db) * 5 // 2, 21, 7, partial(level, panel, db))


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


def equalizer(panel):
    p = panel.p
    bands(panel)
    sprite(p, "eq_balance", 22, 2)
    sprite(p, "eq_textoverlay", 24, 4, 0, 89, 63, 5)
    down = panel.control(
        "Balance",
        18,
        3,
        77,
        20,
        drag=lambda pos: panel.w.option(
            "balance", max(-100, min(100, round((pos.x() - 56) * 100 / 27)))
        ),
        reset=partial(panel.w.option, "balance", 0),
    )
    sprite(
        p,
        "button_balance",
        45 + round(panel.s["balance"] * 0.27),
        10,
        99 if down else 69,
        5,
        23,
        13,
    )
    for label, key, x, y, sx, sy, width in (
        ("EQ on/off", "enabled", 33, 49, 8, 21, 20),
        ("Auto EQ", "eq_auto", 33, 63, 8, 35, 33),
        ("Crossfade", "fade", 25, 28, 0, 0, 18),
    ):
        toggle = (
            partial(change_fade, panel)
            if key == "fade"
            else (lambda key=key: panel.w.option(key, not panel.s[key]))
        )
        down = panel.control(label, x - 1, y - 2, width + 15, 13, toggle)
        sprite(p, "buttons_eq", x, y, sx + 80 * down, sy, width, 9)
        sprite(
            p,
            "shufflerepeat_led",
            x + width + int(key == "fade"),
            y - 2,
            0 if panel.s[key] else 20,
            0,
            13,
            13,
        )
    down = panel.control("Presets", 32, 75, 51, 13, panel.presets)
    sprite(p, "buttons_eq", 33, 77, 8 + 80 * down, 49, 49, 9)
    for x, sx, delta in ((60, 35, -1), (81, 56, 1)):
        down = panel.control(f"{delta:+d} s", x - 1, 26, 9, 13, partial(change_fade, panel, delta))
        sprite(p, "buttons_eq", x, 28, sx + 80 * down, 0, 7, 9)
    sprite(p, "buttons_eq", 68, 28, 46, 21, 12, 9)
    value = str(panel.s["fade"])
    for i, char in enumerate(value):
        sprite(p, "pe_time_font", 74 - len(value) * 2 + i * 4, 29, int(char) * 4, 8, 4, 8)


def caption(p, rect, text, color, *, fit=False):
    p.save()
    p.setPen(QColor(color))
    # Keep translated settings readable in the fixed bitmap inset. User-defined
    # theme names may be arbitrarily long.
    metrics = p.fontMetrics()
    width = metrics.horizontalAdvance(text)
    if fit and width > rect.width():
        p.translate(rect.topLeft())
        p.scale(rect.width() / width, 1)
        rect = QRect(0, 0, width + 1, rect.height())
    elif not fit:
        text = metrics.elidedText(text, Qt.TextElideMode.ElideRight, rect.width())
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
        sprite(p, "options_buttons", 36, y, 290, sy, 77, 14)
        sprite(p, "options_buttons", 36, y, sx, sy, 77, 14)
    for row, (name, active, action) in enumerate(option_rows(panel, page)):
        y = 16 + row * 16
        down = panel.control(name, 126, y, 136 if active is None else 181, 14, action)
        if active is None:
            label = panel.w.t(name)
            if name == "LCD":
                label = "LCD · " + panel.w.t("Settings")
            elif name == "Drawer:Settings":
                label = panel.describe_control("Visualizations")
            button(p, QRect(126, y, 136, 14), label + "…", down, size=10)
        else:
            label = panel.describe_control(name) if name == "Beat" else panel.w.t(name)
            if name == "Detach":
                label += " · " + panel.describe_control("Visualizations")
            sprite(p, "options_buttons2", 126, y, 0, 100 if active else 80, 181, 13)
            caption(p, QRect(140, y, 167, 13), label, "#ffffff", fit=True)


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
    sprite(p, "ct_background", 250, 21, 318, 20, 72, 21)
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
            for i, color in enumerate(colors[name]):
                p.fillRect(200 + i * 4, y + 3, 4, 7, QColor(color))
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
            button(p, QRect(219, y, 13, 13), "▲" if delta < 0 else "▼", pressed)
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
    button(p, custom, panel.w.t("Custom") + "…", down, size=8)
    for name, x, sx, width, action in (
        ("Drawer:Previous", 239, 0, 12, partial(step_theme, panel, -1)),
        ("Drawer:Next", 251, 22, 11, partial(step_theme, panel, 1)),
        ("Switch", 272, 43, 48, lambda: select_theme(panel, panel.theme_choice, True)),
    ):
        pressed = panel.control(name, x, 73, width, 13, action)
        sprite(p, "button_ct_switch", x, 73, sx, 20 if pressed else 0, width, 13)


def draw(panel):
    p = panel.p
    p.save()
    font = QFont("Liberation Sans")
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    font.setPixelSize(10)
    p.setFont(font)
    panel.config_tab = getattr(panel, "config_tab", "eq")
    frame(panel)
    {"eq": equalizer, "options": options, "colors": colors}[panel.config_tab](panel)
    p.restore()
