"""Integration checks for the built-in player and its expandable display."""

import subprocess
from unittest.mock import patch

from PyQt6.QtCore import QPoint, QRect, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QMenu

from classic import fill_skins
from media import DEMO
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
            for y, visible in ((107, True), (97, False), (107, True)):
                QTest.mouseClick(main, Qt.MouseButton.LeftButton, pos=QPoint(232, y) * main.scale)
                self.app.processEvents()
                self.assertEqual(eq.isVisible(), visible)
                self.assertTrue(w.desk.panels["library"].isVisible())
            self.click(eq, "Config")
            self.assertFalse(eq.isVisible())
            self.assertTrue(w.s["enabled"])
            self.assertEqual(w.s["eq"], gains)
            self.assertIs(w.engine.current, deck)
            preferences.assert_not_called()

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
                    round(main.width() * (116 + (VIS_HEIGHT if main.expanded else 0)) / 275),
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
        self.click(panel, "Drawer:Waveform")
        self.assertTrue(w.scope.waveform)
        self.click(panel, "Drawer:Spectrum")
        self.assertFalse(w.scope.waveform)
        self.click(panel, "Pause")
        self.assertEqual(w.engine.state, "Paused")
        self.click(panel, "Jump to time")
        wait_for(lambda: abs(w.engine.position / w.engine.duration - 0.5) < 0.05)
        for key in ["Mute", "Mute", "Remaining time", "Repeat", "Shuffle"]:
            self.click(panel, key)
        self.assertFalse(w.s["mute"])
        self.assertTrue(w.s["shuffle"])
        self.click(panel, "Drawer:Hide")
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
            self.assertEqual(ticker.cells, 40)
            with patch.object(
                w, "now_info", return_value={"rate": 192000, "bitrate": 12345, "channels": 2}
            ) as info:
                first = panel.grab().toImage()
                info.return_value = {"rate": 191000, "bitrate": 12346, "channels": 2}
                second = panel.grab().toImage()
            for rect in (QRect(89, 35, 22, 8), QRect(134, 35, 14, 8)):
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

    def test_video_uses_same_decoder_during_detach_rejoin_and_switch(self):
        w = self.w
        main = self.open(True)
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
        w.queue[:] = [str(path)]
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
