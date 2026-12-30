"""Menus for the built-in silver player, playlist editor and media library."""

from functools import partial
from math import ceil

from PyQt6.QtCore import QPoint, QRect, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QPainter
from PyQt6.QtWidgets import QMenu

from modern_art import blit, color, contrast, luminance, pix
from playlists import web

BARS = {
    "main": ("File", "Play", "Options", "View", "Help"),
    "playlist": ("File", "Playlist", "Sort", "Help"),
    "library": ("File", "View", "Help"),
}

_LABELS = {
    "en": "File|Options|View|Help|Playlist|Visualizations|Playlist Editor|Media Library|Album Art",
    "ro": "Fișier|Opțiuni|Vizualizare|Ajutor|Listă|Vizualizări|Editor de liste|Bibliotecă media|Copertă album",
    "de": "Datei|Optionen|Ansicht|Hilfe|Wiedergabeliste|Visualisierungen|Wiedergabelisten-Editor|Mediathek|Albumcover",
    "es": "Archivo|Opciones|Ver|Ayuda|Lista|Visualizaciones|Editor de listas|Biblioteca multimedia|Carátula",
    "fr": "Fichier|Options|Affichage|Aide|Liste|Visualisations|Éditeur de listes|Médiathèque|Pochette",
    "it": "File|Opzioni|Visualizza|Aiuto|Playlist|Visualizzazioni|Editor di playlist|Libreria multimediale|Copertina",
    "pt": "Ficheiro|Opções|Ver|Ajuda|Lista|Visualizações|Editor de listas|Biblioteca multimédia|Capa do álbum",
    "ru": "Файл|Настройки|Вид|Справка|Плейлист|Визуализации|Редактор плейлиста|Медиатека|Обложка альбома",
    "zh": "文件|选项|视图|帮助|播放列表|可视化|播放列表编辑器|媒体库|专辑封面",
    "ja": "ファイル|オプション|表示|ヘルプ|プレイリスト|視覚効果|プレイリスト編集|メディアライブラリ|アルバムアート",
    "ar": "ملف|خيارات|عرض|مساعدة|قائمة التشغيل|المؤثرات المرئية|محرر قائمة التشغيل|مكتبة الوسائط|غلاف الألبوم",
    "hi": "फ़ाइल|विकल्प|दृश्य|सहायता|प्लेलिस्ट|विज़ुअलाइज़ेशन|प्लेलिस्ट संपादक|मीडिया लाइब्रेरी|एल्बम कवर",
}
_TITLES = {
    code: dict(zip(_LABELS["en"].split("|"), labels.split("|"), strict=True))
    for code, labels in _LABELS.items()
}


def title(w, label):
    return _TITLES[w.s["lang"]].get(label, w.t(label))


def style_popup(menu, panel):
    """Keep the original compact popup spacing, including nested menus."""
    bg, selected, text = (panel.w.colors or ("#7f8795", "#1c3d7d", "#ffffff"))[:3]
    ink = contrast(bg, text) if panel.w.colors else text
    active = contrast(selected, text)
    z = panel.scale
    right = 60 if isinstance(menu, _Popup) and menu.label == "View" else 17
    menu.setStyleSheet(f"""
        QMenu {{
            background: {bg}; color: {ink}; padding: 1px; border-radius: 0;
            border: 1px solid #e3e5e9; border-bottom-color: #3c4656; border-right-color: #3c4656;
            font: {round(12 * z)}px "Liberation Sans";
        }}
        QMenu::item {{ padding: {round(3 * z)}px {round(right * z)}px {round(3 * z)}px {round(15 * z)}px; border-radius: 0; }}
        QMenu::item:selected {{ background: {selected}; color: {active}; }}
        QMenu::item:disabled {{ color: {QColor(ink).darker(125).name()}; }}
        QMenu::separator {{ background: #d7dce5; height: 1px; margin: {round(2 * z)}px 2px; }}
    """)


