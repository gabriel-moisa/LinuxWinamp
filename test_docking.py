"""Classic docking geometry, visibility and visual feedback."""

from unittest.mock import patch

from PyQt6.QtCore import QPoint, QRect
from PyQt6.QtGui import QRegion
from PyQt6.QtWidgets import QApplication

from state import valid_layout, validate
from test_linuxwinamp import WindowCase


class TestFixedPanels(WindowCase):
    def open(self, **settings):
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
        w.set_skin(self.classic_skin())
        self.app.processEvents()
        return w.desk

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
