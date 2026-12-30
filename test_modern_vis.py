"""Live Modern drawer, detached renderer and video toolbar checks."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage
from PyQt6.QtTest import QTest

import modern_vis
from media import DEMO, VISUAL_MS
from skin import MODERN
from test_linuxwinamp import WindowCase, wait_for


class TestAurora(unittest.TestCase):
    def test_bass_midrange_and_treble_independently_affect_the_same_frame(self):
        baseline = modern_vis._flow(0.7, 0, 0, 0)
        for levels in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
            self.assertNotEqual(baseline, modern_vis._flow(0.7, *levels))
        frame = modern_vis._flow(0.7, 1, 1, 1)
        colors = [
            frame.pixelColor(x, y)
            for x in range(0, frame.width(), 8)
            for y in range(0, frame.height(), 8)
        ]
        self.assertTrue(any(c.red() > 220 and c.blue() < 60 for c in colors))
        self.assertTrue(any(c.blue() > 220 and c.green() > 160 for c in colors))

    def test_no_new_frame_when_paused_inactive_or_repainting_same_audio_tick(self):
        engine = SimpleNamespace(visual_mode="spectrum", state="Playing")
        scope = SimpleNamespace(live=True, data=[0.35] * 48)
        panel = SimpleNamespace(w=SimpleNamespace(engine=engine, scope=scope))
        animation = modern_vis.Aurora()
        with patch.object(modern_vis, "monotonic") as clock:
            clock.return_value = 10
            start = animation.image(panel)
            clock.return_value += VISUAL_MS / 2000
            self.assertIs(animation.image(panel), start)
            clock.return_value += VISUAL_MS / 1000
            next_frame = animation.image(panel)
            self.assertNotEqual(next_frame, start)
            phase = animation.phase
            engine.state = "Paused"
            clock.return_value += 300
            self.assertIs(animation.image(panel), next_frame)
            engine.state = "Playing"
            engine.visual_mode = None
            clock.return_value += 300
            self.assertIs(animation.image(panel), next_frame)
            engine.visual_mode = "spectrum"
            self.assertNotEqual(animation.image(panel), next_frame)
            self.assertLess(animation.phase - phase, 0.1)


class TestModernDrawer(WindowCase):
    def open_drawer(self, width=354):
        w = self.w
        w.s.update(skin_scale=100, skin_panels=[], modern_width=width, modern_visual=True)
        w.queue[:] = [DEMO]
        w.refresh()
        w.set_skin(MODERN)
        self.app.processEvents()
        return w.desk.panels["main"]

    def click(self, main, key):
        main.grab()
        center = main.controls[key][0].center()
        self.assertEqual(main.hit(center), key)
        QTest.mouseClick(main, Qt.MouseButton.LeftButton, pos=center * main.scale)
        self.app.processEvents()

    def test_live_aurora_survives_detach_pause_fullscreen_and_docking(self):
        w = self.w
        main = self.open_drawer(806)
        self.click(main, "Drawer:Previous")
        self.assertEqual(modern_vis.mode(main), "Aurora")
        w.start(0)
        wait_for(lambda: w.engine.position > 0.1 and main.aurora and main.aurora.phase > 0)
        deck = w.engine.current
        animation = main.aurora
        self.click(main, "Detach")
        window = main.visual_window
        first = animation.frame
        wait_for(lambda: animation.frame is not first)
        self.click(main, "Pause")
        wait_for(lambda: w.engine.state == "Paused")
        frozen = animation.frame
        self.click(main, "Full screen")
        self.assertTrue(window.isFullScreen())
        QTest.qWait(VISUAL_MS * 3)
        window.grab()
        self.assertIs(animation.frame, frozen)
        QTest.keyClick(window, Qt.Key.Key_Escape)
        self.click(main, "Pause")
        wait_for(lambda: animation.frame is not frozen)
        self.click(main, "Drawer:Dock")
        self.assertIsNone(main.visual_window)
        self.assertIs(main.aurora, animation)
        self.assertIs(w.engine.current, deck)
        w.set_skin("")
        self.assertIsNone(main.aurora)

    def test_video_controls_fit_the_two_recesses_and_dock_the_picture(self):
        w = self.w
        main = self.open_drawer()
        self.click(main, "Drawer:Video")
        main.grab()
        self.assertIn("Open video", main.controls)
        self.assertNotIn("Drawer:Video", main.controls)
        frame = QImage(320, 240, QImage.Format.Format_RGB32)
        frame.fill(Qt.GlobalColor.red)
        w.show_frame(frame)
        self.assertTrue(w.inline_video)
        with patch.object(w, "url") as url, patch.object(w, "video_menu") as options:
            for width in (354, 806):
                w.desk.change("modern_width", width)
                self.click(main, "Open URL")
                self.click(main, "Drawer:Video")
                stream = main.controls["Open URL"][0]
                menu = main.controls["Drawer:Video"][0]
                self.assertEqual(stream.x(), main.logical_width - 55)
                self.assertLess(stream.right(), menu.left())
                self.assertLess(menu.right(), main.logical_width - 10)
            self.assertEqual(url.call_count, 2)
            self.assertEqual(options.call_count, 2)
        self.click(main, "Detach")
        self.assertTrue(w.video.isVisible())
        self.click(main, "Drawer:Dock")
        self.assertFalse(w.video.isVisible())
        self.assertTrue(w.inline_video)

    def test_return_from_empty_video_resumes_drawer_with_vu_or_disabled_lcd(self):
        main = self.open_drawer()
        w = self.w
        w.start(0)
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        for lcd in ("off", "vu"):
            w.s["modern_lcd"] = lcd
            self.click(main, "Drawer:Video")
            self.assertIsNone(w.engine.visual_mode)
            self.click(main, "Drawer:Visualizations")
            self.assertEqual(w.engine.visual_mode, "spectrum")
        self.assertIs(w.engine.current, deck)
