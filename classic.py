"""Dock and undock Winamp-style panels around the existing LinuxWinamp player."""

from functools import partial
from pathlib import Path
from typing import ClassVar

from PyQt6.QtCore import QPoint, Qt, QTimer
from PyQt6.QtGui import QCursor, QRegion, QTransform
from PyQt6.QtWidgets import QApplication, QFileDialog, QMenu, QPushButton, QWidget

from classic_panels import Editor, Equalizer, Extension, Main, caption
from panel_layout import alongside, encode, extent, fit, relocate, rescale_layout, tree
from skin import directory, installed
from skin_render import STYLES
from widgets import icon


def action(menu, label, callback, checked=None):
    item = menu.addAction(label)
    if checked is not None:
        item.setCheckable(True)
        item.setChecked(checked)
    item.triggered.connect(lambda _: callback())


def fill_skins(w, menu):
    current = w.s["skin"]
    action(menu, "LinuxWinamp", partial(w.set_skin, ""), not current)
    paths = installed()
    if current and Path(current) not in paths:
        paths.append(Path(current))
    for path in paths:
        action(menu, path.stem, partial(w.set_skin, str(path)), str(path) == current)
    menu.addSeparator()

    def browse():
        path, _ = QFileDialog.getOpenFileName(
            w, w.t("Skins"), str(directory()), "Winamp Classic (*.wsz *.WSZ)"
        )
        if path:
            w.set_skin(path)

    action(menu, w.t("Open files") + "…", browse)


