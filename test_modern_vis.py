"""Live Modern drawer, detached renderer and video toolbar checks."""

import shutil
import subprocess
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PyQt6.QtCore import QRect, QSize, Qt
from PyQt6.QtGui import QImage, QPainter
from PyQt6.QtTest import QTest

import modern_lcd
import modern_vis
from media import DEMO, VISUAL_MS
from modern_controls import theme_hover
from modern_effects import EFFECTS
from skin import MODERN
from state import validate
from test_linxamp import WindowCase, wait_for


class TestAnimation(unittest.TestCase):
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

    def test_bands_have_separate_energy_and_bass_pulses_decay(self):
        for band, field in ((2, "bass"), (16, "mid"), (120, "treble")):
            audio = modern_vis.Audio()
            bins = [-80.0] * 257
            bins[band] = -23
            audio.advance(bins)
            self.assertGreater(getattr(audio, field), 0.4)
            self.assertEqual(audio.bass + audio.mid + audio.treble, getattr(audio, field))
        bins = [-80.0] * 257
        audio = modern_vis.Audio()
        bins[2] = -44
        for _ in range(120):
            audio.advance(bins)
        self.assertLess(audio.pulse, 0.001)
        bins[2] = -18
        audio.advance(bins)
        self.assertGreater(audio.pulse, 0.65)
        self.assertEqual(len(audio.history), 96)
        self.assertGreater(max(audio.history[0]), max(audio.history[1]))
        bins[2] = -53
        audio.advance(bins)
        self.assertGreater(max(audio.peaks), max(audio.bands))

    def test_all_animations_respond_to_frequency_and_volume_at_the_same_phase(self):
        panel = SimpleNamespace(
            w=SimpleNamespace(
                engine=SimpleNamespace(visual_mode="spectrum", state="Playing"),
                scope=SimpleNamespace(live=True, spectrum_bins=None),
            )
        )
        for name in (*EFFECTS, "Aurora"):
            with self.subTest(name=name):
                images = []
                for index, value in ((2, -15), (16, -15), (120, -15), (2, -48)):
                    audio = modern_vis.Audio()
                    bins = [-80.0] * 257
                    bins[index] = value
                    for _ in range(20):
                        audio.advance(bins)
                    audio.phase = 0.7
                    animation = modern_vis.Animation()
                    animation.audio = audio
                    frame = animation.image(panel, name, 354, 160)
                    self.assertFalse(frame.isNull())
                    self.assertNotIn(frame, images)
                    images.append(frame)

    def test_physical_frames_follow_skin_zoom_and_monitor_scale_without_new_audio(self):
        scope = SimpleNamespace(live=True, spectrum_bins=[-38.0] * 257, data=[0.6] * 48)
        engine = SimpleNamespace(visual_mode="preset", state="Playing")
        panel = SimpleNamespace(
            w=SimpleNamespace(engine=engine, scope=scope),
            s={"modern_avs": "Stereo Glass", "modern_milk": "Northern Lights"},
            preset_wave=([500, -500] * 100, [6100, -6100] * 100),
        )
        canvas = QImage(1920, 1200, QImage.Format.Format_RGB32)
        canvas.setDevicePixelRatio(1.25)
        for style in (*EFFECTS, "Aurora", "AVS", "MilkDrop"):
            with self.subTest(style=style), QPainter(canvas) as p:
                panel.s["modern_effect"] = style
                engine.state = "Playing"
                modern_vis.visual(p, panel, QRect(0, 0, 352, 160))
                view = panel.preset_view if style in ("AVS", "MilkDrop") else panel.animation
                first = view.frame
                self.assertEqual(first.size(), QSize(440, 200))
                engine.state = "Paused"
                p.save()
                p.scale(1.5, 1.5)
                large = QRect(0, 0, 1024, 640)
                modern_vis.visual(p, panel, large)
                frame = view.frame
                self.assertEqual(frame.size(), canvas.size())
                modern_vis.visual(p, panel, large)
                self.assertIs(view.frame, frame)
                p.restore()
                modern_vis.visual(p, panel, QRect(0, 0, 352, 160))
                self.assertEqual(view.frame, first)
                self.assertEqual(modern_vis.render_size(p, 3072, 1728), (3840, 2160))

    def test_native_output_sizes_include_scaled_uhd_ultrawide_and_rotated_displays(self):
        canvas = QImage(32, 32, QImage.Format.Format_RGB32)
        for width, height, dpr in (
            (3440, 1440, 1.25),
            (3840, 1600, 1),
            (3840, 2160, 1.5),
            (4096, 2160, 2),
            (5120, 1440, 1.25),
            (5120, 2160, 1),
            (5120, 2880, 2),
            (2160, 3840, 1.5),
            (7680, 2160, 1.5),
            (7680, 4320, 2),
            (8192, 4320, 2),
        ):
            canvas.setDevicePixelRatio(dpr)
            with self.subTest(width=width, height=height, dpr=dpr), QPainter(canvas) as p:
                size = modern_vis.render_size(p, round(width / dpr), round(height / dpr))
                self.assertEqual(size, (width, height))
        canvas.setDevicePixelRatio(1)
        with QPainter(canvas) as p:
            self.assertEqual(modern_vis.render_size(p, 16384, 8640), (8192, 4320))
            self.assertEqual(modern_vis.render_size(p, 32768, 2048), (16384, 1024))

    def test_active_frames_follow_changes_between_4k_and_super_ultrawide(self):
        scope = SimpleNamespace(live=True, spectrum_bins=[-38.0] * 257, data=[0.6] * 48)
        engine = SimpleNamespace(visual_mode="preset", state="Playing")
        panel = SimpleNamespace(
            w=SimpleNamespace(engine=engine, scope=scope),
            s={"modern_avs": "Stereo Glass", "modern_milk": "Northern Lights"},
            preset_wave=([500, -500] * 80, [6100, -6100] * 80),
        )
        for style in ("Pulse Ring", "Aurora", "AVS", "MilkDrop"):
            panel.s["modern_effect"] = style
            for width, height, dpr in ((3840, 2160, 2), (5120, 1440, 1.25), (550, 310, 1)):
                canvas = QImage(width, height, QImage.Format.Format_RGB32)
                canvas.setDevicePixelRatio(dpr)
                box = QRect(0, 0, round(width / dpr), round(height / dpr))
                with self.subTest(style=style, width=width), QPainter(canvas) as p:
                    modern_vis.visual(p, panel, box)
                    view = panel.preset_view if style in ("AVS", "MilkDrop") else panel.animation
                    self.assertEqual(view.frame.size(), canvas.size())
                    self.assertFalse(view.frame.isNull())

    def test_warp_reuses_only_the_current_monitor_background(self):
        scope = SimpleNamespace(live=True, spectrum_bins=[-38.0] * 257)
        engine = SimpleNamespace(visual_mode="spectrum", state="Playing")
        panel = SimpleNamespace(w=SimpleNamespace(engine=engine, scope=scope))
        animation = modern_vis.Animation()
        animation.image(panel, "Warp Drive", 3840, 2160)
        sky = animation.audio.warp_background
        self.assertIsNotNone(sky)
        scope.spectrum_bins = [-27.0] * 257
        animation.image(panel, "Warp Drive", 3840, 2160)
        self.assertIs(animation.audio.warp_background, sky)
        animation.image(panel, "Warp Drive", 5120, 1440)
        self.assertIsNot(animation.audio.warp_background, sky)
        animation.image(panel, "Afterglow", 5120, 1440)
        self.assertIsNone(animation.audio.warp_background)

    def test_waveform_interpolates_short_buffers_and_spectrum_obeys_peak_setting(self):
        scope = SimpleNamespace(
            live=True, data=[0.2] * 48, held_bands=[0.75] * 48, waveform=False, wave=[16384, -16384]
        )
        panel = SimpleNamespace(w=SimpleNamespace(scope=scope), s={"modern_effect": "Waveform"})
        canvas = QImage(1201, 800, QImage.Format.Format_RGB32)
        with QPainter(canvas) as p:
            modern_vis.visual(p, panel, canvas.rect())
            self.assertGreater(canvas.pixelColor(300, 308).green(), 160)
            self.assertLess(canvas.pixelColor(300, 216).green(), 100)
            for peaks in (True, False):
                panel.s.update(modern_effect="Spectrum", modern_peaks=peaks)
                modern_vis.visual(p, panel, canvas.rect())
                self.assertEqual(canvas.pixelColor(10, 203).green() > 160, peaks)

    def test_new_audio_only_and_freeze_on_pause_disabled_analysis_and_silence(self):
        engine = SimpleNamespace(visual_mode="spectrum", state="Playing")
        scope = SimpleNamespace(live=True, spectrum_bins=[-44.0] * 257)
        panel = SimpleNamespace(w=SimpleNamespace(engine=engine, scope=scope))
        for name in (*EFFECTS, "Aurora"):
            with self.subTest(name=name):
                animation = modern_vis.Animation()

                def draw(animation=animation, name=name):
                    return animation.image(panel, name, 354, 160)

                scope.spectrum_bins = [-44.0] * 257
                start = draw()
                phase = animation.audio.phase
                self.assertIs(draw(), start)
                scope.spectrum_bins = [-24.0] * 257
                engine.state = "Paused"
                self.assertIs(draw(), start)
                engine.state = "Playing"
                engine.visual_mode = None
                self.assertIs(draw(), start)
                self.assertEqual(animation.audio.phase, phase)
                engine.visual_mode = "spectrum"
                self.assertNotEqual(draw(), start)
                self.assertLess(animation.audio.phase - phase, 0.1)
                phase = animation.audio.phase
                for _ in range(5):
                    scope.spectrum_bins = [-80.0] * 257
                    last = draw()
                self.assertEqual(max(animation.audio.bands), 0)
                scope.spectrum_bins = [-80.0] * 257
                self.assertIs(draw(), last)
                self.assertEqual(animation.audio.phase, phase)
                scope.spectrum_bins = [-35.0] * 257
                self.assertNotEqual(draw(), last)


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

    def test_hover_lights_preset_and_only_the_picture_edge(self):
        main = self.open_drawer()
        self.w.set_colors("Good Ol' Winamp")
        fill, _ = theme_hover(self.w.colors)
        main.hover_control(None)
        main.grab()
        caption = main.controls["Drawer:Preset"][0]
        picture = main.controls["Drawer:Full screen"][0]
        idle = main.grab(caption).toImage()
        before = main.grab(picture).toImage()
        main.hover_control("Drawer:Preset")
        label = main.grab(caption).toImage()
        self.assertNotEqual(idle, label)
        self.assertEqual(label.pixelColor(3, label.height() // 2).name(), fill)
        main.hover_control("Drawer:Full screen")
        self.assertEqual(idle, main.grab(caption).toImage())
        frame = main.grab(picture).toImage()
        self.assertNotEqual(before, frame)
        inside = frame.rect().adjusted(4, 4, -4, -4)
        self.assertEqual(before.copy(inside), frame.copy(inside))
        main.hover_control(None)
        self.assertEqual(before, main.grab(picture).toImage())

    def check_fullscreen(self, popup):
        self.assertEqual(popup.windowType(), Qt.WindowType.Window)
        self.assertIs(popup.parentWidget(), self.w)
        wait_for(lambda: popup.isFullScreen() and popup.isVisible())
        # Qt can report fullscreen while Mutter is rejecting a transient dialog.
        # Plain Xvfb has no window manager to apply the requested geometry.
        platform = self.app.platformName()
        if platform == "xcb" and shutil.which("xprop"):
            wm = subprocess.check_output(["xprop", "-root", "_NET_SUPPORTING_WM_CHECK"])
            if b"(WINDOW)" not in wm:
                return
        elif platform != "wayland":
            return
        wait_for(lambda: popup.size() == popup.screen().size())
        QTest.qWait(200)
        self.assertTrue(popup.isFullScreen())
        self.assertEqual(popup.size(), popup.screen().size())
        self.assertFalse(popup.dock_button.isVisible())

    def test_detached_picture_enters_fullscreen_and_only_the_reattach_button_docks(self):
        main = self.open_drawer()
        self.w.s["always_on_top"] = True
        self.w.apply_on_top(self.w)
        modern_vis.select(main, "AVS")
        self.click(main, "Detach")
        popup = main.visual_window
        wait_for(popup.isVisible)
        self.assertNotIn("Drawer:Dock", main.controls)
        self.click(main, "Drawer:Full screen")
        self.assertIs(main.visual_window, popup)
        self.check_fullscreen(popup)
        QTest.keyClick(popup, Qt.Key.Key_Escape)
        wait_for(lambda: not popup.isFullScreen() and popup.dock_button.isVisible())
        QTest.mouseClick(popup.dock_button, Qt.MouseButton.LeftButton)
        self.assertIsNone(main.visual_window)
        self.assertEqual(modern_vis.mode(main), "AVS")

    def test_tray_restore_keeps_the_visualizer_fullscreen(self):
        main = self.open_drawer()
        self.click(main, "Full screen")
        popup = main.visual_window
        self.check_fullscreen(popup)
        with patch.object(self.w, "has_tray", return_value=True):
            self.w.minimize()
            QTest.qWait(250)
            self.assertFalse(popup.isVisible())
            self.w.reveal()
            self.check_fullscreen(popup)
            self.assertIs(main.visual_window, popup)
        QTest.keyClick(popup, Qt.Key.Key_Escape)
        wait_for(lambda: not popup.isFullScreen() and popup.dock_button.isVisible())
        self.assertIsNone(popup.tray_geometry)

    def test_live_aurora_survives_detach_pause_fullscreen_and_docking(self):
        w = self.w
        main = self.open_drawer(806)
        self.click(main, "Drawer:Previous")
        self.assertEqual(modern_vis.mode(main), "Aurora")
        w.start(0)
        wait_for(
            lambda: w.engine.position > 0.1 and main.animation and main.animation.audio.phase > 0
        )
        deck = w.engine.current
        animation = main.animation
        self.click(main, "Detach")
        window = main.visual_window
        first = animation.frame
        wait_for(lambda: animation.frame is not first)
        self.click(main, "Pause")
        wait_for(lambda: w.engine.state == "Paused")
        phase = animation.audio.phase
        self.click(main, "Full screen")
        self.check_fullscreen(window)
        window.grab()
        frozen = animation.frame
        QTest.qWait(VISUAL_MS * 3)
        window.grab()
        self.assertEqual(animation.audio.phase, phase)
        self.assertIs(animation.frame, frozen)
        QTest.keyClick(window, Qt.Key.Key_Escape)
        self.click(main, "Pause")
        wait_for(lambda: animation.audio.phase > phase)
        self.click(main, "Dock")
        self.assertIsNone(main.visual_window)
        self.assertIs(main.animation, animation)
        self.assertIs(w.engine.current, deck)
        w.set_skin("")
        self.assertIsNone(main.animation)

    def test_menu_selection_survives_reload_and_lcd_changes(self):
        main = self.open_drawer()
        with patch.object(self.w, "exec_menu") as show:
            self.click(main, "Drawer:Settings")
            choices = {a.text(): a for a in show.call_args.args[0].actions()}
            self.assertEqual(choices["Full screen"].shortcut().toString(), "F11")
            self.assertIn("F11", main.describe_control("Drawer:Full screen"))
            for name in EFFECTS:
                choices[name].trigger()
                self.assertEqual(modern_vis.mode(main), name)
                self.assertEqual(validate(self.w.s)["modern_effect"], name)
            self.click(main, "Drawer:Preset")
            checked = [a.text() for a in show.call_args.args[0].actions() if a.isChecked()]
            self.assertEqual(checked, [name])
        modern_lcd.select(main, "waveform")
        self.assertEqual(self.w.engine.visual_mode, "preset")
        self.assertEqual(modern_vis.mode(main), name)
        modern_lcd.select(main, "off")
        self.assertEqual(self.w.engine.visual_mode, "spectrum")
        self.w.save()
        main = self.reopen().desk.panels["main"]
        self.assertEqual(modern_vis.mode(main), name)

    def test_all_new_styles_in_fullscreen_share_one_deck(self):
        main = self.open_drawer()
        w = self.w
        w.start(0)
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        modern_vis.select(main, "Pulse Ring")
        QTest.keyClick(main, Qt.Key.Key_F11)
        popup = main.visual_window
        self.check_fullscreen(popup)
        self.assertFalse(popup.dock_button.isVisible())
        for name in EFFECTS:
            with self.subTest(name=name):
                self.assertEqual(modern_vis.mode(main), name)
                popup.grab()
                frame = main.animation.frame
                self.assertFalse(frame.isNull())
                wait_for(lambda frame=frame: main.animation.frame is not frame)
                self.assertIs(deck, w.engine.current)
                self.assertTrue(popup.isFullScreen())
                QTest.keyClick(popup, Qt.Key.Key_Right)
        self.assertEqual(modern_vis.mode(main), "Aurora")
        QTest.keyClick(popup, Qt.Key.Key_Left)
        self.assertEqual(modern_vis.mode(main), "Neon Peaks")
        QTest.keyClick(popup, Qt.Key.Key_Escape)
        wait_for(lambda: not popup.isFullScreen() and popup.dock_button.isVisible())
        QTest.mouseDClick(popup, Qt.MouseButton.LeftButton)
        wait_for(popup.isFullScreen)
        QTest.keyClick(popup, Qt.Key.Key_F11)
        wait_for(lambda: not popup.isFullScreen())
        popup.close()
        self.assertIsNone(main.visual_window)
        self.assertIs(deck, w.engine.current)
        self.assertEqual(modern_vis.mode(main), "Neon Peaks")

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
