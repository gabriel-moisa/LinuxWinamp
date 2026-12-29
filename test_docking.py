"""A tall playlist must never become the scale of a fixed Classic panel."""

from unittest.mock import patch

from PyQt6.QtCore import QRect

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
        return w.desk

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