class Classic(QWidget):
    names: ClassVar = {
        "main": "Play",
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
        self.drag_source = None
        self.row_height = w.table.verticalHeader().defaultSectionSize()
        self.scale = 1
        self.title = ""
        self.offset = 0
        self.last_time = None
        self.timer = QTimer(self)
        self.timer.setInterval(260)
        self.timer.timeout.connect(self.scroll)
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

    def restore(self):
        self.timer.stop()
        w = self.w
        for panel in self.panels.values():
            panel.hide()
        w.takeCentralWidget()
        self.hide()
        w.bottom.setStyleSheet("")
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
        w.resize(self.normal_size)
        if self.maximized:
            w.setWindowState(w.windowState() | Qt.WindowState.WindowMaximized)
        self.deleteLater()

    def change(self, key, value):
        if key == "skin_wide":
            self.s["skin_layout"] = ""
        if key == "skin_scale":
            factor = (value or 200) / (self.s["skin_scale"] or 200)
            self.s["skin_layout"] = rescale_layout(self.s["skin_layout"], factor)
            self.s["skin_sizes"] = {
                k: [max(40, round(n * factor)) for n in size]
                for k, size in self.s["skin_sizes"].items()
            }
        self.s[key] = value
        self.w.dirty()
        self.arrange()
        self.sync()

    def flip(self, setting, key):
        choices = self.s[setting].copy()
        if key in choices:
            choices.remove(key)
        else:
            choices.append(key)
        self.change(setting, choices)

    def toggle(self, key):
        self.flip("skin_panels", key)
        if key == "library" and key in self.s["skin_panels"] and self.w.view == "Queue":
            self.w.switch("Library")

    def library(self):
        if "library" not in self.s["skin_panels"]:
            self.flip("skin_panels", "library")
        panel = self.panels["library"]
        if panel.shaded:
            self.shade("library")
        if panel.isWindow():
            panel.raise_()
            panel.activateWindow()

    def shade(self, key):
        self.flip("skin_shaded", key)

    def detach(self, key):
        if key != "main" and key not in self.s["skin_floating"]:
            anchor = self.panels["main"].mapToGlobal(QPoint())
            self.flip("skin_floating", key)
            self.keep_anchor(anchor)

    def dock(self, *keys):
        floating = self.s["skin_floating"]
        remaining = [key for key in floating if key not in keys] if keys else []
        if remaining != floating:
            self.change("skin_floating", remaining)
            self.w.raise_()
            self.w.activateWindow()

    def attach_at(self, key, target, edge, offset=None, *, match=True, contacts=()):
        if key == target:
            return
        main = self.panels["main"]
        anchor = main.mapToGlobal(QPoint())
        layout = tree(self.s["skin_layout"], self.s["skin_wide"])
        self.s["skin_floating"] = [k for k in self.s["skin_floating"] if k not in (key, target)]
        if offset is not None:
            factor = (self.s["skin_scale"] or 200) / 100 / self.scale
            layout = alongside(layout, key, edge, round(offset * factor))
        else:
            layout = relocate(layout, key, target, edge)
        if match:
            panel = self.panels[key]
            side = edge in ("left", "right")
            targets = [self.panels[k] for k in (contacts or (target,))]
            # Only change the dragged panel. Do not save the height of a
            # collapsed title bar as the expanded height.
            if not panel.shaded and not (side and all(p.shaded for p in targets)):
                width, height = panel.width(), panel.height()
                if side:
                    height = sum(p.height() for p in targets)
                    if key not in ("playlist", "library"):
                        width = round(height * 275 / (60 if key == "thinger" else 116))
                else:
                    width = sum(p.width() for p in targets)
                self.s["skin_sizes"] = {
                    **self.s["skin_sizes"],
                    key: self.panel_size(key, width, height),
                }
        self.change("skin_layout", encode(layout))
        self.keep_anchor(anchor)
        self.w.raise_()
        self.w.activateWindow()

    def keep_anchor(self, anchor):
        main = self.panels["main"]
        if QApplication.platformName() == "xcb":
            # Keep the player stationary when inserting a panel on its left or above.
            pos = anchor - main.pos()
            area = self.w.screen().availableGeometry()
            pos.setX(max(area.left(), min(pos.x(), area.right() + 1 - self.w.width())))
            pos.setY(max(area.top(), min(pos.y(), area.bottom() + 1 - self.w.height())))
            QWidget.move(self.w, pos)

    def resize_panel(self, key, width, height):
        dims = self.s["skin_sizes"].copy()
        if width is None:
            dims.pop(key, None)
            if key == "playlist":
                self.s["skin_rows"] = 0
                self.change("skin_sizes", dims)
                return
        else:
            dims[key] = self.panel_size(key, width, height)
        if dims != self.s["skin_sizes"]:
            self.change("skin_sizes", dims)

    def panel_size(self, key, width, height):
        screen = self.w.screen().availableGeometry()
        if key in ("playlist", "library"):
            min_w, min_h = (480, 260) if key == "library" else (275, 116)
            return [
                min(screen.width(), max(min_w, width)),
                min(screen.height() - 8, max(min_h, height)),
            ]
        else:
            h = 60 if key == "thinger" else 116
            z = min(screen.width() / 275, (screen.height() - 8) / h, max(1, width / 275))
            return [round(275 * z), round(h * z)]

    def zoom(self, steps):
        self.change("skin_scale", max(100, min(400, round(self.scale * 100) + steps * 10)))

    def scale_toggle(self):
        self.change("skin_scale", 100 if self.scale > 1 else 200)

    def library_icons(self, foreground, search):
        for button in self.w.bottom.findChildren(QPushButton):
            source = button.property("iconSource")
            if source:
                button.setIcon(icon(source, foreground))
        self.w.search_icon.setIcon(icon("search", search))

    def style_library(self):
        if self.styled is self.skin:
            return
        self.styled = self.skin
        self.library_icons("#151726", "#354064")
        self.w.table.verticalHeader().setDefaultSectionSize(26)
        colors = {key: color.name() for key, color in self.skin.colors.items()}
        self.w.bottom.setStyleSheet(
            """
            QFrame#card {{ background:transparent; border:none; border-radius:0; }}
            QTableView, QLabel, QLabel#minor, QHeaderView::section {{ color:{normal}; }}
            QTableView {{ selection-color:{normal}; selection-background-color:{selectedbg}; }}
            QHeaderView::section {{ background:{selectedbg}; padding:4px; }}
            QPushButton, QPushButton#chip, QComboBox, QLineEdit {{
                background:#c5c6cf; color:#151726; border:1px outset #e2e4ed; border-radius:0; }}
            QPushButton:checked, QPushButton:pressed {{ background:#9398ab; border-style:inset; }}
            QPushButton:hover {{ background:#dee2ef; }}
            QLineEdit {{ background:white; border:2px inset #c5c6cf; }}
            QScrollBar::handle:vertical {{background:#c5c6cf; border-radius:0; }}
        """.format(**colors)
        )
        self.w.table.model().set_colors({"accent": colors["current"], "muted": colors["normal"]})

    def arrange(self):
        available = self.w.screen().availableGeometry()
        s = self.s
        shown = set(s["skin_panels"]) | {"main"}
        floating = set(s["skin_floating"])
        self.scale, group, dimensions = fit(s, available)
        mask = QRegion()
        for rect in group.values():
            mask |= QRegion(rect)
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
            panel.setFixedSize(width, height)
            z = width / 275
            if key in ("playlist", "library"):
                z = min(z, self.scale)
                if key == "playlist" and not panel.shaded:
                    z = min(z, height / 116)
            panel.scale = z
            panel.logical_width = pw = round(width / z)
            panel.logical_height = ph = round(height / z)
            region = self.skin.regions.get(key)
            if (
                region
                and not panel.shaded
                and not (s["skin_smooth"] and self.skin.artwork in STYLES)
            ):
                panel.setMask(QTransform.fromScale(z, z).map(region))
            else:
                panel.clearMask()
            if key == "library":
                self.style_library()
                self.w.bottom.setGeometry(
                    round(11 * z), round(20 * z), round((pw - 19) * z), max(1, round((ph - 34) * z))
                )
                self.w.bottom.setVisible(not panel.shaded)
            panel.setVisible(not detached or self.visible())
            panel.update()
        self.w.setFixedSize(*extent(group))
        if mask.rectCount() > 1:
            self.w.setMask(mask)
        else:
            self.w.clearMask()
        self.w.fit_tabs()
        self.w.update_visuals()

    def visible(self):
        return self.w.isVisible() and not self.w.isMinimized() and not self.w.shutting_down

    def visibility(self):
        for key, panel in self.panels.items():
            if panel.isWindow():
                panel.setVisible(self.visible() and key in self.s["skin_panels"])
        self.ticker()

    def ticker(self):
        running = (
            self.visible()
            and self.w.engine.state == "Playing"
            and not self.panels["main"].shaded
            and len(self.title) > 30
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

    def scroll(self):
        self.offset += 1
        z = self.panels["main"].scale
        self.panels["main"].update(int(110 * z), int(26 * z), int(154 * z), round(9 * z))

    def sync(self):
        info = self.w.now_info()
        title = caption(info, "LinuxWinamp")
        if self.w.queue:
            title = f"{self.w.index + 1}. {title}"
        if info.get("length"):
            title += " (" + self.w.total.text() + ")"
        if self.w.notice.isActive():
            title = self.w.notice_text
        if title != self.title:
            self.offset = 0
            self.title = title
        self.ticker()
        for panel in self.panels.values():
            panel.update()

    def tick(self, pos, duration):
        now = (int(pos), round(219 * pos / duration) if duration else 0)
        if now != self.last_time:
            if self.last_time is None or self.last_time[0] != now[0]:
                self.panels["playlist"].update()
            self.last_time = now
            self.panels["main"].update()

    def menu(self, key="main"):
        w = self.w
        menu = QMenu(w)
        if self.s["skin_floating"]:
            action(menu, w.t("Dock all") + "\tCtrl+Shift+D", self.dock)
        if key != "main":
            floating = key in self.s["skin_floating"]
            action(
                menu,
                w.t("Dock" if floating else "Detach"),
                partial(self.dock if floating else self.detach, key),
            )
        fill_skins(w, menu.addMenu(w.t("Skins")))
        action(menu, w.t("Compact mode"), partial(self.shade, key), self.panels[key].shaded)
        for k, name in self.names.items():
            if k != "main":
                action(menu, w.t(name), partial(self.toggle, k), k in self.s["skin_panels"])
        menu.addSeparator()
        action(
            menu,
            w.t("Side by side"),
            partial(self.change, "skin_wide", not self.s["skin_wide"]),
            self.s["skin_wide"],
        )
        w.transparency_menu(menu)
        zoom = menu.addMenu(w.t("Scale"))
        action(
            zoom,
            w.t("Smooth graphics"),
            partial(self.change, "skin_smooth", not self.s["skin_smooth"]),
            self.s["skin_smooth"],
        )
        zoom.addSeparator()
        for size in (0, 100, 125, 150, 175, 200, 225, 250, 300, 350, 400):
            action(
                zoom,
                f"{size}%" if size else "Auto",
                partial(self.change, "skin_scale", size),
                self.s["skin_scale"] == size,
            )
        action(menu, w.t("Reset"), self.reset)
        menu.addSeparator()
        w.fill(
            menu,
            [
                ("Add", w.add_menu),
                ("Columns", w.choose_columns),
                w.add_video_menu,
                ("Jump to track", w.jump, "J"),
                ("Settings", w.preferences),
                ("Shortcuts", w.help, "F1"),
                ("Minimize to tray", w.minimize),
                ("Quit", w.exit_app, "Ctrl+Q"),
            ],
        )
        menu.exec(QCursor.pos())
        menu.deleteLater()

    def reset(self):
        self.s.update(
            skin_layout="",
            skin_sizes={},
            skin_rows=0,
            skin_scale=0,
            skin_wide=False,
            skin_shaded=[],
            skin_floating=[],
        )
        self.change("skin_panels", ["eq", "playlist"])
