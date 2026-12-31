"""Classic controls. All coordinates here are unscaled Winamp bitmap pixels."""

import random
from functools import partial
from math import ceil
from pathlib import Path

from PyQt6.QtCore import QMimeData, QPoint, QPointF, QRect, QRectF, Qt
from PyQt6.QtGui import (
    QColor,
    QCursor,
    QDrag,
    QFont,
    QFontMetrics,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygon,
    QRadialGradient,
    QRegion,
    QTransform,
)
from PyQt6.QtWidgets import QApplication, QToolTip, QWidget

import keyboard_navigation
import modern
import modern_art
import modern_lcd
import modern_playlist
import skin_render as render
from columns import DEFAULT_COLUMNS, field_value
from eq_dialog import preset_menu
from equalizer import frequencies
from panel_layout import dock_alignment, drop_edge, seam, snap_target
from player import clock
from playlists import web
from skin import GLYPHS, MODERN, glyphs
from themes import ink as contrast_ink
from ui_graphics import display_text, symbol
from widgets import icon

PANEL_TYPE = "application/x-linxamp-panel"


def clamp(n, high, low=0):
    return min(high, max(low, n))


def caption(info, fallback=""):
    return " - ".join(filter(None, (info.get("artist"), info.get("title")))) or fallback


class Panel(QWidget):
    """The same geometry drives drawing, tooltips and hit testing."""

    def __init__(self, desk, key):
        super().__init__(desk)
        self.desk = desk
        self.key = key
        self.w = desk.w
        self.s = desk.w.s
        self.controls = {}
        self.key_control = None
        self.down = None
        self.armed = None
        self.hover = None
        self.drop_target = None
        self.contact = None
        self.scale = 1
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.translate_title()

    def translate_title(self):
        self.setWindowTitle(self.w.windowTitle() + " · " + self.w.t(self.desk.names[self.key]))
        self.setAccessibleName(self.windowTitle())

    @property
    def shaded(self):
        return self.key in self.s["skin_shaded"]

    @property
    def modern(self):
        return self.desk.skin.artwork == MODERN

    @property
    def corner_radius(self):
        if self.modern:
            return 5
        if self.s["skin_smooth"] and self.desk.skin.artwork == render.SILVER:
            return render.SILVER_RADIUS
        return 0

    def frame_region(self):
        """Return the visible region in widget pixels for this specific mode."""
        skin = self.desk.skin
        if self.modern and self.key in ("main", "eq") and not self.shaded:
            return modern.frame_region(self)
        if self.s["skin_smooth"] and skin.artwork in render.STYLES:
            return None
        shape = skin.regions.get(self.key + ("_shade" if self.shaded else ""))
        if not shape:
            return None
        # Height is rounded independently, especially for a 14-pixel shade.
        transform = QTransform.fromScale(
            self.width() / 275, self.height() / (14 if self.shaded else 116)
        )
        pixels = transform.map(shape)
        if pixels.isEmpty():
            # At reduced zoom both edges of a one-pixel strip can round
            # to the same coordinate. Preserve its visible footprint.
            path = QPainterPath()
            path.addRegion(shape)
            for strip in path.toSubpathPolygons(transform):
                pixels |= QRegion(strip.boundingRect().toAlignedRect().intersected(self.rect()))
        return pixels if pixels and pixels != QRegion(self.rect()) else None

    def inside(self, event):
        point = event.position().toPoint()
        mask = self.mask()
        if not self.rect().contains(point) or (mask and not mask.contains(point)):
            return False
        if self.corner_radius:
            r = min(self.corner_radius * self.scale, self.height() / 2)
            dx = max(0, r - min(point.x(), self.width() - 1 - point.x()) - 0.5)
            dy = max(0, r - min(point.y(), self.height() - 1 - point.y()) - 0.5)
            return dx * dx + dy * dy <= r * r
        return True

    def begin(self, p):
        self.skin = self.desk.skin
        self.smooth = self.s["skin_smooth"]
        self.vector = self.smooth and self.skin.artwork in render.STYLES
        self.silver = bool(self.corner_radius)
        self.art = (
            render.VectorSkin(p, self.skin.artwork, self.down, self.w.colors)
            if self.vector
            else None
        )
        # A detached panel and a cached pixmap both paint the fixed geometry
        # of the skin. Keep track numbers, times and gain signs in their slots.
        p.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, self.smooth)
        p.scale(self.scale, self.scale)
        self.p = p
        if self.modern:
            modern_art.prepare(p, self.w.colors)

    def apply_transparency(self, p):
        # Apply alpha once to the finished panel. The system paint clip also
        # limits this pass to the changed display regions during playback.
        opacity = 100 - self.w.effective_transparency
        if opacity < 100:
            p.resetTransform()
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
            p.fillRect(self.rect(), QColor(0, 0, 0, round(255 * opacity / 100)))
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)

    def paint_surface(self, p, event):
        self.controls.clear()
        self.begin(p)
        if self.modern:
            modern.draw(self)
            return
        if self.art:
            self.art.frame(
                self.key,
                self.logical_width,
                self.logical_height,
                self.shaded,
                floating=self.isWindow(),
            )
        self.draw()
        if not self.vector:
            render.bitmap_brand(p, self.skin, self.key, self.logical_width, self.shaded)

    def paintEvent(self, event):
        with QPainter(self) as p:
            if not self.mask().isEmpty():
                p.setClipRegion(self.mask())
            if self.corner_radius:
                # The title strip, custom tint and feedback are separate passes.
                # Clip the finished panel in widget pixels, including cached art.
                radius = min(self.corner_radius * self.scale, self.height() / 2)
                outline = QPainterPath()
                outline.addRoundedRect(QRectF(self.rect()), radius, radius)
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                p.setClipPath(outline, Qt.ClipOperation.IntersectClip)
            self.paint_surface(p, event)
            if self.w.colors and not self.modern:
                render.frame_tint(
                    p,
                    self.key,
                    self.logical_width,
                    self.logical_height,
                    self.shaded,
                    self.w.colors[0],
                )
            if (
                not self.modern
                and self.s["skin_dim_titles"]
                and (not self.isActiveWindow() or self.desk.focus_key() != self.key)
            ):
                self.dim_title(p)
            if self.isWindow():
                self.dock_button()
            p.resetTransform()
            self.button_feedback(p)
            keyboard_navigation.draw(self, p)
            if (
                not self.modern
                and not self.shaded
                and event.rect().intersects(QRect(self.width() - 21, self.height() - 21, 21, 21))
            ):
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                for distance in (9, 14, 19):
                    for shift, color in self.desk.grip:
                        p.setPen(QColor(color))
                        p.drawLine(
                            self.width() - distance + shift,
                            self.height() - 4,
                            self.width() - 4,
                            self.height() - distance + shift,
                        )
            self.apply_transparency(p)
            if self.drop_target:
                self.docking_hint(p)
            self.p = self.art = None

    def docking_hint(self, p):
        # Point at the centre of each actual contact. Rotate a single motif
        # so a shared edge reads the same in either direction and at any zoom.
        edge = self.drop_target
        vertical = edge in ("left", "right")
        lo, hi = self.contact or (0, self.height() if vertical else self.width())
        mid = (lo + hi) / 2
        x, y, angle = {
            "top": (mid, 0, 0),
            "bottom": (mid, self.height(), 180),
            "left": (0, mid, -90),
            "right": (self.width(), mid, 90),
        }[edge]
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(x, y)
        p.rotate(angle)
        p.setClipRect(QRectF(lo - mid, 0, hi - lo, 14), Qt.ClipOperation.IntersectClip)
        zoom = min(1.5, max(1.0, self.scale))
        p.scale(zoom, zoom)

        # The playlist's current-track colour is often pure white. Use the
        # skin's gold or blue trim when there is no distinct accent hue.
        color = QColor(self.desk.ui["accent"])
        if color.saturation() < 80:
            color = QColor(render.GOLD if self.skin.artwork == render.BASE else "#63d9ff")
        else:
            color.setHsv(color.hue(), min(195, color.saturation()), 255)
        glow = QRadialGradient(0, 0, 9)
        for radius, alpha in ((0, 205), (0.45, 98), (1, 0)):
            color.setAlpha(alpha)
            glow.setColorAt(radius, color)
        p.scale(4, 1)
        p.fillRect(QRectF(-9, 0, 18, 9), glow)
        p.scale(0.25, 1)
        color.setAlpha(255)
        mark = QPolygon([QPoint(-6, 6), QPoint(0, 2), QPoint(6, 6)])
        for ink, width in ((QColor(12, 14, 22, 210), 4), (color, 2)):
            pen = QPen(ink, width)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.drawPolyline(mark)
        p.restore()

    def dim_title(self, p):
        # Keep controls legible on a shaded player and across light and
        # dark skins. SourceAtop leaves transparent parts of the skin clear.
        band = QRegion(0, 0, self.logical_width, 14)
        for rect, *_ in self.controls.values():
            if rect.top() < 14:
                band -= QRegion(rect)
        p.save()
        p.setClipRegion(band, Qt.ClipOperation.IntersectClip)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceAtop)
        p.fillRect(0, 0, self.logical_width, 14, QColor(0, 0, 0, 72))
        p.restore()

    def button_feedback(self, p):
        # Draw on top of the cached surface so hover and press feedback also
        # works with bitmap buttons that have no separate pressed sprite.
        name = self.down or self.hover
        if self.modern:
            return  # Modern controls render their own feedback.
        if name not in self.controls or (self.armed and self.down != self.armed):
            return
        rect, _, drag, _ = self.controls[name]
        if drag:
            return
        p.save()
        p.scale(self.scale, self.scale)
        color = QColor(self.desk.ui["accent"])
        color.setAlpha(63 if self.down else 28)
        rounded = self.silver and rect.top() == render.TITLE_Y
        if rounded:
            p.setBrush(color)
        else:
            p.fillRect(rect, color)
            p.setBrush(Qt.BrushStyle.NoBrush)
        color.setAlpha(210 if self.down else 155)
        p.setPen(QPen(color, 1 / self.scale))
        inset = 0.5 / self.scale
        border = QRectF(rect).adjusted(inset, inset, -inset, -inset)
        if rounded:
            p.drawRoundedRect(border, 2.5, 2.5)
        else:
            p.drawRect(border)
        p.restore()

    def hover_control(self, name):
        if self.hover != name:
            self.hover = name
            self.update()

    def focusOutEvent(self, event):
        keyboard_navigation.clear(self)
        super().focusOutEvent(event)

    def leaveEvent(self, event):
        if not self.key_control:
            self.hover_control(None)
        super().leaveEvent(event)

    def describe_control(self, name):
        if name == "Menu" and self.modern and self.key == "main":
            return "LinxAmp · " + self.w.t("Menu")
        if name in ("LCD", "Beat"):
            return modern_lcd.description(self, name)
        if name == "Equalizer" and self.modern and self.key == "main":
            return self.w.t("Equalizer") + " · " + ("ON" if self.s["enabled"] else self.w.t("Off"))
        if name in ("Display repeat", "Display shuffle"):
            name = name[8:].title()
        if name == "Config":
            action = self.w.t("Equalizer")
            if "eq" in self.s["skin_panels"]:
                action = self.w.t("Hide") + " · " + action
            return action + "   Alt+G"
        if (
            name in ("Drawer:Full screen", "Full screen")
            and self.modern
            and self.key == "main"
            and not self.video_page
            and not self.w.inline_video
        ):
            return self.w.t("Full screen") + "   F11"
        if name and name.startswith("Drawer:"):
            return self.w.t(name[7:])
        if name and name.startswith("Menu:"):
            from modern_menus import title

            return title(self.w, name[5:])
        if name in ("Visualizations", "WAL:Visualizations"):
            from modern_menus import title

            return title(self.w, "Visualizations")
        if name == "visual-shortcut":
            name = "Spectrum" if self.s["waveform"] else "Waveform"
        if name == "Hide":
            if self.key != "main":
                return self.w.t("Hide") + " · " + self.w.t(self.desk.names[self.key])
            name = "Hide" if self.s["tray"] and self.w.has_tray() else "Quit"
            return self.w.t(name) + "   Alt+F4"
        if name in ("Presets", "Preset display"):
            return f"{self.w.t('Preset')} · {self.w.eq_preset_name() or self.w.t('Custom')}"
        if name == "Scale":
            return f"{self.w.t(name)} · {self.desk.requested_percent()}%"
        if name == "Volume":
            return f"{self.w.t(name)} · {self.s['volume']}%"
        if name == "Balance":
            return f"{self.w.t(name)} · {self.s['balance']:+d}"
        if name == "Repeat":
            return self.w.repeat.toolTip()
        if name == "Search":
            return self.w.t("Jump to track") + "   J"
        if name == "Minimize":
            return self.w.t(name) + "   Alt+M"
        if name == "Menu" and self.key == "main":
            return self.w.t(name) + "   Alt+F"
        if name in ("Compact mode", "Restore") and self.key == "main":
            return self.w.t(name) + "   Ctrl+W"
        if name in ("Library", "Queue", "Equalizer") and self.key in ("main", "thinger"):
            key = {"Library": "Alt+L", "Queue": "Alt+E", "Equalizer": "Alt+G"}[name]
            return self.w.t(name) + "   " + key
        if name in (
            "Previous",
            "Play",
            "Pause",
            "Stop",
            "Next",
            "Shuffle",
            "Open files",
            "Settings",
            "Skins",
        ):
            shortcut = next((k for k, (label, _) in self.w.keys.items() if label == name), "")
            if shortcut:
                return self.w.t(name) + "   " + shortcut
        return self.w.t(name) if name else ""

    def dock_button(self):
        # A detached title can be dragged onto another window even on Wayland,
        # where native window moves are handled entirely by the compositor.
        if self.modern:
            from modern_controls import window_button

            down = self.control("Dock", 5, 3, 14, 12, partial(self.desk.dock, self.key))
            window_button(self.p, "Dock", 6, 4, down, self.hover == "Dock")
            return
        if self.silver:
            self.control(
                "Dock",
                render.SILVER_INSET,
                render.TITLE_Y,
                15,
                11,
                partial(self.desk.dock, self.key),
            )
        else:
            self.control("Dock", 1, 0, 20, 14, partial(self.desk.dock, self.key))
        p = self.p
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        ui = self.desk.ui
        p.setPen(QPen(QColor(ui["border"]), 0.65))
        p.setBrush(QColor(ui["selected"] if self.down == "Dock" else ui["card"]))
        if self.silver:
            p.translate(3.5, 2.25)
            p.scale(0.8, 0.72)
        p.drawRoundedRect(3, 1, 16, 12, 2, 2)
        symbol(p, "arrow-up", QRectF(3, 1, 16, 12).center(), 10, ui["accent"])
        p.restore()

    @property
    def title_height(self):
        if not self.modern:
            return 15
        return 25 if self.shaded and self.key in ("main", "playlist") else 18

    def docking_zone(self, pos):
        return self.key != "main" and pos.y() < self.title_height

    def position_drag(self, event, *, release=False):
        # X11 and XWayland expose global coordinates. Keep the native
        # mouse grab so an edge can dock without crossing another window.
        pointer = event.globalPosition().toPoint()
        moving = QRect(pointer - self.grip, self.size())
        targets = {
            key: QRect(panel.mapToGlobal(QPoint()), panel.size())
            for key, panel in self.desk.panels.items()
            if panel is not self and panel.isVisible()
        }
        distance = self.s["skin_snap_distance"]
        key, edge = snap_target(moving, pointer, targets, margin=distance)
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            key = None
        manual = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
        match = self.desk.match_edge(self.key, key) and not manual
        offset, contacts = None, {}
        if key and distance and not self.desk.panels[key].isWindow():
            group = {k: r for k, r in targets.items() if not self.desk.panels[k].isWindow()}
            # A fixed face can follow the player's width but cannot stretch
            # vertically to the player's height when docked at its side.
            stretch = edge in ("top", "bottom") or self.key in ("playlist", "library")
            offset, contacts = seam(
                moving,
                edge,
                key,
                group,
                match=match and stretch,
                margin=distance,
                center=not manual,
            )
        # Floating targets and direct drops may have no shared group seam.
        aligned = None
        local_y = 0
        if key:
            target = targets[key]
            delta = moving.topLeft() - target.topLeft()
            local_y = delta.y()
            if not manual:
                aligned = dock_alignment(edge, delta, moving.size(), target.size())
                if aligned is not None:
                    if edge in ("left", "right"):
                        moving.moveTop(target.top() + aligned)
                    else:
                        moving.moveLeft(target.left() + aligned)
        for other, panel in self.desk.panels.items():
            highlight = (
                edge
                if not release and (other in contacts or (not contacts and other == key))
                else None
            )
            contact = contacts.get(other) if highlight else None
            if (panel.drop_target, panel.contact) != (highlight, contact):
                panel.drop_target = highlight
                panel.contact = contact
                panel.update()
        if release:
            self.desk.finish_move()
            if key:
                self.desk.attach_at(
                    self.key,
                    key,
                    edge,
                    offset,
                    match=match,
                    contacts=contacts,
                    aligned=aligned is not None,
                    local_y=local_y,
                )
                return
            self.desk.detach(self.key, dragging=True)
        self.move(moving.topLeft())
        if release:
            self.desk.request_fit()
            self.w.dirty()

    def drag_panel(self):
        drag = QDrag(self)
        mime = QMimeData()
        mime.setData(PANEL_TYPE, self.key.encode())
        drag.setMimeData(mime)
        drag.setPixmap(self.grab(QRect(0, 0, self.width(), round(14 * self.scale))))
        drag.setHotSpot(self.grip)
        self.desk.drag_source = self
        try:
            result = drag.exec(Qt.DropAction.MoveAction)
        finally:
            self.desk.drag_source = None
        if (
            result == Qt.DropAction.IgnoreAction
            and not self.isWindow()
            and not self.underMouse()
            and self.w.desk is self.desk
        ):
            self.desk.detach(self.key)
        drag.deleteLater()

    def blit(self, name, x, y, sx, sy, width, height):
        if self.vector:
            return
        # QPixmap.copy can return the entire sheet for an out-of-bounds
        # sprite. Older volumes and balances often have no separate handle.
        sheet = self.skin.sheets[name]
        width = min(width, sheet.width() - sx)
        height = min(height, sheet.height() - sy)
        if width <= 0 or height <= 0 or sheet.width() == sheet.height() == 1:
            return
        if self.smooth:
            self.p.drawPixmap(x, y, self.skin.part(name, sx, sy, width, height))
        else:
            self.p.drawPixmap(x, y, sheet, sx, sy, width, height)

    def text(self, x, y, value, limit=30, *, unicode_title=False):
        if not unicode_title:
            value = value[:limit]
        custom = self.w.colors[2] if self.w.colors else None
        if not (self.vector or custom or unicode_title):
            cells = glyphs(value)
            sheet = self.skin.sheets["text"]
            width, height = sheet.width(), sheet.height()
            if cells is not None and all(
                (u + 5 <= width and v + 6 <= height) or ch == " "
                for ch, (u, v) in zip(value, cells)
            ):
                for i, (u, v) in enumerate(cells):
                    self.blit("text", x + 5 * i, y, u, v, 5, 6)
                return
        if custom and (self.key != "main" or self.shaded):
            self.p.fillRect(x, y - 2, limit * 5, 10, QColor(self.w.colors[1]))
        elif not self.vector and not custom:
            custom = render.bitmap_ink(self.skin)
        render.lcd(self.p, self.skin.artwork, x, y, value, limit, custom)

    def control(self, name, x, y, width, height, click=None, drag=None, reset=None):
        self.controls[name] = (QRect(x, y, width, height), click, drag, reset)
        return name == self.down

    def title_buttons(self):
        main = self.key == "main"
        buttons = render.title_buttons(self.key, self.logical_width, self.shaded, self.silver)
        for name, rect in buttons.items():
            if name == "Hide":
                click = self.w.close if main else partial(self.desk.toggle, self.key)
            elif name == "Minimize":
                click = self.w.showMinimized
            elif name == "Menu":
                click = self.desk.menu
            else:
                click = partial(self.desk.shade, self.key)
            self.control(name, *rect.getRect(), click)

    def local(self, event):
        if not self.modern and not self.mask().isEmpty():
            # Invert the mask's rounded edges at the centre of a widget pixel.
            # Truncation alone can miss the first visible column at 125%.
            pos = event.position().toPoint()
            return QPoint(
                ceil((pos.x() + 0.5) * 275 / self.width()) - 1,
                ceil((pos.y() + 0.5) * (14 if self.shaded else 116) / self.height()) - 1,
            )
        return QPoint(
            int(event.position().x() / self.scale), int(event.position().y() / self.scale)
        )

    def hit(self, point):
        if not self.modern and not self.mask().isEmpty():
            shape = self.desk.skin.regions.get(self.key + ("_shade" if self.shaded else ""))
            if shape and not shape.contains(point):
                return None
        face = self.desk.skin.wal if self.key == "main" and not self.shaded else None
        for name, (rect, *_) in reversed(self.controls.items()):
            if rect.contains(point) and (not face or face.hit(name, point, rect)):
                return name
        return None

    def hover_target(self, point):
        return self.hit(point)

    def resize_edges(self, event):
        if not self.inside(event):
            return False, False
        if self.shaded:
            can_widen = self.modern and self.key in ("main", "playlist")
            return can_widen and event.position().x() >= self.width() - 5, False
        dx = self.width() - event.position().x()
        if self.modern and self.key == "eq":
            dx -= round(modern.drawer_inset(self) * self.scale)
        dy = self.height() - event.position().y()
        # The visible diagonal ends 19 px along one edge and 4 px in from
        # the other. The full corner square would cover the Library bolt.
        if dx <= 21 and dy <= 21 and dx + dy <= 23:
            return True, True
        pos = self.local(event)
        if self.hit(pos):
            return False, False
        return dx <= 6 and pos.y() > 15, dy <= 6

    def blank_area(self, pos):
        return (
            self.s["skin_easy_move"]
            and pos.y() >= self.title_height
            and self.childAt(pos * self.scale) is None
            and (self.key != "playlist" or self.row(pos) is None)
        )

    def mousePressEvent(self, event):
        keyboard_navigation.clear(self)
        if not self.inside(event):
            event.ignore()
            return
        pos = self.local(event)
        if event.button() == Qt.MouseButton.RightButton:
            if self.modern and self.key == "main" and self.hit(pos) in ("LCD", "Beat"):
                return modern_lcd.menu(self)
            if self.modern and self.key == "main" and self.hit(pos) == "Drawer:Full screen":
                from modern_vis import settings

                return settings(self)
            self.desk.menu(self.key)
            return
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self.armed = None
        self.origin = event.globalPosition().toPoint()
        self.edges = self.resize_edges(event)
        if any(self.edges):
            self.down = "resize"
            self.initial_size = self.size()
            return
        self.grip = event.position().toPoint()
        self.down = self.hit(pos)
        self.hover_control(self.down)
        if self.down:
            drag = self.controls[self.down][2]
            if drag:
                drag(pos)
            elif self.down != "Dock":
                self.armed = self.down
        elif pos.y() < self.title_height:
            self.down = "title"
        elif self.blank_area(pos):
            self.down = "surface"
        self.update()

    def mouseMoveEvent(self, event):
        keyboard_navigation.clear(self)
        pos = self.local(event)
        if self.down == "moving":
            self.position_drag(event)
            return
        if self.down == "resize":
            delta = event.globalPosition().toPoint() - self.origin
            dx, dy = delta.x() * self.edges[0], delta.y() * self.edges[1]
            if (
                self.key not in ("playlist", "library")
                and not (self.modern and self.key == "main")
                and abs(dy) > abs(dx)
            ):
                dx = round(dy * self.initial_size.width() / self.initial_size.height())
            self.desk.resize_panel(
                self.key, self.initial_size.width() + dx, self.initial_size.height() + dy
            )
            return
        if self.down in ("title", "Dock", "surface"):
            if (
                event.globalPosition().toPoint() - self.origin
            ).manhattanLength() >= QApplication.startDragDistance():
                surface = self.down == "surface"
                self.down = None
                if not surface and self.docking_zone(self.grip / self.scale):
                    if QApplication.platformName() == "xcb":
                        self.desk.begin_move(self)
                        self.grip.setX(min(self.grip.x(), self.width() - 1))
                        self.grip.setY(min(self.grip.y(), self.height() - 1))
                        self.down = "moving"
                        self.raise_()
                        self.grabMouse()
                        self.position_drag(event)
                        return
                    if not event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                        self.drag_panel()
                        return
                if not surface and self.key != "main" and not self.isWindow():
                    self.desk.detach(self.key)
                handle = self.window().windowHandle()
                if handle:
                    handle.startSystemMove()
            return
        if self.armed:
            down = self.armed if self.inside(event) and self.hit(pos) == self.armed else None
            if self.down != down:
                self.down = down
                self.update()
            return
        if self.down in self.controls:
            drag = self.controls[self.down][2]
            if drag:
                drag(pos)
            return
        if not self.inside(event):
            self.hover_control(None)
            self.setToolTip("")
            self.unsetCursor()
            return
        right, bottom = self.resize_edges(event)
        if right or bottom:
            self.hover_control(None)
            self.setToolTip("")
            self.setCursor(
                Qt.CursorShape.SizeFDiagCursor
                if right and bottom
                else Qt.CursorShape.SizeHorCursor
                if right
                else Qt.CursorShape.SizeVerCursor
            )
            return
        name = self.hover_target(pos)
        self.hover_control(name)
        if not name and self.docking_zone(pos):
            self.setToolTip(self.w.t("Drag onto player to dock"))
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            return
        if not name and self.blank_area(pos):
            self.setToolTip(self.w.t("Drag from blank areas"))
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            return
        self.setToolTip(self.describe_control(name))
        self.setCursor(Qt.CursorShape.PointingHandCursor if name else Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self.armed = None
        if self.down == "moving":
            self.position_drag(event, release=True)
            return
        name = self.down
        self.down = None
        hovered = self.hit(self.local(event)) if self.inside(event) else None
        self.hover_control(hovered)
        self.update()
        if name in self.controls and (name == hovered or self.controls[name][2]):
            click = self.controls[name][1]
            if click:
                click()

    def mouseDoubleClickEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or not self.inside(event):
            return
        self.armed = None
        if any(self.resize_edges(event)):
            self.down = None
            self.desk.resize_panel(self.key, None, None)
            return
        pos = self.local(event)
        name = self.hit(pos)
        if name:
            reset = self.controls[name][3]
            if reset:
                reset()
            else:
                # The second native press arrives as a double-click. Keep
                # normal button behavior when there is no special gesture.
                self.mousePressEvent(event)
        elif pos.y() < self.title_height:
            if self.isWindow():
                self.desk.dock(self.key)
            else:
                self.desk.shade(self.key)

    def panel_source(self, event):
        source = event.source() or self.desk.drag_source
        if (
            event.mimeData().hasFormat(PANEL_TYPE)
            and isinstance(source, Panel)
            and source is not self
            and source.desk is self.desk
            and source.key != "main"
        ):
            return source
        return None

    def drop_edge(self, pos):
        return drop_edge(pos, self.size())

    def dragEnterEvent(self, event):
        if not self.inside(event):
            event.ignore()
        elif self.panel_source(event):
            self.dragMoveEvent(event)
        else:
            self.w.dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if not self.inside(event):
            self.drop_target = self.contact = None
            self.update()
            event.ignore()
        elif self.panel_source(event):
            edge = self.drop_edge(event.position())
            if edge != self.drop_target:
                self.drop_target = edge
                self.update()
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dragLeaveEvent(self, event):
        self.drop_target = self.contact = None
        self.update()

    def dropEvent(self, event):
        self.drop_target = self.contact = None
        self.update()
        if not self.inside(event):
            event.ignore()
            return
        if event.mimeData().hasFormat(PANEL_TYPE):
            source = self.panel_source(event)
            if source:
                edge = self.drop_edge(event.position())
                manual = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
                # Native Wayland supplies a local drop position, never a global
                # window origin. Recover the panel origin from the title grip.
                delta = event.position() - QPointF(source.grip)
                event.acceptProposedAction()
                self.desk.attach_at(
                    source.key,
                    self.key,
                    edge,
                    match=not manual,
                    aligned=not manual
                    and dock_alignment(edge, delta, source.size(), self.size()) is not None,
                    local_y=delta.y(),
                )
            else:
                event.ignore()
            return
        self.w.drop_items(event, queue=self.key != "library")

    def closeEvent(self, event):
        event.ignore()
        self.desk.toggle(self.key)

    def wheelEvent(self, event):
        if not self.inside(event):
            event.ignore()
            return
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if event.angleDelta().y():
                self.desk.zoom(1 if event.angleDelta().y() > 0 else -1, self.key)
        elif (
            self.modern
            and self.key == "eq"
            and not self.shaded
            and getattr(self, "config_tab", "eq") in ("colors", "options")
        ):
            import modern_eq

            if event.angleDelta().y():
                scroll = (
                    modern_eq.scroll_themes
                    if self.config_tab == "colors"
                    else modern_eq.scroll_options
                )
                scroll(self, -1 if event.angleDelta().y() > 0 else 1)
        else:
            self.w.set_volume(self.s["volume"] + round(event.angleDelta().y() / 24))

    def transport(self, x, y, small=False):
        for i, (key, fn) in enumerate(
            (
                ("Previous", lambda: self.w.step(-1)),
                ("Play", self.w.play_from_key),
                ("Pause", self.w.toggle),
                ("Stop", self.w.engine.stop),
                ("Next", lambda: self.w.step(1)),
                ("Open files", lambda: self.w.files(True)),
            )
        ):
            if small:
                pressed = self.control(key, x + 10 * i, y, 10, 9, fn)
                if self.art:
                    self.art.mini(i, x + 10 * i, y, pressed)
            else:
                dx, dy, width, height = (x + i * 23, y, 23, 18) if i < 5 else (136, 89, 22, 16)
                pressed = self.control(key, dx, dy, width, height, fn)
                self.blit("cbuttons", dx, dy, min(114, i * 23), 18 * pressed, width, height)
                if self.vector:
                    render.transport(self.p, i, dx, dy, pressed, self.skin.artwork)


class Main(Panel):
    backdrop = None
    separator = "  ***  "
    _ticker = None
    visual_window = None
    before_maximize = None
    random_vis = None
    video_page = False

    @property
    def expanded(self):
        return self.modern and self.s["modern_visual"] and not self.shaded

    def toggle_drawer(self):
        if self.shaded:
            self.desk.shade("main")
        opening = not self.expanded
        self.desk.change("modern_visual", opening)
        if opening and self.w.video_seen:
            self.w.embed_video()

    def ticker_text(self):
        cells = max(1, (self.logical_width - 62) // 9) if self.modern else 30
        if (
            self._ticker is None
            or self._ticker.title != self.desk.title
            or self._ticker.cells != cells
        ):
            self._ticker = render.TickerText(self.desk.title, self.separator, cells)
            # One font for the whole title, even when the unsupported
            # character is temporarily outside the scrolling viewport.
            self._bitmap_title = self.modern and all(
                c == " " or c in modern.GLYPHS for c in (self.desk.title + self.separator).upper()
            )
            self._native_title = set(self.desk.title.lower()) <= GLYPHS.keys()
        return self._ticker

    def update_display(self, field):
        if field == "meters":
            if self.shaded and self.modern and self.s["modern_lcd"] == "vu":
                self.update()
            if not self.shaded and self.backdrop is not None:
                if "beat" in self.fields and self.s["modern_beat"]:
                    self.update(self.fields["beat"])
                if "spectrum" in self.fields and self.s["modern_lcd"] == "vu":
                    self.update(self.fields["spectrum"])
            return
        if field == "spectrum" and self.visual_window:
            self.visual_window.update()
        if self.desk.skin.wal and not self.shaded and self.backdrop is not None:
            if field == "spectrum" and "drawer" in self.fields and not self.w.inline_video:
                self.update(self.fields["drawer"])
            if field not in self.fields:
                return
        if self.shaded:
            if field == "clock" or (
                self.modern
                and (
                    (field == "title" and self.logical_width > 433)
                    or (field == "seek" and self.logical_width > 413)
                    or (field == "spectrum" and self.logical_width > 573)
                )
            ):
                self.update()
        elif self.backdrop is None or field not in self.fields:
            self.update()
        else:
            self.update(self.fields[field])
            if field == "spectrum" and "drawer" in self.fields and not self.w.inline_video:
                self.update(self.fields["drawer"])

    def paint_surface(self, p, event):
        if self.shaded:
            self.backdrop = None
            return super().paint_surface(p, event)
        dirty = event.region()
        ratio = self.devicePixelRatioF()
        geometry = (self.size(), self.scale, ratio, self.modern, self.expanded, self.desk.skin.wal)
        # Rebuild on every ordinary control repaint. Only the four rapidly
        # changing display regions can use the previous high-DPI background.
        resized = self.backdrop is None or self.backdrop_geometry != geometry
        if resized:
            self.backdrop_geometry = geometry
            self.backdrop = QPixmap(self.size() * ratio)
            self.backdrop.setDevicePixelRatio(ratio)
            self.display_region = QRegion()
            self.fields = {}
            fields = (
                modern.fields(self)
                if self.modern
                else (
                    ("clock", 47, 25, 53, 16),
                    ("spectrum", 23, 42, 78, 19),
                    ("title", 110, 24, 153, 12),
                    ("seek", 15, 71, 250, 12),
                )
            )
            for key, x, y, width, height in fields:
                rect = QRectF(
                    x * self.scale, y * self.scale, width * self.scale, height * self.scale
                )
                self.fields[key] = rect.toAlignedRect()
                self.display_region += self.fields[key]
        if resized or not dirty.subtracted(self.display_region).isEmpty():
            self.backdrop.fill(Qt.GlobalColor.transparent)
            with QPainter(self.backdrop) as layer:
                super().paint_surface(layer, event)
        p.drawPixmap(0, 0, self.backdrop)
        self.begin(p)
        for field, draw in (
            ("clock", self.draw_digits),
            ("beat", None),
            ("spectrum", self.spectrum),
            ("title", self.draw_title),
            ("seek", self.draw_seek),
            ("drawer", None),
        ):
            if field not in self.fields:
                continue
            rect = self.fields[field]
            if not dirty.intersects(rect):
                continue
            # Give bitmap sheets the same clip during both partial and full
            # repaints. Otherwise Qt can sample different pixels at 125% zoom.
            p.save()
            p.resetTransform()
            p.setClipRect(rect)
            p.scale(self.scale, self.scale)
            if self.modern:
                modern.live_field(self, field)
            else:
                draw()
            p.restore()
        if self.modern:
            modern.display_feedback(self, p)

    def draw(self):
        w, s, e = self.w, self.s, self.w.engine
        self.title_buttons()
        if self.shaded:
            self.blit("titlebar", 0, 0, 27, 29, 275, 14)
            self.text(90, 4, w.elapsed.text(), 11)
            self.transport(168, 3, True)
            return
        self.blit("main", 0, 0, 0, 0, 275, 116)
        self.blit("titlebar", 0, 0, 27, 0, 275, 14)
        for key, x, u, v in (
            ("Menu", 6, 0, 0),
            ("Minimize", 244, 9, 0),
            ("Compact mode", 254, 0, 18),
            ("Hide", 264, 18, 0),
        ):
            if self.down == key:
                self.blit("titlebar", x, 3, 9 if v else u, 18 if v else 9, 9, 9)
        shortcuts = {
            "Settings": w.preferences,
            "Add": w.add_menu,
            "Edit tags": lambda: w.edit_tags(w.src) if w.src else None,
            "Scale": self.desk.scale_toggle,
            "visual-shortcut": w.toggle_visual,
        }
        show_bar = s["skin_show_shortcuts"] or self.hover in shortcuts or self.down in shortcuts
        if show_bar:
            self.blit("titlebar", 10, 22, 304, 0, 8, 43)
        for i, (name, fn) in enumerate(shortcuts.items()):
            self.control(name, 10, 22 + i * 9, 8, 9, fn)
        info = w.now_info()
        self.blit("playpaus", 24, 28, {"Playing": 0, "Paused": 9}.get(e.state, 18), 0, 9, 9)
        self.control("Remaining time", 36, 24, 64, 16, w.toggle_time)
        remain = s["remaining_time"] and e.duration
        if self.art:
            self.art.display(e.state, info.get("channels", 0), remain, show_bar)
        elif remain:
            digits = self.skin.sheets.get("nums_ex")
            if digits is not None and digits.width() >= 108 and digits.height() >= 13:
                self.blit("nums_ex", 36, 26, 99, 0, 9, 13)
            else:
                self.text(38, 30, "-")
        if self.w.colors:
            render.custom_display(self.p, self.w.colors, e.state, remain)
        self.control(
            "Waveform" if not s["waveform"] else "Spectrum", 24, 43, 76, 16, w.toggle_visual
        )
        self.control("Search", 110, 24, 155, 12, w.jump)
        if info.get("bitrate"):
            self.audio_number(111, info["bitrate"], 3)
        if info.get("rate"):
            self.audio_number(156, round(info["rate"] / 1000), 2)
        channels = info.get("channels", 0)
        self.blit("monoster", 212, 41, 29, 0 if channels == 1 else 12, 27, 12)
        self.blit("monoster", 239, 41, 0, 0 if channels >= 2 else 12, 29, 12)
        if e.duration:
            self.control("Jump to time", 16, 72, 248, 10, drag=self.seek, click=self.seek_end)
        for i, key in enumerate(("eq", "playlist")):
            x = 219 + 23 * i
            pressed = self.control(
                self.desk.names[key], x, 58, 23, 12, partial(self.desk.toggle, key)
            )
            if self.art:
                self.art.face(
                    x + 1.5,
                    59,
                    20,
                    10,
                    self.desk.names[key],
                    ("EQ", "PL")[i],
                    key in s["skin_panels"],
                    True,
                )
            self.blit(
                "shufrep", x, 58, 23 * i + 46 * pressed, 61 + 12 * (key in s["skin_panels"]), 23, 12
            )
        for key, fn, x, u, width, on in (
            ("Shuffle", w.shuffle_click, 164, 28, 47, s["shuffle"]),
            ("Repeat", w.cycle, 210, 0, 28, s["repeat"] != "None"),
        ):
            pressed = self.control(key, x, 89, width, 15, fn)
            if self.art:
                repeat = "repeat-1" if s["repeat"] == "Track" else "repeat"
                glyph = repeat if key == "Repeat" else "shuffle" if self.silver else ""
                self.art.face(
                    x + (6 if key == "Shuffle" else 0) if self.silver else x + 1,
                    91,
                    17 if self.silver else width - 2,
                    12,
                    key,
                    "" if glyph else "SHUFFLE",
                    on,
                    True,
                    glyph=glyph,
                )
            self.blit("shufrep", x, 89, u, 15 * pressed + 30 * on, width, 15)
        self.transport(16, 88)
        self.control("Library", 245, 87, 24, 23, partial(self.desk.toggle, "library"))
        v = 0 if s["mute"] else s["volume"]
        pressed = self.control(
            "Volume",
            107,
            57,
            68,
            13,
            drag=lambda pos: w.set_volume(clamp(round((pos.x() - 114) * 100 / 51), 100)),
            reset=lambda: w.option("mute", not s["mute"]),
        )
        self.blit("volume", 107, 57, 0, round(v * 27 / 100) * 15, 68, 13)
        if self.art:
            self.art.slider(107, 58.5, 65, 51 * v / 100, pressed)
        else:
            self.blit("volume", 107 + round(51 * v / 100), 58, 0 if pressed else 15, 422, 14, 11)
        b = s["balance"]
        sheet = "balance" if "balance" in self.skin.sheets else "volume"
        pressed = self.control(
            "Balance",
            177,
            57,
            38,
            13,
            drag=lambda pos: w.option(
                "balance", clamp(round((pos.x() - 196) * 100 / 12), 100, -100)
            ),
            reset=lambda: w.option("balance", 0),
        )
        self.blit(sheet, 177, 57, 9, round(abs(b) * 27 / 100) * 15, 38, 13)
        if self.art:
            self.art.slider(177, 58.5, 38, 24 * (100 + b) / 200, pressed)
        else:
            self.blit(
                sheet, 177 + round(24 * (100 + b) / 200), 58, 0 if pressed else 15, 422, 14, 11
            )

    def audio_number(self, x, value, cells):
        """Fit lossless bitrates and high sample rates inside the original LCD wells."""
        text = str(value)
        if len(text) <= cells:
            self.text(x, 43, text, cells)
            return
        self.p.save()
        self.p.translate(x - 1, 43)
        self.p.scale((cells * 5 + 2) / (len(text) * 5), 1)
        self.p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        self.text(0, 0, text, len(text))
        self.p.restore()

    def draw_digits(self):
        e = self.w.engine
        remain = self.s["remaining_time"] and e.duration
        seconds = max(0, int(e.duration - e.position if remain else e.position))
        if seconds >= 3600:
            # Keep hours, minutes, seconds and the remaining-time sign. The colon
            # belongs to the cached skin background, so reuse it twice.
            value = clock(seconds)
            ratio = self.scale * self.backdrop.devicePixelRatio()
            strip = QRectF(67 * ratio, 25 * ratio, ratio, 15 * ratio)
            colon = QRectF(70 * ratio, 25 * ratio, 6 * ratio, 15 * ratio)
            self.p.drawPixmap(QRectF(68, 25, 10, 15), self.backdrop, strip)
            self.p.save()
            self.p.translate(47, 0)
            self.p.scale(53 / (11 * (len(value) - 2) + 10), 1)
            x = 0
            for ch in value:
                if ch == ":":
                    self.p.drawPixmap(QRectF(x, 25, 6, 15), self.backdrop, colon)
                    x += 6
                else:
                    self.draw_digit(x, int(ch))
                    x += 11
            self.p.restore()
        else:
            minutes, secs = divmod(seconds, 60)
            for x, digit in zip((48, 60, 78, 90), f"{minutes:02}{secs:02}"):
                self.draw_digit(x, int(digit))

    def draw_digit(self, x, digit):
        if self.vector or self.w.colors:
            render.digit(
                self.p,
                x,
                digit,
                self.skin.artwork,
                self.w.colors[3] if self.w.colors else None,
            )
        else:
            self.blit("numbers", x, 26, 9 * digit, 0, 9, 13)

    def draw_title(self):
        ticker = self.ticker_text()
        self.text(111, 27, ticker.page(self.desk.offset), unicode_title=not self._native_title)

    def draw_seek(self):
        e = self.w.engine
        bar = self.skin.sheets["posbar"]
        y = 72 + max(0, (10 - bar.height()) // 2)
        self.blit("posbar", 16, y, 0, 0, 248, 10)
        if e.duration:
            pressed = self.down == "Jump to time"
            pos = self.preview if pressed else clamp(e.position / e.duration, 1)
            if self.art:
                self.art.slider(16, 72, 248, 219 * pos, pressed, True)
            elif bar.width() >= 277:
                sx = 278 if pressed and bar.width() >= 307 else 248
                self.blit("posbar", 16 + round(219 * pos), y, sx, 0, 29, 10)
            else:
                # The track can be painted directly onto MAIN.BMP. Make
                # elapsed time visible even without a draggable sprite.
                x = 16 + round(219 * pos)
                self.p.fillRect(x, 74, 29, 6, QColor(self.desk.ui["border"]))
                self.p.fillRect(x + 1, 75, 27, 4, QColor(self.desk.ui["accent"]))
        elif self.art:
            self.art.slider(16, 72, 248, None, False, True)

    preview = 0

    def seek(self, pos):
        start, travel = (24, self.logical_width - 136) if self.modern else (30, 219)
        self.preview = clamp((pos.x() - start) / travel, 1)
        self.update()

    def seek_end(self):
        self.w.engine.seek(self.preview * self.w.engine.duration)

    def spectrum(self):
        scope = self.w.scope
        if not scope.live:
            return
        colors = self.desk.spectrum_colors
        if self.art:
            self.art.spectrum(scope, colors)
            return
        if scope.waveform:
            if len(scope.wave):
                self.p.setPen(colors[20])
                self.p.drawPolyline(
                    QPolygon(
                        [
                            QPoint(
                                24 + i,
                                51 - round(7 * scope.wave[i * len(scope.wave) // 76] / 32768),
                            )
                            for i in range(76)
                        ]
                    )
                )
        else:
            for i in range(19):
                height = round(16 * max(scope.data[i * 48 // 19 : (i + 1) * 48 // 19]))
                for j in range(height):
                    self.p.fillRect(24 + 4 * i, 58 - j, 3, 1, colors[17 - j])


class Equalizer(Panel):
    wheel_remainder = 0
    wheel_unit = None
    showing_gain = False

    def gain_index(self, name):
        if name == "Preamp":
            return 0
        if name and name.endswith(" Hz"):
            for i, hz in enumerate(frequencies(self.s["eq_layout"]), 1):
                if name == f"{hz:g} Hz":
                    return i
        return None

    def gain_name(self, i):
        return f"{frequencies(self.s['eq_layout'])[i - 1]:g} Hz" if i else "Preamp"

    def gain_text(self, i):
        return f"{self.w.t(self.gain_name(i))} · {self.s['eq'][i]:+.1f} dB"

    def hover_target(self, point):
        name = self.hit(point)
        if name or "Preamp" not in self.controls:
            return name
        # Both skins put the labels immediately below the tracks. A wheel
        # should adjust the gain there, but clicking must not set it to -12.
        preamp = self.controls["Preamp"][0]
        if preamp.bottom() < point.y() <= preamp.bottom() + 12:
            if self.modern:
                # The wider PREAMP label also spans the dB scale.
                first = self.controls.get(self.gain_name(1))
                if first and preamp.left() <= point.x() < first[0].left():
                    return "Preamp"
            above = self.hit(QPoint(point.x(), preamp.bottom()))
            if self.gain_index(above) is not None:
                return above
        return None

    def describe_control(self, name):
        i = self.gain_index(name)
        if i is not None:
            return self.gain_text(i) if self.s["skin_show_tips"] else ""
        return super().describe_control(name)

    def gain_tip(self, i, point, *, classic_drag=False):
        # Classic's explicit drag readout is retained even with hover hints off.
        tips = self.s["skin_show_tips"]
        text = self.gain_text(i)
        self.setToolTip(text if tips else "")
        if tips or classic_drag:
            if self.modern and (control := self.controls.get(self.gain_name(i))):
                # Keep the whole scale, frequency row and CONFIG tabs readable
                # while dragging. Near the screen edge use the space above.
                metrics = QFontMetrics(QToolTip.font())
                x = round(control[0].center().x() * self.scale)
                point = self.mapToGlobal(
                    QPoint(x - metrics.horizontalAdvance(text) // 2, self.height())
                )
                space = metrics.height() + 32
                if point.y() + space > self.screen().availableGeometry().bottom():
                    point.setY(self.mapToGlobal(QPoint()).y() - space)
            QToolTip.showText(point, text, self)
            self.showing_gain = True

    def hover_control(self, name):
        if self.hover != name or name is None:
            self.wheel_remainder = 0
            if self.showing_gain:
                self.showing_gain = False
                self.setToolTip("")
                QToolTip.hideText()
        super().hover_control(name)

    def mouseMoveEvent(self, event):
        previous = self.hover
        super().mouseMoveEvent(event)
        if not self.down and self.hover != previous:
            i = self.gain_index(self.hover)
            if i is not None:
                self.gain_tip(i, event.globalPosition().toPoint())

    def wheelEvent(self, event):
        mods = event.modifiers()
        if (
            mods & Qt.KeyboardModifier.ControlModifier
            or not self.inside(event)
            or self.shaded
            or (self.modern and getattr(self, "config_tab", "eq") != "eq")
        ):
            self.wheel_remainder = 0
            return super().wheelEvent(event)
        name = (
            self.down
            if self.gain_index(self.down) is not None
            else self.hover_target(self.local(event))
        )
        i = self.gain_index(name)
        self.hover_control(name)
        if i is None:
            return super().wheelEvent(event)

        # A partial wheel turn belongs to one slider, unit and step size only.
        # Prefer eighth-degrees when a trackpad supplies both kinds of delta.
        event.accept()
        fine = bool(mods & Qt.KeyboardModifier.ShiftModifier)
        delta = event.angleDelta()
        tick = 120
        if delta.isNull():
            delta = event.pixelDelta()
            tick = 40
        # Some platforms redirect Shift+wheel to the horizontal axis.
        amount = delta.y() or (delta.x() if fine else 0)
        unit = (tick, fine)
        if unit != self.wheel_unit or event.phase() == Qt.ScrollPhase.ScrollBegin:
            self.wheel_remainder = 0
            self.wheel_unit = unit
        total = self.wheel_remainder + amount
        steps = int(total / tick)
        self.wheel_remainder = total - steps * tick
        if event.phase() == Qt.ScrollPhase.ScrollEnd:
            self.wheel_remainder = 0
        if steps:
            gain = self.s["eq"][i] + steps * (0.1 if fine else 0.5)
            self.set_gain(i, clamp(round(gain, 10), 12, -12), event.globalPosition().toPoint())
        elif amount:
            self.gain_tip(i, event.globalPosition().toPoint())

    def draw(self):
        self.title_buttons()
        sheet = (
            "eqmain_iso"
            if self.s["eq_layout"] == "ISO" and "eqmain_iso" in self.skin.sheets
            else "eqmain"
        )
        if self.shaded:
            if self.art or "eq_ex" in self.skin.sheets:
                if self.art:
                    self.art.slider(60, 2, 99, self.s["volume"] * 0.86, self.down == "Volume")
                    self.art.slider(
                        165, 2, 43, 15 + self.s["balance"] * 0.15, self.down == "Balance"
                    )
                self.blit("eq_ex", 0, 0, 0, 0, 275, 14)
                self.blit("eq_ex", 61 + round(self.s["volume"] * 0.94), 4, 4, 30, 3, 7)
                self.blit("eq_ex", 185 + round(self.s["balance"] * 0.19), 4, 14, 30, 3, 7)
                self.control(
                    "Volume",
                    60,
                    2,
                    99,
                    10,
                    drag=lambda p: self.w.set_volume(round((p.x() - 62) / 0.94)),
                )
                self.control(
                    "Balance",
                    165,
                    2,
                    43,
                    10,
                    drag=lambda p: self.w.option(
                        "balance", clamp(round((p.x() - 186) / 0.19), 100, -100)
                    ),
                )
            else:
                self.blit(sheet, 0, 0, 0, 134, 275, 14)
            return
        bands = frequencies(self.s["eq_layout"])
        if self.art:
            self.art.equalizer(self.s, bands)
        self.blit(sheet, 0, 0, 0, 0, 275, 116)
        self.blit(sheet, 0, 0, 0, 134, 275, 14)
        if not self.art and self.skin.artwork in render.STYLES:
            render.bitmap_bands(self.p, self.skin.sheets[sheet], self.skin.artwork, bands)
        for k, name, x, u, width in (
            ("enabled", "Equalizer", 14, 10, 26),
            ("eq_auto", "Auto EQ", 40, 36, 32),
        ):
            pressed = self.control(
                name, x, 18, width, 12, lambda k=k: self.w.option(k, not self.s[k])
            )
            self.blit(sheet, x, 18, u + 59 * self.s[k] + 118 * pressed, 119, width, 12)
        pressed = self.control("Presets", 217, 18, 44, 12, self.presets)
        self.blit(sheet, 217, 18, 224, 164 + 12 * pressed, 44, 12)
        self.blit(sheet, 86, 17, 0, 294, 113, 19)
        self.blit(sheet, 86, 26 - round(self.s["eq"][0] * 0.75), 0, 314, 113, 1)
        points = []
        for i, (hz, gain) in enumerate(zip((0, *bands), self.s["eq"])):
            x = 21 if not i else 78 + (i - 1) * 18
            frame = round((12 - gain) * 27 / 24)
            name = f"{hz:g} Hz" if hz else "Preamp"
            pressed = self.control(
                name,
                x - 2,
                37,
                18,
                65,
                drag=partial(self.slide, i),
                reset=partial(self.set_gain, i, 0),
            )
            self.blit(sheet, x, 38, 13 + 15 * (frame % 14), 164 + 65 * (frame // 14), 14, 63)
            y = 38 + (12 - gain) * 52 / 24
            if self.silver:
                render.knob(self.p, x + 1.5, y + 0.7, 9.3, 9.3, pressed)
            elif self.vector:
                render.square_knob(self.p, x + 1.4, y + 0.5, pressed, self.skin.artwork)
            else:
                self.blit(sheet, x + 1, round(y), 0, 176 if pressed else 164, 11, 11)
            if i and not self.art:
                points.append(QPoint(86 + round((i - 1) * 112 / 9), 26 - round(gain * 0.75)))
        if self.w.colors:
            render.custom_curve(self.p, self.desk.ui, self.s["eq"])
            return
        if self.art:
            self.art.curve(self.s["eq"][1:])
            return
        self.p.setPen(
            self.skin.sheets[sheet].toImage().pixelColor(115, 303)
            if self.skin.sheets[sheet].height() > 303
            else self.desk.colors["normal"]
        )
        self.p.setRenderHint(QPainter.RenderHint.Antialiasing, self.smooth)
        self.p.drawPolyline(QPolygon(points))

    def slide(self, i, pos):
        gain = clamp(round((69 - pos.y()) * 24 / 52, 1), 12, -12)
        self.set_gain(i, gain, self.mapToGlobal(pos * self.scale), classic_drag=True)

    def set_gain(self, i, value, point=None, *, classic_drag=False):
        gains = self.s["eq"].copy()
        gains[i] = value
        if gains != self.s["eq"]:
            self.w.option("eq", gains)
        if not self.down or self.hover:
            self.gain_tip(
                i, point if point is not None else QCursor.pos(), classic_drag=classic_drag
            )

    def presets(self):
        dialog = self.w.equalizer
        select = dialog.apply if dialog else self.w.apply_eq_preset
        menu = preset_menu(self.window(), self.w, select, self.w.eq_preset_name())
        if self.modern:
            from modern_tools import choose_preset

            first = menu.actions()[0]
            browse = menu.addAction(
                self.w.t("Browse presets") + "…", partial(choose_preset, self.w)
            )
            menu.insertAction(first, browse)
            menu.insertSeparator(first)
        menu.addSeparator()
        menu.addAction(self.w.t("Settings"), self.w.eq_dialog)
        self.w.exec_menu(menu)


class Editor(Panel):
    def __init__(self, desk, key):
        super().__init__(desk, key)
        self.top = 0
        self.hover_slot = None
        self.scroll_grab = modern_playlist.THUMB / 2
        self.selection = {}
        self.anchor = self.lead = None
        self.active = None
        self.rows = 4

    def row_title(self, i, src, info):
        fields = self.s["columns"]
        if title := self.w.entry_override(i, queue=True):
            info = {**info, "title": title}
        if self.s.get("title_pattern"):
            from library_meta import format_title

            return format_title(self.s, src, info)
        if tuple(fields) == DEFAULT_COLUMNS:
            title = caption(info)
        else:
            parts = []
            for field in fields:
                if field in ("number", "length"):
                    continue
                value = field_value(info, field)
                if value:
                    parts.append(f"{value} kbps" if field == "bitrate" else str(value))
            title = " · ".join(parts)
        return title or info.get("title") or Path(src).name or src

    def row_text(self, i, src, info):
        fields = self.s["columns"]
        prefix = f"{i + 1}. " if "number" in fields else ""
        if number := self.w.requests.number(i):
            prefix = f"[{number}]  " + prefix
        duration = clock(info["length"]) if "length" in fields and info.get("length") else ""
        return prefix + self.row_title(i, src, info), duration

    def sync(self):
        if self.modern and self.key in self.s["skin_panels"] and not self.shaded:
            # A jump may bring a resized or hidden playlist back before its first paint.
            self.rows = self.rows_rect().height() // self.row_height
        current = (self.w.index, self.w.src)
        if current != self.active:
            self.active = current
            if not self.top <= self.w.index < self.top + self.rows:
                self.top = max(0, self.w.index - self.rows // 2)
        self.top = clamp(self.top, max(0, len(self.w.queue) - self.rows))

    def clock_rect(self):
        z = self.scale
        if self.modern:
            # Only invalidate the opaque interior of the rounded LCD.
            area = modern_playlist.clock_rect(self).adjusted(4, 2, -4, -2)
            return QRectF(
                area.x() * z, area.y() * z, area.width() * z, area.height() * z
            ).toAlignedRect()
        return QRectF(
            (self.logical_width - 82) * z, (self.logical_height - 18) * z, 32 * z, 12 * z
        ).toAlignedRect()

    def update_clock(self):
        if self.isVisible() and not self.shaded:
            self.update(self.clock_rect())
        elif self.isVisible() and self.modern:
            self.update()

    def paint_surface(self, p, event):
        if self.shaded or not self.controls or not self.clock_rect().contains(event.rect()):
            return super().paint_surface(p, event)
        # A clock tick should never lay out visible rows or move the scroll thumb.
        self.begin(p)
        if self.modern:
            return modern_playlist.draw_clock(self)
        w, h = self.logical_width, self.logical_height
        if self.art:
            self.art.frame(self.key, w, h, False)
            self.art.playlist_display(w, h)
        else:
            self.blit("pledit", w - 150, h - 38, 126, 72, 150, 38)
        self.display_inset()
        self.draw_clock()

    def display_inset(self):
        if self.w.colors and self.skin.artwork == render.SILVER:
            render.display_inset(
                self.p,
                self.logical_width - 147,
                self.logical_height - 33,
                96,
                28,
                self.w.colors[1],
                5,
            )

    def draw_clock(self):
        text = self.w.elapsed.text()
        # Preserve the seconds on long tracks, including negative remaining time.
        cells = max(6, len(text))
        self.p.save()
        self.p.translate(self.logical_width - 81, self.logical_height - 15)
        self.p.scale(6 / cells, 1)
        self.text(0, 0, text, cells)
        self.p.restore()

    def draw(self):
        h = self.logical_height
        extra = self.logical_width - 275
        self.title_buttons()
        if self.shaded:
            for x in range(0, 225 + extra, 25):
                self.blit("pledit", x, 0, 72, 57 if x else 42, 25, 14)
            self.blit("pledit", 225 + extra, 0, 99, 42, 50, 14)
            start = 23 if self.isWindow() else 8 if self.silver else 5
            self.line(start, 0, 221 + extra - start, self.desk.title)
            return
        if self.art:
            self.art.playlist(self.logical_width, h)
        else:
            self.blit("pledit", 0, 0, 0, 0, 25, 20)
            for x in range(25, 250 + extra, 25):
                self.blit("pledit", x, 0, 127, 0, 25, 20)
            self.blit("pledit", 87 + extra // 2, 0, 26, 0, 100, 20)
            self.blit("pledit", 250 + extra, 0, 153, 0, 25, 20)
            for y in range(20, h - 38, 29):
                self.blit("pledit", 0, y, 0, 42, 12, 29)
                self.blit("pledit", 255 + extra, y, 31, 42, 20, 29)
            self.blit("pledit", 0, h - 38, 0, 72, 125, 38)
            for x in range(125, 125 + extra, 25):
                self.blit("pledit", x, h - 38, 179, 0, 25, 38)
            self.blit("pledit", 125 + extra, h - 38, 126, 72, 150, 38)
        self.p.fillRect(12, 20, 243 + extra, h - 58, self.desk.colors["normalbg"])
        self.rows = (h - 58) // 14
        self.sync()
        maximum = max(0, len(self.w.queue) - self.rows)
        pressed = self.control("Queue", 258 + extra, 20, 12, h - 58, drag=self.scroll_to_pointer)
        thumb = 20 + round((h - 76) * self.top / max(1, maximum))
        if self.art:
            self.art.scroll_thumb(260 + extra, thumb, pressed)
        self.blit(
            "pledit",
            260 + extra,
            thumb,
            61 if pressed else 52,
            53,
            8,
            18,
        )
        self.draw_rows()
        for key, x, fn in (
            ("Add", 14, self.w.add_menu),
            ("Remove", 43, self.remove_menu),
            ("Select all", 72, self.select_menu),
            ("Menu", 101, self.misc_menu),
            ("Playlists", 232 + extra, self.list_menu),
        ):
            self.control(key, x, h - 30, 23, 19, fn)
        self.display_inset()
        self.text(
            132 + extra,
            h - 28,
            f"{self.w.index + 1 if self.w.queue else 0}/{len(self.w.queue)}",
            17,
        )
        self.transport(131 + extra, h - 15, True)
        self.draw_clock()
        for j in (0, 1):
            self.control(
                "Move down" if j else "Move up",
                258 + extra,
                h - 37 + j * 7,
                12,
                7,
                partial(self.shift, 1 if j else -1),
            )

    def rows_rect(self):
        if self.modern:
            return modern_playlist.rows_rect(self)
        return QRect(12, 21, self.logical_width - 32, self.logical_height - 58)

    @property
    def row_height(self):
        return modern_playlist.ROW_HEIGHT if self.modern else 14

    def draw_rows(self):
        area = self.rows_rect()
        height = self.row_height
        for i in range(self.top, min(len(self.w.queue), self.top + self.rows)):
            src = self.w.queue[i]
            title, duration = self.row_text(i, src, self.w.lookup.get(src, {}))
            y = area.y() + (i - self.top) * height
            selected = self.selection.get(i) == src
            if selected:
                self.p.fillRect(
                    area.x(), y, area.width(), height, self.desk.playlist_colors["selectedbg"]
                )
            if self.modern and self.hover_slot == i - self.top:
                modern_playlist.highlight_row(self, area, y, selected, i == self.w.index)
            self.line(
                area.x() + 3, y, area.width() - 5, title, i == self.w.index, duration, selected
            )
        if not self.w.queue:
            self.line(area.x() + 3, area.y(), area.width() - 7, self.w.t("Drop files here"))

    def line(self, x, y, width, value, current=False, duration="", selected=False):
        if self.modern:
            return modern_playlist.line(self, x, y, width, value, current, duration, selected)
        font = QFont(self.skin.font)
        if self.art:
            font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        font.setPixelSize(8 if self.shaded else 10)
        self.p.setFont(font)
        key = "current" if current else "normal"
        colors = self.desk.playlist_colors
        self.p.setPen(colors.get("selected" + key, colors[key]) if selected else colors[key])
        metrics = self.p.fontMetrics()
        flags = Qt.AlignmentFlag.AlignVCenter
        if duration:
            space = max(36, metrics.horizontalAdvance(duration) + 2)
            self.p.drawText(
                QRect(x + width - space, y, space, self.row_height),
                flags | Qt.AlignmentFlag.AlignRight,
                duration,
            )
            width -= space + 4
        visible = metrics.elidedText(value, Qt.TextElideMode.ElideRight, width)
        self.p.drawText(
            QRect(x, y, width, self.row_height),
            flags | Qt.AlignmentFlag.AlignLeft,
            display_text(metrics, visible),
        )

    def scroll_to_pointer(self, pos):
        fraction = (
            modern_playlist.scroll_fraction(self, pos)
            if self.modern
            else (pos.y() - 29) / (self.logical_height - 76)
        )
        self.top = round(clamp(fraction, 1) * max(0, len(self.w.queue) - self.rows))
        self.update()

    def shift(self, n):
        self.top = clamp(self.top + n, max(0, len(self.w.queue) - self.rows))
        self.update()

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            super().wheelEvent(event)
        else:
            self.shift(-round(event.angleDelta().y() / 40))

    def mouseMoveEvent(self, event):
        if self.modern:
            row = self.row(self.local(event)) if not self.down and not self.armed else None
            # Keep the highlight under the pointer when the wheel scrolls past
            # duplicate tracks. The selection and its keyboard anchor stay put.
            slot = row - self.top if row is not None else None
            if self.hover_slot != slot:
                self.hover_slot = slot
                self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        if self.hover_slot is not None:
            self.hover_slot = None
            self.update()
        super().leaveEvent(event)

    def row(self, pos):
        area = self.rows_rect()
        if not self.shaded and area.contains(pos):
            i = (pos.y() - area.y()) // self.row_height
            if i < self.rows and self.top + i < len(self.w.queue):
                return self.top + i
        return None

    def mousePressEvent(self, event):
        pos = self.local(event)
        i = self.row(pos)
        if i is None:
            if self.modern and self.hit(pos) == "Queue":
                self.scroll_grab = modern_playlist.grab_offset(self, pos)
            super().mousePressEvent(event)
            if (
                event.button() == Qt.MouseButton.LeftButton
                and self.s["skin_press_menus"]
                and self.armed in ("Add", "Remove", "Select all", "Menu", "Playlists")
            ):
                # A popup takes the grab. Never run this action again
                # when the button is released or the menu is dismissed.
                open_menu = self.controls[self.armed][1]
                self.armed = self.down = None
                open_menu()
            return
        if self.w.request_click(event):
            self.w.toggle_requests([i])
            return
        if event.button() == Qt.MouseButton.RightButton:
            self.row_menu(i)
            return
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.extend_selection(row=i)
        else:
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                self.select(set(self.selection) ^ {i}, anchor=i, lead=i)
            elif i not in self.selection:
                self.select([i])
            else:
                self.down = "row"
        self.origin_row = i

    def mouseReleaseEvent(self, event):
        i = self.row(self.local(event))
        if getattr(self, "origin_row", None) is not None and i is not None:
            if i != self.origin_row:
                self.move_to(i + (i > self.origin_row))
            elif self.down == "row":
                self.select([i])
        self.origin_row = None
        super().mouseReleaseEvent(event)

    def row_menu(self, i, *, keyboard=False):
        if not 0 <= i < len(self.w.queue):
            return
        if i not in self.selection or not self.valid():
            self.select([i])
        src = self.w.queue[i]
        tracks = [self.selection[k] for k in sorted(self.selection)]
        items = [
            ("Play", partial(self.play, i)),
            (
                "Play next",
                partial(self.play_next, sorted(self.selection)),
                "" if self.s["request_q"] else "Q",
            ),
            ("Favorites", partial(self.w.favorite, src)),
            lambda menu: self.w.add_rating_menu(menu, tracks),
            lambda menu: self.w.add_to_playlist_menu(
                menu, tracks, titles=self.w.copy_titles(sorted(self.selection), queue=True)
            ),
            *self.w.playlist_tools(sorted(self.selection), i, queue=True),
            None,
            ("Move up", partial(self.command, "Alt+Up"), "Alt+↑"),
            ("Move down", partial(self.command, "Alt+Down"), "Alt+↓"),
            ("Move to top", partial(self.move_to, 0)),
            ("Move to bottom", partial(self.move_to, len(self.w.queue))),
        ]
        if len(tracks) > 1:
            items.append(("Edit selected files", partial(self.w.edit_files, tracks), "Alt+3"))
        elif not web(src):
            items.append(
                ("Edit tags", partial(self.w.edit_tags, src))
                if Path(src).is_file()
                else ("Locate file", partial(self.w.locate_file, src))
            )
        items.extend(self.w.audio_tools(tracks))
        items.extend([None, ("Remove", self.remove, "Del")])
        anchor = None
        if keyboard:
            if self.isVisible() and not self.shaded:
                self.sync()
                if not self.top <= i < self.top + self.rows:
                    self.shift(i - self.top - self.rows // 2)
                area = self.rows_rect()
                y = area.y() + (i - self.top) * self.row_height + self.row_height // 2
                anchor = self.mapToGlobal(QPoint(area.x() + 4, y) * self.scale)
            else:
                anchor = self.desk.menu_point(self.key)
        self.w.menu(items, anchor, panel=self)

    def move_to(self, dest):
        if not self.valid():
            return
        rest = [i for i in range(len(self.w.queue)) if i not in self.selection]
        dest -= sum(i < dest for i in self.selection)
        order = rest[:dest] + sorted(self.selection) + rest[dest:]
        self.w.reorder(order, queue=True)
        self.select(range(dest, dest + len(self.selection)))

    def mouseDoubleClickEvent(self, event):
        i = self.row(self.local(event))
        if i is None:
            super().mouseDoubleClickEvent(event)
        elif event.button() == Qt.MouseButton.LeftButton:
            self.play(i)

    def play(self, i):
        self.w.shuffle_order.reset()
        self.w.start(i)

    def valid(self):
        return bool(self.selection) and all(
            i < len(self.w.queue) and self.w.queue[i] == src for i, src in self.selection.items()
        )

    def play_next(self, indices):
        self.w.enqueue(indices, True, queue=True)
        self.select([])

    def command(self, key):
        # The library can be browsing a completely different list.
        selection = self.selection if self.valid() else {}
        if key == "Ctrl+A":
            self.select(range(len(self.w.queue)))
        elif key == "Ctrl+S":
            self.w.export(queue=True)
        elif key == "Del":
            self.remove()
        elif key == "Ctrl+I":
            self.select(set(range(len(self.w.queue))) - selection.keys())
        elif key == "Ctrl+Del":
            if selection:
                self.w.confirm_removal(
                    set(range(len(self.w.queue))) - selection.keys(),
                    "Keep selected tracks",
                    queue=True,
                )
                self.select([])
        elif key in ("Ctrl+R", "Ctrl+Shift+R"):
            order = list(reversed(range(len(self.w.queue))))
            if key == "Ctrl+Shift+R":
                random.shuffle(order)
            self.w.reorder(order, queue=True)
            self.select([])
        elif key in ("Ctrl+Alt+Home", "Ctrl+Alt+End", "Alt+Up", "Alt+Down"):
            if selection:
                self.move_to(
                    {
                        "Ctrl+Alt+Home": 0,
                        "Ctrl+Alt+End": len(self.w.queue),
                        "Alt+Up": max(0, min(selection) - 1),
                        "Alt+Down": min(len(self.w.queue), max(selection) + 2),
                    }[key]
                )
        elif key == "Q":
            if self.s["request_q"]:
                self.w.toggle_requests(sorted(selection))
            else:
                self.play_next(sorted(selection))
        elif key == "Shift+F10":
            if self.w.queue:
                self.row_menu(min(selection, default=self.w.index), keyboard=True)
            else:
                self.desk.menu("playlist", keyboard=True)
        elif key == "Alt+3":
            if self.w.queue:
                self.w.edit_files([self.w.queue[i] for i in sorted(selection or {self.w.index})])
        elif key in ("Return", "Enter"):
            if selection:
                self.play(min(selection))
        elif key in ("Home", "End", "PgUp", "PgDown"):
            self.shift(
                {
                    "Home": -len(self.w.queue),
                    "End": len(self.w.queue),
                    "PgUp": -self.rows,
                    "PgDown": self.rows,
                }[key]
            )
        else:
            return False
        return True

    def save_selected(self):
        if self.valid():
            indices = sorted(self.selection)
            self.w.prompt_playlist(
                [self.selection[i] for i in indices], titles=self.w.copy_titles(indices, queue=True)
            )

    def select(self, indices, *, anchor=None, lead=None):
        self.selection = {i: self.w.queue[i] for i in indices if 0 <= i < len(self.w.queue)}
        self.anchor = anchor if anchor in self.selection else next(iter(self.selection), None)
        self.lead = lead if lead in self.selection else next(reversed(self.selection), None)
        self.update()

    def extend_selection(self, *, step=0, row=None):
        # The anchor stays at the first click even after the moving end
        # crosses it. Duplicate songs have independent queue positions.
        if not self.w.queue:
            self.select([])
            return
        last = len(self.w.queue) - 1
        if self.valid():
            anchor, lead = self.anchor, self.lead
        else:
            anchor = lead = clamp(self.w.index, last)
        lead = clamp(lead + step if row is None else row, last)
        first, final = sorted((anchor, lead))
        self.top = clamp(self.top, lead, max(0, lead - self.rows + 1))
        self.select(range(first, final + 1), anchor=anchor, lead=lead)

    def remove(self):
        if self.valid():
            self.w.remove(self.selection, queue=True)
        self.select([])

    def remove_menu(self):
        self.w.menu(
            [
                ("Remove", self.remove),
                *self.w.review_actions(queue=True),
                (
                    "Clear",
                    lambda: self.w.confirm_removal(range(len(self.w.queue)), "Clear", queue=True),
                ),
            ]
        )

    def select_menu(self):
        self.w.menu(
            [
                ("Select all", lambda: self.select(range(len(self.w.queue)))),
                (
                    "Invert selection",
                    lambda: self.select(set(range(len(self.w.queue))) - self.selection.keys()),
                ),
                ("Reset", lambda: self.select([])),
            ]
        )

    def misc_menu(self):
        self.w.menu(
            [
                ("Search", self.w.jump),
                *self.w.playlist_tools(sorted(self.selection) if self.valid() else [], queue=True),
                ("Columns", self.w.choose_columns),
                ("Library", partial(self.desk.toggle, "library")),
                ("Settings", self.w.preferences),
                ("Skins", self.w.skins_menu),
            ]
        )

    def list_menu(self):
        self.w.menu(
            [
                ("Open playlist", self.w.open_list),
                ("Import playlists", self.w.choose_playlists),
                ("Import playlist folder", self.w.choose_playlist_folder),
                ("Save playlist", lambda: self.w.export(queue=True)),
                ("New playlist", lambda: self.w.prompt_playlist(self.w.queue)),
                None,
            ]
            + [(name, partial(self.load, name)) for name in self.s["playlists"]]
        )

    def load(self, name):
        self.w.select_playlist(name)
        self.select([])
        self.w.play_playlist()


class Extension(Panel):
    """Generic Winamp frame for the LinxAmp media library and module shortcuts."""

    def foreground(self, role="text", background="card"):
        ui = self.desk.ui
        contrast = contrast_ink(ui[background])
        return contrast if contrast_ink(ui[role]) == contrast else ui[role]

    def draw(self):
        width = self.logical_width
        height = self.logical_height
        if not self.art:
            self.p.fillRect(0, 0, width, height, self.desk.colors["normalbg"])
        title = "MEDIA LIBRARY" if self.key == "library" else "THINGER"
        if self.art:
            if not self.shaded:
                self.art.box(
                    10, 18, width - 18, height - 29, self.desk.colors["normalbg"], "#888998"
                )
        elif "gen" in self.skin.sheets:
            self.frame(width, height, title)
        else:
            self.p.setPen(QColor(self.desk.ui["border"]))
            self.p.drawRect(0, 0, width - 1, height - 1)
            self.p.fillRect(1, 1, width - 2, 13, QColor(self.desk.ui["card"]))
            self.caption(width, title)
        self.title_buttons()
        if not self.art:
            self.frame_buttons()
        if self.shaded or self.key == "library":
            return
        self.shortcuts()

    def shortcuts(self):
        for i, (name, image, fn) in enumerate(
            (
                ("Add", "folder-plus", self.w.add_menu),
                ("Library", "library", partial(self.desk.toggle, "library")),
                ("Equalizer", "sliders-vertical", partial(self.desk.toggle, "eq")),
                ("Queue", "list-music", partial(self.desk.toggle, "playlist")),
                ("Video", "monitor", self.w.toggle_video),
                ("Settings", "settings", self.w.preferences),
                ("Skins", "panels-top-left", self.w.skins_menu),
            )
        ):
            x = 12 + i * 37
            pressed = self.control(name, x, 20, 31, 27, fn)
            size = round(24 * self.scale * self.devicePixelRatioF())
            visible = (
                self.w.video.isVisible()
                if name == "Video"
                else {"Library": "library", "Equalizer": "eq", "Queue": "playlist"}.get(name)
                in self.s["skin_panels"]
            )
            if pressed or visible:
                self.p.fillRect(x, 20, 31, 27, QColor(self.desk.ui["selected"]))
            color = self.foreground(
                "accent" if visible else "text", "selected" if pressed or visible else "bg"
            )
            if self.modern and self.hover == name and not pressed:
                fill, color = modern.hover_colors(self.p)
                modern.panel_box(self.p, QRect(x, 20, 31, 27), fill, None, 3)
            self.p.drawPixmap(
                QRect(x + 4, 21 + pressed, 24, 24),
                icon(image, color).pixmap(size, size),
            )

    def caption(self, width, title):
        area = QRectF(width / 2 - 49, 1, 98, 12)
        self.p.fillRect(area, QColor(self.desk.ui["card"]))
        render.label(self.p, area, title, 9, self.foreground())

    def frame_buttons(self):
        # GEN supplies the close button, but no shade/restore button.
        for name in ("Restore" if self.shaded else "Compact mode", "Hide"):
            rect = self.controls[name][0]
            if name == "Hide" and self.skin.gen_close:
                if self.down == name and self.skin.sheets["gen"].width() >= 157:
                    self.blit("gen", rect.left(), 3, 148, 42, 9, 9)
                continue
            x, y = rect.center().x(), rect.center().y()
            self.p.fillRect(x - 4, y - 4, 9, 9, QColor(self.desk.ui["card"]))
            self.p.setPen(QPen(QColor(self.foreground()), 1.3))
            if name == "Hide":
                self.p.drawLine(x - 2, y - 2, x + 2, y + 2)
                self.p.drawLine(x - 2, y + 2, x + 2, y - 2)
            else:
                self.p.drawLine(x - 2, y - 1, x + 2, y - 1)
                if self.shaded:
                    self.p.drawLine(x - 2, y + 2, x + 2, y + 2)

    def frame(self, width, height, title):
        for x in range(25, width - 25, 25):
            self.blit("gen", x, 0, 104, 0, min(25, width - 25 - x), 20)
        self.blit("gen", 0, 0, 0, 0, 25, 20)
        self.blit("gen", width - 25, 0, 130, 0, 25, 20)
        glyphs = [self.skin.letters.get(c, (0, 4)) for c in title]
        start = (width - sum(w for _, w in glyphs)) // 2
        if start >= 50 and all(c == " " or c in self.skin.letters for c in title):
            self.blit("gen", start - 25, 0, 26, 0, 25, 20)
            pos = start
            for x, w in glyphs:
                self.blit("gen", pos, 0, 52, 0, w, 20)
                if x:
                    self.blit("gen", pos, 3, x, 88, w, 8)
                pos += w
            self.blit("gen", pos, 0, 78, 0, 25, 20)
        else:
            self.caption(width, title)
        if self.shaded:
            return
        for y in range(20, height - 14, 29):
            tile = min(29, height - 14 - y)
            self.blit("gen", 0, y, 127, 42, 11, tile)
            self.blit("gen", width - 8, y, 139, 42, 8, tile)
        for x in range(125, width - 125, 25):
            self.blit("gen", x, height - 14, 127, 72, min(25, width - 125 - x), 14)
        self.blit("gen", 0, height - 14, 0, 42, 125, 14)
        self.blit("gen", width - 125, height - 14, 0, 57, 125, 14)
