"""Regression checks for Classic panel sizing, docking and title controls."""

import unittest
from copy import deepcopy
from unittest.mock import patch

from PyQt6.QtCore import QEvent, QPoint, QPointF, QRect, Qt
from PyQt6.QtGui import QMouseEvent
from PyQt6.QtTest import QTest

from panel_layout import extent, fit
from state import StateStore, defaults, validate
from test_linuxwinamp import WindowCase


class TestScreenFit(unittest.TestCase):
    def test_tall_playlist_trims_viewport_before_changing_zoom(self):
        screen = QRect(0, 0, 1920, 1040)
        s = defaults()
        s.update(skin_scale=175, skin_sizes={"playlist": [775, 1010]})
        expected = deepcopy(s)
        z, panels, _ = fit(s, screen)
        self.assertEqual(z, 1.75)
        self.assertEqual(panels["main"], QRect(0, 0, 481, 203))
        self.assertEqual(panels["eq"], QRect(0, 203, 481, 203))
        self.assertEqual(panels["playlist"], QRect(0, 406, 775, 626))
        self.assertEqual(s, expected)
        s["skin_floating"] = ["playlist"]
        z, group, sizes = fit(s, screen)
        self.assertEqual(z, 1.75)
        self.assertEqual(group["main"], panels["main"])
        self.assertEqual(sizes["playlist"], (775, 1010))

    def test_wide_editor_loses_columns_before_changing_zoom(self):
        s = defaults()
        s.update(skin_scale=150, skin_wide=True, skin_sizes={"playlist": [1100, 380]})
        for aligned in (False, True):
            with self.subTest(aligned=aligned):
                s["skin_aligned"] = aligned
                z, boxes, _ = fit(s, QRect(-1200, 0, 1200, 720))
                self.assertEqual(z, 1.5)
                main, editor = boxes["main"], boxes["playlist"]
                self.assertEqual(main.width(), round(275 * 1.5))
                self.assertEqual(main.right() + 1, editor.left())
                self.assertEqual(editor.right() + 1, 1200)
                self.assertEqual(s["skin_sizes"]["playlist"], [1100, 380])

    def test_floating_tools_do_not_shrink_with_a_crowded_stack(self):
        s = defaults()
        s.update(
            skin_scale=200,
            skin_panels=["eq", "playlist", "thinger", "library"],
            skin_floating=["eq", "playlist"],
        )
        z, boxes, sizes = fit(s, QRect(0, 0, 940, 490))
        self.assertLess(z, 2)
        self.assertEqual(sizes["eq"], (550, 232))
        self.assertEqual(sizes["playlist"], (550, 232))
        self.assertLessEqual(extent(boxes)[1], 482)
        z, boxes, sizes = fit(s, QRect(0, 0, 1920, 1080))
        self.assertEqual(z, 2)
        self.assertEqual(sizes["eq"], (550, 232))

    def test_rounding_keeps_a_shared_edge_on_a_small_display(self):
        s = defaults()
        s.update(
            skin_panels=["playlist"],
            skin_sizes={"main": [550, 232]},
            skin_scale=100,
            skin_layout="h-180 v v v main eq thinger library playlist",
        )
        for width in range(600, 825):
            _, group, _ = fit(s, QRect(0, 0, width, 640))
            main, editor = group["main"], group["playlist"]
            self.assertEqual(main.right() + 1, editor.left())
            self.assertLessEqual(main.top(), editor.bottom())
            self.assertEqual(editor.right() + 1, width)

    def test_panel_inside_recess_stays_attached(self):
        s = defaults()
        s.update(
            skin_panels=["thinger", "library"],
            skin_scale=125,
            skin_layout="v-351 thinger v v main playlist v library eq",
            skin_sizes={"main": [279, 118]},
        )
        _, group, _ = fit(s, QRect(0, 0, 1920, 1080))
        main, tool, library = group["main"], group["thinger"], group["library"]
        self.assertEqual(tool.bottom() + 1, library.top())
        self.assertEqual(main.bottom() + 1, library.top())
        self.assertFalse(main.intersects(tool))

    def test_free_sizes_accept_known_modules_and_valid_dimensions_only(self):
        s = validate(
            {
                "skin_free_sizes": {
                    "main": [550, 232],
                    "eq": [],
                    "thinger": [320, False],
                    "x": [660, 300],
                    "playlist": [777, 449],
                    "library": [0, 999999999],
                }
            }
        )
        self.assertEqual(s["skin_free_sizes"], {"eq": [], "playlist": [777, 449]})
        self.assertEqual(validate({"skin_scale": 150})["skin_free_sizes"], {})


