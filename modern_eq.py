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
from modern_controls import balance_handle, eq_fader, eq_lamp, hover_colors, pill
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


def hover_label(panel, name, slot, ink):
    """Highlight just the caption, leaving adjacent lamps and scales intact."""
    if (panel.down or panel.hover) != name:
        return ink
    fill, text = hover_colors(panel.p)
    panel_box(panel.p, slot, fill, None, 2)
    return text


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
        slot = QRect(x + 11, 99 + int(pressed), width - 22, 10)
        draw_caption(
            p,
            slot,
            name.upper(),
            hover_label(panel, name, slot.adjusted(-2, 0, 2, 0), ink),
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


def bands(panel, ink, band_ink):
    """Use the original Modern faceplate and put crisp text back on its gradients."""
    p = panel.p
    sprite(p, "eq_bg", 17, 2)
    # The bitmap contains the dB and PREAMP text. Mask it with blank portions
    # of the same sheet so the skin's shading and color themes are preserved.
    sprite(p, "eq_bg", 120, 6, 94, 4, 2, 72, dw=23)
    sprite(p, "eq_bg", 100, 82, 115, 80, 5, 9, dw=31)
    # Draw the fine scale markings without resampling the one-pixel strokes.
    p.save()
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
    sprite(p, "eq_textoverlay", 113, 2, 96, 0, 7, 76)
    sprite(p, "eq_textoverlay", 143, 2, 126, 0, 190, 76)
    p.restore()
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
        slot = QRect(x - 7, 82, 15, 9) if hz else QRect(92, 82, 46, 9)
        if active:
            reading = f"{short if hz else 'PRE'}  {gain:+.1f} dB"
        draw_caption(p, slot, short, hover_label(panel, name, slot, band_ink), size=8.5, stretch=90)
        eq_fader(p, x + 0.5, y, pressed=down, hovered=active, enabled=panel.s["enabled"])
    for db in (12, 0, -12):
        name = f"{db:+d} dB" if db else "0 dB"
        y = 41 - db * 30 // 12
        slot = QRect(121, y - 5, 21, 11)
        panel.control(name, 117, y - 6, 28, 12, partial(level, panel, db))
        draw_caption(p, slot, name, hover_label(panel, name, slot, ink), size=8, stretch=90)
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
    sprite(p, "eq_balance", 22, 2)
    for x, side in ((22, "L"), (82, "R")):
        sprite(p, "eq_balance", x, 3, 0, 1, 2, 7, dw=7)
        draw_caption(p, QRect(x, 2, 7, 9), side, ink, size=8)
    if down or panel.hover == "Balance":
        sprite(p, "eq_balance", 30, 2, 0, 0, 2, 9, dw=51)
        slot = QRect(30, 2, 51, 9)
        draw_caption(p, slot, f"{value:+d}%", hover_label(panel, "Balance", slot, ink), size=8.5)
    balance_handle(p, 56 + value * 0.27, pressed=down, hovered=panel.hover == "Balance")


def crossfade(panel, paper, ink):
    p = panel.p
    seconds = panel.s["fade"]
    down = panel.control("Crossfade", 21, 24, 36, 15, partial(change_fade, panel))
    pill(
        p,
        QRect(24, 26, 20, 13),
        glyph="crossfade",
        pressed=down,
        hovered=panel.hover == "Crossfade",
    )
    eq_lamp(p, 50.5, 32.5, bool(seconds))
    # Cover the two baked-in arrows and give each its own hit target.
    panel_box(p, QRectF(58, 26.5, 32, 12), paper, "#101321", 6)
    for x, delta, glyph in ((58, -1, "chevron-left"), (80, 1, "chevron-right")):
        name = f"{delta:+d} s"
        down = panel.control(name, x, 24, 10, 15, partial(change_fade, panel, delta))
        pill(p, QRectF(x, 27, 10, 11), glyph=glyph, pressed=down, hovered=panel.hover == name)
    draw_caption(p, QRect(68, 27, 9, 11), str(seconds), ink, size=8)
    draw_caption(p, QRect(77, 28, 3, 10), "s", ink, size=7.5)


def equalizer(panel):
    p = panel.p
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    groups = p.modern_groups
    surface = color(groups, "Backgrounds", "#d9dbe4")
    ink = contrast(surface, color(groups, "BGOverlayDark", "#3c4353"))
    label_ink = contrast(
        color(groups, "Backgrounds", "#858c9c"), color(groups, "BGOverlayBright", "#ffffff")
    )
    paper = color(groups, "Display", "#1c3d7d")
    lit = contrast(paper, color(groups, "DisplayElements", "#f0fbff"))
    reading = bands(panel, ink, label_ink)
    balance(panel, label_ink)
    crossfade(panel, paper, lit)
    for label, key, y, width, title in (
        ("EQ on/off", "enabled", 47, 22, "ON" if panel.s["enabled"] else "OFF"),
        ("Auto EQ", "eq_auto", 61, 35, "AUTO"),
    ):
        # Keep the original unequal button lengths and let the whole row toggle.
        down = panel.control(
            label, 20, y, 73, 14, lambda key=key: panel.w.option(key, not panel.s[key])
        )
        pill(
            p,
            QRect(32, y + 1, width, 11),
            title,
            pressed=down,
            hovered=panel.hover == label,
            size=8.5,
        )
        eq_lamp(p, 37.5 + width, y + 6.5, panel.s[key])
    presets(panel, reading, ink)


def presets(panel, reading, ink):
    p = panel.p
    # Continue the faceplate gradient through the strip between the two insets.
    sprite(p, "eq_bg", 22, 39, 78, 37, 2, 9, dw=69)
    display_down = panel.control("Preset display", 20, 39, 73, 8, panel.presets)
    down = panel.control("Presets", 20, 75, 73, 14, panel.presets)
    if not reading:
        name = panel.w.eq_preset_name() or panel.w.t("Custom")
        font = ui_font(8 * p.deviceTransform().m22(), True)
        font.setStretch(70)
        metrics = QFontMetrics(font)
        reading = metrics.elidedText(
            display_text(metrics, name),
            Qt.TextElideMode.ElideRight,
            round(66 * p.deviceTransform().m11()),
        )
    slot = QRect(23, 39, 67, 9)
    draw_caption(
        p, slot, reading, hover_label(panel, "Preset display", slot, ink), size=8, stretch=96
    )
    pill(
        p,
        QRect(32, 76, 51, 11),
        "PRESETS",
        pressed=down or display_down,
        hovered=panel.hover in ("Presets", "Preset display"),
        size=8.5,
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
        if name == panel.hover and not down:
            pill(
                p,
                QRect(36, y, 69, 9),
                glyph="chevron-up" if delta < 0 else "chevron-down",
                hovered=True,
            )
        else:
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
        slot = QRect(41, y, 63, 13)
        caption(p, slot, title, hover_label(panel, name, slot, tint), fit=True, bold=True)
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
            slot = QRect(140, y, 167, 13)
            caption(
                p, slot, label, hover_label(panel, name, slot, contrast(paper, "#ffffff")), fit=True
            )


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
        key = "Theme: " + name if name else "Original colors"
        panel.control(
            key,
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
        slot = QRect(32, y, 166, 13)
        caption(p, slot, title, hover_label(panel, key, slot, ink))
        if name:
            for i, swatch in enumerate(colors[name]):
                p.fillRect(200 + i * 4, y + 3, 4, 7, QColor(swatch))
    if limit:
        for y, delta in ((6, -1), (73, 1)):
            key = "Scroll up" if delta < 0 else "Scroll down"
            pressed = panel.control(
                key,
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
                hovered=panel.hover == key,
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
        grip = hover_colors(p)[0] if panel.hover == "Scroll" else "#ebedf5"
        panel_box(p, QRect(220, 19 + round(top * travel / limit), 11, height), grip, "#33394a", 3)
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
        elif panel.hover == name and not pressed:
            glyph = "chevron-left" if name == "Drawer:Previous" else "chevron-right"
            pill(p, QRect(x, 73, width, 13), glyph=glyph, hovered=True)
        else:
            sprite(p, "button_ct_switch", x, 73, sx, 20 if pressed else 0, width, 13)


def draw(panel):
    p = panel.p
    p.save()
    panel.config_tab = getattr(panel, "config_tab", "eq")
    frame(panel)
    {"eq": equalizer, "options": options, "colors": colors}[panel.config_tab](panel)
    p.restore()