def _highlight(p, rect, down):
    # Three fixed-height slices keep the corners intact on translated menus.
    sheet = "window/menu_elements.png"
    y = 40 if down else 20
    blit(p, sheet, rect.x(), 18, 31, y, 4, 16)
    blit(p, sheet, rect.x() + 4, 18, 35, y, 44, 16, dw=rect.width() - 7)
    blit(p, sheet, rect.right() - 2, 18, 79, y, 3, 16)


def _bar_ink(groups, background, original, native):
    # The bitmap stripe changes under the pointer. Keep the profile's color
    # when it reads clearly against that particular patch of the gradient.
    bg = color(groups, "Menubar", background)
    ink = contrast(bg, original)
    if not native:
        # Antialiasing reduces contrast on fine stems. Aim for 7:1 here.
        paper, text = luminance(bg) + 0.05, luminance(ink) + 0.05
        if max(paper, text) < 7 * min(paper, text):
            return "#ffffff" if text > paper else "#000000"
    return ink


def _fit_font(p, text, zoom, available, *, caption=False):
    font = QFont("Liberation Sans")
    font.setHintingPreference(QFont.HintingPreference.PreferFullHinting)
    font.setPixelSize(max(1, round((7.5 if caption else 11.5) * zoom)))
    if caption:
        font.setBold(True)
        font.setStretch(88)
    p.setFont(font)
    width = p.fontMetrics().horizontalAdvance(text)
    if width and width > available:
        font.setStretch(max(1, int((font.stretch() or 100) * available / width)))
        p.setFont(font)


def draw_caption(p, rect, text, ink):
    """Fit the small silver button label to its native ink box in device pixels."""
    z = p.deviceTransform().m11()
    p.save()
    p.scale(1 / z, 1 / z)
    _fit_font(p, text, z, rect.width() * z, caption=True)
    metrics = p.fontMetrics()
    middle = QRectF(rect).center() * z
    x = round(middle.x() - metrics.horizontalAdvance(text) / 2)
    y = round(middle.y() + metrics.capHeight() / 2)
    p.setPen(QColor(ink))
    p.drawText(x, y, text)
    p.restore()


def _heading(p, rect, text, ink, english):
    # The skin's one-pixel strokes blur when resampled. Draw hinted glyphs
    # directly at the display resolution, keeping the skin's original hit boxes.
    z = p.deviceTransform().m11()
    p.save()
    p.scale(1 / z, 1 / z)
    bounds = QRect(
        round(rect.x() * z),
        round(rect.y() * z),
        round(rect.width() * z),
        round(rect.height() * z),
    )
    _fit_font(p, text, z, bounds.width() - 2)
    p.setPen(QColor(ink))
    flags = Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextSingleLine
    if english:
        # View uses Alt+I. Other English headings use their first letter.
        text = "V&iew" if text == "View" else "&" + text
        flags |= Qt.TextFlag.TextShowMnemonic
    p.drawText(bounds, flags, text)
    p.restore()


