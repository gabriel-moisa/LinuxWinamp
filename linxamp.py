#!/usr/bin/python3
"""LinxAmp for Linux."""

import gettext
import os
import random
import re
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from time import time

import launcher

if __name__ == "__main__" and sys.argv[1:2] == ["--preview"]:
    launcher.use_preview()
    del sys.argv[1]

# Handle command-line setup and queries without starting the GUI or decoder.
if (
    __name__ == "__main__"
    and len(sys.argv) == 2
    and sys.argv[1]
    in ("--version", "--help", "-h", "--status", "--enable-tray-click", "--disable-tray-click")
):
    sys.exit(launcher.cli_info(sys.argv[1], Path(__file__).resolve()))

from dbus import DBusException

import desktop

if __name__ == "__main__":
    try:
        if sys.argv[1:2] and sys.argv[1] in (
            "--backup-profile",
            "--restore-profile",
            "--diagnostics",
        ):
            import maintenance

            sys.exit(maintenance.run(sys.argv[1:]))
        if sys.argv[1:2] == ["--device"]:
            import device_tools

            sys.exit(device_tools.run(sys.argv[2:]))
        if sys.argv[1:2] == ["--network"]:
            import network_tools

            sys.exit(network_tools.run(sys.argv[2:]))
        if sys.argv[1:2] == ["--library-tools"]:
            import music_tools

            sys.exit(music_tools.run(sys.argv[2:]))
        if sys.argv[1:2] == ["--direct-pcm"]:
            from sound_tools import direct_pcm

            direct_pcm(sys.argv[2:])
        launch = desktop.launch_request(sys.argv[1:])
    except ImportError as err:
        sys.exit(f"LinxAmp — missing optional dependency · {err.name}")
    except KeyError as err:
        sys.exit(f"LinxAmp — missing setting or response field · {err}")
    except subprocess.SubprocessError:
        sys.exit("LinxAmp — external tool failed")
    except DBusException as err:
        sys.exit(f"LinxAmp — D-Bus · {err}")
    except (OSError, ValueError, OverflowError) as err:
        sys.exit(f"LinxAmp — {err}")
    if launch is None:
        sys.exit(0)
    if not launcher.PREVIEW and Path(__file__).resolve().with_name("install_deps.py").is_file():
        from install_deps import upgrade_launchers

        upgrade_launchers()

from PyQt6.QtCore import (
    QEvent,
    QItemSelection,
    QItemSelectionModel,
    QLocale,
    QPoint,
    QSignalBlocker,
    QSize,
    Qt,
    QThreadPool,
    QTimer,
    qVersion,
)
from PyQt6.QtGui import QCursor, QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

import keyboard_navigation
import themes
from association_dialog import show_associations
from classic import Classic, fill_skins
from columns import COLUMNS, COUNTRY_TAG, DEFAULT_COLUMNS, STATISTICS, field_value, visible_fields
from columns import FIELDS as COLUMN_KEYS
from conversion import Conversion
from dialogs import PlayerDialog
from eq_dialog import EqualizerDialog
from global_keys import GlobalKeys
from jump import JumpDialog
from languages import LANGS
from library import LibraryBar
from library_meta import format_title
from linux_session import platforms
from media import (
    AUDIO,
    DEMO,
    LISTS,
    ROOT,
    VIDEO,
    ext,
    metadata,
    web,
)
from player import Player, clock, search_key
from playlist_editor import PlaylistEditor
from playlists import (
    WRITABLE,
    PlaylistWriter,
    music_folder,
    music_location,
    playlist_stem,
    valid_stream,
)
from replaygain import OPTIONS as GAIN_OPTIONS
from skin import Skin
from state import PlaylistImport, config_path
from tag_dialog import BatchTagDialog, CoverChoice
from tag_editor import EDITABLE, FIELDS, TagWriter, signature
from tray import TRAY_GRACE_MS, Indicator, create_tray, watch_native_tray
from video_tools import VideoControls, video_fields
from watch_dialog import WatchDialog
from watched import WatchController
from widgets import (
    DARK,
    LIGHT,
    Art,
    CaptionButton,
    ClockLabel,
    Elided,
    Glass,
    Playlist,
    Scope,
    Slider,
    Video,
    box,
    icon,
    label,
    rendered_icon,
    stylesheet,
)


