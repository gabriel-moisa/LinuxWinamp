"""Classic docking geometry, visibility and visual feedback."""

from unittest.mock import patch

from PyQt6.QtCore import QMimeData, QPoint, QPointF, QRect, Qt
from PyQt6.QtGui import QDropEvent, QRegion
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from classic_panels import PANEL_TYPE
from panel_layout import centered_left, fit, seam, snap_target
from skin import MODERN
from state import valid_layout, validate
from test_linxamp import WindowCase


class TestFixedPanels(WindowCase):
    def open(self, *, skin=None, **settings):
        w = self.w
        layout = {
            "skin_scale": 125,
            "skin_panels": ["eq", "playlist"],
            "skin_layout": "v+0 h+0 v v main thinger library playlist eq",
            "skin_sizes": {"playlist": [455, 550]},
            **settings,
        }
        w.s.update(valid_layout(layout))
        screen = patch.object(w, "screen")
        self.addCleanup(screen.stop)
        screen.start().return_value.availableGeometry.return_value = QRect(0, 0, 1920, 1040)
        w.set_skin(skin or self.classic_skin())
        self.app.processEvents()
        return w.desk

    def test_horizontal_tolerance_uses_the_target_and_includes_exactly_ten_percent(self):
        for edge in ("top", "bottom"):
            for width in (320, 450, 600):
                middle = (450 - width) // 2
                for dx in (-46, -45, -1, 0, 1, 45, 46):
                    with self.subTest(edge=edge, width=width, dx=dx):
                        self.assertEqual(
                            centered_left(edge, middle + dx, width, 450),
                            middle if abs(dx) <= 45 else None,
                        )
            # Widths of different parity give half-pixel center distances.
            self.assertEqual(centered_left(edge, 56, 344, 455), 55)
            self.assertEqual(centered_left(edge, 101, 344, 455), 55)
            self.assertIsNone(centered_left(edge, 102, 344, 455))
        for edge in ("left", "right"):
            self.assertIsNone(centered_left(edge, 5, 450, 450))

    def test_top_alignment_corrects_before_contact_and_handles_short_targets(self):
        for height in (14, 25, 116, 200, 413):
            group = {"main": QRect(-500, -210, 300, height)}
            for side, x in (("left", -810), ("right", -190)):
                limit = height // 10
                for dy in (-limit - 1, -limit, limit, limit + 1):
                    moving = QRect(x, -210 + dy, 300, height)
                    with self.subTest(side=side, height=height, dy=dy):
                        expected = 0 if abs(dy) <= limit else dy
                        if not expected:
                            self.assertEqual(
                                snap_target(moving, moving.center(), group), ("main", side)
                            )
                        for match in (True, False):
                            self.assertEqual(
                                seam(moving, side, "main", group, match=match),
                                (
                                    expected,
                                    {"main": (max(0, expected), min(height, height + expected))},
                                ),
                            )
                        self.assertEqual(
                            seam(moving, side, "main", group, match=False, center=False)[0], dy
                        )
                        self.assertEqual(seam(moving, side, "main", group, margin=9), (None, {}))
        # A small overhang into the next panel must not grow the playlist.
        column = {"main": QRect(0, 0, 350, 300), "eq": QRect(0, 300, 350, 116)}
        self.assertEqual(
            seam(QRect(351, 30, 400, 300), "right", "main", column),
            (0, {"main": (0, 300)}),
        )

    def test_side_drag_matches_top_in_preview_on_release_and_after_restore(self):
        desk = self.open(
            skin=MODERN,
            skin_keep_size=True,
            skin_panels=["playlist"],
            skin_module_scales={"playlist": 110},
            skin_floating=["playlist"],
        )
        pl, main = desk.panels["playlist"], desk.panels["main"]
        original = pl.size()
        grip = QPoint(95, 10)
        button = Qt.MouseButton.LeftButton
        ctrl = Qt.KeyboardModifier.ControlModifier
        plain = Qt.KeyboardModifier.NoModifier
        limit = main.height() // 10
        with patch.object(QApplication, "platformName", return_value="xcb"):
            for side in ("left", "right"):
                for dy, mod in (
                    (-limit, plain),
                    (limit, plain),
                    (limit + 1, plain),
                    (-limit - 1, plain),
                    (5, ctrl),
                ):
                    with self.subTest(side=side, dy=dy, modifier=mod):
                        desk.detach("playlist")
                        origin = main.mapToGlobal(QPoint())
                        pl.move(origin + QPoint(40, 35))
                        self.app.processEvents()
                        x = main.width() if side == "right" else -pl.width()
                        dest = origin + QPoint(x + (5 if x > 0 else -5), dy) + grip
                        QTest.mousePress(pl, button, mod, grip)
                        QTest.mouseMove(pl, pl.mapFromGlobal(dest))
                        expected = dy if mod == ctrl or abs(dy) > limit else 0
                        if mod == plain:
                            self.assertEqual(pl.mapToGlobal(QPoint()).y() - origin.y(), expected)
                            self.assertEqual(main.contact, (max(0, expected), main.height()))
                        QTest.mouseRelease(pl, button, mod, pl.mapFromGlobal(dest))
                        self.assertFalse(pl.isWindow())
                        self.assertEqual(pl.pos() - main.pos(), QPoint(x, expected))
                        self.assertEqual(pl.size(), original)
                        self.assertEqual(fit(validate(self.w.s))[1]["playlist"], pl.geometry())

    def test_native_side_drop_uses_title_grip_and_keeps_target_row(self):
        desk = self.open(
            skin_floating=["playlist"], skin_keep_size=True, skin_sizes={"playlist": [455, 300]}
        )
        pl, eq = desk.panels["playlist"], desk.panels["eq"]
        mime = QMimeData()
        mime.setData(PANEL_TYPE, b"playlist")
        pl.grip = QPoint(123, 10)
        for side in ("left", "right"):
            for dy, manual in ((14, False), (15, False), (-5, True)):
                with self.subTest(side=side, dy=dy, manual=manual):
                    desk.detach("playlist")
                    event = QDropEvent(
                        QPointF(25 if side == "left" else eq.width() - 25, dy + pl.grip.y()),
                        Qt.DropAction.MoveAction,
                        mime,
                        Qt.MouseButton.LeftButton,
                        Qt.KeyboardModifier.ControlModifier
                        if manual
                        else Qt.KeyboardModifier.NoModifier,
                    )
                    with patch.object(desk, "drag_source", pl):
                        eq.dropEvent(event)
                    self.assertTrue(event.isAccepted())
                    self.assertEqual(pl.y() - eq.y(), 0 if dy == 14 else dy)
                    self.assertEqual(pl.x() - eq.x(), -pl.width() if side == "left" else eq.width())

    def test_centering_precedes_corner_alignment_and_respects_the_snap_distance(self):
        group = {"main": QRect(-510, 100, 500, 140)}
        moving = QRect(-456, 258, 492, 120)
        # A centered 492px EQ has 4px at each end. The existing 6px corner
        # tolerance must not pull it away from center.
        self.assertEqual(
            seam(moving, "bottom", "main", group, match=False), (4, {"main": (4, 496)})
        )
        self.assertEqual(
            seam(moving, "bottom", "main", group, match=False, center=False),
            (54, {"main": (54, 500)}),
        )
        moving.translate(0, 1)
        self.assertEqual(seam(moving, "bottom", "main", group, match=False), (None, {}))

    def test_preview_release_and_manual_placement_on_both_sides_of_the_limit(self):
        desk = self.open(skin_scale=200, skin_panels=["eq"], skin_sizes={})
        eq, main = desk.panels["eq"], desk.panels["main"]
        self.assertEqual(main.width(), 550)
        grip = QPoint(95, 10)
        button = Qt.MouseButton.LeftButton
        ctrl = Qt.KeyboardModifier.ControlModifier
        plain = Qt.KeyboardModifier.NoModifier
        with patch.object(QApplication, "platformName", return_value="xcb"):
            for dx, modifier in ((-56, plain), (-55, plain), (55, plain), (56, plain), (42, ctrl)):
                with self.subTest(dx=dx, modifier=modifier):
                    desk.detach("eq")
                    origin = main.mapToGlobal(QPoint())
                    # Start each drag far enough from the previous release
                    # to cross Qt's drag threshold even for a 1px test step.
                    eq.move(origin + QPoint(100, 25))
                    self.app.processEvents()
                    dest = origin + QPoint(dx, main.height() + 6) + grip
                    QTest.mousePress(eq, button, modifier, grip)
                    QTest.mouseMove(eq, eq.mapFromGlobal(dest))
                    expected = dx if modifier == ctrl or abs(dx) > 55 else 0
                    if modifier == plain:
                        self.assertEqual(eq.mapToGlobal(QPoint()).x() - origin.x(), expected)
                        self.assertEqual(main.contact, (max(0, expected), min(550, 550 + expected)))
                    QTest.mouseRelease(eq, button, modifier, eq.mapFromGlobal(dest))
                    self.assertFalse(eq.isWindow())
                    self.assertIsNone(main.drop_target)
                    self.assertEqual(eq.x() - main.x(), expected)
                    self.assertEqual(eq.y(), main.y() + main.height())

    def test_little_overhang_does_not_stretch_the_playlist_across_two_panels(self):
        desk = self.open(
            skin_scale=200,
            skin_sizes={},
            skin_layout="v h main eq v v playlist library thinger",
            skin_floating=["playlist"],
        )
        main, eq, pl = (desk.panels[name] for name in ("main", "eq", "playlist"))
        self.assertEqual(eq.x(), main.x() + main.width())
        grip = QPoint(120, 10)
        dest = main.mapToGlobal(QPoint(55, main.height() + 4) + grip)
        with patch.object(QApplication, "platformName", return_value="xcb"):
            QTest.mousePress(pl, Qt.MouseButton.LeftButton, pos=grip)
            QTest.mouseMove(pl, pl.mapFromGlobal(dest))
            self.assertEqual(main.contact, (0, main.width()))
            self.assertIsNone(eq.drop_target)
            QTest.mouseRelease(pl, Qt.MouseButton.LeftButton, pos=pl.mapFromGlobal(dest))
        self.assertEqual(pl.width(), main.width())
        self.assertEqual(pl.x(), main.x())

    def test_center_retains_module_scale_and_survives_layout_restore(self):
        desk = self.open(
            skin_panels=["eq", "playlist"],
            skin_module_scales={"eq": 125},
            skin_floating=["eq"],
            skin_sizes={"playlist": [454, 224]},
            skin_layout="h main v eq v playlist v library thinger",
        )
        eq, pl = desk.panels["eq"], desk.panels["playlist"]
        self.assertEqual((eq.width(), pl.width()), (344, 454))
        self.assertGreater(pl.x(), 0)
        grip = QPoint(115, 10)
        dest = pl.mapToGlobal(QPoint(10, -eq.height() - 3) + grip)
        with patch.object(QApplication, "platformName", return_value="xcb"):
            QTest.mousePress(eq, Qt.MouseButton.LeftButton, pos=grip)
            QTest.mouseMove(eq, eq.mapFromGlobal(dest))
            self.assertEqual(pl.contact, (55, 399))
            QTest.mouseRelease(eq, Qt.MouseButton.LeftButton, pos=eq.mapFromGlobal(dest))
        self.assertEqual(eq.x(), pl.x() + 55)
        self.assertEqual(eq.y() + eq.height(), pl.y())
        self.assertEqual(self.w.s["skin_module_scales"], {"eq": 125})
        restored = fit(validate(self.w.s))[1]
        self.assertEqual(restored["eq"], eq.geometry())
        self.assertEqual(restored["playlist"], pl.geometry())

    def test_dragging_a_wider_attached_panel_does_not_count_its_old_offset_twice(self):
        desk = self.open(
            skin_scale=100,
            skin_panels=["eq"],
            skin_module_scales={"eq": 140},
            skin_layout="v-55 main v eq v playlist v library thinger",
            skin_sizes={},
        )
        main, eq = desk.panels["main"], desk.panels["eq"]
        self.assertEqual((main.x(), eq.x()), (55, 0))
        grip = QPoint(95, 10)
        with patch.object(QApplication, "platformName", return_value="xcb"):
            QTest.mousePress(eq, Qt.MouseButton.LeftButton, pos=grip)
            # Detaching removes the old overhang. The window manager may
            # reposition the remaining group when it becomes narrower.
            QTest.mouseMove(eq, grip + QPoint(40, 0))
            self.app.processEvents()
            dest = main.mapToGlobal(QPoint(-35, -eq.height() - 3) + grip)
            QTest.mouseMove(eq, eq.mapFromGlobal(dest))
            self.assertEqual(main.contact, (0, main.width()))
            QTest.mouseRelease(eq, Qt.MouseButton.LeftButton, pos=eq.mapFromGlobal(dest))
        self.assertFalse(eq.isWindow())
        self.assertEqual(eq.y() + eq.height(), main.y())
        self.assertEqual((main.x(), eq.x()), (55, 0))

    def test_native_drop_uses_the_title_grip_and_keeps_the_target_in_its_column(self):
        desk = self.open(
            skin=MODERN,
            skin_scale=100,
            modern_width=500,
            skin_panels=["eq", "playlist"],
            skin_floating=["eq"],
            skin_module_scales={"eq": 100},
            skin_sizes={},
            skin_layout="h v main eq v playlist v library thinger",
        )
        eq, main, pl = (desk.panels[name] for name in ("eq", "main", "playlist"))
        self.assertEqual((eq.width(), main.width()), (354, 500))
        mime = QMimeData()
        mime.setData(PANEL_TYPE, b"eq")
        for y, dx, expected in ((20, -50, 73), (100, 50, 73), (100, 51, 0)):
            with self.subTest(y=y, dx=dx):
                desk.detach("eq")
                eq.grip = QPoint(115, 9)
                event = QDropEvent(
                    QPointF(73 + dx + eq.grip.x(), y),
                    Qt.DropAction.MoveAction,
                    mime,
                    Qt.MouseButton.LeftButton,
                    Qt.KeyboardModifier.NoModifier,
                )
                with patch.object(desk, "drag_source", eq):
                    main.dropEvent(event)
                self.assertTrue(event.isAccepted())
                self.assertEqual(eq.x() - main.x(), expected)
                self.assertEqual(eq.width(), 354)
                self.assertEqual(pl.x(), main.x() + main.width())
                self.assertEqual(pl.y(), 0)
                self.assertEqual(eq.y() < main.y(), y == 20)

    def test_returning_eq_fills_the_cutout_without_a_resize_on_xwayland(self):
        desk = self.open(skin_sizes={"playlist": [455, 290]})
        w = self.w
        eq = desk.panels["eq"]
        outer, slot = w.rect(), eq.geometry()
        with patch.object(QApplication, "platformName", return_value="xcb"):
            for action in ("toggle", "drag", "cancel", "dock"):
                with self.subTest(action=action):
                    if action == "toggle":
                        desk.toggle("eq")
                    elif action == "cancel":
                        desk.begin_move(eq)
                    else:
                        desk.detach("eq")
                    self.assertEqual(w.rect(), outer)
                    self.assertFalse(w.mask().intersects(slot))
                    self.assertTrue(w.mask().contains(desk.panels["main"].geometry().center()))
                    if action == "toggle":
                        desk.toggle("eq")
                    elif action == "cancel":
                        desk.finish_move(cancel=True)
                    elif action == "drag":
                        desk.attach_at("eq", "main", "bottom", 0)
                    else:
                        desk.dock("eq")
                    self.assertTrue(eq.isVisible())
                    self.assertFalse(eq.isWindow())
                    self.assertEqual(eq.geometry(), slot)
                    self.assertEqual(w.rect(), outer)
                    # The fixture excludes one column at the left of the
                    # main player. Docking must restore the whole EQ slot
                    # without making that transparent column intercept clicks.
                    strip = QRect(0, 0, 1, desk.panels["main"].height())
                    self.assertEqual(w.mask(), QRegion(outer) - QRegion(strip))

    def test_reopening_a_covered_floating_eq_places_it_in_free_space(self):
        desk = self.open(skin_sizes={"playlist": [455, 290]})
        eq, pl = desk.panels["eq"], desk.panels["playlist"]
        with patch.object(QApplication, "platformName", return_value="xcb"):
            self.w.move(0, 0)
            desk.detach("eq")
            eq.move(pl.mapToGlobal(QPoint()))
            desk.toggle("eq")
            self.assertFalse(eq.isVisible())
            with patch.object(eq, "raise_", wraps=eq.raise_) as raised:
                desk.toggle("eq")
                raised.assert_called()
            self.assertTrue(eq.isWindow() and eq.isVisible())
            self.assertFalse(any(eq.geometry().intersects(rect) for rect in desk.occupied(eq)))
            self.assertEqual(eq.size(), desk.panels["main"].size())

    def test_docking_hint_is_local_colored_and_clears_on_every_edge(self):
        desk = self.open()
        panel = desk.panels["eq"]
        desk.ui["accent"] = "#ffffff"
        plain = panel.grab().toImage()
        for edge in ("top", "bottom", "left", "right"):
            vertical = edge in ("left", "right")
            with self.subTest(edge=edge):
                panel.contact = (13, 133)
                panel.drop_target = edge
                hint = panel.grab().toImage()
                changed = []
                for y in range(hint.height()):
                    for x in range(hint.width()):
                        if plain.pixel(x, y) != hint.pixel(x, y):
                            changed.append((x, y))
                            self.assertLessEqual(abs((y if vertical else x) - 73), 46)
                            self.assertNotEqual(hint.pixelColor(x, y).name(), "#ffffff")
                self.assertGreater(len(changed), 50)
                self.assertLess(len(changed), 950)
                panel.dragLeaveEvent(None)
                self.assertIsNone(panel.contact)
                self.assertEqual(panel.grab().toImage(), plain)

    def test_equalizer_does_not_inherit_playlist_height(self):
        desk = self.open()
        eq = desk.panels["eq"]
        main = desk.panels["main"]
        playlist = desk.panels["playlist"]
        for target in ("main", "playlist"):
            for edge in ("left", "right", "top", "bottom"):
                with self.subTest(target=target, edge=edge):
                    desk.detach("eq")
                    desk.attach_at(
                        "eq", target, edge, 0, contacts={"main": (0, 145), "playlist": (0, 550)}
                    )
                    self.assertEqual((eq.width(), eq.height()), (344, 145))
                    self.assertEqual(eq.size(), main.size())
                    self.assertEqual((playlist.width(), playlist.height()), (455, 550))
                    self.assertEqual(self.w.s["skin_scale"], 125)
                    self.assertNotIn("eq", self.w.s["skin_sizes"])
                    desk.detach("eq")
                    self.assertEqual((eq.width(), eq.height()), (344, 145))
                    desk.attach_at("eq", target, edge)
                    self.assertEqual((eq.width(), eq.height()), (344, 145))
        self.assertEqual(self.w.s["skin_sizes"], {"playlist": [455, 550]})

    def test_legacy_matching_geometry_recovers_once_in_profile_and_saved_layouts(self):
        for floating in ([], ["eq"]):
            old = {
                "skin_layout": "h+0 eq h+0 v v main thinger library playlist",
                "skin_scale": 125,
                "skin_floating": floating,
                "skin_panels": ["eq", "playlist"],
                "skin_sizes": {"eq": [1304, 550], "playlist": [455, 550]},
            }
            migrated = validate({**old, "layouts": {"Tall list": old}})
            for state in (migrated, migrated["layouts"]["Tall list"]):
                self.assertEqual(state["skin_sizes"], {"playlist": [455, 550]})
                self.assertEqual(state["skin_scale"], 125)
                self.assertEqual(state["skin_floating"], floating)
                self.assertEqual(state["skin_layout"], old["skin_layout"])
            self.assertEqual(old["skin_sizes"]["eq"], [1304, 550])
            migrated["skin_sizes"]["eq"] = [1304, 550]
            self.assertEqual(validate(migrated)["skin_sizes"]["eq"], [1304, 550])

    def test_keep_manual_fixed_sizes_and_normal_legacy_layouts(self):
        desk = self.open(skin_panels=["eq", "playlist", "thinger"])
        for key, width, height in (("eq", 402, 170), ("thinger", 385, 84)):
            desk.detach(key)
            desk.resize_panel(key, width, height)
            expected = desk.panels[key].size()
            for target in ("playlist", "main"):
                desk.attach_at(key, target, "left")
                self.assertEqual(desk.panels[key].size(), expected)
                desk.detach(key)
                self.assertEqual(desk.panels[key].size(), expected)
        for size in ([344, 145], [459, 194], [1100, 464], [1250, 527]):
            sizes = {"eq": size, "playlist": [455, 550]}
            self.assertEqual(valid_layout({"skin_sizes": sizes})["skin_sizes"], sizes)