def draw_bar(panel):
    if panel.shaded:
        return
    p, w = panel.p, panel.logical_width
    p.save()
    sheet = "player/menubar.png"
    blit(p, sheet, 0, 18, 0, 0, 5, 17)
    blit(p, sheet, 5, 18, 5, 0, 5, 17, dw=w - 50)
    blit(p, sheet, w - 45, 18, 75, 0, 45, 17)
    original = color(p.modern_groups, "MenubarText", "#000000")
    native = p.deviceTransform().m11() == 1
    ink = _bar_ink(p.modern_groups, "#eaeaef", original, native)
    if panel.key == "main":
        blit(p, sheet, w - 45, 18, 25, 0, 45, 17)
        if native and ink == original:
            blit(p, sheet, w - 45, 18, 125, 0, 45, 17)
        else:
            draw_caption(p, QRect(w - 43, 26, 39, 5), "VIDEO/VIS", ink)
    names = BARS[panel.key]
    available = w - (46 if panel.key == "main" else 2)
    english = panel.s["lang"] == "en"
    if english:
        labels = names
        widths = [pix("window/menu/" + name.lower() + ".png").width() for name in names]
    else:
        labels = [title(panel.w, name) for name in names]
        font = QFont("Liberation Sans")
        font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        font.setPixelSize(11)
        metrics = QFontMetricsF(font)
        widths = [ceil(metrics.horizontalAdvance(text)) for text in labels]
        pad = max(4, min(15, (available - sum(widths)) // len(names)))
        widths = [width + pad for width in widths]
    scale = min(1.0, available / sum(widths))
    active = getattr(panel, "open_heading", None) or panel.down
    x = 1
    for name, text, width in zip(names, labels, widths):
        key = "Menu:" + name
        rect = QRect(x, 18, int(width * scale), 16)
        panel.control(key, *rect.getRect(), partial(open_menu, panel, name))
        foreground = ink
        if key == (active or panel.hover):
            _highlight(p, rect, key == active)
            bg = "#b9bfcb" if key == active else "#efeff2"
            foreground = _bar_ink(p.modern_groups, bg, original, native)
        if english and native and foreground == original and width == rect.width():
            blit(p, "window/menu/" + name.lower() + ".png", x, 18)
        else:
            _heading(p, rect, text, foreground, english)
        x += rect.width()
    p.restore()


def _file(panel, menu):
    w = panel.w
    if panel.key != "library":
        w.fill(
            menu,
            [
                ("Open files", lambda: w.files(True), "Ctrl+O"),
                ("Open folder", lambda: w.folder(True), "Shift+L"),
                ("Open URL", w.url, "Ctrl+L"),
                None,
            ],
        )
        w.fill(menu.addMenu(w.t("Add")), [("Files", w.files), ("Folder", w.folder)])
    if panel.key != "playlist":
        w.library_import_menu(menu)
        w.fill(menu, [("Watched folders", w.watch_folders)])
    if w.src and not web(w.src):
        label = w.t("File info")
        if not w.art.art.isNull():
            label = title(w, "Album Art") + " · " + label
        menu.addAction(label + "…", lambda: w.edit_tags(w.src))
    w.fill(
        menu,
        [
            None,
            ("New playlist", w.prompt_playlist, "Ctrl+N"),
            ("Open playlist", w.open_list),
            ("Import playlists", w.choose_playlists),
        ],
    )
    if panel.key == "playlist":
        w.fill(
            menu,
            [
                ("Save playlist", partial(panel.command, "Ctrl+S"), "Ctrl+S"),
                ("Save queue as playlist", lambda: w.prompt_playlist(w.queue)),
            ],
        )
        if w.s["playlists"]:
            lists = menu.addMenu(w.t("Playlists"))
            for name in w.s["playlists"]:
                lists.addAction(name.replace("&", "&&"), partial(panel.load, name))
    elif panel.key == "library":
        w.fill(menu, [("Save playlist", w.export, "Ctrl+S")])
    else:
        w.fill(menu, [None, ("Quit", w.exit_app, "Ctrl+Q")])


def _play(panel, menu):
    w = panel.w
    w.fill(
        menu,
        [
            ("Previous", lambda: w.step(-1), "Z"),
            ("Pause" if w.engine.state == "Playing" else "Play", w.toggle, "Space"),
            ("Stop", w.engine.stop, "V"),
            ("Next", lambda: w.step(1), "B"),
            None,
            ("Shuffle", w.shuffle_click, "S", w.s["shuffle"]),
            ("Repeat", w.cycle, "R", w.s["repeat"] != "None"),
            None,
            ("Jump to track", w.jump, "J"),
            *w.playback_commands(),
        ],
    )


def _options(panel, menu):
    from classic import fill_skins

    w, desk = panel.w, panel.desk
    fill_skins(w, menu.addMenu(w.t("Skins") + "\tCtrl+Alt+W"))
    desk.layout_menu(menu.addMenu(w.t("Layouts")))
    desk.scale_menu(menu.addMenu(w.t("Scale")))
    w.colors_menu(menu)
    w.transparency_menu(menu)
    menu.addSeparator()
    w.add_on_top(menu)
    w.fill(menu, [("Compact mode", w.toggle_compact, "Ctrl+W", panel.shaded)])
    if w.s["skin_floating"]:
        w.fill(menu, [("Dock all", desk.dock, "Ctrl+Shift+D")])
    w.fill(menu, [None, ("Settings", w.preferences, "Ctrl+P")])


def _view(panel, menu):
    from classic import action

    w, desk = panel.w, panel.desk

    def module(key, name, shortcut=""):
        checked = not desk.main_hidden if key == "main" else key in w.s["skin_panels"]
        label = title(w, name) + ("\t" + shortcut if shortcut else "")
        action(
            menu,
            label,
            desk.toggle_equalizer if key == "eq" else partial(desk.toggle, key),
            checked,
        )

    main = desk.panels["main"]
    video = w.inline_video or (main.expanded and main.video_page)
    module("playlist", "Playlist Editor", "Alt+E")
    action(menu, w.t("Video") + "\tAlt+V", w.toggle_video, video or w.video_visible())
    module("library", "Media Library", "Alt+L")
    import modern_presets
    import modern_vis
    from modern_tools import album

    label = title(w, "Visualizations") + "\tCtrl+Shift+K"
    modes = menu.addMenu(label)
    showing = bool((main.expanded and not video) or main.visual_window)
    modes.menuAction().setCheckable(True)
    modes.menuAction().setChecked(showing)
    action(modes, label, partial(toggle_visuals, main), showing)
    modes.addSeparator()
    for name in modern_vis.MODES:
        action(modes, w.t(name), partial(show_visuals, main, name), modern_vis.mode(main) == name)
    modern_presets.add_menus(main, modes)
    module("eq", "Equalizer", "Alt+G")
    action(
        menu,
        title(w, "Album Art") + "\tAlt+A",
        partial(album, w),
        bool(getattr(w, "album_window", None)),
    )
    if web(w.src or ""):
        import modern_station

        action(
            menu,
            modern_station.title(w),
            partial(modern_station.toggle, w),
            bool(getattr(w, "station_info", None)),
        )
    if panel.key == "library":
        menu.addSeparator()
        module("main", "Main window", "Alt+W")
        module("thinger", "Thinger")
        w.fill(
            menu,
            [
                None,
                ("Playlists", partial(w.show_collection, "Playlists"), "Alt+P"),
                ("History", partial(w.show_collection, "History"), "Ctrl+H"),
                ("Columns", w.choose_columns),
            ],
        )


def show_visuals(main, name=None):
    import modern_vis

    if main.visual_window and name:
        # A preset change in the pop-out must leave the video drawer and
        # player visibility alone, including changes made by the timer.
        modern_vis.select(main, name)
        return
    if main.desk.main_hidden:
        main.desk.toggle_main()
    if not main.expanded and not main.visual_window:
        if main.shaded:
            main.desk.shade("main")
        if not main.expanded:
            main.toggle_drawer()
    if main.video_page or main.w.inline_video:
        modern_vis.show_video(main, False)
    if name:
        modern_vis.select(main, name)


def toggle_visuals(main):
    if main.visual_window:
        main.visual_window.close()
    elif main.expanded and not main.video_page and not main.desk.main_hidden:
        main.toggle_drawer()
    else:
        show_visuals(main)


def _playlist(panel, menu):
    w = panel.w
    items = [
        ("Select all", partial(panel.command, "Ctrl+A"), "Ctrl+A"),
        ("Invert selection", partial(panel.command, "Ctrl+I"), "Ctrl+I"),
        ("Select none", lambda: panel.select([])),
    ]
    if panel.valid():
        items.append(None)
        for key in ("Alt+Up", "Alt+Down", "Ctrl+Alt+Home", "Ctrl+Alt+End", "Ctrl+Del", "Del"):
            items.append((w.keys[key][0], partial(panel.command, key), key))
    items.extend(
        [
            None,
            *w.review_actions(queue=True),
            ("Clear", lambda: w.confirm_removal(range(len(w.queue)), "Clear", queue=True)),
        ]
    )
    w.fill(menu, items)


def _sort(panel, menu):
    w = panel.w
    w.fill(
        menu,
        [
            ("Display title", partial(w.sort_entries, "title", queue=True)),
            ("Filename", partial(w.sort_entries, "name", queue=True)),
            ("Folder and filename", partial(w.sort_entries, "path", queue=True)),
            None,
            ("Reverse order", partial(panel.command, "Ctrl+R"), "Ctrl+R"),
            ("Randomize order", partial(panel.command, "Ctrl+Shift+R"), "Ctrl+Shift+R"),
        ],
    )


def _help(panel, menu):
    from modern import about

    panel.w.fill(menu, [("Shortcuts", panel.w.help, "F1")])
    menu.addAction("LinuxWinamp…", partial(about, panel))


_MENUS = {
    "File": _file,
    "Play": _play,
    "Options": _options,
    "View": _view,
    "Playlist": _playlist,
    "Sort": _sort,
    "Help": _help,
}


class _Popup(QMenu):
    """Move between painted headings, keeping native submenu navigation."""

    def __init__(self, panel, label):
        super().__init__(title(panel.w, label), panel.window())
        self.panel = panel
        self.label = label
        self.next_label = None
        self.keyboard = False

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.label == "View":
            # Keep the checkmarks in their own column on both reading directions.
            x = round(23 * self.panel.scale)
            if self.isRightToLeft():
                x = self.width() - 1 - x
            with QPainter(self) as p:
                p.fillRect(x, 2, 1, self.height() - 4, QColor(255, 255, 255, 115))

    def keyPressEvent(self, event):
        key = event.key()
        active = self.activeAction()
        right = key == Qt.Key.Key_Right
        if key == Qt.Key.Key_Left or (right and not (active and active.menu())):
            labels = BARS[self.panel.key]
            self.next_label = labels[
                (labels.index(self.label) + (1 if right else -1)) % len(labels)
            ]
            self.keyboard = True
            self.close()
            return
        super().keyPressEvent(event)

    def mouseMoveEvent(self, event):
        if self.rect().contains(event.position().toPoint()):
            return super().mouseMoveEvent(event)
        local = self.panel.mapFromGlobal(event.globalPosition().toPoint())
        z = self.panel.scale
        name = self.panel.hit(QPoint(int(local.x() / z), int(local.y() / z)))
        if (
            name
            and name.startswith("Menu:")
            and name[5:] in BARS[self.panel.key]
            and name[5:] != self.label
        ):
            self.next_label = name[5:]
            self.close()
            return
        super().mouseMoveEvent(event)


def open_menu(panel, label="File", *, keyboard=False):
    while label in BARS.get(panel.key, ()) and panel.isVisible() and not panel.shaded:
        control = panel.controls.get("Menu:" + label)
        if not control:
            return
        rect = control[0]
        anchor = panel.mapToGlobal(QPoint(rect.left(), rect.bottom() + 1) * panel.scale)
        menu = _Popup(panel, label)
        _MENUS[label](panel, menu)
        # Setting an active submenu here opens it immediately in Qt, which
        # would trap the next Left/Right key inside Options or Library.
        if keyboard and not menu.actions()[0].menu():
            menu.setActiveAction(menu.actions()[0])
        panel.open_heading = "Menu:" + label
        panel.update()
        try:
            panel.w.exec_menu(menu, anchor)
        finally:
            panel.open_heading = None
            panel.update()
        label, keyboard = menu.next_label, menu.keyboard


def accelerator(desk, key):
    """Native menu mnemonics on the focused Modern window."""
    if key == "Ctrl+Shift+K":
        toggle_visuals(desk.panels["main"])
        return True
    if key == "Alt+A":
        from modern_tools import album

        album(desk.w)
        return True
    panel = desk.panels[desk.menu_key(desk.focus_key())]
    name = {
        "Alt+I": "View",
        "Alt+O": "Options",
        "Alt+P": "Playlist" if panel.key == "playlist" else "Play",
        "Alt+S": "Sort",
        "Alt+H": "Help",
    }.get(key)
    if name and name in BARS.get(panel.key, ()) and not panel.shaded:
        open_menu(panel, name, keyboard=True)
        return True
    return False
