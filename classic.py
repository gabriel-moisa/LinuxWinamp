"""Dock and undock Winamp-style panels around the existing LinxAmp player."""

from copy import deepcopy
from functools import partial
from pathlib import Path
from typing import ClassVar

from PyQt6.QtCore import QPoint, QRect, Qt, QTimer
from PyQt6.QtGui import QColor, QRegion
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QInputDialog,
    QMenu,
    QMessageBox,
    QPushButton,
    QToolTip,
    QWidget,
)

import modern_library
import modern_shade
import modern_vis
from classic_panels import Editor, Equalizer, Extension, Main, caption
from modern_art import contrast
from panel_layout import (
    BENTO,
    alongside,
    encode,
    extent,
    face_size,
    fit,
    minimum_viewport,
    module_scale,
    relocate,
    rescale_layout,
    tool_position,
    tree,
)
from skin import (
    MODERN,
    MODERN_HEIGHT,
    MODERN_NAME,
    MODERN_WIDTH,
    SKIN_FILTER,
    VIS_HEIGHT,
    directory,
    installed_groups,
)
from skin_render import BASE, CLASSIFIED, SILVER
from state import layout_defaults, valid_layout
from themes import blend, ink, palette
from widgets import DARK, LIGHT, icon, stylesheet


def action(menu, label, callback, checked=None):
    item = menu.addAction(label)
    if checked is not None:
        item.setCheckable(True)
        item.setChecked(checked)
    item.triggered.connect(lambda _: callback())


def playlist_colors(colors):
    """Repair conflicting PLEDIT colors without changing the skin or its menus."""
    background, selected = colors["normalbg"], colors["selectedbg"]
    if selected == background:
        normal = colors["normal"]
        # Spyamp Y2K combines two black backgrounds with dark blue text.
        # Bring its text closer to the contrasting ink before deriving a fill.
        if abs(normal.lightness() - background.lightness()) < 64:
            normal = QColor(blend(normal, ink(background), 0.75))
        return dict(colors, normal=normal, selectedbg=QColor(blend(background, normal, 0.28)))
    # Classic keeps the same two text colors on highlighted rows. If the
    # highlight reverses light and dark and swallows both, soften the fill.
    foreground = ink(selected)
    if foreground != ink(background) and all(
        ink(colors[key]) == foreground for key in ("normal", "current")
    ):
        return dict(colors, selectedbg=QColor(blend(background, selected, 0.22)))
    return colors


def fill_skins(w, menu):
    current = w.s["skin"]
    action(menu, "LinxAmp", partial(w.set_skin, ""), not current)
    action(menu, MODERN_NAME, partial(w.set_skin, MODERN), current == MODERN)
    first, other = installed_groups(w.s)
    if current and current != MODERN and Path(current) not in first and Path(current) not in other:
        other.append(Path(current))
    for path in first + other:
        if first and other and path == other[0]:
            menu.addSeparator()
        action(
            menu, path.stem.replace("&", "&&"), partial(w.set_skin, str(path)), str(path) == current
        )
    menu.addSeparator()

    def browse():
        path, _ = QFileDialog.getOpenFileName(w, w.t("Skins"), str(directory(w.s)), SKIN_FILTER)
        if path:
            w.set_skin(path)

    def manage():
        from skin_manager import show_manager

        show_manager(w)

    action(menu, w.t("Open files") + "…", browse)
    action(menu, w.t("Manage skins") + "…", manage)


