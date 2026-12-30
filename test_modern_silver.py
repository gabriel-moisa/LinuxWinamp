"""Integration checks for the built-in player and its expandable display."""

import subprocess
from unittest.mock import patch

from PyQt6.QtCore import QPoint, QRect, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QMenu

from classic import fill_skins
from media import DEMO
from panel_layout import fit
from skin import MODERN, MODERN_NAME, VIS_HEIGHT
from skin_manager import show_manager
from test_linuxwinamp import WindowCase, wait_for


class TestModernSilver(WindowCase):
    def open(self, expanded=False):
        w = self.w
        w.s.update(
            skin_scale=130,
            skin_panels=["eq", "playlist"],
            skin_wide=True,
            skin_module_scales={"eq": 167},
            modern_visual=expanded,
            skin_smooth=False,
        )
        w.set_skin(MODERN)
        self.app.processEvents()
        main = w.desk.panels["main"]
        main.grab()
        return main

    def click(self, panel, name):
        panel.grab()
        point = panel.controls[name][0].center()
        self.assertEqual(panel.hit(point), name)
        QTest.mouseClick(panel, Qt.MouseButton.LeftButton, pos=point * panel.scale)
        self.app.processEvents()

    def test_config_arrow_and_label_toggle_the_eq_panel_during_playback(self):
        w = self.w
        with patch.object(w, "preferences") as preferences:
            main = self.open()
            w.desk.modern_layout("library")
            eq = w.desk.panels["eq"]
            w.queue[:] = [DEMO]
            w.start(0)
            wait_for(lambda: w.engine.position > 0.1)
            w.apply_eq_preset("Rock")
            deck = w.engine.current
            gains = w.s["eq"].copy()
            self.assertFalse(eq.isVisible())
            self.assertIn("Alt+G", main.describe_control("Config"))
            for y, visible in ((156, True), (143, False), (156, True)):
                QTest.mouseClick(main, Qt.MouseButton.LeftButton, pos=QPoint(294, y) * main.scale)
                self.app.processEvents()
                self.assertEqual(eq.isVisible(), visible)
                self.assertTrue(w.desk.panels["library"].isVisible())
            self.click(eq, "Config")
            self.assertFalse(eq.isVisible())
            self.assertTrue(w.s["enabled"])
            self.assertEqual(w.s["eq"], gains)
            self.assertIs(w.engine.current, deck)
            preferences.assert_not_called()

    def test_volume_grip_reaches_both_ends_in_the_drawer_and_compact_bar(self):
        main = self.open(True)
        for compact in (False, True):
            if compact:
                self.w.desk.shade("main")
                self.app.processEvents()
            main.grab()
            rect = main.controls["Volume"][0]
            self.click(main, "Mute")
            self.assertTrue(self.w.s["mute"])
            for x, value in (
                (rect.left() + 1, 0),
                (rect.center().x(), 50),
                (rect.right() - 1, 100),
            ):
                pos = QPoint(x, rect.center().y()) * main.scale
                QTest.mouseClick(main, Qt.MouseButton.LeftButton, pos=pos)
                self.assertFalse(self.w.s["mute"])
                self.assertAlmostEqual(self.w.s["volume"], value, delta=5)

    def test_live_palette_switch_recolors_both_slider_grips_in_full_and_compact_mode(self):
        w = self.w
        w.s.update(modern_width=500, skin_scale=130, skin_panels=[])
        w.s["custom_themes"]["Pink"] = ["#102030", "#080808", "#eeeeee", "#ff2088"]
        w.set_skin(MODERN)
        main = w.desk.panels["main"]
        w.set_volume(50)
        w.engine.position, w.engine.duration = 60, 120

        def grip_hue(image, key):
            # At half travel, sample around the center to avoid the dark grip grooves.
            point = main.controls[key][0].center() * (main.scale * image.devicePixelRatio())
            pixels = (
                image.pixelColor(point + QPoint(x, y)) for x in range(-3, 4) for y in (-1, 0, 1)
            )
            return max(pixels, key=lambda c: c.saturation() * c.value()).hsvHue()

        for compact in (False, True):
            if compact:
                w.desk.shade("main")
            main.grab()
            for name, hue in (("Good Ol' Winamp", 120), ("Blues", 215), ("Pink", 332), ("", 215)):
                with self.subTest(compact=compact, theme=name):
                    w.set_colors(name)
                    self.app.processEvents()
                    # Check the cached volume control before a full grab can repaint it.
                    if not compact:
                        self.assertAlmostEqual(
                            grip_hue(main.backdrop.toImage(), "Volume"), hue, delta=25
                        )
                    image = main.grab().toImage()
                    for key in ("Volume", "Jump to time"):
                        self.assertAlmostEqual(grip_hue(image, key), hue, delta=25, msg=key)

    def test_config_reopens_floating_eq_with_visualizations_expanded(self):
        main = self.open(True)
        d = self.w.desk
        d.detach("eq")
        eq = d.panels["eq"]
        size = eq.size()
        self.click(main, "Config")
        self.assertFalse(eq.isVisible())
        QTest.keyClick(main, Qt.Key.Key_G, Qt.KeyboardModifier.AltModifier)
        self.app.processEvents()
        self.assertTrue(eq.isVisible())
        self.click(eq, "Hide")
        self.click(main, "Config")
        self.assertTrue(main.expanded)
        self.assertTrue(eq.isVisible() and eq.isWindow())
        self.assertEqual(eq.size(), size)
        self.assertEqual(self.w.s["skin_module_scales"]["eq"], 167)

    def test_dark_player_uses_drawer_edge_and_inset_corners_at_each_zoom(self):
        main = self.open()
        w = self.w
        w.desk.change("skin_panels", [])
        w.set_transparency(0)
        w.set_colors("Good Ol' Winamp")
        for zoom in (100, 125, 130, 150, 200):
            with self.subTest(zoom=zoom):
                w.desk.set_scale("main", zoom)
                self.app.processEvents()
                image = main.grab().toImage()
                z = main.scale * image.devicePixelRatio()
                # The last three rows run under both the transport and CONFIG.
                for x in (45, 205, main.logical_width - 60, main.logical_width - 25):
                    edge = [
                        image.pixelColor(round(x * z), y)
                        for y in range(round(161 * z), image.height())
                    ]
                    self.assertTrue(edge)
                    self.assertTrue(all(c.red() < 115 for c in edge))
                    self.assertTrue(any(c.blue() > c.red() for c in edge))
                for x in (6, main.logical_width - 6):
                    corner = QPoint(round(x * main.scale), main.height() - 1)
                    self.assertFalse(main.mask().contains(corner))
                    self.assertFalse(image.pixelColor(round(x * z), image.height() - 1).alpha())
                self.assertEqual(main.hit(QPoint(main.logical_width - 60, 156)), "Config")
        w.desk.shade("main")
        self.assertTrue(main.mask().isEmpty())
        w.desk.shade("main")
        self.assertFalse(main.mask().isEmpty())

    def test_fractional_zoom_keeps_lit_dots_and_config_text_legible(self):
        def bright_pixels(image, z, x, y, width, height):
            return sum(
                image.pixelColor(i, j).green() > 225
                for i in range(round(x * z), round((x + width) * z))
                for j in range(round(y * z), round((y + height) * z))
            )

        main = self.open()
        self.w.set_transparency(0)
        self.w.set_colors("Good Ol' Winamp")
        for zoom in (125, 130, 150):
            self.w.desk.set_scale("main", zoom)
            self.app.processEvents()
            main.desk.title = "112. ECHO AVENUE - SALINA (3:51)"
            image = main.grab().toImage()
            z = main.scale * image.devicePixelRatio()

            # Interpolating the original one-pixel matrix dims almost every dot.
            self.assertGreater(bright_pixels(image, z, 12, 82, 292, 17), 100)
            self.assertGreater(bright_pixels(image, z, main.logical_width - 76, 141, 33, 7), 5)

    def test_select_preview_restart_and_switch_without_an_archive(self):
        w = self.w
        w.s["skin_scale"] = 130
        w.s["skin_folder"] = str(self.root)
        dialog = show_manager(w)
        self.assertEqual(str(dialog.current()), MODERN)
        self.assertFalse(dialog.remove.isEnabled() or dialog.rename.isEnabled())
        self.assertFalse(dialog.preview.pixmap().isNull())
        self.assertIsNone(w.desk)
        dialog.use.click()
        self.app.processEvents()
        self.assertEqual(w.s["skin"], MODERN)
        menu = QMenu(w)
        fill_skins(w, menu)
        self.assertEqual([a.text() for a in menu.actions() if a.isChecked()], [MODERN_NAME])
        self.assertNotIn(MODERN, [a.text() for a in menu.actions()])
        self.click(w.desk.panels["main"], "Visualizations")
        w = self.reopen()
        self.app.processEvents()
        self.assertTrue(w.desk.panels["main"].expanded)
        w.queue[:] = [DEMO]
        w.start(0)
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        for skin in [self.classic_skin(), MODERN, "", MODERN]:
            w.set_skin(skin)
            self.app.processEvents()
            if w.desk:
                main = w.desk.panels["main"]
                main.grab()
                self.assertEqual("Menu:File" in main.controls, skin == MODERN)
                self.assertEqual(main.expanded, skin == MODERN)
                self.assertEqual(
                    main.height(),
                    round(main.width() * (164 + VIS_HEIGHT) / 354)
                    if main.modern
                    else round(main.width() * 116 / 275),
                )
            self.assertIs(w.engine.current, deck)
            self.assertEqual(w.s["skin_scale"], 130)
        self.assertEqual(w.s["skin_copies"], {})

    def test_expand_seek_and_collapse_keep_the_same_track_and_eq_size(self):
        w = self.w
        panel = self.open()
        eq = w.desk.panels["eq"]
        sizes = panel.size(), eq.size()
        w.queue[:] = [DEMO]
        self.click(panel, "Play")
        wait_for(lambda: w.engine.position > 0.1 and w.engine.duration > 0.5)
        deck = w.engine.current
        self.click(panel, "Visualizations")
        self.assertTrue(panel.expanded)
        self.assertEqual(eq.size(), sizes[1])
        self.assertEqual(panel.width(), sizes[0].width())
        self.assertGreater(panel.height(), sizes[0].height())
        self.click(panel, "Drawer:Next")
        self.assertTrue(w.scope.waveform)
        self.click(panel, "Drawer:Previous")
        self.assertFalse(w.scope.waveform)
        self.click(panel, "Pause")
        self.assertEqual(w.engine.state, "Paused")
        self.click(panel, "Jump to time")
        wait_for(lambda: abs(w.engine.position / w.engine.duration - 0.5) < 0.05)
        for key in ["Mute", "Mute", "Remaining time", "Repeat", "Shuffle"]:
            self.click(panel, key)
        self.assertFalse(w.s["mute"])
        self.assertTrue(w.s["shuffle"])
        self.click(panel, "Visualizations")
        self.assertEqual((panel.size(), eq.size()), sizes)
        self.assertIs(w.engine.current, deck)
        self.assertFalse(panel.expanded)
        self.click(panel, "Play")
        wait_for(lambda: w.engine.state == "Playing")
        self.click(panel, "Stop")
        wait_for(lambda: w.engine.current is None)

    def test_long_readouts_unicode_and_fractional_zoom(self):
        w = self.w
        panel = self.open()
        for scale in [100, 125, 167, 200]:
            w.desk.set_scale("main", scale)
            self.app.processEvents()
            w.desk.title = "Liniște în oraș 日本語 🎧 " * 4
            ticker = panel.ticker_text()
            self.assertTrue(ticker.scrolls)
            self.assertEqual(ticker.cells, 32)
            with patch.object(
                w, "now_info", return_value={"rate": 192000, "bitrate": 12345, "channels": 2}
            ) as info:
                first = panel.grab().toImage()
                info.return_value = {"rate": 191000, "bitrate": 12346, "channels": 2}
                second = panel.grab().toImage()
            # Compare just the final digit, inside each rounded LCD badge.
            for rect in (QRect(143, 55, 4, 7), QRect(184, 55, 4, 7)):
                ratio = panel.scale * first.devicePixelRatio()
                box = QRect(rect.topLeft() * ratio, rect.size() * ratio)
                self.assertNotEqual(first.copy(box), second.copy(box))
            self.assertEqual(panel.hit(QPoint(2, 2)), None)
            self.assertLess(panel.controls["Hide"][0].right(), panel.logical_width - 4)

    def test_compact_panels_and_reopen_from_detached_playlist(self):
        w = self.w
        panel = self.open(True)
        d = w.desk
        d.toggle("thinger")
        d.library()
        for key, p in d.panels.items():
            d.shade(key)
            p.grab()
            self.assertTrue(p.shaded)
            self.assertNotIn("Menu:File", p.controls)
            self.click(p, "Restore")
            self.assertFalse(p.shaded)
        d.detach("playlist")
        pl = d.panels["playlist"]
        QTest.keyClick(pl, Qt.Key.Key_W, Qt.KeyboardModifier.AltModifier)
        self.assertFalse(panel.isVisible())
        self.assertTrue(pl.isVisible())
        QTest.keyClick(pl, Qt.Key.Key_W, Qt.KeyboardModifier.AltModifier)
        self.assertTrue(panel.isVisible() and panel.expanded)

    def test_modern_layout_choices_preserve_zoom_and_restore_saved_drawer(self):
        w = self.w
        main = self.open()
        d = w.desk
        menu = QMenu(w)
        d.layout_menu(menu)
        presets = menu.actions()[0].menu()
        self.assertEqual(presets.title(), MODERN_NAME)
        library, eq, visual = presets.actions()
        library.trigger()
        self.assertEqual(w.view, "Library")
        self.assertFalse(d.panels["eq"].isVisible())
        self.assertTrue(d.panels["library"].isVisible())
        self.assertEqual(d.panels["playlist"].x(), main.width())
        visual.trigger()
        self.assertTrue(main.expanded)
        self.assertTrue(d.panels["eq"].isVisible())
        with patch("classic.QInputDialog.getText", return_value=("Live", True)):
            d.save_layout()
        eq.trigger()
        self.assertFalse(main.expanded)
        self.assertFalse(d.panels["library"].isVisible())
        d.load_layout("Live")
        self.assertTrue(main.expanded)
        self.assertEqual(w.s["skin_scale"], 130)
        self.assertEqual(w.s["skin_module_scales"], {"eq": 167})

    def test_wide_preset_and_inset_eq_keep_user_scale_and_resized_library(self):
        w = self.w
        self.open()
        desk = w.desk
        w.s.update(skin_module_scales={}, skin_scale=100)
        with patch.object(w, "screen") as screen:
            screen.return_value.availableGeometry.return_value = QRect(0, 0, 1920, 1280)
            desk.modern_layout("visual")
            eq = desk.panels["eq"]
            library = desk.panels["library"]
            self.assertEqual(desk.panels["main"].geometry(), QRect(0, 0, 807, 394))
            self.assertEqual(eq.geometry(), QRect(0, 394, 807, 116))
            self.assertEqual(eq.mask().boundingRect(), QRect(8, 0, 791, 116))
            self.assertEqual(library.geometry(), QRect(0, 510, 807, 349))
            desk.set_scale("main", 125)
            self.assertEqual(library.height(), round(349 * 1.25))
            self.assertEqual(eq.mask().boundingRect().x(), 10)
            self.assertFalse(eq.mask().contains(QPoint(12, eq.height() - 1)))
            desk.modern_layout("library")
            self.assertEqual(library.height(), 500)
            desk.resize_panel("library", 881, 468)
            desk.modern_layout("visual")
            self.assertEqual(library.height(), 468)
            self.assertEqual(w.s["skin_scale"], 125)
            desk.detach("eq")
            self.assertEqual(eq.mask().boundingRect(), eq.rect())
            self.assertTrue(eq.mask().contains(QPoint(1, eq.height() // 2)))
            self.assertFalse(eq.mask().contains(QPoint(1, eq.height() - 1)))

    def sample_video(self):
        path = self.root / "sample.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-f",
                "lavfi",
                "-i",
                "color=red:s=160x90:r=15:d=10",
                "-c:v",
                "mpeg4",
                str(path),
            ],
            check=True,
            timeout=10,
        )
        return str(path)

    def test_video_drawer_returns_to_visualizer_when_video_stops_or_audio_starts(self):
        w = self.w
        main = self.open(True)
        w.queue[:] = [self.sample_video(), DEMO]
        for detached in (False, True):
            for stop in (False, True):
                with self.subTest(detached=detached, stop=stop):
                    w.start(0)
                    wait_for(lambda: w.inline_video and not w.video.frame.isNull())
                    if detached:
                        self.click(main, "Detach")
                        wait_for(w.video.isVisible)
                    self.assertTrue(main.video_page)
                    if stop:
                        w.engine.stop()
                    else:
                        if detached:
                            with patch.object(w, "has_tray", return_value=True):
                                w.minimize()
                            self.assertTrue(w.restore_video)
                        w.start(1)
                        if detached:
                            w.reveal()
                        wait_for(lambda: w.engine.position > 0.1)
                        self.assertEqual(w.engine.current.src, DEMO)
                    main.grab()
                    self.assertTrue(main.expanded)
                    self.assertFalse(main.video_page or w.inline_video or w.video_seen)
                    self.assertFalse(w.video.isVisible() or w.restore_video)
                    self.assertIn("Drawer:Next", main.controls)
                    self.assertNotIn("Open video", main.controls)

    def test_manually_opened_video_page_survives_sync_until_stop_or_track_change(self):
        w = self.w
        main = self.open(True)
        w.queue[:] = [DEMO]
        for action in (w.engine.stop, lambda: w.start(0), w.engine.stop):
            self.click(main, "Drawer:Video")
            w.sync()
            main.grab()
            self.assertTrue(main.video_page)
            self.assertIn("Open video", main.controls)
            action()
            main.grab()
            self.assertFalse(main.video_page)
            self.assertIn("Drawer:Next", main.controls)

    def test_video_uses_same_decoder_during_detach_rejoin_and_switch(self):
        w = self.w
        main = self.open(True)
        w.queue[:] = [self.sample_video()]
        w.start(0)
        wait_for(lambda: w.video_seen and w.inline_video and not w.video.frame.isNull())
        self.assertFalse(w.video.isVisible())
        image = main.grab().toImage()
        point = QPoint(130, 100) * (main.scale * image.devicePixelRatio())
        self.assertGreater(image.pixelColor(point).red(), 210)
        deck = w.engine.current
        with patch.object(w, "exec_menu") as show:
            self.click(main, "Drawer:Video")
            self.assertIs(show.call_args.args[0].parent(), w)
        self.click(main, "Detach")
        wait_for(w.video.isVisible)
        self.assertFalse(w.inline_video)
        self.click(main, "Dock")
        self.assertTrue(w.inline_video and not w.video.isVisible())
        self.assertTrue(w.engine.video_visible)
        with patch.object(w, "has_tray", return_value=True):
            w.minimize()
            wait_for(lambda: not w.engine.video_visible)
            w.reveal()
            wait_for(lambda: w.engine.video_visible)
            self.assertTrue(w.inline_video and not w.video.isVisible())
        self.click(main, "Visualizations")
        self.assertTrue(w.video.isVisible() and not main.expanded)
        self.click(main, "Visualizations")
        self.assertTrue(w.inline_video)
        w.set_skin("")
        self.assertTrue(w.video.isVisible() and not w.inline_video)
        self.assertIs(w.engine.current, deck)

    def test_native_eq_indicator_changes_audio_while_config_controls_visibility(self):
        main = self.open()
        w = self.w
        eq = w.desk.panels["eq"]
        w.apply_eq_preset("Rock")
        self.click(main, "Equalizer")
        self.assertFalse(w.s["enabled"])
        self.assertTrue(eq.isVisible())
        self.click(eq, "Options")
        self.click(main, "Config")
        self.assertFalse(eq.isVisible())
        self.click(main, "Config")
        self.assertEqual(eq.config_tab, "options")
        w.run_key("Alt+G")
        self.assertEqual(eq.config_tab, "eq")
        self.assertTrue(eq.isVisible())
        self.assertFalse(w.s["enabled"])
        self.click(main, "Equalizer")
        self.assertEqual(w.s["eq"][0], 0.0)
        self.assertTrue(w.s["enabled"])

    def test_visualizer_preset_changes_and_pop_out_keep_the_track(self):
        w = self.w
        main = self.open(True)
        w.queue[:] = [DEMO, DEMO]
        w.start(0)
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        self.click(main, "Drawer:Previous")
        self.assertEqual(main.spectrum_style, "Aurora")
        self.click(main, "Drawer:Random")
        self.assertTrue(main.random_vis.isActive())
        self.click(main, "Drawer:Random")
        self.assertIsNone(main.random_vis)
        self.click(main, "Detach")
        wait_for(main.visual_window.isVisible)
        with patch.object(w, "has_tray", return_value=True):
            w.minimize()
            self.assertFalse(main.visual_window.isVisible())
            w.reveal()
            wait_for(main.visual_window.isVisible)
        self.click(main, "Dock")
        self.assertIsNone(main.visual_window)
        self.click(main, "Drawer:Video")
        self.assertTrue(main.video_page)
        self.click(main, "Drawer:Visualizations")
        self.assertFalse(main.video_page)
        self.click(main, "Full screen")
        self.assertTrue(main.visual_window.isFullScreen())
        QTest.keyClick(main.visual_window, Qt.Key.Key_Escape)
        self.assertFalse(main.visual_window.isFullScreen())
        self.assertEqual(w.index, 0)
        self.assertIs(w.engine.current, deck)
        w.set_skin("")
        self.assertIsNone(main.visual_window)

    def test_player_stretches_at_fixed_zoom_and_keeps_right_buttons_aligned(self):
        w = self.w
        main = self.open(True)
        w.desk.set_scale("main", 100)
        w.desk.change("skin_panels", [])
        with patch.object(w, "screen") as screen:
            screen.return_value.availableGeometry.return_value = QRect(0, 0, 1920, 1080)
            w.desk.resize_panel("main", 806, 392)
            main.grab()
            self.assertEqual(w.s["modern_vis_height"], 228)
            self.assertEqual(main.scale, 1)
            self.assertEqual(main.size().width(), 806)
            self.assertEqual(main.fields["drawer"], QRect(4, 56, 798, 181))
            self.assertEqual(main.hit(QPoint(746, 384)), "Config")
            self.assertEqual(main.hit(QPoint(777, 370)), "About")
            self.click(main, "Visualizations")
            self.assertEqual(main.height(), 164)
            self.assertEqual(main.width(), 806)
            screen.return_value.availableGeometry.return_value = QRect(0, 0, 800, 800)
            w.desk.arrange()
            self.assertEqual(main.width(), 800)
            self.assertEqual(w.s["modern_width"], 806)
        w = self.reopen()
        self.assertEqual(w.s["modern_width"], 806)
        self.assertEqual(fit(w.s, QRect(0, 0, 1920, 1080))[1]["main"].width(), 806)

    def test_short_playlist_touches_player_above_wide_eq_at_fractional_zoom(self):
        self.open()
        for expanded in (False, True):
            settings = dict(self.w.s, modern_visual=expanded, skin_scale=112)
            scale, group, _ = fit(settings, QRect(0, 0, 800, 800))
            self.assertEqual(scale, 1.12)
            self.assertEqual(group["main"].right() + 1, group["playlist"].left())
            self.assertEqual(group["main"].height(), group["playlist"].height())
            self.assertFalse(group["playlist"].intersects(group["eq"]))

    def test_menu_accelerators_cover_and_preset_selection(self):
        from PyQt6.QtWidgets import QListWidget

        from modern_tools import choose_preset

        w = self.w
        main = self.open()
        main.setFocus()
        with patch("modern_menus.open_menu") as show:
            for key, heading in [
                (Qt.Key.Key_O, "Options"),
                (Qt.Key.Key_I, "View"),
                (Qt.Key.Key_H, "Help"),
                (Qt.Key.Key_P, "Play"),
            ]:
                QTest.keyClick(main, key, Qt.KeyboardModifier.AltModifier)
                show.assert_called_with(main, heading, keyboard=True)
        QTest.keyClick(
            main,
            Qt.Key.Key_K,
            Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier,
        )
        self.assertTrue(main.expanded)
        QTest.keyClick(main, Qt.Key.Key_A, Qt.KeyboardModifier.AltModifier)
        self.assertTrue(w.album_window.isVisible())
        w.album_window.grab()
        w.album_window.close()
        self.assertIsNone(w.album_window)
        w.option("eq", [-6] + [0] * 10)
        choose_preset(w)
        names = w.preset_window.findChild(QListWidget)
        self.assertEqual(names.count(), 50)
        names.setCurrentItem(names.findItems("Rock", Qt.MatchFlag.MatchExactly)[0])
        self.assertEqual(w.s["eq"][0], -6)
        QTest.keyClick(names, Qt.Key.Key_Return)
        self.assertEqual(w.eq_preset_name(), "Rock")
        self.assertEqual(w.s["eq"][0], 0.0)
        self.assertIsNone(w.preset_window)
