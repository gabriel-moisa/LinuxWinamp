"""Regression checks for Classic panel sizing, docking and title controls."""

import unittest
from copy import deepcopy
from unittest.mock import patch

from PyQt6.QtCore import QEvent, QPoint, QPointF, QRect, Qt
from PyQt6.QtGui import QColor, QMouseEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMenu

from panel_layout import extent, fit, seam, snap_target
from skin_render import SILVER
from state import StateStore, layout_defaults, validate
from test_linxamp import WindowCase, wait_for


class TestScreenFit(unittest.TestCase):
    def test_tall_playlist_trims_viewport_before_changing_zoom(self):
        screen = QRect(0, 0, 1920, 1040)
        s = layout_defaults()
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
        s = layout_defaults()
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
        s = layout_defaults()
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

    def test_detached_windows_fit_their_own_screen(self):
        s = layout_defaults()
        s.update(
            skin_scale=200,
            skin_panels=["eq", "playlist"],
            skin_floating=["eq", "playlist"],
            skin_sizes={"playlist": [1130, 850]},
            skin_module_scales={"eq": 250},
        )
        original = deepcopy(s)
        compact = QRect(0, 0, 500, 402)
        large = QRect(-1920, 0, 1920, 1050)
        z, group, sizes = fit(s, compact, tool_screens={"playlist": large, "eq": large})
        self.assertLess(z, 2)
        self.assertEqual(sizes["eq"], (688, 290))
        self.assertEqual(sizes["playlist"], (1130, 850))
        self.assertLessEqual(group["main"].width(), 500)
        z, group, sizes = fit(s, large, tool_screens={"playlist": compact, "eq": compact})
        self.assertEqual(z, 2)
        self.assertEqual(sizes["eq"], (500, 211))
        self.assertEqual(sizes["playlist"], (500, 394))
        self.assertEqual(group["main"].width(), 550)
        self.assertEqual(fit(s)[2]["playlist"], (1130, 850))
        self.assertEqual(s, original)

    def test_rounding_keeps_a_shared_edge_on_a_small_display(self):
        s = layout_defaults()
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
        s = layout_defaults()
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

    def test_selected_rows_remain_visible_with_conflicting_skin_colors(self):
        desk = self.open()
        editor = desk.panels["playlist"]
        self.w.set_transparency(0)
        self.w.queue[:] = ["one", "two", "three"]
        editor.select([1])
        for bg, selection, text, current, expected in (
            ("#081008", "#081008", "#20fff4", "#ffeeff", "#0f534a"),
            ("#ffffff", "#7f0000", "#7f4f4f", "#000000", "#e3c7c7"),
            ("#000000", "#0000c6", "#00ff00", "#ffffff", "#0000c6"),
        ):
            with self.subTest(selection=selection):
                desk.skin.colors.update(
                    normalbg=QColor(bg),
                    selectedbg=QColor(selection),
                    normal=QColor(text),
                    current=QColor(current),
                )
                desk.update_colors()
                image = editor.grab().toImage()
                scale = editor.scale * image.devicePixelRatio()
                self.assertEqual(image.pixelColor(round(190 * scale), round(27 * scale)).name(), bg)
                self.assertEqual(
                    image.pixelColor(round(190 * scale), round(41 * scale)).name(), expected
                )
                self.assertEqual(desk.skin.colors["selectedbg"].name(), selection)

    def test_dark_on_black_playlist_keeps_its_blue_tint_and_readable_selection(self):
        desk = self.open()
        desk.skin.colors.update(
            normalbg=QColor("#000000"),
            selectedbg=QColor("#000000"),
            normal=QColor("#003060"),
            current=QColor("#729df0"),
        )
        desk.update_colors()
        palette = desk.playlist_colors
        text, fill = palette["normal"], palette["selectedbg"]
        self.assertGreater(text.blue(), text.red())
        self.assertGreater(fill.lightness(), 50)
        for key in ("normal", "current"):
            self.assertGreater(palette[key].lightness() - fill.lightness(), 95)
        self.assertEqual(desk.skin.colors["normal"].name(), "#003060")
        self.assertEqual(desk.colors["selectedbg"].name(), "#000000")
        self.w.set_colors("Forest")
        self.assertEqual(desk.playlist_colors, desk.colors)

    def test_silver_title_buttons_stay_inside_tinted_round_corners(self):
        desk = self.open(skin_smooth=True, skin_dim_titles=True)
        desk.skin.artwork = SILVER
        self.w.set_colors("Forest")
        for scale in (75, 100, 125, 200, 250):
            desk.change("skin_scale", scale)
            for key, panel in desk.panels.items():
                with self.subTest(scale=scale, panel=key):
                    panel.hover = "Hide"
                    image = panel.grab().toImage()
                    for x in (0, image.width() - 1):
                        for y in (0, image.height() - 1):
                            self.assertEqual(image.pixelColor(x, y).alpha(), 0)
                    self.assertGreater(image.pixelColor(image.width() // 2, 5).alpha(), 0)
                    close = panel.controls["Hide"][0]
                    self.assertEqual(panel.logical_width - close.right() - 1, 5)
                    self.assertIsNone(panel.hit(QPoint(panel.logical_width - 2, 7)))
                    left = "Menu" if key == "main" else "Dock"
                    self.assertEqual(panel.controls[left][0].left(), 5)
                    names = [left, "Compact mode", "Hide"]
                    if key == "main":
                        names.append("Minimize")
                    for name in names:
                        self.assertEqual(panel.hit(panel.controls[name][0].center()), name)
                    panel.hover = None

    def test_silver_eq_title_actions_and_original_bitmap_targets(self):
        desk = self.open(skin_scale=125, skin_smooth=True)
        desk.skin.artwork = SILVER
        eq = desk.panels["eq"]
        for name in ("Compact mode", "Restore", "Hide"):
            eq.grab()
            pos = eq.controls[name][0].center() * eq.scale
            QTest.mouseClick(eq, Qt.MouseButton.LeftButton, pos=pos)
            self.assertEqual(eq.shaded, name == "Compact mode")
        self.assertNotIn("eq", self.w.s["skin_panels"])
        desk.toggle("eq")
        desk.change("skin_smooth", False)
        eq.grab()
        self.assertTrue(eq.isVisible())
        self.assertEqual(eq.hit(QPoint(eq.logical_width - 2, 7)), "Hide")
        self.assertEqual(eq.controls["Dock"][0], QRect(1, 0, 20, 14))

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

    def test_native_double_click_restores_the_panel_on_second_release(self):
        desk = self.open()
        panel = desk.panels["library"]
        pos = QPoint(panel.width() - 16, 6)
        QTest.mouseClick(panel, Qt.MouseButton.LeftButton, pos=pos)
        self.assertTrue(panel.shaded)
        panel.grab()
        QTest.mouseDClick(panel, Qt.MouseButton.LeftButton, pos=pos)
        QTest.mouseRelease(panel, Qt.MouseButton.LeftButton, pos=pos)
        self.assertFalse(panel.shaded)
        self.assertIsNone(panel.down)

    def test_press_leave_return_and_shortcut_hints(self):
        desk = self.open()
        main = desk.panels["main"]
        pos = QPoint(187, 96)
        # Hit regions are registered by the first paint. On a busy X server
        # the five top-level surfaces may need more than one frame to map.
        wait_for(lambda: main.hit(pos) == "Shuffle")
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


class TestModulePreferences(WindowCase):
    def open(self):
        self.w.s.update(skin_scale=125)
        self.w.set_skin(self.classic_skin())
        return self.w.desk

    def test_independent_eq_survives_align_dock_zoom_and_reopen(self):
        d = self.open()
        d.set_scale("eq", 167)
        main, eq = d.panels["main"], d.panels["eq"]
        width = round(275 * 1.67)
        for enabled in (False, True):
            d.change("skin_aligned", enabled)
            self.assertEqual(eq.width(), width)
            d.detach("eq")
            self.assertEqual(eq.width(), width)
            d.dock("eq")
            self.assertEqual(eq.width(), width)
            d.attach_at("eq", "main", "bottom")
            self.assertEqual(eq.width(), width)
        d.set_scale("main", 175)
        self.assertEqual(eq.width(), width)
        self.assertEqual(main.width(), round(275 * 1.75))
        d.zoom(1, "eq")
        self.assertEqual(self.w.s["skin_module_scales"], {"eq": 177})
        self.assertEqual(self.w.s["skin_scale"], 175)
        d.zoom(-1, "eq")
        d.detach("eq")
        self.w.save()
        w = self.reopen()
        d = w.desk
        self.assertEqual(w.s["skin_module_scales"], {"eq": 167})
        self.assertTrue(d.panels["eq"].isWindow())
        self.assertEqual(d.panels["eq"].width(), width)
        d.dock()
        d.set_scale("eq", 0)
        self.assertEqual(d.panels["eq"].width(), d.panels["main"].width())
        self.assertEqual(w.s["skin_module_scales"], {})

    def test_panel_scale_menu_and_custom_percent(self):
        d = self.open()

        def find(menu, title):
            self.assertIn(title, [a.text() for a in menu.actions()])
            return next(a for a in menu.actions() if a.text() == title)

        menu = QMenu(self.w)
        d.scale_menu(menu)
        self.assertTrue(find(menu, "125%").isChecked())
        eq = find(find(menu, "Module scale").menu(), "Equalizer").menu()
        self.assertTrue(find(eq, "Follow player scale").isChecked())
        with patch("classic.QInputDialog.getInt", return_value=(167, True)):
            find(eq, "Custom…").trigger()
        self.assertEqual(self.w.s["skin_module_scales"], {"eq": 167})
        menu2 = QMenu(self.w)
        d.scale_menu(menu2)
        eq = find(find(menu2, "Module scale").menu(), "Equalizer · 167%").menu()
        self.assertTrue(find(eq, "167%").isChecked())
        self.assertFalse(find(eq, "On screen · 167%").isEnabled())
        with patch("classic.QInputDialog.getInt", return_value=(200, False)):
            find(eq, "Custom…").trigger()
        self.assertEqual(self.w.s["skin_module_scales"]["eq"], 167)
        find(eq, "Follow player scale").trigger()
        self.assertEqual(self.w.s["skin_module_scales"], {})

    def test_custom_values_restore_with_a_named_layout(self):
        d = self.open()
        d.change("skin_panels", ["eq", "playlist", "thinger", "library"])
        d.change("skin_floating", ["eq", "playlist", "thinger", "library"])
        sizes = {"eq": 115, "playlist": 167, "thinger": 143, "library": 131}
        for key, value in sizes.items():
            d.set_scale(key, value)
        d.change("skin_snap_distance", 32)
        d.change("skin_keep_size", True)
        d.resize_panel("playlist", 535, 392)
        d.set_scale("main", 200)
        for key, value in sizes.items():
            self.assertEqual(round(d.panels[key].scale * 100), value)
        d.attach_at("playlist", "main", "bottom")
        self.assertEqual(d.panels["playlist"].width(), 535)
        self.assertEqual(d.panels["playlist"].height(), 392)
        with patch("classic.QInputDialog.getText", return_value=("Studio", True)):
            d.save_layout()
        d.reset()
        self.assertEqual(self.w.s["skin_module_scales"], {})
        d.load_layout("Studio")
        self.assertEqual(self.w.s["skin_module_scales"], sizes)
        self.assertEqual(self.w.s["skin_snap_distance"], 32)
        self.assertTrue(self.w.s["skin_keep_size"])
        self.assertEqual(self.w.s["skin_sizes"]["playlist"], [535, 392])
        d.set_scale("playlist", 133)
        self.assertEqual(self.w.s["layouts"]["Studio"]["skin_module_scales"], sizes)
        self.w.save()
        self.assertEqual(
            StateStore(self.w.config).load()["layouts"]["Studio"]["skin_module_scales"], sizes
        )

    def test_distance_menu_direct_drop_and_keep_size(self):
        d = self.open()
        menu = QMenu(self.w)
        with patch.object(QApplication, "platformName", return_value="xcb"):
            d.layout_menu(menu)
        distances = next(a.menu() for a in menu.actions() if a.text() == "Snap distance")
        self.assertEqual([a.text() for a in distances.actions() if a.isChecked()], ["18 px"])
        next(a for a in distances.actions() if a.text() == "32 px").trigger()
        self.assertEqual(self.w.s["skin_snap_distance"], 32)
        next(a for a in menu.actions() if a.text() == "Keep size when docking").trigger()
        d.detach("playlist")
        d.resize_panel("playlist", 380, 356)
        d.attach_at("playlist", "main", "bottom")
        self.assertEqual(d.panels["playlist"].width(), 380)
        stack = {"main": QRect(0, 0, 320, 150)}
        moving = QRect(344, 4, 320, 300)
        self.assertEqual(snap_target(moving, moving.center(), stack), (None, None))
        self.assertEqual(snap_target(moving, moving.center(), stack, 32), ("main", "right"))
        self.assertEqual(seam(moving, "right", "main", stack, margin=32)[0], 0)
        self.assertEqual(seam(moving, "right", "main", stack, margin=18), (None, {}))
        moving.moveLeft(320)
        self.assertEqual(snap_target(moving, moving.center(), stack, 0), (None, None))
        self.assertEqual(snap_target(moving, QPoint(35, 65), stack, 0), ("main", "left"))

    def test_bad_scale_or_distance_does_not_enter_settings(self):
        got = validate(
            {
                "skin_keep_size": 1,
                "skin_snap_distance": -4,
                "skin_module_scales": {
                    "main": 125,
                    "eq": True,
                    "test": 150,
                    "playlist": 401,
                    "thinger": 99,
                    "library": 175,
                },
            }
        )
        self.assertFalse(got["skin_keep_size"])
        self.assertEqual(got["skin_module_scales"], {"library": 175})
        self.assertEqual(got["skin_snap_distance"], 18)

    def test_alt_space_targets_the_active_floating_tool(self):
        d = self.open()
        d.detach("eq")
        with (
            patch.object(QApplication, "activeWindow", return_value=d.panels["eq"]),
            patch.object(d, "menu") as show,
        ):
            self.w.run_key("Alt+Space")
        show.assert_called_once_with("eq", keyboard=True)


class TestWindowMenus(WindowCase):
    def actions(self, show):
        with patch.object(self.w, "exec_menu") as execute:
            show()
        return {action.text(): action for action in execute.call_args.args[0].actions()}

    def test_playback_checks_match_in_both_main_menus(self):
        w = self.w
        for skin in ("", self.classic_skin()):
            with self.subTest(skin=skin):
                if skin:
                    w.set_skin(skin)
                for state in (True, False):
                    w.engine.stop_after = state
                    w.s["remaining_time"] = state
                    actions = self.actions(w.main_menu)
                    for text in ("Remaining time\tCtrl+T", "Stop after current\tCtrl+V"):
                        self.assertTrue(actions[text].isCheckable())
                        self.assertEqual(actions[text].isChecked(), state)
                    self.assertIn("Jump to time\tCtrl+J", actions)
                    self.assertIn("Fade out and stop\tShift+V", actions)
                    actions["Remaining time\tCtrl+T"].trigger()
                    self.assertEqual(w.s["remaining_time"], not state)
        w.engine.stop_after = False

    def test_on_top_menu_retains_the_request_when_switching_desktops(self):
        w = self.w
        with patch.object(QApplication, "platformName", return_value="xcb"):
            self.assertFalse(self.actions(w.window_menu)["Always on top"].isChecked())
            self.actions(w.main_menu)["Always on top"].trigger()
            self.assertTrue(w.s["always_on_top"])
            self.assertTrue(self.actions(w.window_menu)["Always on top"].isChecked())
            w.set_skin(self.classic_skin())
            self.assertTrue(self.actions(w.main_menu)["Always on top"].isChecked())
        with patch.object(QApplication, "platformName", return_value="wayland"):
            item = self.actions(w.main_menu)["Always on top (X11)"]
            self.assertFalse(item.isEnabled())
            self.assertFalse(item.isChecked())
            w.toggle_on_top()
            self.assertTrue(w.s["always_on_top"])
        self.assertTrue(validate(w.s)["always_on_top"])
        self.assertFalse(validate({"always_on_top": "yes"})["always_on_top"])


class TestWindowPlacement(WindowCase):
    def open(self):
        self.w.s.update(skin_scale=125, skin_wide=True, skin_sizes={"playlist": [374, 310]})
        self.w.set_skin(self.classic_skin())
        return self.w.desk

    def test_drag_preview_never_becomes_a_saved_floating_window(self):
        d = self.open()
        editor = d.panels["playlist"]
        group = {key: p.geometry() for key, p in d.panels.items() if p.isVisible()}
        d.begin_move(editor)
        self.assertTrue(editor.isWindow())
        self.assertNotIn("playlist", d.s["skin_floating"])
        self.assertEqual(self.w.s["skin_sizes"]["playlist"], [374, 310])
        d.panels["main"].drop_target = "right"
        d.panels["main"].contact = (0, 120)
        self.w.autosave(wait=True)
        QTest.keyClick(editor, Qt.Key.Key_Escape)
        self.assertIsNone(d.moving)
        self.assertIsNone(d.panels["main"].drop_target)
        self.assertIsNone(d.panels["main"].contact)
        self.assertFalse(editor.isWindow())
        self.assertEqual(group, {key: p.geometry() for key, p in d.panels.items() if p.isVisible()})
        self.assertEqual(self.reopen().s["skin_floating"], [])

    def test_restore_free_position_and_preserve_main_anchor_when_zooming(self):
        d = self.open()
        eq = d.panels["eq"]
        with patch.object(QApplication, "platformName", return_value="xcb"):
            d.detach("eq")
            eq.move(89, 80)
            d.dock("eq")
            self.assertEqual(d.s["skin_positions"]["eq"], [89, 80])
            d.detach("eq")
            self.assertEqual(eq.pos(), QPoint(89, 80))
            d.begin_move(eq)
            eq.move(50, 65)
            self.assertEqual(d.positions()["eq"], [89, 80])
            d.finish_move(cancel=True)
            self.assertEqual(eq.pos(), QPoint(89, 80))
            d.toggle("playlist")
            d.attach_at("eq", "main", "top")
            self.w.move(60, 40)
            anchor = d.panels["main"].mapToGlobal(QPoint())
            d.set_scale("main", 100)
            self.assertEqual(d.panels["main"].mapToGlobal(QPoint()), anchor)
            d.shade("eq")
            self.assertEqual(d.panels["main"].mapToGlobal(QPoint()), anchor)
            d.shade("eq")
            self.assertEqual(d.panels["main"].mapToGlobal(QPoint()), anchor)

    def test_attaching_screen_listeners_does_not_schedule_a_second_layout(self):
        self.w.set_skin(self.classic_skin())
        desk = self.w.desk
        self.assertIn("main", desk.handles)
        self.assertFalse(desk.refit_timer.isActive())
        with patch.object(desk, "reflow", wraps=desk.reflow) as reflow:
            desk.request_fit()
            desk.request_fit()
            self.assertTrue(desk.refit_timer.isActive())
            wait_for(lambda: not desk.refit_timer.isActive())
            reflow.assert_called_once_with()
            self.assertFalse(desk.refit_timer.isActive())

    def test_missing_monitor_does_not_stack_the_equalizer_under_the_player(self):
        desk = self.open()
        desk.toggle("playlist")
        with patch.object(QApplication, "platformName", return_value="xcb"):
            desk.detach("eq")
            eq = desk.panels["eq"]
            area = self.w.screen().availableGeometry()
            desk.s["skin_positions"] = {
                "main": [area.left(), area.top()],
                "eq": [area.left() - 5000, area.top()],
            }
            desk.restore_positions()
            self.assertTrue(area.contains(eq.geometry()))
            self.assertFalse(eq.geometry().intersects(self.w.geometry()))
            self.assertEqual(desk.s["skin_scale"], 125)
            # If a saved overlap still fits, don't move it arbitrarily.
            desk.s["skin_positions"]["eq"] = [area.left() + 25, area.top() + 10]
            desk.restore_positions()
            self.assertEqual(eq.pos(), area.topLeft() + QPoint(25, 10))

    def test_native_wayland_refits_after_display_changes_without_warping_windows(self):
        desk = self.open()
        with patch.object(QApplication, "platformName", return_value="wayland"):
            desk.detach("eq")
            eq = desk.panels["eq"]
            old = deepcopy(self.w.s["skin_positions"])
            with (
                patch.object(self.w, "move", wraps=self.w.move) as main_move,
                patch.object(eq, "move", wraps=eq.move) as tool_move,
            ):
                desk.display_changed()
                desk.refit()
                main_move.assert_not_called()
                tool_move.assert_not_called()
            self.assertEqual(self.w.s["skin_positions"], old)
            self.assertFalse(desk.screen_origins)
            self.assertTrue(eq.isWindow())
            self.assertEqual(self.w.s["skin_scale"], 125)

    def test_native_wayland_retains_independent_zoom_after_side_docking(self):
        desk = self.open()
        with patch.object(QApplication, "platformName", return_value="wayland"):
            desk.toggle("playlist")
            desk.detach("eq")
            desk.set_scale("eq", 155)
            eq, main = desk.panels["eq"], desk.panels["main"]
            before = eq.size()
            desk.attach_at("eq", "main", "left", aligned=True)
            desk.set_scale("main", 100)
            desk.display_changed()
            desk.refit()
            self.assertEqual(eq.y(), main.y())
            self.assertEqual(eq.x() + eq.width(), main.x())
            self.assertEqual(eq.size(), before)
            self.assertEqual(desk.s["skin_module_scales"]["eq"], 155)

    def test_mode_change_keeps_positions_from_before_compositor_moves(self):
        desk = self.open()
        desk.toggle("playlist")
        with patch.object(QApplication, "platformName", return_value="xcb"):
            desk.detach("eq")
            eq = desk.panels["eq"]
            self.w.move(64, 58)
            eq.move(122, 225)
            desk.display_changed()
            self.w.move(10, 11)
            eq.move(160, 86)
            desk.display_changed()
            desk.refit()
            self.assertEqual(self.w.pos(), QPoint(64, 58))
            self.assertEqual(eq.pos(), QPoint(122, 225))
            self.assertFalse(desk.screen_origins)
            eq.move(50, 85)
            desk.refit()
            self.assertEqual(eq.pos(), QPoint(50, 85))


class TestPanelAppearance(WindowCase):
    def open(self):
        self.w.s.update(skin_scale=125)
        self.w.set_skin(self.classic_skin())
        QTest.qWait(45)
        return self.w.desk

    def test_dim_titles_preserves_controls_and_content(self):
        d = self.open()
        eq = d.panels["eq"]
        left = QRect(50, 3, 200, 11)
        controls = QRect(eq.width() - 24, 4, 18, 8)
        body = QRect(8, 28, 270, 90)
        normal = eq.grab().toImage()
        d.change("skin_dim_titles", True)
        with patch.object(eq, "isActiveWindow", return_value=True):
            with patch.object(d, "focus_key", return_value="main"):
                inactive = eq.grab().toImage()
            with patch.object(d, "focus_key", return_value="eq"):
                active = eq.grab().toImage()
        self.assertNotEqual(normal.copy(left), inactive.copy(left))
        self.assertEqual(normal.copy(controls), inactive.copy(controls))
        self.assertEqual(normal.copy(body), inactive.copy(body))
        self.assertEqual(active, normal)
        d.change("skin_dim_titles", False)
        self.assertEqual(eq.grab().toImage(), normal)

    def test_drag_from_unused_areas_excludes_controls_and_rows(self):
        d = self.open()
        eq = d.panels["eq"]
        playlist = d.panels["playlist"]
        blank = QPoint(77, 25) * eq.scale
        button = Qt.MouseButton.LeftButton
        QTest.mousePress(eq, button, pos=blank)
        self.assertIsNone(eq.down)
        QTest.mouseRelease(eq, button, pos=blank)
        d.change("skin_easy_move", True)
        QTest.mousePress(eq, button, pos=blank)
        self.assertEqual(eq.down, "surface")
        QTest.mouseRelease(eq, button, pos=blank)
        self.assertFalse(playlist.blank_area(QPoint(50, 26)))
        QTest.mouseClick(playlist, button, pos=QPoint(50, 26) * playlist.scale)
        self.assertEqual(list(playlist.selection), [0])
        QTest.mousePress(eq, button, pos=QPoint(24, 62) * eq.scale)
        self.assertEqual(eq.down, "Preamp")
        QTest.mouseRelease(eq, button, pos=QPoint(24, 62) * eq.scale)
        d.library()
        QTest.qWait(35)
        self.assertFalse(d.panels["library"].blank_area(QPoint(100, 50)))
        self.assertFalse(eq.isWindow())
        self.assertFalse(playlist.isWindow())

    def test_new_layout_preferences_are_optional_and_saved(self):
        d = self.open()
        menu = QMenu(self.w)
        d.layout_menu(menu)
        actions = {a.text(): a for a in menu.actions()}
        for name in ("Drag from blank areas", "Dim inactive titles"):
            self.assertFalse(actions[name].isChecked())
            actions[name].trigger()
        self.w.save()
        w = self.reopen()
        for key in ("skin_easy_move", "skin_dim_titles"):
            self.assertTrue(w.s[key])
        w.desk.reset()
        for key in ("skin_easy_move", "skin_dim_titles"):
            self.assertFalse(w.s[key])


class TestClassicOptions(WindowCase):
    def open(self):
        self.w.s.update(skin_scale=125, skin_wide=True)
        self.w.set_skin(self.classic_skin())
        QTest.qWait(40)
        return self.w.desk

    def test_title_number_keeps_the_scroll_and_duration(self):
        d = self.open()
        self.w.notice.stop()
        info = {
            "title": "A long sample title that continues through the whole display",
            "length": 300,
        }
        self.w.total.setText("5:00")
        with patch.object(self.w, "now_info", return_value=info):
            d.sync()
            start = d.title
            self.assertTrue(start.startswith("1. "))
            self.assertTrue(start.endswith(" (5:00)"))
            d.offset = 18
            d.change("skin_track_number", False)
            self.assertEqual(d.title, start[3:])
            self.assertEqual(d.offset, 15)
            d.change("skin_track_number", True)
            self.assertEqual(d.title, start)
            self.assertEqual(d.offset, 18)

    def test_disabled_hints_keep_the_tool_label_and_eq_readout(self):
        d = self.open()
        eq = d.panels["eq"]
        label = eq.accessibleName()
        d.change("skin_show_tips", False)
        self.assertTrue(self.w.eventFilter(eq, QEvent(QEvent.Type.ToolTip)))
        self.assertEqual(eq.accessibleName(), label)
        with patch("classic_panels.QToolTip.showText") as readout:
            eq.slide(0, QPoint(26, 42))
            readout.assert_called_once()
            self.assertIn("dB", readout.call_args.args[1])
        d.change("skin_show_tips", True)
        self.assertFalse(self.w.eventFilter(eq, QEvent(QEvent.Type.ToolTip)))

    def test_playlist_menus_open_once_on_press_or_release(self):
        d = self.open()
        panel = d.panels["playlist"]
        left = Qt.MouseButton.LeftButton
        for on_press in (False, True):
            d.change("skin_press_menus", on_press)
            for name in ("Add", "Remove", "Select all", "Menu", "Playlists"):
                panel.grab()
                point = panel.controls[name][0].center() * panel.scale
                with (
                    self.subTest(on_press=on_press, name=name),
                    patch.object(self.w, "menu") as menu,
                ):
                    QTest.mousePress(panel, left, pos=point)
                    self.assertEqual(menu.call_count, int(on_press))
                    QTest.mouseRelease(panel, left, pos=point)
                    menu.assert_called_once()
                    self.assertIsNone(panel.down)
                    self.assertIsNone(panel.armed)
        d.change("skin_press_menus", False)
        with patch.object(self.w, "menu") as menu:
            QTest.mousePress(panel, left, pos=point)
            QTest.mouseRelease(panel, left, pos=QPoint(55, 40))
            menu.assert_not_called()

    def test_shortcut_bar_stays_operable_when_hidden_until_hover(self):
        d = self.open()
        main = d.panels["main"]
        d.change("skin_show_shortcuts", False)
        main.grab()
        for name in ("Settings", "Add", "Edit tags", "Scale", "visual-shortcut"):
            rect = main.controls[name][0]
            self.assertEqual(main.hit(rect.center()), name)
        with patch.object(self.w, "preferences") as settings:
            main.grab()
            pos = main.controls["Settings"][0].center() * main.scale
            QTest.mouseClick(main, Qt.MouseButton.LeftButton, pos=pos)
            settings.assert_called_once()