class Classic(QWidget):
    names: ClassVar = {
        "main": "Main window",
        "eq": "Equalizer",
        "playlist": "Queue",
        "library": "Library",
        "thinger": "Thinger",
    }

    def __init__(self, w, skin):
        super().__init__(w)
        self.w = w
        self.s = w.s
        self.skin = skin
        self.styled = None
        # Session-only. The main panel retains its slot so hiding it never
        # shifts adjacent tools or changes a saved layout.
        self.main_hidden = False
        self.host_hidden = False
        self.refocus_timer = QTimer(self)
        self.refocus_timer.setSingleShot(True)
        self.refocus_timer.timeout.connect(self.restore_tool_focus)
        self.pending_focus = None
        self.drag_source = None
        self.moving = None
        self.row_height = w.table.verticalHeader().defaultSectionSize()
        self.scale = 1
        self.title = ""
        self.offset = 0
        self.last_time = None
        self.timer = QTimer(self)
        self.timer.setInterval(260)
        self.timer.timeout.connect(self.scroll_title)
        self.handles = {}
        self.screen_origins = {}
        self.refit_timer = QTimer(self)
        self.refit_timer.setSingleShot(True)
        self.refit_timer.timeout.connect(self.refit)
        app = QApplication.instance()
        app.focusChanged.connect(self.update_titles)
        app.focusWindowChanged.connect(self.update_titles)
        if w.wayland:
            app.focusWindowChanged.connect(self.wait_for_focus)
        app.screenAdded.connect(self.watch_screen)
        app.screenAdded.connect(self.request_fit)
        app.screenRemoved.connect(self.request_fit)
        for screen in app.screens():
            self.watch_screen(screen)
        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.panels = {
            key: cls(self, key)
            for key, cls in (
                ("main", Main),
                ("eq", Equalizer),
                ("thinger", Extension),
                ("playlist", Editor),
                ("library", Extension),
            )
        }
        self.normal_size = w.normalGeometry().size() if w.isMaximized() else w.size()
        self.maximized = w.isMaximized()
        if self.maximized:
            w.setWindowState(w.windowState() & ~Qt.WindowState.WindowMaximized)
        self.root = w.takeCentralWidget()
        self.root.setParent(w)
        self.root.hide()
        w.bottom.setParent(self.panels["library"])
        w.setCentralWidget(self)

    def update_titles(self):
        if self.s["skin_dim_titles"]:
            for panel in self.panels.values():
                if panel.isVisible():
                    panel.update(0, 0, panel.width(), round(14 * panel.scale) + 1)

    def watch_screen(self, screen):
        screen.availableGeometryChanged.connect(self.request_fit)
        screen.logicalDotsPerInchChanged.connect(self.request_fit)
        screen.geometryChanged.connect(self.display_changed)

    def watch_windows(self):
        for key, window in self.windows():
            handle = window.windowHandle()
            if handle and self.handles.get(key) is not handle:
                self.handles[key] = handle
                handle.screenChanged.connect(self.request_fit)
                # arrange() already fitted the main screen. Only a new tool
                # mapped to a different display may need a second measurement.
                if key != "main" and window.screen() != self.w.screen():
                    self.request_fit()

    def display_changed(self):
        # XWayland can restore each surface to the monitor where it was
        # first mapped when an output changes mode. Save the placement
        # before those configure events arrive, once per sequence.
        if QApplication.platformName() == "xcb" and self.visible() and not self.moving:
            for key, window in self.windows():
                if window.isVisible() and not window.isMinimized():
                    self.screen_origins.setdefault(key, window.pos())
        self.request_fit()

    def request_fit(self):
        # A monitor or workspace change can emit several signals before
        # the compositor has finished updating all available rectangles.
        self.refit_timer.start(80)

    def refit(self):
        origins, self.screen_origins = self.screen_origins, {}
        if self.panels and self.visible() and not self.moving:
            for key, window in self.windows():
                point = origins.get(key)
                if point is not None and window.pos() != point and QApplication.screenAt(point):
                    window.move(point)
            self.reflow()
            self.sync()

    def positions(self):
        points = self.s["skin_positions"].copy()
        if self.moving is not None:
            return points
        if QApplication.platformName() == "xcb":
            for key, window in self.windows():
                if not window.isMinimized() and window.isVisible():
                    points[key] = [window.x(), window.y()]
        return points

    def windows(self):
        yield "main", self.w
        for key, panel in self.panels.items():
            if panel.isWindow() and key in self.s["skin_floating"]:
                yield key, panel

    def restore_positions(self):
        if QApplication.platformName() != "xcb":
            return
        screens = {}
        for key, window in self.windows():
            if key not in self.s["skin_positions"]:
                continue
            point = QPoint(*self.s["skin_positions"][key])
            screen = QApplication.screenAt(point) or self.w.screen()
            screens.setdefault(screen, []).append((window, QRect(point, window.size())))
        for screen, windows in screens.items():
            bounds = screen.availableGeometry()
            group = QRect()
            for _, rect in windows:
                group = group.united(rect)

            # If possible, shift all windows by the same amount after a
            # monitor change, preserving space between floating tools.
            def shift(start, end, low, high):
                if end - start > high - low:
                    return 0
                return max(low - start, min(0, high - end))

            dx = shift(group.left(), group.right(), bounds.left(), bounds.right())
            dy = shift(group.top(), group.bottom(), bounds.top(), bounds.bottom())
            for window, rect in windows:
                x = max(bounds.left(), min(rect.x() + dx, bounds.right() + 1 - rect.width()))
                y = max(bounds.top(), min(rect.y() + dy, bounds.bottom() + 1 - rect.height()))
                window.move(x, y)
                if window is not self.w and rect.topLeft() != QPoint(x, y):
                    self.recover_tool(window, bounds)

    def recover_tool(self, panel, bounds):
        # A removed monitor can collapse several independent tools into
        # the same corner. Preserve deliberate overlaps in unchanged layouts.
        if panel is self.moving or panel.key not in self.s["skin_panels"]:
            return
        exposed = QRegion(QRect(panel.pos(), panel.size()))
        for other in self.occupied(panel):
            exposed -= QRegion(other)
        if exposed.isEmpty():
            self.place_tool(panel, bounds)
            panel.raise_()

    def save_layout(self):
        w = self.w
        name, ok = QInputDialog.getText(w, w.t("Save layout"), w.t("Name"))
        name = name.strip()
        if not ok or not name:
            return
        layouts = self.s["layouts"].copy()
        existing = next((k for k in layouts if k.casefold() == name.casefold()), None)
        if existing:
            if not self.confirm_layout("Replace layout", existing):
                return
            name = existing
        layout = valid_layout(self.s)
        layout["skin_positions"] = self.positions()
        layouts[name] = deepcopy(layout)
        self.s["layouts"] = layouts
        w.dirty()

    def confirm_layout(self, title, name):
        box = QMessageBox(QMessageBox.Icon.Question, self.w.t("Layouts"), "", parent=self.w)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(self.w.t(title) + " · " + name + "?")
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        accepted = box.exec() == QMessageBox.StandardButton.Yes
        box.deleteLater()
        return accepted

    def delete_layout(self, name):
        if self.confirm_layout("Delete layout", name):
            self.s["layouts"] = {k: v for k, v in self.s["layouts"].items() if k != name}
            self.w.dirty()

    def load_layout(self, name):
        self.s.update(deepcopy(self.s["layouts"][name]))
        self.arrange()
        self.restore_positions()
        self.sync()
        self.w.dirty()

    def modern_layout(self, mode):
        """Apply an explicit arrangement without replacing the user's zoom settings."""
        self.main_hidden = False
        if mode == "bento":
            # Keep one host, engine and set of keyboard shortcuts. The same
            # panes can still be detached and returned to their slots.
            self.s.update(
                skin_panels=["library", "playlist"],
                skin_shaded=[],
                skin_floating=[],
                skin_wide=False,
                skin_aligned=False,
                modern_visual=False,
                modern_width=3 * MODERN_WIDTH,
                modern_library_height=400,
            )
            self.change("skin_layout", BENTO)
            self.w.switch("Library")
            return
        panels = [] if mode == "visual" else ["playlist"]
        if mode != "library":
            panels.append("eq")
        if mode != "eq":
            panels.append("library")
        self.s.update(
            skin_panels=panels,
            skin_shaded=[],
            skin_floating=[],
            modern_visual=mode == "visual",
            modern_width=807 if mode == "visual" else MODERN_WIDTH,
            modern_vis_height=230 if mode == "visual" else VIS_HEIGHT,
            modern_library_height=349 if mode == "visual" else 400,
        )
        self.panels["eq"].config_tab = "eq"
        self.align_panels(True)
        if "library" in panels:
            self.w.switch("Library")
        if mode == "visual" and self.w.video_seen:
            self.w.embed_video()

    def layout_menu(self, menu):
        layouts = self.s["layouts"]
        if self.skin.artwork == MODERN:
            from modern_menus import title

            presets = menu.addMenu(MODERN_NAME)
            for mode, name in (
                ("library", "Media Library"),
                ("eq", "Equalizer"),
                ("visual", "Visualizations"),
            ):
                action(presets, title(self.w, name), partial(self.modern_layout, mode))
            action(menu, "Bento", partial(self.modern_layout, "bento"))
            menu.addSeparator()
        action(menu, self.w.t("Align panels"), self.align_panels, self.s["skin_aligned"])
        for key, label in (
            ("skin_keep_size", "Keep size when docking"),
            ("skin_easy_move", "Drag from blank areas"),
            ("skin_dim_titles", "Dim inactive titles"),
        ):
            action(menu, self.w.t(label), partial(self.change, key, not self.s[key]), self.s[key])
        if QApplication.platformName() == "xcb":
            distances = menu.addMenu(self.w.t("Snap distance"))
            distance = self.s["skin_snap_distance"]
            for size in sorted({0, 6, 12, 18, 24, 32, 48, 64, distance}):
                label = f"{size} px" if size else self.w.t("Off")
                action(
                    distances,
                    label,
                    partial(self.change, "skin_snap_distance", size),
                    size == distance,
                )
        menu.addSeparator()
        action(menu, self.w.t("Save layout") + "…", self.save_layout)
        if layouts:
            delete = menu.addMenu(self.w.t("Delete layout"))
            menu.addSeparator()
            for name in layouts:
                label = name.replace("&", "&&")
                action(menu, label, partial(self.load_layout, name))
                action(delete, label, partial(self.delete_layout, name))

    def restore(self):
        modern_vis.cleanup(self.panels["main"])
        self.s["skin_positions"] = self.positions()
        self.timer.stop()
        self.refit_timer.stop()
        self.cancel_refocus()
        w = self.w
        for panel in self.panels.values():
            panel.hide()
            # Hit-test callbacks can reference their own panel. Release them
            # with the old window instead of retaining the high-DPI pixmaps.
            panel.controls.clear()
        modern_library.restore(self.panels["library"])
        w.takeCentralWidget()
        self.hide()
        w.bottom.setStyleSheet("")
        w.bottom.layout().setContentsMargins(12, 12, 12, 12)
        w.bottom.layout().setSpacing(7)
        w.playlist_bar.layout().setSpacing(5)
        for button in w.bottom.findChildren(QPushButton):
            button.setFixedHeight(34)
        for field in (w.search, w.playlist_combo, w.country_combo):
            field.setMinimumHeight(0)
            field.setMaximumHeight(16777215)
        w.table.model().set_colors(w.c)
        self.library_icons(w.c["text"], w.c["muted"])
        w.table.verticalHeader().setDefaultSectionSize(self.row_height)
        w.content_layout.addWidget(w.bottom, 1)
        w.bottom.setVisible(not w.compact)
        w.clearMask()
        w.setMinimumSize(0, 0)
        w.setMaximumSize(16777215, 16777215)
        w.setCentralWidget(self.root)
        self.root.show()
        if self.host_hidden and not w.in_tray:
            w.show()
        w.resize(self.normal_size)
        if self.maximized:
            w.setWindowState(w.windowState() | Qt.WindowState.WindowMaximized)
        self.panels.clear()
        self.deleteLater()

    def side_by_side(self):
        main = self.panels["main"]
        editor = self.panels["playlist"]
        if not editor.isWindow() and "playlist" in self.s["skin_panels"]:
            return editor.x() >= main.geometry().right() + 1 or editor.geometry().right() < main.x()
        return self.s["skin_wide"]

    def align_panels(self, wide=None):
        # Reflow only docked modules. Retain the old sizes when alignment is
        # switched off and leave the user's floating windows where they are.
        if wide is None and self.s["skin_aligned"]:
            self.change("skin_aligned", False)
        else:
            if not self.s["skin_layout"]:
                self.s["skin_layout"] = encode(tree("", self.s["skin_wide"]))
            self.s["skin_wide"] = self.side_by_side() if wide is None else wide
            self.change("skin_aligned", True)

    def rescale_sizes(self, factor, key=None):
        for field in ("skin_sizes", "skin_free_sizes"):
            sizes = self.s[field].copy()
            if key in ("eq", "thinger"):
                # The percentage determines both dimensions for a fixed face.
                sizes.pop(key, None)
            else:
                for name, size in sizes.items():
                    if key is not None and name != key:
                        continue
                    if key is None and name in self.s["skin_module_scales"]:
                        continue
                    sizes[name] = [max(40, min(16384, round(n * factor))) for n in size]
            self.s[field] = sizes

    def change(self, key, value):
        old_title, old_offset = self.title, self.offset
        if key == "skin_show_tips" and not value:
            QToolTip.hideText()
        if key == "skin_wide":
            self.s["skin_layout"] = ""
        if key == "skin_scale":
            factor = (value or 200) / (self.s["skin_scale"] or 200)
            self.s["skin_layout"] = rescale_layout(self.s["skin_layout"], factor)
            self.rescale_sizes(factor)
        self.s[key] = value
        self.w.dirty()
        self.reflow()
        self.sync()
        if key == "skin_track_number" and old_offset and min(len(old_title), len(self.title)) > 30:
            # Keep the same word in view when changing only the prefix.
            before = old_offset % (len(old_title) + len(Main.separator))
            self.offset = max(0, before + len(self.title) - len(old_title))

    def reflow(self):
        anchor = self.panels["main"].mapToGlobal(QPoint())
        self.arrange()
        self.keep_anchor(anchor)
        if QApplication.platformName() == "xcb":
            for key, panel in self.windows():
                if key != "main" and panel is not self.moving and panel.isVisible():
                    old = panel.pos()
                    self.constrain(panel, panel.pos())
                    if old != panel.pos():
                        self.recover_tool(panel, panel.screen().availableGeometry())

    def flip(self, setting, key):
        choices = self.s[setting].copy()
        if key in choices:
            choices.remove(key)
        else:
            choices.append(key)
        self.change(setting, choices)

    def toggle_main(self):
        if not self.s["skin_panels"]:
            self.w.minimize()
            return
        if self.moving:
            self.finish_move(cancel=True)
        self.s["skin_positions"] = self.positions()
        # Revealing the player must not divert typing from a floating Library
        # search field to playback shortcuts in the main window.
        focus = QApplication.focusWidget()
        self.main_hidden = not self.main_hidden
        self.arrange()
        self.sync()
        if not self.main_hidden and self.visible():
            target = self.w
            if focus and focus.isVisible() and focus.window() in self.panels.values():
                target = focus.window()
            target.raise_()
            target.activateWindow()

    def toggle_equalizer(self):
        panel = self.panels["eq"]
        if panel.modern and getattr(panel, "config_tab", "eq") != "eq":
            panel.config_tab = "eq"
            if panel.isVisible():
                if panel.shaded:
                    self.shade("eq")
                panel.update()
                panel.raise_()
                return
        self.toggle("eq")

    def toggle(self, key):
        if key == "main":
            self.toggle_main()
            return
        if key == "library" and key not in self.s["skin_panels"]:
            self.library()
            if self.w.view == "Queue":
                self.w.switch("Library")
            return
        panel = self.panels[key]
        if panel.isWindow():
            self.s["skin_positions"] = self.positions()
        self.flip("skin_panels", key)
        if panel.isWindow() and panel.isVisible():
            self.place_floating(panel)

    def library(self):
        panel = self.panels["library"]
        opening = "library" not in self.s["skin_panels"]
        if opening or panel.shaded:
            proposed = self.s.copy()
            if opening:
                proposed["skin_panels"] = [*self.s["skin_panels"], "library"]
            proposed["skin_shaded"] = [key for key in self.s["skin_shaded"] if key != "library"]
            available = self.w.screen().availableGeometry()
            # A hidden library may be nested inside a stack assembled while
            # it was closed. Check the result before changing any widgets.
            if "library" not in self.s["skin_floating"]:
                _, group, _ = fit(proposed, available)
                outside = QApplication.platformName() == "xcb" and not available.contains(
                    QRect(self.w.pos(), self.w.size()).united(
                        group["library"].translated(self.w.pos())
                    )
                )
                if outside or any(
                    rect != self.panels[key].geometry()
                    for key, rect in group.items()
                    if key != "library"
                ):
                    self.s["skin_floating"] = [*self.s["skin_floating"], "library"]
            self.s["skin_shaded"] = proposed["skin_shaded"]
            self.change("skin_panels", proposed["skin_panels"])
            if panel.isWindow() and opening:
                self.place_floating(panel)
        if panel.isWindow():
            panel.raise_()
            panel.activateWindow()

    def place_floating(self, panel):
        if QApplication.platformName() != "xcb":
            return
        # A saved slot can be covered after another panel moves. Preserve
        # deliberate partial overlaps and bring the reopened tool to the front.
        saved = self.s["skin_positions"].get(panel.key)
        screen = QApplication.screenAt(QPoint(*saved)) if saved else None
        if screen:
            rect = QRect(QPoint(*saved), panel.size())
            exposed = QRegion(rect)
            for other in self.occupied(panel):
                exposed -= QRegion(other)
            if screen.availableGeometry().contains(rect) and not exposed.isEmpty():
                panel.move(rect.topLeft())
            else:
                self.place_tool(panel, screen.availableGeometry())
        else:
            self.place_tool(panel, self.w.screen().availableGeometry())
        panel.raise_()

    def occupied(self, panel):
        # The host can still be waiting for its first map after applying
        # a skin. isVisible() is false for *all* its children at that point.
        shown = set(self.s["skin_panels"])
        if not self.main_hidden:
            shown.add("main")
        occupied = [
            QRect(p.mapToGlobal(QPoint()), p.size())
            for key, p in self.panels.items()
            if key in shown and p is not panel
        ]
        occupied.extend(
            d.frameGeometry()
            for d in self.w.findChildren(QDialog)
            if d is not panel and d.isVisible() and d.isWindow()
        )
        return occupied

    def place_tool(self, panel, area):
        panel.move(
            tool_position(
                self.w.frameGeometry(),
                panel.frameGeometry().size().expandedTo(panel.size()),
                area,
                self.occupied(panel),
                side_first=isinstance(panel, QDialog),
            )
        )

    def shade(self, key):
        self.flip("skin_shaded", key)

    def begin_move(self, panel):
        self.screen_origins.clear()
        # A drag is only a preview. Even an autosave before release must
        # describe the last committed placement, including the player origin.
        self.s["skin_positions"] = self.positions()
        self.moving = panel
        if not panel.isWindow():
            self.reflow()

    def finish_move(self, *, cancel=False):
        panel, self.moving = self.moving, None
        panel.down = None
        panel.releaseMouse()
        if cancel:
            for other in self.panels.values():
                if other.drop_target:
                    other.drop_target = other.contact = None
                    other.update()
            self.arrange()
            self.restore_positions()

    def detach(self, key, *, dragging=False):
        if key != "main" and key not in self.s["skin_floating"]:
            self.flip("skin_floating", key)
            if not dragging:
                self.place_floating(self.panels[key])

    def dock(self, *keys):
        floating = self.s["skin_floating"]
        remaining = [key for key in floating if key not in keys] if keys else []
        if remaining != floating:
            self.s["skin_positions"] = self.positions()
            self.change("skin_floating", remaining)
            self.w.raise_()
            self.w.activateWindow()

    def attach_at(
        self, key, target, edge, offset=None, *, match=True, contacts=(), aligned=False, local_y=0
    ):
        if key == target:
            return
        self.release_alignment()
        layout = tree(self.s["skin_layout"], self.s["skin_wide"])
        # A previous edge match is a docked size. Start a new drag with the
        # module's own dimensions, including when Ctrl bypasses matching.
        sizes = self.s["skin_sizes"].copy()
        free = self.s["skin_free_sizes"].copy()
        if key in free:
            original = free.pop(key)
            if original:
                sizes[key] = original
            else:
                sizes.pop(key, None)
        self.s.update(skin_sizes=sizes, skin_free_sizes=free)
        # A drag can start from the attached group itself. Use the same
        # origin as the preview, with the moving panel outside the group.
        preview = self.s
        if aligned and offset is not None and key not in self.s["skin_floating"]:
            preview = {**self.s, "skin_floating": [*self.s["skin_floating"], key]}
        _, preferred, dimensions = fit(preview)
        self.s["skin_floating"] = [k for k in self.s["skin_floating"] if k not in (key, target)]
        match = match and self.match_edge(key, target, contacts)
        side = edge in ("left", "right")
        if match:
            panel = self.panels[key]
            targets = [self.panels[k] for k in (contacts or (target,))]
            # Only change the dragged panel. Do not save the height of a
            # collapsed title bar as the expanded height.
            if not panel.shaded and not (side and all(p.shaded for p in targets)):
                width, height = dimensions[key]
                previous = sizes.get(key, [])
                length = 0
                for p in targets:
                    box = preferred.get(p.key)
                    size = (box.width(), box.height()) if box else dimensions[p.key]
                    length += size[1 if side else 0]
                if side:
                    height = length
                    if key not in ("playlist", "library"):
                        base, tall = face_size(self.s, key)
                        width = round(height * base / tall)
                else:
                    width = length
                if {key, target} == {"eq", "main"} and len(targets) == 1 and target not in sizes:
                    # Keep the native EQ proportions at the player width.
                    # Keep them linked when another module forces a smaller zoom.
                    sizes.pop(key, None)
                else:
                    sizes[key] = self.panel_size(key, width, height, constrain=False)
                if sizes.get(key, []) != previous:
                    free[key] = previous
        # Docking can restore a free size or change the width of the Modern
        # drawer. Calculate the saved displacement at the requested zoom.
        local = 0
        factor = (self.s["skin_scale"] or 200) / 100 / self.scale
        if aligned and not (match and len(contacts) > 1):
            if not side:
                _, _, docked = fit(self.s)
                local = (docked[target][0] - docked[key][0]) // 2
            if offset is not None:
                offset = preferred[target].y() if side else preferred[target].x() + local
        elif offset is not None:
            offset = round(offset * factor)
        elif side and (not match or key not in ("playlist", "library")):
            local = round(local_y * factor)
        if offset is None:
            layout = relocate(layout, key, target, edge, local)
        else:
            layout = alongside(layout, key, edge, offset)
        self.change("skin_layout", encode(layout))
        self.w.raise_()
        self.w.activateWindow()

    def keep_anchor(self, anchor):
        main = self.panels["main"]
        if QApplication.platformName() == "xcb" and self.w.isVisible():
            # Keep the player stationary when inserting a panel on its left or above.
            pos = anchor - main.pos()
            self.constrain(self.w, pos)

    @staticmethod
    def constrain(window, pos):
        area = window.screen().availableGeometry()
        pos.setX(max(area.left(), min(pos.x(), area.right() + 1 - window.width())))
        pos.setY(max(area.top(), min(pos.y(), area.bottom() + 1 - window.height())))
        if pos != window.pos():
            window.move(pos)

    def release_alignment(self):
        if not self.s["skin_aligned"]:
            return
        # Freeze the aligned geometry, excluding temporary screen constraints.
        dims = self.s["skin_sizes"].copy()
        _, group, _ = fit(self.s)
        _, plain, _ = fit({**self.s, "skin_aligned": False, "skin_layout": ""})
        for key, rect in group.items():
            if not self.panels[key].shaded and rect.size() != plain[key].size():
                dims[key] = [rect.width(), rect.height()]
        self.s.update(skin_layout="", skin_aligned=False, skin_sizes=dims)

    def resize_panel(self, key, width, height):
        if key == "main" and self.skin.artwork == MODERN:
            panel = self.panels["main"]
            bento = self.s["skin_layout"] == BENTO and not self.s["skin_aligned"]
            # The original handle stretches the LCD and the open display.
            # Scale is an independent setting and never changes during resize.
            minimum = MODERN_WIDTH + 480 if bento else MODERN_WIDTH
            self.s["modern_width"] = (
                (3 * MODERN_WIDTH if bento else MODERN_WIDTH)
                if width is None
                else min(4096, max(minimum, round(width / panel.scale)))
            )
            if panel.expanded:
                self.s["modern_vis_height"] = (
                    VIS_HEIGHT
                    if height is None
                    else min(2160, max(120, round(height / panel.scale) - MODERN_HEIGHT))
                )
            self.w.dirty()
            self.reflow()
            self.sync()
            return
        if (
            key == "playlist"
            and self.panels[key].modern
            and self.panels[key].shaded
            and width is not None
            and height == self.panels[key].height()
        ):
            unshaded = {**self.s, "skin_shaded": [k for k in self.s["skin_shaded"] if k != key]}
            height = fit(unshaded)[2][key][1]
        if key not in self.s["skin_floating"]:
            self.release_alignment()
        dims = self.s["skin_sizes"].copy()
        restore = key in self.s["skin_free_sizes"]
        if restore:
            self.s["skin_free_sizes"] = {
                k: v for k, v in self.s["skin_free_sizes"].items() if k != key
            }
        if width is None:
            dims.pop(key, None)
            if key == "playlist":
                self.s["skin_rows"] = 0
                self.change("skin_sizes", dims)
                return
        else:
            dims[key] = self.panel_size(key, width, height)
            if key in ("eq", "thinger") and key in self.s["skin_module_scales"]:
                percent = max(100, min(400, round(dims[key][0] * 100 / face_size(self.s, key)[0])))
                self.s["skin_module_scales"] = {**self.s["skin_module_scales"], key: percent}
        if restore or dims != self.s["skin_sizes"]:
            self.change("skin_sizes", dims)

    def panel_size(self, key, width, height, *, constrain=True):
        max_w, max_h = 16384, 16384
        if constrain:
            screen = self.panels[key].screen().availableGeometry()
            max_w, max_h = screen.width(), screen.height() - 8
        if key in ("playlist", "library"):
            min_w, min_h = minimum_viewport(key, module_scale(self.s, key, 1), self.s)
            return [min(max_w, max(min_w, width)), min(max_h, max(min_h, height))]
        base, h = face_size(self.s, key)
        if key in self.s["skin_module_scales"]:
            max_w = min(max_w, 4 * base)
        z = min(max_w / base, max_h / h, max(1, width / base))
        return [round(base * z), round(h * z)]

    def requested_percent(self):
        return self.s["skin_scale"] or max(100, round(self.scale * 100))

    def match_edge(self, key, target, contacts=()):
        if self.s["skin_keep_size"] or key in self.s["skin_module_scales"]:
            return False
        # Only the list views can safely stretch to fit an arbitrary
        # edge. A fixed face would magnify both axes to match a tall
        # playlist. Link an unmodified EQ to the player alone.
        return key in ("playlist", "library") or (
            key == "eq"
            and target == "main"
            and len(contacts) <= 1
            and key not in self.s["skin_sizes"]
        )

    def set_scale(self, key, percent):
        if key == "main":
            self.change("skin_scale", percent)
            return
        scales = self.s["skin_module_scales"].copy()
        default = self.s["skin_scale"] or 200
        previous = scales.pop(key, default)
        if percent:
            scales[key] = percent
        self.rescale_sizes((percent or default) / previous, key)
        self.change("skin_module_scales", scales)

    def zoom(self, steps, key="main"):
        scales = self.s["skin_module_scales"]
        if key not in scales:
            key = "main"
        current = scales.get(key, self.requested_percent())
        self.set_scale(key, max(100, min(400, current + steps * 10)))

    def scale_toggle(self):
        self.change("skin_scale", 100 if self.requested_percent() > 100 else 200)

    def library_icons(self, foreground, search):
        for button in self.w.bottom.findChildren(QPushButton):
            source = button.property("iconSource")
            if source:
                button.setIcon(icon(source, foreground))
        self.w.search_icon.setIcon(icon("search", search))

    def update_colors(self, *, arrange=False):
        self.colors = self.skin.colors
        self.spectrum_colors = self.skin.palette
        if self.w.colors:
            _, bg, text, accent = self.w.colors
            self.colors = {
                "normal": QColor(text),
                "normalbg": QColor(bg),
                "current": QColor(accent),
                "selectedbg": QColor(blend(bg, accent, 0.26)),
            }
            self.spectrum_colors = [
                QColor(blend(accent, text, max(0, 1 - i / 17))) for i in range(23)
            ]
        self.playlist_colors = self.colors if self.w.colors else playlist_colors(self.colors)
        if self.skin.artwork == MODERN and self.w.colors:
            # The custom accent can disappear on either the list or its highlight.
            # Resolve both once per switch. Keep the saved swatches unchanged.
            self.playlist_colors = self.colors.copy()
            for prefix in ("", "selected"):
                bg = self.colors["selectedbg" if prefix else "normalbg"]
                for key in ("normal", "current"):
                    self.playlist_colors[prefix + key] = QColor(contrast(bg, self.colors[key]))
        # Classic menus and auxiliary windows follow the skin's actual LCD
        # and playlist colors, independently of the desktop light/dark setting.
        frame = {SILVER: "#94b2df", CLASSIFIED: "#9794aa", BASE: "#8281ac"}.get(
            self.skin.artwork, self.colors["selectedbg"].name()
        )
        self.ui = palette(
            self.w.colors
            or (
                frame,
                self.colors["normalbg"].name(),
                self.colors["normal"].name(),
                self.colors["current"].name(),
            ),
            DARK,
            LIGHT,
        )
        tint = self.w.colors[0] if self.w.colors else frame
        self.grip = ((-1, blend(tint, "#101018", 0.64)), (0, blend(tint, "#ffffff", 0.8)))
        self.ui["rail"] = blend(self.ui["card"], self.ui["text"], 0.44)
        style = stylesheet(self.ui, classic=True)
        if self.skin.artwork == MODERN:
            from modern_controls import dialog_feedback

            style += dialog_feedback(self.w.colors)
        app = QApplication.instance()
        if app.styleSheet() != style:
            app.setStyleSheet(style)
        self.styled = None
        if arrange:
            # Fit the actual library panel before styling its controls. An
            # initial pass at the previous zoom would repolish every child.
            self.arrange()
            return
        if "library" in self.s["skin_panels"]:
            self.style_library()
            if self.skin.artwork == MODERN:
                modern_library.arrange(self.panels["library"])
        for panel in self.panels.values():
            panel.update()

    def style_library(self):
        scale = self.panels["library"].scale
        font = max(11, min(16, round(10 * scale)))
        height = max(26, font + 14)
        if self.styled == (self.skin, font):
            return
        self.styled = (self.skin, font)
        w, c = self.w, self.ui
        self.library_icons(c["text"], c["muted"])
        w.table.verticalHeader().setDefaultSectionSize(font + 10)
        w.bottom.layout().setContentsMargins(6, 6, 6, 6)
        w.bottom.layout().setSpacing(5)
        for button in w.bottom.findChildren(QPushButton):
            button.setFixedHeight(height)
        w.playlist_bar.layout().setSpacing(3)
        for field in (w.search, w.playlist_combo, w.country_combo):
            field.setFixedHeight(height)
        w.bottom.setStyleSheet(
            """
            QFrame#card {{ background:transparent; border:none; border-radius:0; }}
            QWidget {{font-size:{font}px; color:{text};}}
            QLabel#minor {{color:{muted}; font-size:{font}px;}}
            QTableView {{selection-color:{text}; selection-background-color:{selected};}}
            QHeaderView::section {{background:{card}; color:{text}; padding:4px 6px;
                border-bottom:1px solid {border}; font-size:{font}px;}}
            QPushButton, QPushButton#chip, QComboBox, QLineEdit {{
                background:{card}; color:{text}; border:1px solid {border};
                padding:0 6px; border-radius:3px; }}
            QPushButton#icon {{padding:0;}}
            QPushButton:checked, QPushButton:pressed {{
                background:{selected}; border-color:{accent}; color:{accent}; }}
            QPushButton:disabled {{color:{muted};}}
            QPushButton:hover, QLineEdit:focus, QComboBox:focus {{border-color:{accent};}}
            QLineEdit {{background:{bg}; selection-color:{ink}; selection-background-color:{accent};}}
            QScrollBar::handle:vertical {{background:{rail}; border-radius:2px;}}
        """.format(font=font, **c)
            + (modern_library.style(w.colors) if self.skin.artwork == MODERN else "")
        )
        w.table.model().set_colors(c)
        w.table.viewport().update()

    @staticmethod
    def fixed_size(widget, width, height):
        widget.setFixedSize(width, height)
        # A compositor can send the previous geometry during a mode
        # change. Qt skips a repeated setFixedSize if the limits still
        # match, even when the actual surface no longer does.
        if widget.width() != width or widget.height() != height:
            widget.resize(width, height)

    def arrange(self):
        available = self.w.screen().availableGeometry()
        s = self.s
        if self.moving and self.moving.key not in s["skin_floating"]:
            s = {**s, "skin_floating": [*s["skin_floating"], self.moving.key]}
        if not s["skin_panels"]:
            self.main_hidden = False
        shown = set(s["skin_panels"]) | {"main"}
        floating = set(s["skin_floating"])
        tool_screens = {
            key: self.panels[key].screen().availableGeometry()
            for key in floating & shown
            if self.panels[key].isWindow()
        }
        if self.w.inline_video and not s["modern_visual"]:
            self.w.show_video()
        if self.skin.artwork != MODERN:
            modern_vis.cleanup(self.panels["main"])
            modern_library.restore(self.panels["library"])
        self.scale, group, dimensions = fit(s, available, tool_screens=tool_screens)
        mask = QRegion()
        for key, panel in self.panels.items():
            if key not in shown:
                panel.hide()
                continue
            detached = key in floating
            if detached != panel.isWindow():
                pos = panel.mapToGlobal(panel.rect().topLeft())
                panel.hide()
                flags = (
                    Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                    if detached
                    else Qt.WindowType.Widget
                )
                panel.setParent(self, flags)
                if detached:
                    panel.move(pos)
            if detached:
                width, height = dimensions[key]
            else:
                rect = group[key]
                width, height = rect.width(), rect.height()
                panel.move(rect.topLeft())
            self.fixed_size(panel, width, height)
            base, tall = face_size(s, key)
            z = width / base
            if key in ("playlist", "library"):
                default = (s["skin_scale"] or 200) / 100 if detached else self.scale
                z = min(z, module_scale(s, key, default))
                if key == "playlist" and not panel.shaded:
                    z = min(z, height / tall)
            panel.scale = z
            panel.logical_width = pw = round(width / z)
            panel.logical_height = ph = round(height / z)
            shape = panel.frame_region()
            if shape is None:
                panel.clearMask()
                shape = QRegion(panel.rect())
            else:
                panel.setMask(shape)
            if key == "library":
                self.style_library()
                if panel.modern:
                    modern_library.arrange(panel)
                else:
                    self.w.bottom.setGeometry(
                        round(11 * z),
                        round(20 * z),
                        round((pw - 19) * z),
                        max(1, round((ph - 34) * z)),
                    )
                    self.w.bottom.setVisible(not panel.shaded)
            hidden = key == "main" and self.main_hidden
            if not detached and not hidden:
                mask |= shape.translated(panel.pos())
            panel.setVisible(not hidden and (not detached or self.visible()))
            panel.update()
        self.fixed_size(self.w, *extent(group))
        # With only floating tools there is no docked surface to map. An
        # empty Qt mask would make the whole transparent host intercept clicks.
        remap = self.w.wayland and self.visible() and self.host_hidden != mask.isEmpty()
        focus = (QApplication.focusWidget() or QApplication.activeWindow()) if remap else None
        if mask.isEmpty():
            self.host_hidden = True
            self.w.hide()
        else:
            self.group_mask(mask)
            if self.host_hidden:
                self.host_hidden = False
                if not self.w.in_tray:
                    self.w.show()
        if remap:
            self.remap_tools(focus)
        self.w.update_show_action()
        self.watch_windows()
        self.w.fit_tabs()
        self.w.update_visuals()

    def remap_tools(self, focus):
        # Mutter can unmap a transient with its parent while Qt still reports
        # the tool as visible. Only remap on the actual host transition.
        self.cancel_refocus()
        tools = [p for p in self.panels.values() if p.isWindow() and p.isVisible()]
        if self.host_hidden:
            for tool in tools:
                tool.hide()
                tool.show()
        if not focus or (target := focus.window()) not in tools:
            return

        self.pending_focus = (target, focus)
        # When Qt keeps reporting the same window, no change signal arrives.
        self.refocus_timer.start(320)

    def wait_for_focus(self):
        # Wait until newly mapped siblings have finished taking focus.
        if self.pending_focus:
            self.refocus_timer.start(45)

    def cancel_refocus(self):
        self.refocus_timer.stop()
        self.pending_focus = None

    def restore_tool_focus(self):
        if not self.pending_focus:
            return
        target, focus = self.pending_focus
        self.pending_focus = None
        if (
            self.w.desk is not self
            or not self.visible()
            or not target.isWindow()
            or not target.isVisible()
            or (target.focusWidget() or target) is not focus
        ):
            return
        active = QApplication.activeWindow()
        if QApplication.focusWindow() is target.windowHandle():
            # The compositor can keep the keyboard on the same surface while
            # Qt loses its active widget during the hide and show.
            if active is None and target.windowHandle().isActive():
                QApplication.setActiveWindow(target)
                focus.setFocus()
        elif active is self.w or active in self.panels.values():
            target.hide()
            target.show()
            focus.setFocus()

    def group_mask(self, mask):
        shaped = mask != QRegion(self.w.rect())
        if QApplication.platformName() == "xcb":
            previous = self.w.mask()
            if shaped and self.w.isVisible():
                # Clear vacated pixels before the new mask clips repaints.
                # Some XWayland compositors still display the old surface.
                removed = (QRegion(self.w.rect()) if previous.isEmpty() else previous) - mask
                if not removed.isEmpty():
                    self.w.repaint(removed)
            # Clearing the mask can leave Mutter clipping a rejoined panel
            # until a resize. Send the full rectangle explicitly instead.
            shaped = shaped or not previous.isEmpty()
        if shaped:
            self.w.setMask(mask)
        else:
            self.w.clearMask()

    def visible(self):
        return (
            (self.w.isVisible() or self.host_hidden)
            and not self.w.in_tray
            and not self.w.isMinimized()
            and not self.w.shutting_down
        )

    def visibility(self):
        for key, panel in self.panels.items():
            if panel.isWindow():
                panel.setVisible(self.visible() and key in self.s["skin_panels"])
        if self.visible():
            self.watch_windows()
            self.request_fit()
        self.ticker()

    def ticker(self):
        main = self.panels["main"]
        playlist = self.panels["playlist"]
        running = (
            self.visible()
            and self.w.player_exposed
            and self.w.engine.state == "Playing"
            and (
                (main.isVisible() and not main.shaded and main.ticker_text().scrolls)
                or (
                    main.modern
                    and any(p.isVisible() and modern_shade.scrolls(p) for p in (main, playlist))
                )
            )
        )
        if running != self.timer.isActive():
            if running:
                self.timer.start()
            else:
                self.timer.stop()

    def editor_active(self):
        library = self.panels["library"]
        focus = self.w.focusWidget()
        return not (
            library.isVisible()
            and (
                library.isActiveWindow()
                if library.isWindow()
                else focus and library.isAncestorOf(focus)
            )
        )

    def scroll_title(self):
        self.offset += 1
        self.panels["main"].update_display("title")
        editor = self.panels["playlist"]
        if editor.modern and editor.shaded and editor.isVisible():
            editor.update()

    def sync(self):
        info = self.w.now_info()
        from library_meta import format_title

        title = format_title(self.s, self.w.src, info) or caption(info, "LinxAmp")
        if self.w.queue and self.s["skin_track_number"]:
            title = f"{self.w.index + 1}. {title}"
        if info.get("length"):
            title += " (" + self.w.total.text() + ")"
        if self.w.notice.isActive():
            title = self.w.notice_text
        if title != self.title:
            self.offset = 0
            self.title = title
        self.ticker()
        if self.skin.artwork == MODERN:
            modern_library.sync(self.panels["library"])
        eq = self.panels["eq"]
        if eq.hover in ("Presets", "Preset display"):
            eq.setToolTip(eq.describe_control("Presets"))
        for panel in self.panels.values():
            panel.update()

    def tick(self, pos, duration):
        panel = self.panels["main"]
        width = (
            (panel.logical_width - 136 if panel.modern else 219)
            * panel.scale
            * panel.devicePixelRatioF()
        )
        now = (self.w.elapsed.text(), round(width * pos / duration) if duration else None)
        before, self.last_time = self.last_time, now
        if before == now:
            return
        if before is None or before[0] != now[0]:
            self.panels["playlist"].update_clock()
            panel.update_display("clock")
        if before is None or (before[1] is None) != (now[1] is None):
            # The seek control itself is present only for seekable media.
            panel.update()
        elif before[1] != now[1]:
            panel.update_display("seek")

    def focus_key(self):
        active = QApplication.activeWindow()
        focus = QApplication.focusWidget()
        for key, panel in self.panels.items():
            if panel.isVisible() and (
                panel is active or panel is focus or (focus and panel.isAncestorOf(focus))
            ):
                return key
        return "main"

    def custom_scale(self, key):
        current = self.s["skin_module_scales"].get(key, self.requested_percent())
        parent = self.panels[key]
        owner = parent.window() if parent.isVisible() else self.w
        value, ok = QInputDialog.getInt(
            owner, self.w.t("Scale"), self.w.t("Scale") + " (%)", current, 100, 400, 1
        )
        if ok:
            self.set_scale(key, value)

    def scale_choices(self, menu, key):
        w = self.w
        current = (
            self.s["skin_scale"] if key == "main" else self.s["skin_module_scales"].get(key, 0)
        )
        panel = self.panels[key]
        if key == "main" or key in self.s["skin_panels"]:
            actual = round(panel.scale * 100)
            line = menu.addAction(w.t("On screen") + f" · {actual}%")
            line.setEnabled(False)
        auto = w.t("Automatic") if key == "main" else w.t("Follow player scale")
        action(menu, auto, partial(self.set_scale, key, 0), current == 0)
        choices = {100, 125, 150, 175, 200, 225, 250, 300, 350, 400}
        if current:
            choices.add(current)
        for size in sorted(choices):
            action(menu, f"{size}%", partial(self.set_scale, key, size), current == size)
        action(menu, w.t("Custom") + "…", partial(self.custom_scale, key))

    def scale_menu(self, menu):
        w = self.w
        if self.skin.artwork != MODERN:
            action(
                menu,
                w.t("Smooth graphics"),
                partial(self.change, "skin_smooth", not self.s["skin_smooth"]),
                self.s["skin_smooth"],
            )
        modules = menu.addMenu(w.t("Module scale"))
        for key, name in self.names.items():
            if key != "main":
                value = self.s["skin_module_scales"].get(key, 0)
                label = w.t(name) + (f" · {value}%" if value else "")
                self.scale_choices(modules.addMenu(label), key)
        menu.addSeparator()
        self.scale_choices(menu, "main")

    def control_menu(self, menu):
        for key, label in (
            ("skin_show_shortcuts", "Always show shortcut bar"),
            ("skin_show_tips", "Show tooltips"),
            ("skin_track_number", "Show track number in title"),
            ("skin_press_menus", "Open playlist menus on press"),
        ):
            action(menu, self.w.t(label), partial(self.change, key, not self.s[key]), self.s[key])

    def menu_key(self, key="main"):
        if self.panels[key].isVisible():
            return key
        focused = self.focus_key()
        if self.panels[focused].isVisible():
            return focused
        return next((k for k, p in self.panels.items() if p.isVisible()), "main")

    def menu_point(self, key="main"):
        panel = self.panels[self.menu_key(key)]
        return panel.mapToGlobal(QPoint(9, 13) * panel.scale)

    def menu(self, key="main", *, keyboard=False):
        w = self.w
        key = self.menu_key(key)
        panel = self.panels[key]
        menu = QMenu(panel.window() if panel.isVisible() else w)
        if self.s["skin_floating"]:
            action(menu, w.t("Dock all") + "\tCtrl+Shift+D", self.dock)
        if key != "main":
            floating = key in self.s["skin_floating"]
            action(
                menu,
                w.t("Dock" if floating else "Detach"),
                partial(self.dock if floating else self.detach, key),
            )
        fill_skins(w, menu.addMenu(w.t("Skins") + "\tCtrl+Alt+W"))
        self.layout_menu(menu.addMenu(w.t("Layouts")))
        self.control_menu(menu.addMenu(w.t("Classic controls")))
        w.add_on_top(menu)
        compact = w.t("Compact mode") + ("\tCtrl+W" if key == "main" else "")
        action(menu, compact, partial(self.shade, key), self.panels[key].shaded)
        shortcuts = {"main": "Alt+W", "eq": "Alt+G", "playlist": "Alt+E", "library": "Alt+L"}
        for k, name in self.names.items():
            label = w.t(name) + ("\t" + shortcuts[k] if k in shortcuts else "")
            selected = not self.main_hidden if k == "main" else k in self.s["skin_panels"]
            action(menu, label, partial(self.toggle, k), selected)
        menu.addSeparator()
        action(
            menu,
            w.t("Side by side"),
            partial(self.align_panels, not self.side_by_side()),
            self.side_by_side(),
        )
        w.colors_menu(menu)
        w.transparency_menu(menu)
        self.scale_menu(menu.addMenu(w.t("Scale")))
        action(menu, w.t("Reset"), self.reset)
        menu.addSeparator()
        w.fill(
            menu,
            [
                ("Add", w.add_menu),
                ("Columns", w.choose_columns),
                w.add_video_menu,
                ("Jump to track", w.jump, "J"),
                *w.playback_commands(),
                ("Settings", w.preferences, "Ctrl+P"),
                ("Shortcuts", w.help, "F1"),
                ("Minimize to tray", w.minimize),
                ("Quit", w.exit_app, "Ctrl+Q"),
            ],
        )
        w.exec_menu(menu, self.menu_point(key) if keyboard else None)

    def reset(self):
        layout = layout_defaults()
        # Reset the geometry and interaction options, preserving the
        # user's choice between the original pixels and smooth drawing.
        layout.pop("skin_smooth")
        self.s.update(layout)
        self.w.dirty()
        self.reflow()
        self.sync()
