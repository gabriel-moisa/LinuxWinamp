"""Menus for the built-in silver player, playlist editor and media library."""

from functools import partial
from math import ceil

from PyQt6.QtCore import QPoint, QRect, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient
from PyQt6.QtWidgets import QMenu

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


def draw_bar(panel):
    if panel.shaded:
        return
    p = panel.p
    p.save()
    strip = QRect(2, 13, panel.logical_width - 4, 12)
    p.setClipRect(strip, Qt.ClipOperation.IntersectClip)
    silver = QLinearGradient(0, 13, 0, 25)
    for pos, color in ((0, "#c2c8d3"), (0.32, "#e4e6ed"), (0.9, "#fafaff"), (1, "#9aa1ae")):
        silver.setColorAt(pos, QColor(color))
    p.fillRect(strip, silver)
    font = QFont("Liberation Sans")
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    font.setPixelSize(9)
    p.setFont(font)
    p.setPen(QColor("#111620"))
    metrics = QFontMetricsF(font)
    names = BARS[panel.key]
    texts = [title(panel.w, name) for name in names]
    widths = [ceil(metrics.horizontalAdvance(text)) for text in texts]
    # Fallback fonts can be much wider than the intended UI typeface.
    # Reduce padding before fitting glyphs, and keep each full label clickable.
    pad = max(3, min(11, (strip.width() - sum(widths)) // len(names)))
    total = sum(widths) + pad * len(names)
    scale = min(1.0, strip.width() / total)
    x = strip.x()
    for name, text, advance in zip(names, texts, widths):
        width = int((advance + pad) * scale)
        rect = QRect(x, strip.top(), width, strip.height())
        panel.control("Menu:" + name, *rect.getRect(), partial(open_menu, panel, name))
        p.save()
        p.translate(x, strip.top())
        p.scale(scale, 1)
        p.drawText(QRect(0, 0, advance + pad, strip.height()), Qt.AlignmentFlag.AlignCenter, text)
        p.restore()
        x += width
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
        action(menu, label, partial(desk.toggle, key), checked)

    module("playlist", "Playlist Editor", "Alt+E")
    if w.video_seen:
        action(menu, w.t("Video") + "\tAlt+V", w.toggle_video, w.inline_video or w.video_visible())
    module("library", "Media Library", "Alt+L")
    modes = menu.addMenu(title(w, "Visualizations"))
    main = desk.panels["main"]
    action(modes, title(w, "Visualizations"), main.toggle_drawer, main.expanded)
    modes.addSeparator()
    for name, waveform in (("Spectrum", False), ("Waveform", True)):
        action(
            modes,
            w.t(name),
            lambda target=waveform: w.toggle_visual() if w.scope.waveform != target else None,
            w.scope.waveform == waveform,
        )
    module("eq", "Equalizer", "Alt+G")
    if w.src and not web(w.src):
        label = w.t("File info")
        if not w.art.art.isNull():
            label = title(w, "Album Art") + " · " + label
        action(menu, label + "…", lambda: w.edit_tags(w.src))
    menu.addSeparator()
    module("main", "Main window", "Alt+W")
    module("thinger", "Thinger")
    if panel.key == "library":
        w.fill(
            menu,
            [
                None,
                ("Playlists", partial(w.show_collection, "Playlists"), "Alt+P"),
                ("History", partial(w.show_collection, "History"), "Ctrl+H"),
                ("Columns", w.choose_columns),
            ],
        )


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
    panel.w.fill(menu, [("Shortcuts", panel.w.help, "F1")])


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
        panel.w.exec_menu(menu, anchor)
        label, keyboard = menu.next_label, menu.keyboard