class Window(PlaylistEditor, Player):
    def __init__(self, name=None):
        super().__init__()
        self.setWindowTitle(launcher.APP_TITLE)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        available = self.screen().availableGeometry()
        width, height = self.s["window_size"] or (902, 700)
        self.resize(min(width, available.width() - 32), min(height, available.height() - 52))
        self.setAcceptDrops(True)
        self.wayland = QApplication.platformName().startswith("wayland")
        self.pending_restore = None
        self.keyboard_input = False
        self.player_exposed = self.video_exposed = True
        self.desk = None
        self.transparency = self.s["transparency"]
        self.colors = themes.available(self.s).get(self.s["color_theme"])
        self.compact = False
        self.waiting_search = False
        self.pending_search_key = None
        self.pending_table_position = None
        self.sorted_by = None
        self.large_size = self.size()
        self.convert_job = None
        self.batch_converter = None
        self.jump_dialog = None
        self.request_dialog = None
        self.equalizer = None
        self.in_tray = False
        self.restore_video = False
        self.pending_frames = set()
        self.dialog_timer = QTimer(self)
        self.dialog_timer.setSingleShot(True)
        self.dialog_timer.timeout.connect(self.reveal_dialogs)
        self.shutting_down = False
        self.export_job = None
        self.import_job = None
        self.tag_jobs = {}
        self.notice = QTimer(self)
        self.notice.setSingleShot(True)
        self.notice.timeout.connect(self.clear_notice)
        self.notice_text = ""
        self.art_pool = QThreadPool(self)
        self.art_pool.setMaxThreadCount(2)
        self.video = Video()
        self.video.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.video.customContextMenuRequested.connect(self.video_menu)
        self.video_seen = False
        self.inline_video = False
        self.video_controls = VideoControls(self)
        self.settings = desktop.DesktopTheme(self.system_changed)
        hints = QApplication.styleHints()
        if self.settings.dark is None and hasattr(hints, "colorSchemeChanged"):
            hints.colorSchemeChanged.connect(self.system_changed)
        self.tray_menu = QMenu(self)
        self.tray = create_tray(self)
        self.tray_check = None
        if isinstance(self.tray, QSystemTrayIcon) and (
            self.wayland or QApplication.platformName() == "xcb"
        ):
            self.tray_check = watch_native_tray(self, self.tray)
        self.info()
        self.restore_metadata()
        if name:
            self.mpris = desktop.Mpris(name, self)
        self.build()
        if self.s["maximized"] and not self.desk:
            self.setWindowState(Qt.WindowState.WindowMaximized)
        self.shortcuts()
        self.global_keys = GlobalKeys(self)
        self.engine.visual.connect(self.visual)
        self.engine.levels.connect(self.stereo_levels)
        self.engine.stereo_frame.connect(self.stereo_frame)
        self.engine.frame.connect(self.show_frame)
        self.engine.stopped.connect(self.reset_video)
        self.engine.output_changed.connect(self.dirty)
        self.engine.output_notice.connect(lambda message: self.show_notice(self.t(message)))
        from podcast_dialog import Podcasts
        from portable_dialog import Portable

        self.podcasts = Podcasts(self)
        self.portable = Portable(self)
        self.watcher = WatchController(self)
        self.sync()
        if self.state_writer.store.recovered:
            self.show_notice(self.t("Restored the backup session"))
        elif self.state_writer.store.damaged:
            self.show_notice(self.t("Unreadable settings. Using defaults."))

    def playback_finished(self):
        self.podcasts.finished()
        self.finish()

    def clear_notice(self):
        self.count.show_text(self.totals)
        if self.desk:
            self.desk.sync()

    def show_notice(self, message):
        self.notice_text = message
        self.count.show_text(message)
        self.notice.start(10000)
        if self.desk:
            self.desk.sync()

    def system_dark(self):
        if self.settings.dark is not None:
            return self.settings.dark
        hints = QApplication.styleHints()
        if hasattr(hints, "colorScheme") and hints.colorScheme() != Qt.ColorScheme.Unknown:
            return hints.colorScheme() == Qt.ColorScheme.Dark
        # Qt 6.4 (including Xubuntu 24.04) predates colorScheme().
        return QApplication.palette().window().color().lightness() < 128

    @property
    def effective_transparency(self):
        if not self.settings.composited and QApplication.platformName() == "xcb":
            return 0
        return self.transparency

    def system_changed(self):
        if self.shutting_down:
            return
        self.preview_transparency(self.transparency)
        if self.s["theme"] == "System":
            self.apply_theme()

    def dark_theme(self):
        theme = self.s["theme"]
        return theme == "Dark" or theme == "System" and self.system_dark()

    def apply_theme(self):
        # A desktop palette change needs no new widgets or file reads. In
        # Classic mode only the hidden modern window follows the base theme.
        glass = self.desk.root if self.desk else self.centralWidget()
        dark = self.dark_theme()
        if glass is None or glass.dark == dark:
            return
        glass.dark = dark
        glass.background = None
        if not self.desk and not self.colors:
            self.preview_colors(None)

    def skins_menu(self, *, keyboard=False):
        key = self.desk.menu_key() if self.desk else None
        menu = QMenu(self.desk.panels[key].window() if self.desk else self)
        fill_skins(self, menu)
        if self.desk:
            self.exec_menu(menu, self.desk.menu_point(key) if keyboard else None)
        else:
            self.exec_menu(menu, self.skins_btn)

    def open_items(self, items, *, startup=False, action=""):
        if action:
            return self.add(
                items,
                autoplay=action in ("play", "enqueue-play"),
                replace=action == "play",
                insert=action == "insert",
            )
        if len(items) == 1 and not web(items[0]) and items[0].lower().endswith((".wsz", ".wal")):
            self.set_skin(items[0])
            # A skin opened explicitly on first launch supplies its own palette.
            if startup and self.state_writer.store.fresh and self.s["skin"] == items[0]:
                self.set_colors("")
            return
        super().open_items(items)

    def set_skin(self, path, *, startup=False):
        if path:
            try:
                skin = Skin(path)
            except ValueError as error:
                message = f"{self.t('Invalid skin')} · {Path(path).name} ({self.t(str(error))})"
                if startup:
                    self.s["skin"] = ""
                    self.show_notice(message)
                else:
                    QMessageBox.warning(self, self.t("Skins"), message)
                return
            if self.compact:
                self.toggle_compact()
            if self.inline_video and path != self.s["skin"]:
                self.show_video()
            self.s["skin"] = path
            with self.changing_size():
                opening = self.desk is None
                if self.desk:
                    self.desk.skin = skin
                else:
                    self.desk = Classic(self, skin)
                    if startup:
                        self.desk.maximized = self.s["maximized"]
                self.desk.update_colors(arrange=True)
                if opening:
                    self.desk.restore_positions()
        elif self.desk:
            if self.inline_video:
                self.show_video()
            desk, self.desk = self.desk, None
            desk.restore()
            self.preview_colors(self.colors)
        self.s["skin"] = path
        if not startup:
            self.dirty()
        self.sync()

    def build(self):
        QApplication.instance().setLayoutDirection(
            Qt.LayoutDirection.RightToLeft
            if self.s["lang"] == "ar"
            else Qt.LayoutDirection.LeftToRight
        )
        if hasattr(self, "table"):
            self.apply_theme()
            self.translate_controls()
            if self.s["skin"] != (self.desk.skin.path if self.desk else ""):
                self.set_skin(self.s["skin"], startup=True)
            return
        dark = self.dark_theme()
        self.c = (
            themes.palette(self.colors, DARK, LIGHT) if self.colors else DARK if dark else LIGHT
        )
        style = stylesheet(self.c)
        if QApplication.instance().styleSheet() != style:
            QApplication.instance().setStyleSheet(style)
        root = Glass(dark, self.effective_transparency)
        root.colors = self.colors
        root.setObjectName("main")
        self.setCentralWidget(root)
        frame = box(root, True, 0)
        self.caption = QWidget()
        self.caption.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.caption.setMouseTracking(True)
        frame.addWidget(self.caption)
        top = box(self.caption, gap=5)
        logo = self.logo = QPushButton()
        logo.setObjectName("icon")
        logo.setIcon(self.windowIcon())
        logo.setIconSize(QSize(25, 25))
        logo.setFixedSize(30, 34)
        logo.clicked.connect(lambda: self.window_menu())
        top.addWidget(logo)
        top.addWidget(label("LinxAmp", "brand"))
        top.addStretch()
        self.add_btn = self.button("plus", "Add", self.add_menu, True)
        top.addWidget(self.add_btn)
        self.eq_btn = self.button("sliders-vertical", "Equalizer", self.eq_dialog, True)
        top.addWidget(self.eq_btn)
        self.skins_btn = self.button("panels-top-left", "Skins", self.skins_menu)
        top.addWidget(self.skins_btn)
        self.compact_btn = self.button(
            "maximize-2" if self.compact else "minimize-2", "Compact mode", self.toggle_compact
        )
        top.addWidget(self.compact_btn)
        top.addWidget(self.button("settings", "Settings", self.preferences))
        self.menu_btn = self.button("menu", "Menu", self.main_menu)
        top.addWidget(self.menu_btn)
        top.addSpacing(7)
        commands = box(gap=0)
        self.minimize_btn = CaptionButton("minimize", self.showMinimized)
        self.zoom_btn = CaptionButton("maximize", self.zoom)
        self.close_btn = CaptionButton("close", self.close)
        for btn in (self.minimize_btn, self.zoom_btn, self.close_btn):
            commands.addWidget(btn)
        top.addLayout(commands)
        layout = box(vertical=True, gap=13)
        layout.setContentsMargins(16, 0, 16, 16)
        frame.addLayout(layout, 1)
        player = QFrame()
        player.setObjectName("card")
        layout.addWidget(player)
        card = box(player, True, 10, 19)
        head = box(gap=17)
        self.art = Art(self.art_pool, share=bool(self.mpris))
        if self.mpris:
            self.art.published.connect(self.mpris.sync)
        self.art.load(self.src)
        self.scope = Scope()
        self.scope.clicked.connect(self.toggle_visual)
        head.addWidget(self.art)
        details = box(vertical=True, gap=3)
        self.status = Elided("accent")
        self.title = Elided("title")
        self.artist = Elided("artist")
        self.audio_info = Elided("minor")
        details.addStretch()
        for item in (self.status, self.title, self.artist, self.audio_info):
            details.addWidget(item)
        details.addStretch()
        head.addLayout(details, 4)
        self.heart = self.button("heart", "Favorites", lambda: self.favorite(self.src))
        head.addWidget(self.heart)
        self.scope.live = self.engine.state != "Stopped"
        self.scope.waveform = self.s["waveform"]
        head.addWidget(self.scope, 3)
        card.addLayout(head)
        # A visible unparented scope creates a short-lived Wayland window.
        # Its pending activation can leave GNOME showing a busy cursor for 15 s.
        self.art.show()
        self.scope.setVisible(not self.compact)
        seek = box(gap=12)
        seek.setDirection(
            seek.Direction.RightToLeft if self.isRightToLeft() else seek.Direction.LeftToRight
        )
        self.elapsed = ClockLabel("0:00")
        self.elapsed.setObjectName("clock")
        self.elapsed.setCursor(Qt.CursorShape.PointingHandCursor)
        self.elapsed.clicked.connect(self.toggle_time)
        self.total = label("0:00", "clock")
        self.seek = Slider(0, 10000)
        self.seek.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.seek.setTracking(False)
        self.seek.valueChanged.connect(lambda v: self.engine.seek(v * self.engine.duration / 10000))
        self.seek.sliderMoved.connect(self.preview_seek)
        for item in (self.elapsed, self.seek, self.total):
            seek.addWidget(item)
        card.addLayout(seek)
        controls = box(gap=4)
        controls.setDirection(
            controls.Direction.RightToLeft
            if self.isRightToLeft()
            else controls.Direction.LeftToRight
        )
        left = box(gap=2)
        left.setDirection(controls.direction())
        self.shuffle = self.button(
            "shuffle", "Shuffle", lambda: self.option("shuffle", not self.s["shuffle"])
        )
        self.repeat = self.button("repeat", "Repeat", self.cycle)
        left.addWidget(self.shuffle)
        left.addWidget(self.repeat)
        self.video_button = self.button("monitor", "Video", self.show_video)
        left.addWidget(self.video_button)
        left.addStretch()
        controls.addLayout(left, 1)
        controls.addWidget(self.button("skip-back", "Previous", lambda: self.step(-1), size=22))
        self.play_btn = self.button("play", "Play", self.toggle, size=23)
        self.play_btn.setObjectName("play")
        self.play_btn.setFixedSize(50, 50)
        controls.addWidget(self.play_btn)
        controls.addWidget(self.button("skip-forward", "Next", lambda: self.step(1), size=22))
        controls.addWidget(self.button("square", "Stop", self.engine.stop, size=15))
        right = box(gap=4)
        right.setDirection(controls.direction())
        right.addStretch()
        self.mute = self.button("volume-2", "Mute", lambda: self.option("mute", not self.s["mute"]))
        self.volume = Slider(0, 100, self.s["volume"])
        self.volume.setFixedWidth(96)
        self.volume.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.volume.valueChanged.connect(self.set_volume)
        right.addWidget(self.mute)
        right.addWidget(self.volume)
        controls.addLayout(right, 1)
        card.addLayout(controls)

        self.content_layout = layout
        self.bottom = QFrame()
        self.bottom.setObjectName("card")
        layout.addWidget(self.bottom, 1)
        bottom = box(self.bottom, True, 7, 12)
        nav = box(gap=3)
        self.tabs = {}
        for key, image in [
            ("Queue", "list-music"),
            ("Library", "library"),
            ("Playlists", "list-end"),
            ("Favorites", "heart"),
            ("History", "history"),
        ]:
            btn = self.button(image, key, lambda k=key: self.switch(k), True)
            btn.setObjectName("tab")
            btn.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            btn.setMinimumWidth(38)
            self.tabs[key] = btn
            nav.addWidget(btn)
        nav.addStretch()
        self.search = QLineEdit()
        self.search.setMinimumWidth(94)
        self.search.setMaximumWidth(195)
        self.search_icon = self.search.addAction(
            icon("search", self.c["muted"]), QLineEdit.ActionPosition.LeadingPosition
        )
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh)
        self.search.returnPressed.connect(self.first_result)
        nav.addWidget(self.search, 1)
        self.columns_btn = self.button("columns", "Columns", self.choose_columns)
        nav.addWidget(self.columns_btn)
        nav.addWidget(self.button("ellipsis", "Sort", self.list_menu))
        bottom.addLayout(nav)
        self.fit_tabs()
        self.library_bar = LibraryBar(self)
        bottom.addWidget(self.library_bar)
        self.playlist_bar = QWidget()
        playlist_row = box(self.playlist_bar, gap=5)
        self.playlist_combo = QComboBox()
        self.playlist_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.playlist_combo.setMinimumContentsLength(8)
        self.playlist_combo.textActivated.connect(self.select_playlist)
        playlist_row.addWidget(self.playlist_combo, 1)
        self.country_combo = QComboBox()
        # Do not reserve a second combo before the first country index exists.
        self.country_combo.hide()
        self.country_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.country_combo.setMinimumContentsLength(5)
        self.country_combo.setMaxVisibleItems(12)
        self.country_combo.activated.connect(self.choose_country)
        self.country_options = None
        self.country_language = None
        playlist_row.addWidget(self.country_combo, 1)
        self.new_list = self.button("plus", "New playlist", self.prompt_playlist, True)
        playlist_row.addWidget(self.new_list)
        self.list_actions = []
        for image, key, action in [
            (
                "file-plus-2",
                "Add files to playlist",
                lambda: self.files(playlist=self.s["playlist"]),
            ),
            ("play", "Play", self.play_playlist),
            ("list-plus", "Add to queue", lambda: self.enqueue(self.visible)),
            ("ellipsis", "Settings", self.playlist_menu),
        ]:
            button = self.button(image, key, action)
            self.list_actions.append(button)
            playlist_row.addWidget(button)
        bottom.addWidget(self.playlist_bar)
        headers = [self.t(key) for key in COLUMNS.values()]
        self.table = Playlist(headers, self.c)
        table = self.table
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        table.customContextMenuRequested.connect(self.context_menu)
        table.dropped.connect(self.drop_rows)
        table.doubleClicked.connect(lambda index: self.play_selection(self.visible[index.row()]))
        table.verticalHeader().setDefaultSectionSize(38)
        header = table.horizontalHeader()
        # This header sorts columns, while selection is by row. Sharing the table
        # selection makes Qt check every selected cell whenever the header paints.
        header.setSelectionModel(QItemSelectionModel(table.model(), header))
        header.setHighlightSections(False)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        header.setSectionsClickable(True)
        header.sectionClicked.connect(self.sort)
        header.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        header.customContextMenuRequested.connect(lambda _: self.choose_columns())
        bottom.addWidget(table, 1)
        self.empty = label()
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bottom.addWidget(self.empty, 1)
        foot = box(gap=3)
        self.count = Elided("minor")
        foot.addWidget(self.count, 1)
        foot.addWidget(self.library_bar.picker, 2)
        foot.addWidget(self.button("folder-plus", "Folder", self.folder))
        foot.addWidget(self.button("save", "Save playlist", self.export))
        foot.addWidget(self.button("trash-2", "Remove", self.remove_selected))
        bottom.addLayout(foot)
        self.bottom.setVisible(not self.compact)
        self.describe_controls()
        self.build_tray()
        self.show_track()
        self.refresh()
        if self.s["skin"]:
            self.set_skin(self.s["skin"], startup=True)

    def describe_controls(self):
        self.logo.setAccessibleName(self.t("Menu"))
        self.minimize_btn.describe(self.t("Minimize"))
        self.update_caption()
        self.scope.setToolTip(self.t("Spectrum" if self.scope.waveform else "Waveform"))
        self.elapsed.setToolTip(self.t("Remaining time") + "  Ctrl+T")
        self.seek.setAccessibleName(self.t("Jump to time"))
        self.volume.setAccessibleName(self.t("Volume"))
        self.search.setPlaceholderText(self.t("Search"))
        self.search.setAccessibleName(self.t("Search"))
        self.playlist_combo.setAccessibleName(self.t("Playlists"))
        self.playlist_combo.setPlaceholderText(self.t("Playlists"))
        self.country_combo.setAccessibleName(self.t("All countries"))

    def translate_controls(self):
        # A language change keeps the live model, search results and native
        # window handles. In classic mode the modern root has no parent.
        for owner in (self, self.desk.root) if self.desk else (self,):
            for button in owner.findChildren(QPushButton):
                key = button.property("labelKey")
                if key:
                    button.setAccessibleName(self.t(key))
                    button.setToolTip(self.t(key))
        self.describe_controls()
        self.new_list.setText("" if self.country_options else "  " + self.t("New playlist"))
        if self.view == "Playlists":
            self.update_countries(self.collection(), self.search.text().strip())
        if self.view == "Library":
            self.library_bar.rebuild(self.collection())
        self.fit_tabs()
        self.table.setAccessibleName(self.t(self.view))
        self.table.model().unrated = self.t("Unrated")
        self.table.translate_headers([self.t(key) for key in COLUMNS.values()])
        self.list_labels()
        self.build_tray()
        if self.desk:
            for panel in self.desk.panels.values():
                panel.translate_title()
        if self.jump_dialog:
            self.jump_dialog.translate_controls()
        if self.equalizer:
            self.equalizer.translate_controls()
        self.show_track()
        self.sync()

    def fit_tabs(self):
        if not hasattr(self, "tabs"):
            return
        compact = self.width() < 610 + sum(
            btn.fontMetrics().horizontalAdvance(self.t(key))
            for btn, key in [(self.add_btn, "Add"), (self.eq_btn, "Equalizer")]
        )
        for btn, key in [(self.add_btn, "Add"), (self.eq_btn, "Equalizer")]:
            btn.setText("" if compact else "  " + self.t(key))
            btn.setMinimumWidth(36)
            btn.setMaximumWidth(36 if compact else btn.sizeHint().width())
        widths = {
            key: btn.fontMetrics().horizontalAdvance("  " + self.t(key)) + 50
            for key, btn in self.tabs.items()
        }
        narrow = sum(widths.values()) + 270 > (self.bottom.width() if self.desk else self.width())
        for key, btn in self.tabs.items():
            btn.setText("" if narrow else "  " + self.t(key))
            btn.setMaximumWidth(38 if narrow else widths[key])

    def moveEvent(self, event):
        super().moveEvent(event)
        if (
            getattr(self, "desk", None)
            and not self.shutting_down
            and self.isVisible()
            and QApplication.platformName() == "xcb"
        ):
            self.dirty()

    def autosave(self, *, wait=False):
        if self.desk:
            self.s["skin_positions"] = self.desk.positions()
        super().autosave(wait=wait)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.pending_restore = None
        self.fit_tabs()

    def button(self, image, key, fn, caption=False, size=18):
        btn = QPushButton("  " + self.t(key) if caption else "")
        btn.setProperty("iconSource", image)
        btn.setProperty("labelKey", key)
        btn.setObjectName("chip" if caption else "icon")
        btn.setToolTip(self.t(key))
        btn.setAccessibleName(self.t(key))
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setIcon(icon(image, self.c["text"]))
        btn.setIconSize(QSize(size, size))
        btn.setFixedHeight(34)
        if not caption:
            btn.setFixedWidth(36)
        btn.clicked.connect(lambda checked=False: fn())
        return btn

    def reset_video(self):
        self.inline_video = False
        self.video_seen = False
        self.restore_video = False
        self.video_controls.clear()
        keep = self.s["video_keep"] and self.video.isVisible() and not self.shutting_down
        self.video.reset(keep=keep)
        self.video_controls.sync()
        if self.desk:
            self.desk.panels["main"].video_page = False

    def track_changed(self):
        self.loop_points = (None, None)
        self.pending_position = None
        self.serial += 1
        if self.desk:
            self.desk.panels["main"].preset_wave = None
            self.desk.panels["main"].animation = None
        self.reset_video()
        self.scope.clear()
        self.art.load(self.src)
        self.show_track()
        self.draw_time(0, 0)

    def show_track(self):
        info = self.now_info()
        self.title.show_text(
            format_title(self.s, self.src, info) or info["title"] or self.t("Drop files here")
        )
        self.artist.show_text("  ·  ".join(filter(None, [info["artist"], info["album"]])))
        attrs = [info["fmt"]]
        if info.get("missing") and self.src:
            attrs.insert(0, self.t("File missing"))
        if info.get("bitrate"):
            attrs.append(f"{info['bitrate']} kbps")
        if info.get("rate"):
            attrs.append(f"{info['rate'] / 1000:g} kHz")
        deck = self.engine.current
        if deck and deck.src == self.src and self.s["replaygain"] != "Off":
            gain = deck.adjustment
            attrs.insert(1, f"RG {gain.applied:+.1f} dB · {self.t(gain.source)}")
        self.audio_info.show_text("   /   ".join(attrs))

    def player_visible(self):
        return self.player_exposed and self.isVisible() and not self.isMinimized()

    def video_visible(self):
        return self.video_exposed and self.video.isVisible() and not self.video.isMinimized()

    def visible_tools(self):
        tools = [self.video, *self.findChildren(PlayerDialog)]
        if self.desk:
            tools.extend(self.desk.panels.values())
        return [tool for tool in tools if tool.isWindow() and tool.isVisible()]

    def apply_on_top(self, widget):
        # Changing the QWidget flags would remap the window, losing its
        # position and potentially dismissing open tools. Keep its XID.
        handle = widget.windowHandle()
        hint = Qt.WindowType.WindowStaysOnTopHint
        if handle and bool(handle.flags() & hint) != self.s["always_on_top"]:
            handle.setFlag(hint, self.s["always_on_top"])

    def toggle_on_top(self):
        if QApplication.platformName() == "xcb":
            self.option("always_on_top", not self.s["always_on_top"])
            for widget in (self, *self.visible_tools()):
                self.apply_on_top(widget)

    def add_on_top(self, menu):
        available = QApplication.platformName() == "xcb"
        item = menu.addAction(self.t("Always on top") + ("" if available else " (X11)"))
        item.setEnabled(available)
        item.setCheckable(True)
        item.setChecked(available and self.s["always_on_top"])
        item.triggered.connect(self.toggle_on_top)

    def group_visible(self):
        if self.player_visible():
            return True
        if not self.wayland or self.in_tray or not self.isVisible() or self.isMinimized():
            return False
        # A dialog or a floating module can cover the entire player. Keep
        # the analyzer asleep, but let the tray hide the visible windows.
        return any(tool.windowHandle().isExposed() for tool in self.visible_tools())

    def update_show_action(self):
        hidden = self.desk and self.desk.main_hidden
        self.tray_show.setText(
            self.t("Hide" if not hidden and self.group_visible() else "Show player")
        )

    def update_visuals(self):
        visible = self.player_visible() and not self.compact
        stereo = False
        mode = "waveform" if self.scope.waveform else "spectrum"
        if self.desk:
            main = self.desk.panels["main"]
            from modern_shade import has_visual

            visible = (
                visible and not self.desk.main_hidden and (not main.shaded or has_visual(main))
            )
            detached = (
                main.visual_window
                and main.visual_window.isVisible()
                and not main.visual_window.isMinimized()
            )
            if main.modern:
                from modern_lcd import has_beat

                lcd = self.s["modern_lcd"]
                stereo = visible and (
                    lcd == "vu" or (not main.shaded and has_beat(main) and self.s["modern_beat"])
                )
                drawer = (
                    visible
                    and main.expanded
                    and not (self.inline_video or main.video_page or main.visual_window)
                )
                if drawer or detached:
                    effect = self.s["modern_effect"]
                    if effect in ("MilkDrop", "AVS"):
                        mode = "preset"
                    elif effect != "Spectrum":
                        # Only collect both streams when the LCD needs a waveform.
                        mode = "preset" if lcd == "sync" and self.scope.waveform else "spectrum"
                elif lcd != "sync":
                    mode = None
            if detached:
                visible = True
        self.engine.set_visual_mode(mode if visible else None, stereo)
        if self.inline_video:
            self.engine.set_video_visible(visible)
        self.video_controls.sync()
        if visible and not self.scope.live and not self.desk:
            self.scope.idle_preview(self.src, self.info())
        else:
            self.scope.cancel()

    def stereo_frame(self, channels):
        if self.desk:
            self.desk.panels["main"].preset_wave = channels
            if self.scope.waveform:
                self.scope.wave = [(l + r) / 2 for l, r in zip(*channels)]

    def stereo_levels(self, left, right):
        if self.desk:
            self.scope.stereo(left, right)
            self.desk.panels["main"].update_display("meters")

    def visual(self, bins, wave):
        self.record_playback()
        if self.scope.isVisible() or (self.desk and self.desk.visible()):
            self.scope.receive(bins, wave)
            if self.desk:
                self.desk.panels["main"].update_display("spectrum")

    def toggle_visual(self):
        self.scope.waveform = not self.scope.waveform
        self.option("waveform", self.scope.waveform)
        self.scope.setToolTip(self.t("Spectrum" if self.scope.waveform else "Waveform"))
        self.scope.update()

    def show_frame(self, image):
        self.record_playback()
        if not self.video_seen:
            self.video_seen = True
            self.video.setWindowTitle(self.info()["title"] + " — " + launcher.APP_TITLE)
            if not self.s["video_auto"]:
                self.engine.set_video_visible(self.video_visible())
                self.video_controls.sync()
            elif self.desk and self.desk.panels["main"].expanded:
                self.embed_video()
            elif self.in_tray:
                # First frame of a new source while the player is hidden.
                self.restore_video = True
                self.engine.set_video_visible(False)
            else:
                self.video.show()
            self.video_button.show()
            self.video_controls.sync()
        self.video.display(image)
        if self.inline_video:
            self.desk.panels["main"].update_display("drawer")

    def show_position(self, pos, duration):
        self.elapsed.setText(
            "−" + clock(max(0, duration - pos))
            if self.s["remaining_time"] and duration
            else clock(pos)
        )

    def preview_seek(self, value):
        duration = self.engine.duration
        self.show_position(value * duration / 10000, duration)

    def draw_time(self, pos, duration):
        if self.video_seen:
            self.video_controls.position(pos)
        # Disabling a dragged slider normally commits the pending position.
        # Never seek the old deck on stop or while switching to another track.
        if self.seek.isEnabled() != bool(duration):
            with QSignalBlocker(self.seek):
                self.seek.setEnabled(bool(duration))
        if not self.player_visible() and not (self.desk and self.desk.visible()):
            return
        if not self.seek.isSliderDown():
            with QSignalBlocker(self.seek):
                self.seek.setValue(round(10000 * pos / duration) if duration else 0)
            self.show_position(pos, duration)
        length = duration or self.info()["length"]
        self.total.setText(clock(length) if length else "–:––")
        if self.desk:
            self.desk.tick(pos, duration)

    def sync(self):
        state = self.engine.state
        playing = state == "Playing"
        caption = (
            "Stop after current"
            if self.stop_after and state != "Stopped"
            else (state if state != "Stopped" else "Ready")
        )
        if self.engine.fade_out_at is not None:
            caption = "Fade out and stop"
        status = self.t(caption)
        network = self.engine.network
        self.show_track()
        if playing and network and network.status and caption == "Playing":
            key, detail = network.status
            status = (self.t(key) + " " + detail).rstrip()
        self.status.show_text("●  " + status.upper())
        action = self.t("Pause" if playing else "Play")
        self.play_btn.setIcon(icon("pause" if playing else "play", self.c["ink"]))
        self.play_btn.setToolTip(action + "   Space")
        self.play_btn.setAccessibleName(action)
        self.tray_play.setText(action)
        self.tray.setToolTip(launcher.APP_TITLE + " — " + self.now_info()["title"])
        self.update_show_action()
        for btn, img, active in [
            (self.heart, "heart", self.src in self.s["favorites"]),
            (self.shuffle, "shuffle", self.s["shuffle"]),
            (
                self.repeat,
                "repeat-1" if self.s["repeat"] == "Track" else "repeat",
                self.s["repeat"] != "None",
            ),
            (self.mute, "volume-x" if self.s["mute"] else "volume-2", self.s["mute"]),
        ]:
            btn.setIcon(icon(img, self.c["accent" if active else "text"]))
            btn.setCheckable(True)
            btn.setChecked(active)
        self.repeat.setToolTip(
            self.t("Repeat")
            + " · "
            + self.t({"None": "Off", "Track": "Track", "Playlist": "Queue"}[self.s["repeat"]])
        )
        with QSignalBlocker(self.volume):
            self.volume.setValue(self.s["volume"])
        self.volume.setToolTip(f"{self.t('Volume')}  {self.s['volume']}%")
        self.scope.live = state != "Stopped"
        self.update_visuals()
        if state == "Stopped":
            self.scope.clear()
            # Automatic advance skips the stopped signal. An ordinary sync
            # while idle must leave a manually opened blank video page alone.
            if self.video_seen:
                self.reset_video()
        self.video_button.setVisible(self.video_seen)
        self.draw_time(self.engine.position, self.engine.duration)
        if self.desk:
            self.desk.sync()
        if self.equalizer:
            self.equalizer.sync_controls()
        if self.mpris:
            self.mpris.sync()

    def cycle(self):
        self.option(
            "repeat", {"None": "Playlist", "Playlist": "Track", "Track": "None"}[self.s["repeat"]]
        )

    def switch(self, key):
        self.view = key
        self.sorted_by = None
        if not self.s["remember_searches"]:
            with QSignalBlocker(self.search):
                self.search.clear()
        self.refresh()

    def choose_country(self, index):
        code = self.country_combo.itemData(index)
        phrase = COUNTRY_TAG.sub("", self.search.text().strip())
        self.search.setText(f"[{code}] {phrase}" if code else phrase)
        self.search.setFocus()

    def update_countries(self, rows, query):
        combo = self.country_combo
        countries = self.lookup.country_index(rows) if self.lookup.stations else None
        combo.setVisible(bool(countries))
        if self.country_options is not countries or self.country_language != self.s["lang"]:
            if bool(self.country_options) != bool(countries):
                button = self.new_list
                button.setText("" if countries else "  " + self.t("New playlist"))
                button.setObjectName("icon" if countries else "chip")
                button.style().unpolish(button)
                button.style().polish(button)
            self.country_options = countries
            self.country_language = self.s["lang"]
            combo.clear()
            if countries:
                tr = gettext.translation(
                    "iso_3166-1", languages=[self.s["lang"]], fallback=True
                ).gettext
                options = []
                for code, indices in countries.items():
                    territory = QLocale.codeToTerritory(code)
                    name = tr(QLocale.territoryToString(territory)) if territory.value else code
                    options.append((search_key(name), code, f"{name} [{code}] · {len(indices)}"))
                combo.addItem(self.t("All countries"), "")
                for _, code, text in sorted(options):
                    combo.addItem(text, code)
        if countries:
            tag = COUNTRY_TAG.match(query)
            code = tag[1].upper() if tag else ""
            index = combo.findData(code) if code else 0
            combo.setPlaceholderText(f"[{code}]" if index < 0 else "")
            combo.setCurrentIndex(index)
            combo.setToolTip(combo.currentText() or combo.placeholderText())

    def table_position(self):
        selected = set(self.selected())
        row = self.table.currentIndex().row()
        current = self.visible[row] if row >= 0 else None
        if self.view == "History":
            # History is unique by source and inserts recent plays at the front.
            previous = self.table.model().sources
            positions = {src: i for i, src in enumerate(self.collection())}
            selected = {positions[previous[i]] for i in selected if previous[i] in positions}
            if current is not None:
                current = positions.get(previous[current])
        return selected, current, self.table.verticalScrollBar().value()

    def restore_table_position(self, selected, current, offset):
        if current is not None and current in self.visible:
            self.table.selectionModel().setCurrentIndex(
                self.table.row_index(self.visible.index(current)),
                QItemSelectionModel.SelectionFlag.NoUpdate,
            )
        if selected:
            self.select_rows(selected)
        self.table.verticalScrollBar().setValue(offset)

    def refresh_background(self):
        # A scanner or a history update can arrive while the user is
        # selecting tracks, even during a refresh of the current filter.
        position = self.pending_table_position if self.waiting_search else self.table_position()
        key = self.pending_search_key
        self.refresh()
        if self.waiting_search:
            self.pending_table_position = position
            self.pending_search_key = key
            return
        if position:
            self.restore_table_position(*position)
        if key and self.search.hasFocus():
            if key == Qt.Key.Key_Return:
                self.first_result()
            else:
                self.focus_list(0 if key == Qt.Key.Key_Down else len(self.visible) - 1)

    def active_track(self, rows):
        if self.view == "Queue":
            return self.index
        if self.view == "Playlists":
            if self.index < len(rows) and rows[self.index] == self.src:
                return self.index
            return rows.index(self.src) if self.src in rows else None
        return self.src

    def highlight_playback(self):
        # Automatic transitions don't change the list. Resetting its model
        # would discard the selection, keyboard focus and scroll position.
        model = self.table.model()
        active = self.active_track(model.sources)
        if model.active != active:
            model.active = active
            if self.visible:
                model.dataChanged.emit(
                    model.index(0, model.marker), self.table.row_index(len(self.visible) - 1)
                )
            if (
                self.view == "Queue"
                and not self.search.text()
                and not self.table.selectionModel().hasSelection()
                and active in self.visible
            ):
                self.table.scrollTo(self.table.row_index(self.visible.index(active)))
        self.sync()

    def refresh(self):
        named = self.view == "Playlists"
        self.table.setAccessibleName(self.t(self.view))
        self.library_bar.setVisible(self.view == "Library")
        self.library_bar.picker.setVisible(self.view == "Library")
        self.playlist_bar.setVisible(named)
        if named:
            combo = self.playlist_combo
            if list(self.s["playlists"]) != [combo.itemText(i) for i in range(combo.count())]:
                combo.clear()
                combo.addItems(list(self.s["playlists"]))
            combo.setCurrentText(self.s["playlist"])
            combo.setToolTip(self.s["playlist"])
            combo.setEnabled(bool(combo.count()))
        for key, btn in self.tabs.items():
            btn.setCheckable(True)
            btn.setChecked(key == self.view)
        self.library_bar.restore_query()
        query = self.search.text().strip()
        rows = self.collection()
        stations = self.lookup.stations
        self.prepare_search(rows if stations and len(rows) > 1024 else None)
        # Typing immediately after opening a catalog must not force synchronous
        # normalization of every remaining title. Hide stale, actionable rows.
        self.pending_search_key = None
        self.pending_table_position = None
        self.waiting_search = bool(
            query
            and self.search_timer.isActive()
            and len(rows) - self.search_offset > 2048
            and (COUNTRY_TAG.sub("", query) or not self.lookup.country_index(rows))
        )
        if self.waiting_search:
            self.visible, seconds = [], 0
        elif self.view == "Library":
            self.visible, seconds = self.library_bar.apply(rows, query)
        else:
            self.visible, seconds = self.filter_entries(rows, query)
        if named:
            self.update_countries(rows, query)
            for i, button in enumerate(self.list_actions):
                button.setEnabled(bool(self.visible) if i in (1, 2) else bool(combo.count()))
        if self.view == "Library":
            self.library_bar.picker.play.setEnabled(bool(self.visible))
        radio = bool(self.visible) and (
            self.lookup.large_radio_list(rows) or all(rows[i] in stations for i in self.visible)
        )
        shown = visible_fields(self.s, self.lookup, rows, self.visible, radio)
        self.table.show_fields(shown, len(rows))
        active = self.active_track(rows)
        self.table.setDragEnabled(self.view in ("Queue", "Playlists"))
        model = self.table.model()
        model.titles = self.entry_titles()
        model.requests = self.requests if self.view == "Queue" else None
        model.replace(rows, self.visible, self.lookup, active, self.s, self.t("Unrated"))
        if self.jump_dialog:
            self.jump_dialog.refresh_queue()
        if self.request_dialog:
            self.request_dialog.refresh()
        if self.view == "Queue" and active in self.visible:
            self.table.scrollTo(self.table.row_index(self.visible.index(active)))
        self.visible_radio = radio
        self.visible_seconds = seconds
        self.empty.setVisible(not self.visible)
        self.table.setVisible(bool(self.visible))
        self.list_labels()
        self.sync()

    def filtered(self):
        return bool(self.search.text().strip()) or (
            self.view == "Library" and self.library_bar.filtered()
        )

    def list_labels(self):
        self.empty.setText(
            self.t("Search") + "…"
            if self.waiting_search
            else self.t(
                "Create a playlist"
                if self.view == "Playlists" and not self.s["playlist"]
                else "No results"
                if self.filtered() or self.view in ["Favorites", "History"]
                else "Drop files here"
            )
        )
        n = len(self.visible)
        self.totals = (
            "…"
            if self.waiting_search
            else f"{n}   ·   {self.t('Radio stations')}"
            if self.visible_radio
            else f"{n} {self.t('Track' if n == 1 else 'Tracks')}   ·   {clock(self.visible_seconds)}"
        )
        if self.view == "Library" and self.library_bar.scan:
            self.totals += " · " + self.t("Checking media types")
        self.count.show_text(self.notice_text if self.notice.isActive() else self.totals)

    def drop_rows(self, row):
        at = self.visible[row] if row < len(self.visible) else len(self.collection())
        self.place(self.selected(), at)

    def search_ready(self):
        if self.waiting_search:
            self.refresh_background()

    def first_result(self):
        if self.waiting_search:
            self.pending_search_key = Qt.Key.Key_Return
            return
        if self.visible:
            self.play_selection(self.visible[0])
            self.table.setFocus()

    def focus_list(self, row):
        if not self.visible:
            return
        row = min(max(0, row), len(self.visible) - 1)
        self.table.setFocus()
        index = self.table.row_index(row)
        flags = QItemSelectionModel.SelectionFlag
        self.table.selectionModel().setCurrentIndex(index, flags.ClearAndSelect | flags.Rows)
        self.table.scrollTo(index)

    def selected(self):
        # SelectRows always includes the first column. Use the contiguous
        # ranges instead of asking Qt to materialize and inspect every cell.
        ranges = sorted(
            (span.top(), span.bottom() + 1)
            for span in self.table.selectionModel().selection()
            if span.left() == 0
        )
        result = []
        for start, end in ranges:
            result.extend(self.visible[start:end])
        return result

    def edit_selection(self):
        return [] if self.compact else self.selected()

    def select_rows(self, indices):
        indices = set(indices)
        if not indices:
            return
        selection = QItemSelection()
        model = self.table.model()
        start = None
        for row, i in enumerate(self.visible):
            if i in indices:
                if start is None:
                    start = row
            elif start is not None:
                selection.select(
                    model.index(start, 0), model.index(row - 1, model.columnCount() - 1)
                )
                start = None
        if start is not None:
            selection.select(
                model.index(start, 0), model.index(len(self.visible) - 1, model.columnCount() - 1)
            )
        self.table.selectionModel().select(selection, QItemSelectionModel.SelectionFlag.Select)

    def invert_selection(self):
        if self.visible and not self.compact:
            model = self.table.model()
            all_rows = QItemSelection(
                model.index(0, 0), model.index(len(self.visible) - 1, model.columnCount() - 1)
            )
            self.table.selectionModel().select(all_rows, QItemSelectionModel.SelectionFlag.Toggle)

    def remove_selected(self):
        indices = self.edit_selection()
        if indices:
            first = self.visible.index(indices[0])
            self.remove(indices)
            self.focus_list(first)

    def crop_selection(self):
        if self.view not in ("Queue", "Playlists") or self.compact:
            return
        selected = set(self.selected())
        unwanted = set(self.visible) - selected
        if selected and unwanted:
            self.confirm_removal(unwanted, "Keep selected tracks")

    def confirm_removal(self, indices, title, *, queue=False):
        if not indices:
            return
        rows = self.queue if queue else self.collection()
        original = rows.copy()
        action = self.t("Remove results" if title == "Remove results" else "Remove")
        if (
            QMessageBox.question(
                self,
                self.t(title),
                f"{self.t('Queue' if queue else self.view)}\n{action} · {len(indices)} / {len(original)}?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            == QMessageBox.StandardButton.Yes
        ):
            # The nested dialog event loop may have reordered history or
            # accepted more scanner results while the question was open.
            results_changed = title == "Remove results" and (
                not self.filtered() or list(indices) != list(self.visible)
            )
            if (queue or rows is self.collection()) and rows == original and not results_changed:
                self.remove(indices, queue=queue)
            else:
                self.refresh_background()
                self.show_notice(self.t("List changed. Try again."))

    def arrange(self, shuffle=False):
        if self.view not in ("Queue", "Playlists") or self.compact:
            return
        tracks = list(self.visible)
        if shuffle:
            random.shuffle(tracks)
        else:
            tracks.reverse()
        self.reorder_visible(tracks, set(self.selected()))

    def show_collection(self, key):
        if self.desk:
            self.desk.library()
        if self.compact:
            self.toggle_compact()
        self.switch(key)
        self.focus_list(
            self.visible.index(self.index) if key == "Queue" and self.index in self.visible else 0
        )

    def row_menu(self):
        if self.compact or not self.visible:
            return
        row = self.table.currentIndex().row()
        row = max(row, 0)
        self.table.scrollTo(self.table.row_index(row))
        rect = self.table.visualRect(self.table.row_index(row))
        self.context_menu(rect.center(), keyboard=True)

    def sort(self, col):
        if not col:
            return
        field = COLUMN_KEYS[col]

        def value(i):
            src = self.collection()[i]
            if field == "rating":
                return self.s["ratings"].get(src, 0)
            if field in STATISTICS:
                return self.s["statistics"].get(src, {}).get(field, 0)
            if field == "title" and (title := self.entry_override(i)):
                return title.casefold()
            if field == "title" and src in self.lookup.stations:
                return self.lookup.stations[src].casefold()
            v = field_value(self.lookup.get(src) or self.row_info(src), field)
            return v.casefold() if isinstance(v, str) else v

        reverse = self.sorted_by == (col, False)
        self.sorted_by = (col, reverse)
        if self.view == "Library" and self.library_bar.picker.key:
            self.library_bar.picker.order = (field, reverse)
            self.refresh_background()
            return
        tracks = sorted(self.visible, key=value, reverse=reverse)
        self.reorder_visible(tracks, set(self.selected()))

    def prompt_playlist(self, tracks=(), rename=False, *, titles=None):
        initial = self.s["playlist"] if rename else ""
        name, ok = QInputDialog.getText(
            self, self.t("Rename" if rename else "New playlist"), self.t("Name"), text=initial
        )
        if ok and name.strip():
            if self.name_playlist(name, tracks, rename, titles=titles):
                if self.compact:
                    self.toggle_compact()
                return True
            self.error(self.t("Name already used"))
        return False

    def confirm_delete_playlist(self):
        name = self.s["playlist"]
        if not name:
            return
        dlg = QMessageBox(QMessageBox.Icon.Question, self.t("Delete playlist"), "", parent=self)
        dlg.setTextFormat(Qt.TextFormat.PlainText)
        dlg.setText(self.t("Delete playlist") + " · " + name + "?")
        dlg.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        dlg.setDefaultButton(QMessageBox.StandardButton.No)
        if dlg.exec() == QMessageBox.StandardButton.Yes:
            self.delete_playlist(name)
        dlg.deleteLater()

    def playlist_menu(self):
        self.menu(
            [
                ("Rename", lambda: self.prompt_playlist(rename=True)),
                ("Save playlist", self.export),
                None,
                ("Delete playlist", self.confirm_delete_playlist),
            ],
            self.sender(),
        )

    def add_rating_menu(self, menu, tracks):
        submenu = menu.addMenu(self.t("Rating"))
        selected = {self.s["ratings"].get(src, 0) for src in tracks}
        for stars in range(6):
            label = "★" * stars if stars else self.t("Unrated")
            action = submenu.addAction(f"&{stars}  {label}")
            action.setCheckable(True)
            action.setChecked(selected == {stars})
            action.triggered.connect(lambda checked=False, n=stars: self.rate(tracks, n))

    def add_to_playlist_menu(self, menu, tracks, *, titles=None):
        submenu = menu.addMenu(self.t("Add to playlist"))
        submenu.addAction(
            self.t("New playlist"), lambda: self.prompt_playlist(tracks, titles=titles)
        )
        if self.s["playlists"]:
            submenu.addSeparator()
        for name in self.s["playlists"]:
            action = submenu.addAction(name.replace("&", "&&"))
            action.triggered.connect(
                lambda checked=False, n=name: self.append_playlist(n, tracks, titles=titles)
            )
        send = menu.addMenu(self.t("Send to"))
        send.addAction(self.t("Portable device"), lambda: self.portable.show(tracks))

    def menu(self, entries, anchor=None, *, panel=None):
        # Wayland positions a popup relative to its parent surface. A detached
        # playlist or library has a different surface from the player.
        if panel is None and isinstance(anchor, QWidget):
            panel = anchor
        if panel is None and self.desk:
            active = QApplication.activeWindow()
            if active in self.desk.panels.values():
                panel = active
        menu = QMenu(panel.window() if panel and panel.isVisible() else self)
        self.fill(menu, entries)
        self.exec_menu(menu, anchor)

    def exec_menu(self, menu, anchor=None):
        if self.desk and self.desk.panels["main"].modern:
            from modern_menus import style_popup

            parent = menu.parentWidget()
            if parent is self or parent in self.desk.panels.values():
                key = self.desk.focus_key() if parent is self else parent.key
                style_popup(menu, self.desk.panels[key])
        if isinstance(anchor, QWidget):
            anchor = anchor.mapToGlobal(anchor.rect().bottomLeft())
        menu.exec(anchor if isinstance(anchor, QPoint) else QCursor.pos())
        menu.deleteLater()

    def fill(self, menu, entries):
        for entry in entries:
            if entry is None:
                menu.addSeparator()
                continue
            if callable(entry):
                entry(menu)
                continue
            key, fn, *suffix = entry
            action = menu.addAction(self.t(key) + ("\t" + suffix[0] if suffix else ""))
            if len(suffix) > 1:
                action.setCheckable(True)
                action.setChecked(suffix[1])
            action.triggered.connect(lambda checked=False, f=fn: f())

    def build_tray(self):
        menu = self.tray_menu
        # The panel may still have the menu open during a theme or language
        # change. Keep the exported item IDs and their signal connections.
        if menu.actions():
            for key, action in self.tray_commands.items():
                action.setText(self.t(key))
            return
        self.tray_show = menu.addAction(self.t("Show player"))
        self.tray_show.triggered.connect(self.toggle_window)
        menu.addSeparator()
        self.tray_play = menu.addAction(self.t("Play"))
        self.tray_play.triggered.connect(self.toggle)
        self.tray_commands = {}
        for key, callback in (
            ("Previous", lambda: self.step(-1)),
            ("Next", lambda: self.step(1)),
            ("Stop", self.engine.stop),
            (None, None),
            ("Files", self.files),
            ("Settings", self.preferences),
            ("Quit", self.exit_app),
        ):
            if key:
                self.tray_commands[key] = menu.addAction(self.t(key), callback)
            else:
                menu.addSeparator()
        if isinstance(self.tray, Indicator):
            self.tray.update_menu(menu)

    def library_import_menu(self, menu):
        submenu = menu.addMenu(self.t("Add to library"))
        submenu.addAction(self.t("Files"), lambda: self.files(library_only=True))
        submenu.addAction(self.t("Folder"), lambda: self.folder(library_only=True))
        submenu.addAction("~/Music", self.add_music)

    def add_music(self):
        try:
            folder = music_folder()
        except OSError as error:
            self.error(str(error))
            return
        self.add([str(folder)], library_only=True)

    def watch_folders(self):
        dlg = WatchDialog(self)
        dlg.exec()
        dlg.deleteLater()

    def add_menu(self):
        self.menu(
            [
                ("Files", self.files),
                ("Folder", self.folder),
                self.library_import_menu,
                ("Watched folders", self.watch_folders),
                None,
                ("Open files", lambda: self.files(True), "Ctrl+O"),
                ("Open folder", lambda: self.folder(True), "Shift+L"),
                ("Open URL", self.url, "Ctrl+L"),
                ("Open playlist", self.open_list),
                ("Import playlists", self.choose_playlists),
                ("Import playlist folder", self.choose_playlist_folder),
                ("Demo", lambda: self.add([DEMO])),
            ],
            self.sender(),
        )

    def output_menu(self, parent):
        menu = parent.addMenu(self.t("Audio output"))
        menu.aboutToShow.connect(
            lambda: self.fill_outputs(menu, self.s["audio_output"], self.engine.set_output)
        )

    def fill_outputs(self, menu, selected, choose):
        menu.clear()
        devices = self.engine.output_devices()
        for key, name in [("", self.t("System default")), *devices.items()]:
            action = menu.addAction(name.replace("&", "&&"))
            action.setData(key)
            action.setCheckable(True)
            action.setChecked(key == selected)
            action.triggered.connect(lambda checked=False, sink=key: choose(sink))
        if not devices:
            menu.addAction(self.t("No other outputs available")).setEnabled(False)

    def playback_commands(self):
        import linux_plugins
        import sound_tools

        return [
            lambda menu: sound_tools.menu(self, menu),
            lambda menu: linux_plugins.menu(self, menu),
            ("Jump to time", self.jump_time, "Ctrl+J"),
            ("Remaining time", self.toggle_time, "Ctrl+T", self.s["remaining_time"]),
            ("Stop after current", self.stop_later, "Ctrl+V", self.stop_after),
            ("Fade out and stop", self.engine.fade_stop, "Shift+V"),
            self.output_menu,
            ("Podcasts", self.podcasts.show),
            ("Portable device", self.portable.show),
        ]

    def main_menu(self):
        if self.desk:
            panel = self.desk.panels[self.desk.menu_key(self.desk.focus_key())]
            if panel.modern and "Menu:File" in panel.controls and not panel.shaded:
                from modern_menus import open_menu

                open_menu(panel, keyboard=True)
                return
            self.desk.menu(keyboard=True)
            return
        self.menu(
            [
                ("Search", self.jump, "J"),
                *self.playback_commands(),
                self.add_video_menu,
                None,
                self.add_on_top,
                ("Skins", self.skins_menu, "Ctrl+Alt+W"),
                self.colors_menu,
                self.transparency_menu,
                ("Settings", self.preferences),
                ("Shortcuts", self.help, "F1"),
                ("Minimize to tray", self.minimize),
                ("Quit", self.exit_app, "Ctrl+Q"),
            ],
            self.menu_btn,
        )

    def list_menu(self):
        filtered = self.filtered()
        self.menu(
            [
                *(
                    [
                        self.library_import_menu,
                        self.library_bar.picker.submenu,
                        ("Browse album covers", self.library_bar.browse),
                        ("Library preferences", self.library_bar.preferences),
                        ("Watched folders", self.watch_folders),
                    ]
                    if self.view == "Library"
                    else []
                ),
                *(
                    [
                        ("Play results", self.play_results),
                        ("Add to queue", lambda: self.enqueue(self.visible)),
                    ]
                    if self.view == "Library" and filtered and self.visible
                    else []
                ),
                ("New playlist", self.prompt_playlist, "Ctrl+N"),
                ("Save queue as playlist", lambda: self.prompt_playlist(self.queue)),
                *(
                    [("Save results as playlist", self.save_results)]
                    if filtered and self.visible
                    else []
                ),
                ("Open playlist", self.open_list),
                ("Import playlists", self.choose_playlists),
                ("Import playlist folder", self.choose_playlist_folder),
                ("Save playlist", self.export, "Ctrl+S"),
                ("Columns", self.choose_columns),
                ("Jump to track", self.jump_dialog_open, "Ctrl+Shift+J"),
                *self.playlist_tools(self.selected()),
                ("Select all", self.table.selectAll, "Ctrl+A"),
                ("Invert selection", self.invert_selection, "Ctrl+I"),
                *(
                    [
                        ("Reverse order", self.arrange, "Ctrl+R"),
                        ("Randomize order", lambda: self.arrange(True), "Ctrl+Shift+R"),
                        ("Keep selected tracks", self.crop_selection, "Ctrl+Del"),
                    ]
                    if self.view in ("Queue", "Playlists")
                    else []
                ),
                ("Remove", self.remove_selected, "Del"),
                ("Remove results" if filtered else "Clear", self.clear_list),
                *(
                    [("Reset play statistics", self.confirm_reset_statistics)]
                    if self.view == "History"
                    else []
                ),
            ],
            self.sender(),
        )

    def context_menu(self, point, keyboard=False):
        row = self.table.rowAt(point.y())
        if row < 0:
            return self.list_menu()
        if not self.table.selectionModel().isRowSelected(row):
            self.table.selectRow(row)
        i = self.visible[row]
        indices = self.selected()
        src = self.collection()[i]
        tracks = [self.collection()[index] for index in indices]
        items = [
            ("Play", lambda: self.activate(i)),
            (
                "Play next",
                lambda: self.enqueue(indices, True),
                "" if self.view == "Queue" and self.s["request_q"] else "Q",
            ),
            ("Favorites", lambda: self.favorite(src)),
            lambda menu: self.add_rating_menu(menu, tracks),
            lambda menu: self.add_to_playlist_menu(menu, tracks, titles=self.copy_titles(indices)),
            *self.playlist_tools(indices, i),
        ]
        if self.view in ("Queue", "Playlists"):
            items.extend(
                [
                    ("Move up", lambda: self.move_tracks(indices, -1), "Alt+↑"),
                    ("Move down", lambda: self.move_tracks(indices, 1), "Alt+↓"),
                    ("Move to top", lambda: self.place(indices, 0)),
                    ("Move to bottom", lambda: self.place(indices, len(self.collection()))),
                ]
            )
        if self.view != "Queue":
            items.append(("Add to queue", lambda: self.enqueue(indices)))
        if len(tracks) > 1:
            items.extend([None, ("Edit selected files", lambda: self.edit_files(tracks), "Alt+3")])
        if not web(src) and not Path(src).is_file():
            items.append(("Locate file", lambda: self.locate_file(src)))
        elif not web(src) and len(tracks) < 2:
            items.extend([None, ("Edit tags", lambda: self.edit_tags(src))])
        items.extend(self.audio_tools(tracks))
        self.menu(
            items + [None, ("Remove", lambda: self.remove(indices), "Del")],
            self.table.viewport().mapToGlobal(point) if keyboard else None,
            panel=self.table,
        )

    def save_results(self):
        if self.visible:
            rows = self.collection()
            tracks = [rows[i] for i in self.visible]
            if self.entry_titles():
                self.prompt_playlist(tracks, titles=self.copy_titles(self.visible))
            else:
                self.prompt_playlist(tracks)

    def clear_list(self):
        self.confirm_removal(self.visible, "Remove results" if self.filtered() else "Clear")

    def confirm_reset_statistics(self):
        if (
            QMessageBox.question(
                self,
                self.t("Reset play statistics"),
                self.t("Clear all play counts and last played dates?"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            == QMessageBox.StandardButton.Yes
        ):
            self.reset_statistics()

    def confirm_merge_plays(self, old, new):
        counts = f"{old['plays']} + {new['plays']}"
        return (
            QMessageBox.question(
                self,
                self.t("Locate file"),
                f"{self.t('Combine play counts?')}  {counts}",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            == QMessageBox.StandardButton.Yes
        )

    def files(self, replace=False, *, playlist=None, library_only=False):
        formats = " ".join("*." + x for x in sorted(AUDIO | VIDEO | LISTS))
        paths, _ = QFileDialog.getOpenFileNames(
            self, self.t("Files"), music_location(), f"LinxAmp ({formats});;* (*)"
        )
        self.add(paths, replace, replace, playlist=playlist, library_only=library_only)

    def folder(self, replace=False, *, library_only=False):
        path = QFileDialog.getExistingDirectory(self, self.t("Folder"), music_location())
        if path:
            self.add([path], replace, replace, library_only=library_only)

    def url(self):
        url, ok = QInputDialog.getText(self, self.t("Open URL"), "HTTP / HTTPS")
        url = url.strip()
        if ok and url:
            if valid_stream(url):
                self.add([url], True)
            else:
                self.error("HTTP / HTTPS")

    def choose_rating(self, old, new):
        dialog = QMessageBox(
            QMessageBox.Icon.Question,
            self.t("Rating"),
            self.t("Which rating should be kept?"),
            parent=self,
        )
        role = QMessageBox.ButtonRole
        previous = dialog.addButton(f"{self.t('Missing track')}  {old}/5", role.AcceptRole)
        located = dialog.addButton(f"{self.t('Located file')}  {new}/5", role.AcceptRole)
        cancel = dialog.addButton(QMessageBox.StandardButton.Cancel)
        dialog.setDefaultButton(cancel)
        dialog.exec()
        clicked = dialog.clickedButton()
        dialog.deleteLater()
        if clicked is previous:
            return old
        if clicked is located:
            return new
        return None

    def locate_file(self, src):
        fmt = " ".join("*." + suffix for suffix in sorted(AUDIO | VIDEO))
        path, _ = QFileDialog.getOpenFileName(
            self,
            self.t("Locate file"),
            music_location(Path(src).name),
            f"LinxAmp ({fmt});;* (*)",
        )
        if path:
            self.relocate(src, path)

    def choose_playlist_folder(self):
        from playlist_folder import FolderPreview

        if self.import_job:
            self.show_notice(self.t("Importing playlists"))
            return
        folder = QFileDialog.getExistingDirectory(
            self, self.t("Import playlist folder"), music_location()
        )
        if folder:
            dialog = FolderPreview(self, Path(folder))
            dialog.open()
            return dialog

    def choose_playlists(self):
        if self.import_job:
            self.show_notice(self.t("Importing playlists"))
            return
        formats = " ".join("*." + suffix for suffix in sorted(LISTS))
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            self.t("Import playlists"),
            music_location(),
            f"{self.t('Playlists')} ({formats});;* (*)",
        )
        if paths:
            self.start_playlist_import(PlaylistImport(paths))

    def start_playlist_import(self, job):
        if self.import_job or self.shutting_down:
            return
        self.import_job = job
        self.show_notice(self.t("Importing playlists"))
        start = (self.view, self.s["playlist"], self.search.text())

        def finish():
            self.import_job = None
            job.deleteLater()
            if self.shutting_down:
                return
            if job.error:
                self.show_notice(self.t("Error"))
                self.error(job.error)
                return
            unchanged = start == (self.view, self.s["playlist"], self.search.text())
            imported = self.import_playlists([job.result])
            if imported:
                if unchanged and start[:2] != ("Playlists", imported[0]):
                    self.select_playlist(imported[0])
                self.show_notice(f"✓  {self.t('Playlists')} · {len(imported)}")

        job.finished.connect(finish)
        job.start()

    def open_list(self):
        formats = " ".join("*." + suffix for suffix in sorted(LISTS))
        path, _ = QFileDialog.getOpenFileName(
            self,
            self.t("Open playlist"),
            music_location(),
            f"{self.t('Playlists')} ({formats});;* (*)",
        )
        if path:
            self.add([path], replace=True)

    def export(self, *, queue=False):
        if self.export_job:
            self.show_notice(f"{self.t('Saving')} · {Path(self.export_job.path).name}")
            return
        title = self.s["playlist"] if self.view == "Playlists" and not queue else ""
        path, fmt = QFileDialog.getSaveFileName(
            self,
            self.t("Save playlist"),
            music_location(playlist_stem(title)),
            "M3U8 (*.m3u8);;M3U (*.m3u);;PLS (*.pls);;XSPF (*.xspf)",
        )
        if path:
            if ext(path) not in WRITABLE:
                path += "." + (fmt.split()[0].lower() if fmt else "m3u8")
                if (
                    Path(path).exists()
                    and QMessageBox.question(
                        self,
                        self.t("Save playlist"),
                        self.t("Replace existing file?") + "\n" + path,
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.No,
                    )
                    != QMessageBox.StandardButton.Yes
                ):
                    return
            try:
                job = PlaylistWriter(
                    path,
                    self.queue if queue else self.collection(),
                    self.lookup.data,
                    self.lookup.stations,
                    titles=self.entry_titles(queue=queue),
                )
            except OSError as err:
                return self.error(str(err))
            self.export_job = job
            self.show_notice(f"{self.t('Saving')} · {Path(path).name}")
            job.finished.connect(self.export_finished)
            job.start()

    def export_finished(self):
        job = self.export_job
        self.export_job = None
        job.deleteLater()
        name = Path(job.path).name
        if job.error:
            self.show_notice(f"{self.t('Error')} · {name}")
            self.error(self.t(job.error))
        else:
            self.show_notice(f"✓  {name}")

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        self.drop_items(event)

    def drop_items(self, event, *, queue=False):
        urls = event.mimeData().urls()
        if (
            len(urls) == 1
            and urls[0].isLocalFile()
            and urls[0].toLocalFile().lower().endswith((".wsz", ".wal"))
        ):
            self.set_skin(urls[0].toLocalFile())
            event.acceptProposedAction()
            return
        named = not queue and self.view == "Playlists"
        if named and not self.s["playlist"] and not self.prompt_playlist():
            event.ignore()
            return
        self.add(
            [
                u.toString()
                for u in event.mimeData().urls()
                if u.scheme() in ["file", "http", "https"]
            ],
            playlist=self.s["playlist"] if named and self.s["playlist"] else None,
        )
        event.acceptProposedAction()

    def dialog(self, key):
        dlg = PlayerDialog(self)
        dlg.setWindowTitle(self.t(key))
        dlg.setMinimumWidth(360)
        layout = box(dlg, True, 16, 20)
        layout.addWidget(label(self.t(key), "brand"))
        return dlg, layout

    def accept_dialog(self, dlg, layout):
        buttons = QDialogButtonBox(dlg)
        buttons.addButton(self.t("Cancel"), QDialogButtonBox.ButtonRole.RejectRole)
        save = buttons.addButton(self.t("Save"), QDialogButtonBox.ButtonRole.AcceptRole)
        save.setObjectName("primary")
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addWidget(buttons)
        save.setDefault(True)
        return dlg.exec()

    def choose_columns(self):
        dlg, layout = self.dialog("Columns")
        dlg.setMinimumWidth(408)
        dlg.setObjectName("columns")
        grid = QGridLayout()
        grid.setHorizontalSpacing(30)
        grid.setVerticalSpacing(12)
        panel = QFrame()
        panel.setObjectName("card")
        grid.setContentsMargins(14, 14, 14, 14)
        panel.setLayout(grid)
        box(dlg.scrollable_fields(), True).addWidget(panel)
        checks = {}
        for i, (key, caption) in enumerate(COLUMNS.items()):
            check = QCheckBox(self.t("Row number" if key == "number" else caption))
            check.setObjectName(key)
            check.setChecked(key in self.s["columns"])
            checks[key] = check
            grid.addWidget(check, i // 2, i % 2)
        auto = QCheckBox(self.t("Hide empty columns"))
        auto.setObjectName("hide_empty_columns")
        auto.setChecked(self.s["hide_empty_columns"])
        layout.addWidget(auto)
        buttons = QDialogButtonBox(dlg)
        role = QDialogButtonBox.ButtonRole
        reset = buttons.addButton(self.t("Reset"), role.ResetRole)
        buttons.addButton(self.t("Cancel"), role.RejectRole)
        save = buttons.addButton(self.t("Save"), role.AcceptRole)
        save.setObjectName("saveColumns")
        layout.addWidget(buttons)
        save.setDefault(True)

        def reset_fields():
            for key, check in checks.items():
                check.setChecked(key in DEFAULT_COLUMNS)
            auto.setChecked(True)

        def validate():
            save.setEnabled(
                any(check.isChecked() for key, check in checks.items() if key != "number")
            )

        for check in checks.values():
            check.toggled.connect(validate)
        # Some Qt platforms also toggle checkboxes on Return. In this list
        # Space toggles a field and Enter accepts the whole selection.
        for check in (*checks.values(), auto):
            submit = QShortcut(check)
            submit.setContext(Qt.ShortcutContext.WidgetShortcut)
            submit.setKeys([QKeySequence(Qt.Key.Key_Return), QKeySequence(Qt.Key.Key_Enter)])
            submit.setAutoRepeat(False)
            submit.activated.connect(save.click)
        reset.clicked.connect(reset_fields)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        if dlg.exec():
            self.s["columns"] = [key for key, check in checks.items() if check.isChecked()]
            self.s["hide_empty_columns"] = auto.isChecked()
            self.refresh_background()
            self.dirty()
        dlg.deleteLater()

    def preview_transparency(self, percent):
        self.transparency = percent
        glass = self.desk.root if self.desk else self.centralWidget()
        glass.transparency = self.effective_transparency
        glass.update()
        if self.desk:
            for panel in self.desk.panels.values():
                panel.update()

    def set_transparency(self, percent):
        self.preview_transparency(percent)
        if self.s["transparency"] != percent:
            self.s["transparency"] = percent
            self.dirty()

    def colors_menu(self, parent):
        themes.menu(self, parent)

    def set_colors(self, name):
        self.s["color_theme"] = name
        self.preview_colors(themes.available(self.s).get(name))
        self.dirty()

    def preview_colors(self, colors):
        self.colors = colors
        for key in ("preset_window", "station_info"):
            if dialog := getattr(self, key, None):
                dialog.update_hover_style()
        if self.desk:
            self.desk.update_colors()
            return
        glass = self.centralWidget()
        glass.colors = colors
        glass.background = None
        glass.update()
        self.c = themes.palette(colors, DARK, LIGHT) if colors else DARK if glass.dark else LIGHT
        style = stylesheet(self.c)
        app = QApplication.instance()
        if app.styleSheet() != style:
            app.setStyleSheet(style)
        self.table.model().set_colors(self.c)
        self.table.viewport().update()
        for button in glass.findChildren(QPushButton):
            source = button.property("iconSource")
            if source:
                button.setIcon(icon(source, self.c["text"]))
        self.search_icon.setIcon(icon("search", self.c["muted"]))
        self.sync()

    def transparency_menu(self, parent):
        menu = parent.addMenu(self.t("Transparency"))
        for pct in sorted({0, 10, 20, 30, 40, 50, 60, 70, self.transparency}):
            action = menu.addAction(f"{pct}%")
            action.setCheckable(True)
            action.setChecked(self.transparency == pct)
            action.triggered.connect(lambda checked=False, pct=pct: self.set_transparency(pct))

    def preferences(self):
        dlg, frame = self.dialog("Settings")
        dlg.setObjectName("preferences")
        dlg.setProperty("settingsFields", True)
        frame.setSpacing(10)
        form = QFormLayout(dlg.scrollable_fields())
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(9)
        lang, theme = QComboBox(), QComboBox()
        lang.setObjectName("language")
        theme.setObjectName("theme")
        for code, (name, _) in LANGS.items():
            lang.addItem(name, code)
        for key in ["System", "Light", "Dark"]:
            theme.addItem(self.t(key), key)
        lang.setCurrentIndex(lang.findData(self.s["lang"]))
        theme.setCurrentIndex(theme.findData(self.s["theme"]))
        form.addRow(self.t("Language"), lang)
        form.addRow(self.t("Theme"), theme)
        if not launcher.PREVIEW:
            associations = QPushButton(self.t("Choose file types…"))
            associations.setObjectName("formAction")
            associations.setAutoDefault(False)
            associations.clicked.connect(lambda: show_associations(self, dlg))
            form.addRow(self.t("File associations"), associations)
            import file_actions

            actions = QCheckBox(self.t("File manager actions"))
            actions.setObjectName("fileActions")
            actions.setToolTip(
                self.t("Add Play, Enqueue and Play next to Nautilus, Dolphin and Thunar.")
            )
            actions.setChecked(file_actions.enabled())
            form.addRow(actions)
            updates = QCheckBox(self.t("Check for updates at startup"))
            updates.setObjectName("updateChecks")
            updates.setChecked(self.s["update_checks"])
            form.addRow(updates)
            if hasattr(self, "updates"):
                check = QPushButton(self.t("Check for updates now"))
                check.setObjectName("checkNow")
                check.setAutoDefault(False)
                check.clicked.connect(self.updates.manual)
                form.addRow(check)
        shortcut_button = QPushButton(self.t("Global shortcuts") + "…")
        shortcut_button.setObjectName("formAction")
        shortcut_button.setAutoDefault(False)
        shortcut_button.clicked.connect(self.global_keys.edit)
        form.addRow(self.t("Keyboard"), shortcut_button)
        adjustment = box()
        opacity = Slider(0, 70, self.s["transparency"])
        opacity.setObjectName("transparency")
        opacity.setAccessibleName(self.t("Transparency"))
        percent = label(f"{opacity.value()}%")
        percent.setMinimumWidth(42)
        opacity.valueChanged.connect(lambda value: percent.setText(f"{value}%"))
        opacity.valueChanged.connect(self.preview_transparency)
        adjustment.addWidget(opacity, 1)
        adjustment.addWidget(percent)
        form.addRow(self.t("Transparency"), adjustment)
        fade = QSpinBox()
        fade.setRange(0, 12)
        fade.setValue(self.s["fade"])
        fade.setSuffix(" s")
        fade.setSpecialValueText(self.t("Off"))
        form.addRow(self.t("Crossfade"), fade)
        from audio_preferences import audio_controls

        audio_values = audio_controls(self, form, fade)
        video_values = video_fields(self, form)
        output = QPushButton()
        output.setObjectName("audioOutput")
        output.setAutoDefault(False)
        output.setMaximumWidth(310)
        outputs = QMenu(output)
        output.setMenu(outputs)
        pending_output = None

        def display_output(name):
            description = (
                self.engine.output_devices().get(name, name) if name else self.t("System default")
            )
            output.setToolTip(description)
            text = output.fontMetrics().elidedText(description, Qt.TextElideMode.ElideRight, 252)
            output.setText(text.replace("&", "&&"))

        def choose_output(name):
            nonlocal pending_output
            pending_output = name
            display_output(name)

        def show_outputs():
            selected = self.s["audio_output"] if pending_output is None else pending_output
            self.fill_outputs(outputs, selected, choose_output)

        outputs.aboutToShow.connect(show_outputs)
        display_output(self.s["audio_output"])
        form.addRow(self.t("Audio output"), output)
        tray = QCheckBox(self.t("Close to tray"))
        tray.setObjectName("closeToTray")
        tray.setChecked(self.s["tray"])
        tray.setEnabled(self.has_tray())
        form.addRow(tray)
        click = self.tray.click_preference() if isinstance(self.tray, Indicator) else None
        if click is not None:
            single = QCheckBox(self.t("Single click on tray icon (GNOME extension)"))
            single.setObjectName("gnome_tray_click")
            single.setToolTip(self.t("Sign out and back in to apply."))
            single.setChecked(click)
            single.setEnabled(click or self.has_tray())
            form.addRow(single)
        enqueue = QCheckBox(self.t("Enqueue on double-click"))
        enqueue.setChecked(self.s["enqueue"])
        form.addRow(enqueue)
        reconnect = QCheckBox(self.t("Reconnect to interrupted streams"))
        reconnect.setChecked(self.s["reconnect"])
        form.addRow(reconnect)
        tracking = {}
        for key, text in (
            ("remember_files", "Remember local plays"),
            ("remember_streams", "Remember stream plays"),
        ):
            check = QCheckBox(self.t(text))
            check.setObjectName(key)
            check.setChecked(self.s[key])
            tracking[key] = check
            form.addRow(check)
        seconds = QSpinBox()
        seconds.setObjectName("count_seconds")
        seconds.setRange(1, 3600)
        seconds.setSuffix(" s")
        seconds.setValue(self.s["count_seconds"])
        form.addRow(self.t("Count a play after"), seconds)
        portion = QSpinBox()
        portion.setObjectName("count_percent")
        portion.setRange(0, 100)
        portion.setSuffix("%")
        portion.setSpecialValueText(self.t("Off"))
        portion.setValue(self.s["count_percent"])
        form.addRow(self.t("Or after this much"), portion)

        def update_history_controls():
            enabled = any(check.isChecked() for check in tracking.values())
            seconds.setEnabled(enabled)
            portion.setEnabled(enabled)

        for check in tracking.values():
            check.toggled.connect(update_history_controls)
        update_history_controls()
        mode = QComboBox()
        for key in ("Off", "Track", "Album"):
            mode.addItem(self.t(key), key)
        mode.setCurrentIndex(mode.findData(self.s["replaygain"]))
        form.addRow("ReplayGain", mode)

        def gain_field(key, caption):
            field = QDoubleSpinBox()
            field.setRange(-12, 12)
            field.setDecimals(1)
            field.setSingleStep(0.1)
            field.setSuffix(" dB")
            field.setValue(self.s[key])
            form.addRow(self.t(caption), field)
            return field

        preamp = gain_field("rg_preamp", "Preamp")
        untagged = gain_field("rg_untagged", "Untagged")
        protect = QCheckBox(self.t("Prevent clipping"))
        protect.setChecked(self.s["rg_protect"])
        strict = QCheckBox(self.t("Use only the selected gain type"))
        strict.setChecked(self.s["rg_strict"])
        form.addRow(protect)
        form.addRow(strict)

        def update_gain_controls():
            enabled = mode.currentData() != "Off"
            for control in (preamp, untagged, protect, strict):
                form.setRowVisible(control, enabled)
            if dlg.isVisible():
                dlg.fit_fields()

        mode.currentIndexChanged.connect(update_gain_controls)
        update_gain_controls()
        if self.accept_dialog(dlg, frame):
            values = {
                "lang": lang.currentData(),
                "theme": theme.currentData(),
                "transparency": opacity.value(),
                "fade": fade.value(),
                **audio_values(),
                **video_values(),
                "tray": tray.isChecked(),
                "enqueue": enqueue.isChecked(),
                "reconnect": reconnect.isChecked(),
                **{key: check.isChecked() for key, check in tracking.items()},
                "count_seconds": seconds.value(),
                "count_percent": portion.value(),
                "replaygain": mode.currentData(),
                "rg_preamp": preamp.value(),
                "rg_untagged": untagged.value(),
                "rg_protect": protect.isChecked(),
                "rg_strict": strict.isChecked(),
            }
            if not launcher.PREVIEW:
                values.update(update_checks=updates.isChecked(), update_prompt_seen=True)
            changed = {key for key, value in values.items() if self.s[key] != value}
            if changed:
                self.s.update(values)
                self.engine.restrict_history()
                self.video_controls.sync()
                self.dirty()
                gain_changed = not changed.isdisjoint(GAIN_OPTIONS)
                if gain_changed or "mono" in changed:
                    self.configure_decks()
                if "lang" in changed:
                    self.build()
                else:
                    if "theme" in changed:
                        self.apply_theme()
                    if "tray" in changed:
                        self.update_caption()
                    if gain_changed:
                        self.sync()
            if click is not None and single.isChecked() != click:
                self.tray.configure_click(single.isChecked())
            if not launcher.PREVIEW and actions.isChecked() != file_actions.enabled():
                try:
                    file_actions.configure(actions.isChecked())
                except OSError as error:
                    self.error(str(error))
            if pending_output is not None:
                self.engine.set_output(pending_output)
        elif self.transparency != self.s["transparency"]:
            self.preview_transparency(self.s["transparency"])
        dlg.deleteLater()

    def eq_dialog(self):
        if self.equalizer is None:
            dlg = self.equalizer = EqualizerDialog(self)
            dlg.setWindowFlag(Qt.WindowType.WindowMinMaxButtonsHint)

            def finished():
                self.equalizer = None
                dlg.deleteLater()

            dlg.finished.connect(finished)
        dlg = self.equalizer
        if dlg.isMinimized():
            dlg.setWindowState(dlg.windowState() & ~Qt.WindowState.WindowMinimized)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def audio_tools(self, tracks):
        if not tracks or all(web(src) for src in tracks):
            return []

        def gains(menu):
            group = menu.addMenu(self.t("Scan ReplayGain"))
            self.fill(
                group,
                [
                    ("Track gain", lambda: self.scan_gain(tracks)),
                    ("Album gain", lambda: self.scan_gain(tracks, album=True)),
                ],
            )

        items = []
        if len(tracks) == 1 and Path(tracks[0]).is_file():
            items.append(("Convert", lambda: self.convert(tracks[0])))
        items.extend([("Convert selection…", lambda: self.convert_selection(tracks)), gains])
        return items

    def scan_gain(self, tracks, *, album=False):
        from gain_dialog import GainDialog

        if self.tag_jobs:
            return self.show_notice(self.t("Already saving tags"))
        dialog = GainDialog(self, tracks, album=album)
        dialog.exec()
        dialog.deleteLater()

    def convert_selection(self, tracks):
        from conversion_dialog import ConversionDialog

        if self.convert_job:
            self.conversion_dialog.raise_()
            return self.conversion_dialog.activateWindow()
        if self.batch_converter is None:
            dialog = self.batch_converter = ConversionDialog(self, tracks)

            def finished():
                self.batch_converter = None
                dialog.deleteLater()

            dialog.finished.connect(finished)
        dialog = self.batch_converter
        if dialog.isMinimized():
            dialog.showNormal()
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def edit_files(self, sources):
        if len(sources) == 1:
            if not web(sources[0]):
                self.edit_tags(sources[0])
            return
        if not sources:
            return
        if self.tag_jobs:
            return self.show_notice(self.t("Already saving tags"))
        dialog = BatchTagDialog(self, sources)
        dialog.exec()
        dialog.deleteLater()

    def edit_tags(self, src):
        if src in self.tag_jobs:
            return
        try:
            original = signature(Path(src))
        except OSError as err:
            self.error(str(err))
            return
        info = metadata(src)
        editable = ext(src) in EDITABLE
        dlg, layout = self.dialog("Edit tags" if editable else "File info")
        dlg.setMinimumWidth(495)
        body = box(dlg.scrollable_fields(), True, 12, 4)
        details = box(gap=16)
        if not editable:
            art = Art(self.art_pool)
            art.load(src)
            details.addWidget(art)
        specs = box(vertical=True, gap=5)
        filename = Elided("artist")
        filename.show_text(Path(src).name)
        filename.setToolTip(src)
        specs.addWidget(filename)
        specs.addWidget(
            label(
                "  ·  ".join(
                    filter(
                        None,
                        [
                            info["fmt"],
                            clock(info["length"]) if info["length"] else "",
                            f"{info['rate'] / 1000:g} kHz" if info.get("rate") else "",
                            f"{info['bitrate']} kbps" if info.get("bitrate") else "",
                        ],
                    )
                )
            )
        )
        details.addLayout(specs, 1)
        body.addLayout(details)
        if editable:
            artwork = CoverChoice(self, src)
            body.addWidget(artwork)
        form = QFormLayout()
        form.setVerticalSpacing(6)
        fields = {}
        for field, title in FIELDS.items():
            edit = QLineEdit(info.get(field, ""))
            edit.setReadOnly(not editable)
            edit.setAccessibleName(self.t(title))
            fields[field] = edit
            form.addRow(self.t(title), edit)
        body.addLayout(form)
        if editable and self.accept_dialog(dlg, layout):
            changes = {
                key: field.text().strip()
                for key, field in fields.items()
                if field.text().strip() != info.get(key, "")
            }
            if changes or artwork.artwork is not None:
                job = TagWriter(src, changes, original, artwork.artwork)
                self.tag_jobs[src] = job
                job.saved.connect(self.tags_saved)
                job.failed.connect(self.tag_error)
                job.finished.connect(lambda: self.tag_jobs.pop(src, None))
                job.finished.connect(job.deleteLater)
                self.count.show_text(self.t("Saving") + " …")
                job.start()
        elif not editable:
            close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
            close.rejected.connect(dlg.reject)
            layout.addWidget(close)
            dlg.exec()
        dlg.deleteLater()

    def tag_error(self, message):
        self.refresh_background()
        self.error(self.t(message))

    def tags_saved(self, src, info):
        self.files_updated({src: info})

    def files_updated(self, updates):
        if not updates:
            return
        now = int(time())
        self.pending_tags.difference_update(updates)
        self.lookup.update(updates)
        library = self.library_paths.intersection(updates)
        for src in library:
            self.update_library_date(src, now)
        if library:
            self.dirty()
        if self.src in updates:
            self.art.load(self.src)
            self.show_track()
        self.refresh_background()

    def convert(self, src):
        if self.batch_converter:
            return self.convert_selection([src])
        if self.convert_job:
            self.conversion_dialog.raise_()
            return self.conversion_dialog.activateWindow()
        path, fmt = QFileDialog.getSaveFileName(
            self,
            self.t("Convert"),
            music_location(Path(src).stem),
            "FLAC (*.flac);;MP3 (*.mp3);;WAV (*.wav);;Opus (*.opus);;AAC (*.m4a)",
        )
        if not path:
            return
        suffix = fmt.split("*")[1].rstrip(")")
        if not path.lower().endswith(suffix):
            path += suffix
        if Path(path).exists() or Path(path).is_symlink():
            return self.error(path + " · " + self.t("Name") + "?")
        seconds = self.info(src)["length"]
        job = self.convert_job = Conversion(path, seconds, self)
        dialog = self.conversion_dialog = QProgressDialog(
            "", self.t("Cancel"), 0, 100 if seconds else 0, self
        )
        dialog.setWindowTitle(self.t("Convert"))
        name = QLabel()
        name.setTextFormat(Qt.TextFormat.PlainText)
        name.setText(
            name.fontMetrics().elidedText(Path(path).name, Qt.TextElideMode.ElideMiddle, 360)
        )
        name.setToolTip(path)
        dialog.setLabel(name)
        dialog.setValue(0)
        dialog.canceled.connect(job.cancel)
        dialog.rejected.connect(job.cancel)
        job.progress.connect(dialog.setValue)

        def done(message):
            self.convert_job = None
            self.conversion_dialog = None
            dialog.hide()
            dialog.deleteLater()
            job.deleteLater()
            if self.shutting_down or job.cancelled:
                return
            if message:
                self.error(message)
            else:
                self.add([path])

        job.completed.connect(done)
        dialog.show()
        job.encode(src)

    def shortcuts(self):
        self.video_keys = {
            "F": ("Full screen", self.video.toggle_fullscreen),
            "A": ("Audio track", lambda: self.cycle_stream("audio")),
            "T": ("Subtitles", lambda: self.cycle_stream("text")),
            "Shift+F10": ("Menu", self.video_menu),
            "Alt+V": ("Video", self.toggle_video),
        }
        self.keys = {
            "Space": ("Play / Pause", self.toggle),
            "Z": ("Previous", lambda: self.step(-1)),
            "X": ("Play", self.play_from_key),
            "C": ("Pause", self.toggle),
            "V": ("Stop", self.engine.stop),
            "B": ("Next", lambda: self.step(1)),
            "S": ("Shuffle", self.shuffle_click),
            "R": ("Repeat", self.cycle),
            "J": ("Search", self.jump),
            "Ctrl+Shift+J": ("Jump to track", self.jump_dialog_open),
            "F3": ("Search", self.jump),
            "Ctrl+J": ("Jump to time", self.jump_time),
            "Ctrl+T": ("Remaining time", self.toggle_time),
            "Ctrl+H": ("History", lambda: self.show_collection("History")),
            "Ctrl+A": ("Select all", lambda: self.table.selectAll()),
            "Ctrl+N": ("New playlist", self.prompt_playlist),
            "Alt+P": ("Playlists", lambda: self.show_collection("Playlists")),
            "Alt+M": ("Minimize", self.showMinimized),
            "Alt+W": (
                "Main window",
                lambda: self.desk.toggle_main() if self.desk else self.minimize(),
            ),
            "Ctrl+V": ("Stop after current", self.stop_later),
            "Shift+V": ("Fade out and stop", self.engine.fade_stop),
            "Q": (
                "Play next",
                lambda: (
                    self.toggle_requests(self.edit_selection())
                    if self.view == "Queue" and self.s["request_q"]
                    else self.enqueue(self.edit_selection(), True)
                ),
            ),
            "Ctrl+I": ("Invert selection", self.invert_selection),
            "Ctrl+R": ("Reverse order", self.arrange),
            "Ctrl+Shift+R": ("Randomize order", lambda: self.arrange(True)),
            "Ctrl+Del": ("Keep selected tracks", self.crop_selection),
            "Shift+F10": ("Menu", self.row_menu),
            "Ctrl+Alt+Home": ("Move to top", lambda: self.place(self.edit_selection(), 0)),
            "Ctrl+Alt+End": (
                "Move to bottom",
                lambda: self.place(self.edit_selection(), len(self.collection())),
            ),
            "Alt+V": ("Video", self.toggle_video),
            "Alt+F": ("Menu", self.main_menu),
            "Alt+Space": ("Menu", self.window_menu),
            "Alt+3": ("Edit tags", self.tag_selected),
            "Left": ("−5 s", lambda: self.engine.seek(self.engine.position - 5)),
            "Right": ("+5 s", lambda: self.engine.seek(self.engine.position + 5)),
            "Up": ("Volume +", lambda: self.set_volume(self.s["volume"] + 5)),
            "Down": ("Volume −", lambda: self.set_volume(self.s["volume"] - 5)),
            "Ctrl+O": ("Open files", lambda: self.files(True)),
            "L": ("Open files", lambda: self.files(True)),
            "Shift+L": ("Open folder", lambda: self.folder(True)),
            "Ctrl+L": ("Open URL", self.url),
            "Ctrl+S": ("Save playlist", self.export),
            "Ctrl+F": ("Search", self.focus_search),
            "Ctrl+Alt+W": ("Skins", lambda: self.skins_menu(keyboard=True)),
            "Ctrl+Shift+D": ("Dock all", lambda: self.desk.dock() if self.desk else None),
            "Alt+L": (
                "Library",
                lambda: (
                    self.desk.toggle("library") if self.desk else self.show_collection("Library")
                ),
            ),
            "Alt+E": (
                "Queue",
                lambda: (
                    self.desk.toggle("playlist") if self.desk else self.show_collection("Queue")
                ),
            ),
            "Alt+G": (
                "Equalizer",
                lambda: self.desk.toggle_equalizer() if self.desk else self.eq_dialog(),
            ),
            "Ctrl+W": ("Compact mode", self.toggle_compact),
            "Ctrl+P": ("Settings", self.preferences),
            "Ctrl+Q": ("Quit", self.exit_app),
            "Alt+Up": (
                "Move up",
                lambda: self.move_tracks(self.edit_selection(), -1),
            ),
            "Alt+Down": (
                "Move down",
                lambda: self.move_tracks(self.edit_selection(), 1),
            ),
            "Del": ("Remove", self.remove_selected),
            "F1": ("Shortcuts", self.help),
        }
        # Keep text editing shortcuts and arrows available to Qt input controls.
        for key in self.keys:
            if "+" in key or key in ("F1", "F3"):
                shortcut = QShortcut(QKeySequence(key), self)
                shortcut.setAutoRepeat(key in ("Alt+Up", "Alt+Down"))
                shortcut.activated.connect(lambda key=key: self.run_key(key))
        QApplication.instance().installEventFilter(self)

    def run_key(self, key):
        if self.desk and self.desk.panels["main"].modern and key == "Alt+P":
            from modern_menus import accelerator

            if accelerator(self.desk, key):
                return
        if self.desk and self.desk.editor_active() and self.desk.panels["playlist"].command(key):
            return
        self.keys[key][1]()

    def activate_queue_offset(self, offset):
        self.shuffle_order.reset()
        self.start(max(0, min(self.index + offset, len(self.queue) - 1)))

    def shuffle_click(self):
        self.option("shuffle", not self.s["shuffle"])

    def prepare_wayland_menu(self, menu):
        # A compositor may reject a popup grab made with a keyboard serial.
        # Keep QMenu's keyboard handling but ask Qt Wayland for a non-grabbing
        # native popup, including submenus opened from that popup.
        flags = Qt.WindowType
        handle = menu.windowHandle()
        if not handle or menu.windowType() != flags.Popup:
            return
        parent = menu.parentWidget()
        nested = (
            isinstance(parent, QMenu)
            and parent.windowHandle()
            and parent.windowHandle().type() == flags.ToolTip
        )
        role = flags.ToolTip if self.keyboard_input or nested else flags.Popup
        if handle.type() != role:
            handle.setFlags((handle.flags() & ~flags.WindowType_Mask) | role)

    def eventFilter(self, obj, event):
        kind = event.type()
        if (
            kind == QEvent.Type.MouseButtonPress
            and self.view == "Queue"
            and obj is self.table.viewport()
            and self.request_click(event)
        ):
            row = self.table.rowAt(event.position().toPoint().y())
            if 0 <= row < len(self.visible):
                self.toggle_requests([self.visible[row]])
                return True
        if (
            kind == QEvent.Type.ToolTip
            and self.desk
            and not self.s["skin_show_tips"]
            and isinstance(obj, QWidget)
            and (obj.window() is self or obj.window() in self.desk.panels.values())
        ):
            # Suppress hover hints only. Explicit EQ gain readouts and
            # accessible names remain available during adjustments.
            event.ignore()
            return True
        if kind == QEvent.Type.Expose and QApplication.platformName() == "xcb" and obj.isExposed():
            # Setting a flag before the native window is mapped can replace
            # its XID before QWidget has finished processing the Show event.
            for widget in (self, *self.visible_tools()):
                if obj is widget.windowHandle():
                    self.apply_on_top(widget)
                    break
        if (
            kind == QEvent.Type.WindowActivate
            and obj is self
            and QApplication.platformName() == "xcb"
        ):
            # Xfwm may activate the parent last when mapping a detached
            # panel. Forward focus to the dialog still blocking the player.
            modal = QApplication.activeModalWidget()
            if isinstance(modal, PlayerDialog) and modal.parentWidget() is self:
                modal.raise_()
                modal.activateWindow()
        # A legacy XEmbed host can vanish without a D-Bus owner change. Qt
        # hides its top-level icon widget on loss. Coalesce hide events and
        # confirm the tray is still absent after the same restart grace period.
        if (
            kind == QEvent.Type.Hide
            and self.in_tray
            and self.tray_check is not None
            and not self.wayland
            and obj.isWidgetType()
            and obj.isWindow()
        ):
            self.tray_check.start(TRAY_GRACE_MS)
        if self.pending_frames and obj in self.pending_frames:
            if kind == QEvent.Type.Paint and obj.isWidgetType() and (handle := obj.windowHandle()):
                self.pending_frames.remove(obj)
                self.pending_frames.add(handle)
                handle.requestUpdate()
            elif kind == QEvent.Type.UpdateRequest and obj.isWindowType():
                self.pending_frames.remove(obj)
                if not self.pending_frames:
                    self.dialog_timer.start(0)
        if self.wayland:
            if kind in (QEvent.Type.KeyPress, QEvent.Type.Shortcut):
                if self.desk:
                    self.desk.cancel_refocus()
                self.keyboard_input = True
            elif kind in (
                QEvent.Type.MouseButtonPress,
                QEvent.Type.TouchBegin,
                QEvent.Type.TabletPress,
            ):
                if self.desk:
                    self.desk.cancel_refocus()
                self.keyboard_input = False
            elif kind == QEvent.Type.Show and isinstance(obj, QMenu):
                self.prepare_wayland_menu(obj)
        if self.wayland and kind == QEvent.Type.Expose:
            # Wayland can clear WindowMinimized while the compositor still
            # withholds frames. Resume the analyzer only when exposed again.
            if obj is self.windowHandle() and self.player_exposed != obj.isExposed():
                self.player_exposed = obj.isExposed()
                self.update_visuals()
                if self.desk:
                    self.desk.ticker()
                self.draw_time(self.engine.position, self.engine.duration)
            elif obj is self.video.windowHandle() and self.video_exposed != obj.isExposed():
                self.video_exposed = obj.isExposed()
                self.engine.set_video_visible(self.video_visible())
                self.video_controls.sync()
            if obj is self.windowHandle() or not self.player_exposed:
                self.update_show_action()
            return False
        if (
            kind == QEvent.Type.Show
            and self.desk
            and isinstance(obj, QDialog)
            and obj.parentWidget() is self
            and not isinstance(obj, QFileDialog)
            and not obj.isFullScreen()
            and QApplication.platformName() == "xcb"
            and not obj.property("lwPositioned")
        ):
            obj.setProperty("lwPositioned", True)
            self.desk.place_tool(obj, self.screen().availableGeometry())
        if (obj is self or obj is self.video) and kind in (
            QEvent.Type.Show,
            QEvent.Type.Hide,
            QEvent.Type.WindowStateChange,
        ):
            if obj is self:
                if kind == QEvent.Type.Show:
                    self.player_exposed = True
                if kind == QEvent.Type.WindowStateChange:
                    self.update_caption()
                if self.desk:
                    self.desk.visibility()
                self.update_visuals()
                self.draw_time(self.engine.position, self.engine.duration)
                self.update_show_action()
            elif obj is self.video:
                if kind == QEvent.Type.Show:
                    self.video_exposed = True
                self.engine.set_video_visible(self.video_visible())
                self.video_controls.sync()
            return False
        if kind != QEvent.Type.KeyPress or not isinstance(obj, QWidget):
            return False
        if keyboard_navigation.navigate(self, obj, event):
            return True
        if self.desk and self.desk.moving and event.key() == Qt.Key.Key_Escape:
            self.desk.finish_move(cancel=True)
            return True
        if (
            self.desk
            and event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down)
            and event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
            == Qt.KeyboardModifier.ShiftModifier
        ):
            editor = self.desk.panels["playlist"]
            targets = (self, self.desk.panels["main"], editor)
            if (
                editor.isVisible()
                and not editor.shaded
                and obj in targets
                and (obj is editor or QApplication.focusWidget() in (*targets, None))
            ):
                editor.extend_selection(step=1 if event.key() == Qt.Key.Key_Down else -1)
                return True
        if (
            self.desk
            and self.desk.panels["main"].modern
            and (obj.window() is self or obj.window() in self.desk.panels.values())
            and event.modifiers()
            in (
                Qt.KeyboardModifier.AltModifier,
                Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier,
            )
            and not isinstance(obj, (QComboBox, QLineEdit))
        ):
            from modern_menus import accelerator

            if not event.isAutoRepeat() and accelerator(
                self.desk, QKeySequence(event.keyCombination()).toString()
            ):
                return True
        if self.desk and obj.window() in self.desk.panels.values():
            if event.modifiers() != Qt.KeyboardModifier.NoModifier:
                name = QKeySequence(event.keyCombination()).toString()
                editing = isinstance(obj, (QComboBox, QLineEdit))
                if name in self.keys and (
                    not editing or name in ("Alt+W", "Alt+L", "Alt+P", "Ctrl+H", "Ctrl+F")
                ):
                    if not event.isAutoRepeat() or name in ("Alt+Up", "Alt+Down"):
                        self.run_key(name)
                    return True
        elif obj.window() not in (self, self.video):
            return False
        key = event.key()
        if obj.window() == self.video:
            name = QKeySequence(event.keyCombination()).toString()
            if key == Qt.Key.Key_Menu:
                name = "Shift+F10"
            if name in self.video_keys:
                if not event.isAutoRepeat():
                    self.video_keys[name][1]()
                return True
        if event.modifiers() not in (
            Qt.KeyboardModifier.NoModifier,
            Qt.KeyboardModifier.KeypadModifier,
        ):
            return False
        if self.desk and (
            obj is getattr(self.desk.panels["library"], "navigation", None)
            or obj.objectName() == "modernBrowser"
        ):
            return False
        if isinstance(obj, QComboBox):
            return False
        if isinstance(obj, QLineEdit):
            if (
                obj is self.search
                and self.waiting_search
                and key in (Qt.Key.Key_Down, Qt.Key.Key_Up)
            ):
                self.pending_search_key = key
                return True
            if key in (Qt.Key.Key_Down, Qt.Key.Key_Up) and self.visible:
                self.focus_list(0 if key == Qt.Key.Key_Down else len(self.visible) - 1)
                return True
            if (
                key == Qt.Key.Key_Escape
                and self.desk
                and obj is self.search
                and not self.search.text()
                and self.desk.panels["library"].isWindow()
            ):
                self.desk.toggle("library")
                self.activateWindow()
                self.setFocus()
                return True
            if key == Qt.Key.Key_Escape:
                self.search.clear()
                if obj.window() == self:
                    self.setFocus()
                return True
            return False
        if (
            key == Qt.Key.Key_Escape
            and self.search.isVisible()
            and self.search.text()
            and obj.window() == self
        ):
            self.search.clear()
            return True
        if key == Qt.Key.Key_F11 and self.desk:
            main = self.desk.panels["main"]
            if main.modern and (main.visual_window or (main.expanded and not main.video_page)):
                from modern_vis import fullscreen

                if not event.isAutoRepeat():
                    fullscreen(main)
                return True
        if key == Qt.Key.Key_Menu and (obj == self.table or self.desk):
            self.run_key("Shift+F10")
            return True
        if key in (Qt.Key.Key_Enter, Qt.Key.Key_Return) and obj == self.table and self.selected():
            self.play_selection(self.selected()[0])
            return True
        if obj == self.table and key in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            return False
        name = QKeySequence(key).toString()
        if event.modifiers() == Qt.KeyboardModifier.KeypadModifier:
            if key in (Qt.Key.Key_1, Qt.Key.Key_3):
                if self.queue:
                    self.activate_queue_offset(-10 if key == Qt.Key.Key_1 else 10)
                return True
            name = {
                "0": "L",
                "2": "Down",
                "4": "Z",
                "5": "X",
                "6": "B",
                "7": "Left",
                "8": "Up",
                "9": "Right",
            }.get(name, name)
        if (
            self.desk
            and obj == self.desk.panels["playlist"]
            and name in ("Return", "Enter", "Home", "End", "PgUp", "PgDown", "Del", "Q")
        ):
            if event.isAutoRepeat() and name in ("Del", "Q", "Return", "Enter"):
                return True
            return obj.command(name)
        if name in self.keys:
            if not event.isAutoRepeat() or name in ("Left", "Right", "Up", "Down"):
                self.run_key(name)
            return True
        return False

    def help(self):
        dlg, layout = self.dialog("Shortcuts")
        build = label(
            f"{launcher.APP_TITLE} {launcher.VERSION}  ·  Qt {qVersion()} / {QApplication.platformName()}  ·  Built with OpenAI Codex"
        )
        build.setWordWrap(True)
        build.setToolTip(str(Path(__file__).resolve()))
        build.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(build)
        table = QTableWidget(len(self.keys) + len(self.video_keys) + 1, 2)
        table.setMinimumSize(430, 405)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.horizontalHeader().hide()
        table.verticalHeader().hide()
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for row, (key, (title, _)) in enumerate(self.keys.items()):
            if key == "Q" and self.s["request_q"]:
                title = "Toggle request"
            table.setItem(row, 0, QTableWidgetItem(key))
            text = " / ".join(self.t(part) for part in title.split(" / "))
            table.setItem(row, 1, QTableWidgetItem(text))
        table.setItem(len(self.keys), 0, QTableWidgetItem("Shift+↑ / Shift+↓"))
        table.setItem(len(self.keys), 1, QTableWidgetItem(self.t("Extend track selection")))
        for row, (key, (title, _)) in enumerate(self.video_keys.items(), len(self.keys) + 1):
            table.setItem(row, 0, QTableWidgetItem(f"{self.t('Video')} · {key}"))
            table.setItem(row, 1, QTableWidgetItem(self.t(title)))
        layout.addWidget(table)
        dlg.exec()
        dlg.deleteLater()

    def jump(self):
        if self.desk:
            self.jump_dialog_open()
        else:
            self.switch("Queue")
            self.focus_search()

    def jump_dialog_open(self):
        if self.jump_dialog is None:
            self.jump_dialog = JumpDialog(self)
            self.jump_dialog.finished.connect(lambda: setattr(self, "jump_dialog", None))
            self.jump_dialog.open()
        else:
            self.jump_dialog.raise_()
            self.jump_dialog.query.setFocus()

    def toggle_time(self):
        self.option("remaining_time", not self.s["remaining_time"])

    def stop_later(self):
        if self.engine.current:
            self.engine.stop_after = not self.stop_after
            self.sync()
        elif self.engine.network:
            self.engine.stop()

    def embed_video(self):
        self.desk.panels["main"].video_page = True
        self.inline_video = True
        self.restore_video = False
        self.video.hide()
        self.update_visuals()
        self.desk.panels["main"].update()

    def show_video(self):
        if self.inline_video:
            self.inline_video = False
            self.desk.panels["main"].update()
            if self.in_tray:
                self.restore_video = True
                return
        if not self.video_exposed and self.video.isVisible():
            self.video.hide()
        if self.video.isMinimized():
            self.video.setWindowState(self.video.windowState() & ~Qt.WindowState.WindowMinimized)
        self.video.show()

    def toggle_video(self):
        if self.video_seen:
            if self.video_visible():
                self.video.close()
            else:
                self.show_video()
        elif self.desk and self.desk.panels["main"].modern:
            import modern_vis

            main = self.desk.panels["main"]
            if self.desk.main_hidden:
                self.desk.toggle_main()
            if main.expanded and main.video_page:
                modern_vis.show_video(main, False)
                main.toggle_drawer()
            else:
                if main.shaded:
                    self.desk.shade("main")
                if not main.expanded:
                    main.toggle_drawer()
                modern_vis.show_video(main, True)

    def add_video_menu(self, parent):
        if self.video_seen:
            self.fill_video_menu(parent.addMenu(self.t("Video")))

    def video_menu(self, point=None):
        if not self.video_seen:
            return
        if self.inline_video:
            panel = self.desk.panels["main"]
            menu = QMenu(panel.window())
            self.fill_video_menu(menu)
            area = panel.controls.get("Drawer:Video")
            anchor = area[0].bottomLeft() if area else QPoint(100, 54)
            return self.exec_menu(menu, panel.mapToGlobal(anchor * panel.scale))
        menu = QMenu(self.video)
        self.fill_video_menu(menu)
        if point is None:
            point = self.video.rect().center()
        menu.exec(self.video.mapToGlobal(point))
        menu.deleteLater()

    def fullscreen_video(self):
        if self.inline_video:
            self.show_video()
        self.video.toggle_fullscreen()

    def fill_video_menu(self, menu):
        deck = self.engine.current
        if not deck:
            return
        play = "Pause" if self.engine.state == "Playing" else "Play"
        self.fill(menu, [(play, self.toggle, "Space"), ("Stop", self.engine.stop, "V"), None])
        fullscreen = menu.addAction(self.t("Full screen") + "\tF")
        fullscreen.setCheckable(True)
        fullscreen.setChecked(self.video.isFullScreen())
        fullscreen.triggered.connect(self.fullscreen_video)
        for kind, title, key in (("audio", "Audio track", "A"), ("text", "Subtitles", "T")):
            names = deck.stream_names(kind)
            submenu = menu.addMenu(self.t(title) + "\t" + key)
            submenu.setEnabled(bool(names))
            selected = deck.selected_stream(kind)
            for index in range(-1 if kind == "text" else 0, len(names)):
                text = self.t("Off") if index == -1 else names[index]
                action = submenu.addAction(text.replace("&", "&&"))
                action.setCheckable(True)
                action.setChecked(index == selected)
                action.triggered.connect(
                    lambda checked=False, k=kind, i=index: self.select_stream(deck, k, i)
                )

        self.video_controls.menu(menu, deck)

    def select_stream(self, deck, kind, index):
        if deck is not self.engine.current:
            return
        names = deck.stream_names(kind)
        if index >= len(names) or not deck.request_stream(kind, index):
            return
        if kind == "text":
            self.video_controls.clear()
        title = self.t("Audio track" if kind == "audio" else "Subtitles")
        name = self.t("Off") if index < 0 else names[index]
        self.video.show_message(f"{title} · {name}")

    def cycle_stream(self, kind):
        deck = self.engine.current
        if not deck:
            return
        count = deck.stream_count(kind)
        if not count:
            return
        index = deck.selected_stream(kind) + 1
        if index >= count:
            index = -1 if kind == "text" else 0
        self.select_stream(deck, kind, index)

    def tag_selected(self):
        sel = self.edit_selection()
        if sel:
            rows = self.collection()
            self.edit_files([rows[i] for i in sel])
        elif self.src:
            self.edit_files([self.src])

    def jump_time(self):
        if not self.engine.duration:
            return
        text, ok = QInputDialog.getText(
            self, self.t("Jump to time"), "[hh:]mm:ss", text=clock(self.engine.position)
        )
        if not ok:
            return
        parts = text.strip().split(":")
        if not (
            1 <= len(parts) <= 3
            and all(p.isdecimal() and len(p) <= 6 for p in parts)
            and all(int(p) < 60 for p in parts[1:])
        ):
            self.error("[hh:]mm:ss")
            return
        self.engine.seek(sum(int(p) * 60**i for i, p in enumerate(reversed(parts))))

    def focus_search(self):
        if self.desk:
            self.desk.library()
        if self.compact:
            self.toggle_compact()
        self.search.setFocus()
        self.search.selectAll()

    def update_caption(self):
        maximized = self.isMaximized()
        self.caption.layout().setContentsMargins(
            14, 0 if maximized else 7, 0 if maximized else 7, 8
        )
        self.zoom_btn.describe(self.t("Restore" if maximized else "Maximize"))
        self.zoom_btn.update()
        self.close_btn.describe(self.t("Hide" if self.s["tray"] and self.has_tray() else "Quit"))
        self.centralWidget().unsetCursor()

    def window_menu(self, point=None):
        if self.desk:
            self.desk.menu(self.desk.focus_key(), keyboard=point is None)
            return
        self.menu(
            [
                ("Restore" if self.isMaximized() else "Maximize", self.zoom),
                ("Minimize", self.showMinimized),
                ("Compact mode", self.toggle_compact, "Ctrl+W", self.compact),
                self.add_on_top,
                None,
                ("Hide" if self.s["tray"] and self.has_tray() else "Quit", self.close, "Alt+F4"),
            ],
            point if point is not None else self.mapToGlobal(QPoint(12, self.caption.height())),
        )

    def zoom(self):
        if self.isMaximized():
            self.pending_restore = self.normalGeometry().size()
            self.showNormal()
        else:
            self.showMaximized()

    @contextmanager
    def changing_size(self):
        # Older Qt Wayland clients can commit the new size before the
        # compositor acknowledges unset_maximized. That disconnects the app.
        remap = (
            self.wayland
            and self.isVisible()
            and (self.isMaximized() or self.pending_restore is not None)
        )
        if remap:
            self.hide()
        try:
            if self.pending_restore is not None:
                self.resize(self.pending_restore)
                self.pending_restore = None
            yield
        finally:
            if remap:
                self.show()

    def toggle_compact(self):
        if self.desk:
            self.desk.shade("main")
            return
        with self.changing_size():
            if not self.compact:
                self.restore_maximized = self.isMaximized()
                self.large_size = (
                    self.normalGeometry().size() if self.restore_maximized else self.size()
                )
            if self.isMaximized():
                self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMaximized)
            self.compact = not self.compact
            symbol = "maximize-2" if self.compact else "minimize-2"
            self.compact_btn.setProperty("iconSource", symbol)
            self.compact_btn.setIcon(icon(symbol, self.c["text"]))
            self.bottom.setVisible(not self.compact)
            self.scope.setVisible(not self.compact)
            self.update_visuals()
            self.setMinimumSize(0, 0)
            self.resize(QSize(550, 340) if self.compact else self.large_size)
            if not self.compact and self.restore_maximized:
                self.setWindowState(self.windowState() | Qt.WindowState.WindowMaximized)

    def tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle_window()
        if reason == QSystemTrayIcon.ActivationReason.MiddleClick:
            self.toggle()

    def toggle_window(self):
        if self.desk and self.desk.main_hidden:
            self.reveal()
        elif self.group_visible():
            self.minimize()
        else:
            self.reveal()

    def has_tray(self):
        if isinstance(self.tray, Indicator):
            return self.tray.isVisible()
        return self.tray.isVisible() and QSystemTrayIcon.isSystemTrayAvailable()

    def minimize(self):
        self.dialog_timer.stop()
        self.pending_frames.clear()
        if self.has_tray():
            self.in_tray = True
            for dialog in self.findChildren(PlayerDialog):
                if dialog.isVisible():
                    dialog.in_tray = True
                    dialog.hide()
            if self.video.isVisible():
                self.restore_video = True
                self.video.hide()
            self.hide()
            if self.desk and self.desk.host_hidden:
                self.desk.visibility()
        else:
            self.showMinimized()
        self.sync()

    def reveal(self):
        self.dialog_timer.stop()
        self.pending_frames.clear()
        if self.desk and self.desk.main_hidden:
            self.desk.toggle_main()
        self.in_tray = False
        if not self.player_exposed and self.isVisible():
            # Re-map a minimized Wayland surface on an explicit Show request.
            self.hide()
        if self.isMinimized():
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.show()
        if self.restore_video:
            self.restore_video = False
            self.video.show()
        dialogs = self.findChildren(PlayerDialog)
        for dialog in dialogs:
            if dialog.in_tray and not dialog.isModal():
                dialog.restore_from_tray()
        if self.wayland and any(dialog.in_tray for dialog in dialogs):
            self.pending_frames.update(self.visible_tools())
        if self.pending_frames:
            # Wayland maps sibling windows asynchronously. A late panel can
            # take focus from the search or settings dialog. Wait for the
            # first frame of each, with a fallback for fully covered windows.
            self.pending_frames.add(self)
            self.dialog_timer.start(180)
        else:
            self.reveal_dialogs()
        self.sync()

    def reveal_dialogs(self):
        self.pending_frames.clear()
        if self.in_tray or not self.isVisible() or self.shutting_down:
            return
        for dialog in self.findChildren(PlayerDialog):
            if dialog.in_tray:
                dialog.restore_from_tray()
        target = QApplication.activeModalWidget()
        if target is None and self.desk:
            popup = self.desk.panels["main"].visual_window
            if popup and popup.isVisible() and popup.isFullScreen():
                target = popup
        target = target or self
        target.raise_()
        target.activateWindow()

    def closeEvent(self, event):
        if self.s["tray"] and self.has_tray():
            event.ignore()
            self.minimize()
        else:
            self.exit_app()
            event.accept()

    def exit_app(self):
        # A detached tool can veto Qt's close-all request. Exit the GUI loop
        # directly so aboutToQuit saves the original visibility of every panel.
        QApplication.instance().exit(0)

    def shutdown(self):
        self.shutting_down = True
        if proc := getattr(self, "active_plugin", None):
            proc.kill()
            proc.waitForFinished(1000)
        self.video_controls.lock.change(False)
        self.global_keys.close()
        self.podcasts.shutdown()
        self.portable.shutdown()
        self.settings.close()
        if self.equalizer:
            self.equalizer.close()
        for key in ("station_info", "album_window", "preset_window", "request_dialog"):
            dialog = getattr(self, key, None)
            if dialog:
                dialog.close()
        normal = (
            self.large_size
            if self.compact
            else self.pending_restore or self.normalGeometry().size()
        )
        if self.desk:
            from modern_vis import cleanup

            cleanup(self.desk.panels["main"])
            self.s["skin_positions"] = self.desk.positions()
            self.desk.visibility()
            normal = self.desk.normal_size
        if normal.isValid() and not normal.isEmpty():
            self.s["window_size"] = [normal.width(), normal.height()]
        self.s["maximized"] = (
            self.desk.maximized
            if self.desk
            else (self.restore_maximized if self.compact else self.isMaximized())
        )
        QApplication.instance().removeEventFilter(self)
        self.tray.hide()
        self.engine.close_output()
        self.engine.stop()
        self.scope.cancel()
        self.watcher.shutdown()
        self.library_bar.shutdown()
        self.import_generation += 1
        self.redraw.stop()
        self.notice.stop()
        self.search_timer.stop()
        if self.restorer:
            self.restorer.requestInterruption()
            self.restorer.wait()
        for worker in self.workers:
            worker.requestInterruption()
            worker.wait()
        self.art.cancel()
        self.art_pool.clear()
        self.art_pool.waitForDone()
        for writer in self.tag_jobs.values():
            writer.wait()
        if self.export_job:
            self.export_job.wait()
        if self.import_job:
            self.import_job.wait()
        if self.staged_job:
            self.staged_job.wait()
        if self.convert_job:
            self.convert_job.waitForFinished(-1)
        if self.batch_converter:
            self.batch_converter.shutdown()
        self.save()

    def error(self, message):
        self.reveal()
        dlg = QMessageBox(QMessageBox.Icon.Warning, self.t("Error"), "", parent=self)
        dlg.setTextFormat(Qt.TextFormat.PlainText)
        dlg.setText(message)
        dlg.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dlg.open()


def classic_platform(args):
    """Use XWayland for classic edge snapping when a local X display exists."""
    if os.getenv("QT_QPA_PLATFORM"):
        return []
    choices = platforms(os.environ)
    if len(choices) < 2:
        return ["-platform", choices[0]] if choices else []
    active = len(args) == 1 and args[0].lower().endswith((".wsz", ".wal")) and not web(args[0])
    if not active:
        # Qt chooses its platform before Window reads the session. Limit this
        # preliminary check to the settings header, before the collections.
        path = config_path()
        for source in (path, path.with_suffix(".json.bak")):
            try:
                with source.open("rb") as stream:
                    active = bool(re.search(rb'"skin"\s*:\s*"[^"]', stream.read(4096)))
            except FileNotFoundError:
                continue
            except OSError:
                active = False
            break
        else:
            # The first launch opens Modern Silver, which supports edge snapping.
            active = True
    return ["-platform", ";".join(platforms(os.environ, active))]


def application():
    # Qt 6.10 registers the desktop ID with the portal during construction.
    # Setting it afterwards asks the same D-Bus connection to register twice.
    QApplication.setDesktopFileName(launcher.desktop_id())
    app = QApplication(["linxamp", *classic_platform(sys.argv[1:])])
    app.setApplicationName(launcher.APP_TITLE)
    app.setApplicationVersion(launcher.VERSION)
    app.setApplicationDisplayName(launcher.APP_TITLE)
    app.setStyle("Fusion")
    logo = ROOT / "linxamp.svg"
    window_icon = QIcon(str(logo))
    # Direct source launches can precede installation of Qt's SVG icon plugin.
    if window_icon.pixmap(32).isNull():
        window_icon = rendered_icon(logo.read_bytes(), 128)
    app.setWindowIcon(window_icon)
    app.setQuitOnLastWindowClosed(False)
    return app


def run_player(app, window):
    # Save the layout and stop worker threads before Qt drains deferred deletes.
    # The video window is independent. Destroy both trees while Qt is alive
    # so PyQt never has to tear down a live player during interpreter shutdown.
    app.aboutToQuit.connect(window.shutdown)
    app.aboutToQuit.connect(window.video.deleteLater)
    app.aboutToQuit.connect(window.deleteLater)
    return app.exec()


def main(name, items, action=""):
    app = application()
    window = Window(name)
    window.show()
    window.sync()
    if items:
        window.open_items(items, startup=True, action=action)
    show_associations(window)
    if not launcher.PREVIEW:
        from startup_updates import StartupUpdates

        window.updates = StartupUpdates(window)
        window.updates.timer.start(1200)
    return run_player(app, window)


if __name__ == "__main__":
    sys.exit(main(*launch))