class TestWindowScale(WindowCase):
    def test_wheel_and_double_size_use_the_chosen_value_during_temporary_fit(self):
        w = self.w
        w.s.update(skin_scale=275, skin_panels=["eq", "playlist", "library"])
        w.set_skin(self.classic_skin())
        d = w.desk
        with patch.object(w, "screen") as screen:
            screen.return_value.availableGeometry.return_value = QRect(0, 0, 640, 455)
            d.arrange()
            self.assertLess(d.scale, 2)
            d.zoom(-1)
            self.assertEqual(w.s["skin_scale"], 265)
            d.zoom(1)
            self.assertEqual(w.s["skin_scale"], 275)
            d.scale_toggle()
            self.assertEqual(w.s["skin_scale"], 100)
            d.scale_toggle()
            self.assertEqual(w.s["skin_scale"], 200)

    def test_matching_an_edge_preserves_the_original_free_size_and_zoom(self):
        w = self.w
        w.s.update(skin_scale=125, skin_sizes={"playlist": [429, 454]})
        w.set_skin(self.classic_skin())
        d = w.desk
        editor = d.panels["playlist"]
        for _ in range(3):
            d.detach("playlist")
            self.assertEqual(editor.size().width(), 429)
            self.assertEqual(editor.size().height(), 454)
            d.attach_at("playlist", "main", "right", 0, contacts=("main", "eq"))
            self.assertEqual(editor.height(), d.panels["main"].height() + d.panels["eq"].height())
            self.assertEqual(w.s["skin_scale"], 125)
            w.save()
            state = StateStore(w.config).load()
            self.assertEqual(validate(w.s)["skin_sizes"], state["skin_sizes"])
            self.assertEqual(
                fit({**state, "skin_floating": ["playlist"]}, QRect(0, 0, 1000, 750))[2][
                    "playlist"
                ],
                (429, 454),
            )
        d.detach("playlist")
        d.attach_at("playlist", "main", "right", 0, match=False)
        self.assertEqual(editor.height(), 454)


class TestPanelControls(WindowCase):
    def open(self, **settings):
        self.w.s.update(
            skin_panels=["eq", "playlist", "thinger", "library"],
            skin_floating=["eq", "playlist", "thinger", "library"],
            skin_scale=100,
        )
        self.w.s.update(settings)
        self.w.set_skin(self.classic_skin())
        QTest.qWait(20)
        return self.w.desk

    def test_control_centres_are_not_resize_handles(self):
        desk = self.open()
        for scale in (100, 110, 125, 150, 175, 200):
            desk.change("skin_scale", scale)
            for panel in desk.panels.values():
                panel.grab()
                for name, (rect, *_) in panel.controls.items():
                    with self.subTest(scale=scale, panel=panel.key, name=name):
                        cursor = QPointF(rect.center()) * panel.scale
                        ev = QMouseEvent(
                            QEvent.Type.MouseMove,
                            cursor,
                            cursor,
                            Qt.MouseButton.NoButton,
                            Qt.MouseButton.NoButton,
                            Qt.KeyboardModifier.NoModifier,
                        )
                        self.assertEqual(panel.hit(panel.local(ev)), name)
                        self.assertEqual(panel.resize_edges(ev), (False, False))

    def test_library_button_at_native_size_and_diagonal_grip(self):
        desk = self.open(skin_panels=[], skin_floating=[])
        main = desk.panels["main"]
        QTest.mouseClick(main, Qt.MouseButton.LeftButton, pos=QPoint(257, 98))
        self.assertIn("library", self.w.s["skin_panels"])
        corner = main.rect().bottomRight() - QPoint(9, 9)
        QTest.mousePress(main, Qt.MouseButton.LeftButton, pos=corner)
        self.assertEqual(main.down, "resize")
        QTest.mouseRelease(main, Qt.MouseButton.LeftButton, pos=corner)

    def test_visual_shortcut_remains_available_in_both_modes(self):
        desk = self.open()
        main = desk.panels["main"]
        for pos in (QPoint(14, 61), QPoint(14, 61), QPoint(50, 49), QPoint(50, 49)):
            before = self.w.s["waveform"]
            main.grab()
            QTest.mouseClick(main, Qt.MouseButton.LeftButton, pos=pos)
            self.assertEqual(self.w.s["waveform"], not before)

    def test_extension_title_controls_restore_from_windowshade(self):
        desk = self.open()
        for key in ("library", "thinger"):
            panel = desk.panels[key]
            for shaded in (True, False):
                panel.grab()
                pt = QPoint(panel.width() - 16, 6)
                self.assertEqual(panel.hit(pt), "Compact mode" if shaded else "Restore")
                QTest.mouseClick(panel, Qt.MouseButton.LeftButton, pos=pt)
                self.assertEqual(panel.shaded, shaded)
                self.assertEqual(panel.height() == 14, shaded)
                self.assertEqual(key in self.w.s["skin_panels"], True)

    def test_press_leave_return_and_shortcut_hints(self):
        desk = self.open()
        main = desk.panels["main"]
        pos = QPoint(187, 96)
        self.assertIn("Alt+L", main.describe_control("Library"))
        self.assertIn("100%", main.describe_control("Scale"))
        self.assertIn("Ctrl+P", main.describe_control("Settings"))
        self.assertEqual(main.describe_control("Play"), "Play   X")
        initial = self.w.s["shuffle"]

        def move(point):
            local = QPointF(point)
            event = QMouseEvent(
                QEvent.Type.MouseMove,
                local,
                local,
                Qt.MouseButton.NoButton,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
            )
            self.app.sendEvent(main, event)

        QTest.mousePress(main, Qt.MouseButton.LeftButton, pos=pos)
        self.assertEqual(main.down, "Shuffle")
        move(QPoint(2, 70))
        self.assertIsNone(main.down)
        move(pos)
        self.assertEqual(main.down, "Shuffle")
        QTest.mouseRelease(main, Qt.MouseButton.LeftButton, pos=QPoint(2, 70))
        self.assertEqual(self.w.s["shuffle"], initial)
        QTest.mouseClick(main, Qt.MouseButton.LeftButton, pos=pos)
        self.assertEqual(self.w.s["shuffle"], not initial)
