"""Preset compatibility, playback isolation and local file round trips."""

import math
import os
import tempfile
import unittest
from array import array
from pathlib import Path
from unittest.mock import patch

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QMenu

import modern_milk as milk
import modern_presets as presets
import modern_vis
from media import DEMO, Deck
from modern_menus import _view
from skin import MODERN
from state import validate
from test_linuxwinamp import WindowCase, wait_for


class TestMilkDrop(unittest.TestCase):
    def test_examples_are_regular_files_with_audio_driven_feedback(self):
        wave = ([6000, -8000] * 80, [11000, 3000] * 80)
        with tempfile.TemporaryDirectory() as home:
            for name, data in milk.EXAMPLES.items():
                with self.subTest(name=name):
                    path = Path(home) / (name + ".milk")
                    path.write_bytes(data)
                    renderer = milk.Renderer(milk.load(path))
                    quiet = milk.Renderer(milk.PRESETS[name])
                    first = renderer.render(wave, [0.5] * 48, 0.04)
                    self.assertFalse(first.isNull())
                    self.assertNotEqual(first, quiet.render(([], []), [0.0] * 48, 0.04))
                    second = renderer.render(wave, [0.5] * 48, 0.04)
                    self.assertNotEqual(first, second)
                    self.assertEqual(renderer.frame_no, 2)

    def test_equations_order_registers_and_finite_results(self):
        example = b"""[preset00]
nWaveMode=6
fDecay=0.9
per_frame_init_1=q1=4;
per_frame_2=wave_r=if(above(q1,5),.9,.2); arbitrary=pow(-1,0.5);
per_frame_1=q1=q1+1; rot=.1*sin(time); q3=1/0;
per_pixel_1=zoom=1+.1*rad;
"""
        obj = milk.Renderer(milk.parse(example))
        for expected in (0.2, 0.9):
            obj.render(([], []), [0] * 48, 0.04)
            self.assertEqual(obj.env["wave_r"], expected)
            self.assertEqual(obj.env["q3"], 0)
            self.assertEqual(obj.env["arbitrary"], 0)
            self.assertAlmostEqual(obj.env["rot"], 0.1 * math.sin(obj.time))
        self.assertAlmostEqual(obj.vertex["zoom"], 1.1)

    def test_per_pixel_radius_stays_bounded_across_feedback_frames(self):
        for radius, zoom, exponent in ((1e6, 2, 4), (-1e6, 0.5, 0.1)):
            body = f"[preset00]\nzoom={zoom}\nzoomexp={exponent}\nper_pixel_1=rad={radius};"
            obj = milk.Renderer(milk.parse(body.encode()))
            for _ in range(2):
                image = obj.render(([], []), [0] * 48, 0.04)
                self.assertFalse(image.isNull())

    def test_all_standard_wave_modes_render_with_volume_and_borders(self):
        for i in range(8):
            body = f"""[preset00]
nWaveMode={i}
wave_x=.4
wave_y=.55
bWaveThick=1
bWaveDots={i % 2}
bModWaveAlphaByVolume=1
bMaximizeWaveColor=1
ob_size=.02
ob_r=1
ob_a=.7
"""
            r = milk.Renderer(milk.parse(body.encode()))
            frame = r.render(([987, 987], [-111, -102]), [0.5] * 48, 0.04)
            self.assertGreater(frame.pixelColor(1, 1).red(), 100)
            self.assertEqual(r.env["wave_mode"], i)

    def test_unsupported_features_and_bad_files_are_rejected_before_render(self):
        for extra in (
            b"PSVERSION=2",
            b"shapecode_2_enabled=1",
            b"wavecode_0_enabled=1",
            b"warp_1=shader_body",
            b"wave_g=NaN",
            b"per_frame_1=q1=unavailable(1);",
            b"per_frame_1=q1=2.3.4;",
            b"per_frame_1=q1=1+" + b"1+" * 340 + b"2;",
            b"per_pixel_1=" + b"zoom=1.1;" * 85,
            b"per_frame_1=x=(1,2);",
            b"[preset01]",
        ):
            with self.subTest(case=extra[:50]), self.assertRaises(ValueError):
                milk.parse(b"[preset00]\nfDecay=0.9\n" + extra)
        with tempfile.TemporaryDirectory() as home:
            path = Path(home) / "invalid.milk"
            path.write_bytes(b" " * (milk.MAX_FILE + 1))
            with self.assertRaises(ValueError):
                milk.load(path)
            path.unlink()
            os.mkfifo(path)
            with self.assertRaises(ValueError):
                milk.load(path)

    def test_stereo_frame_keeps_channels_and_is_bounded(self):
        values = memoryview(array("f", [-1.0, 0.5] * 1920))
        left, right = Deck.stereo_wave(values)
        self.assertLessEqual(len(left), 512)
        self.assertEqual(len(left), len(right))
        self.assertEqual(set(left), {-32768})
        self.assertEqual(set(right), {16384})

    def test_invalid_visual_preferences_fall_back_to_the_analyzer(self):
        state = validate(
            {
                "modern_effect": "absent",
                "modern_recent": [
                    3,
                    "/tmp/example.milk",
                    "/tmp/example.milk",
                    "x.avs",
                    "/tmp/b.png",
                    None,
                ],
            }
        )
        self.assertEqual(state["modern_effect"], "Spectrum")
        self.assertEqual(state["modern_recent"], ["/tmp/example.milk"])


class TestVisualPresets(WindowCase):
    def open(self):
        w = self.w
        w.s.update(skin_panels=[], skin_scale=100, modern_visual=False)
        w.queue[:] = [DEMO]
        w.refresh()
        w.set_skin(MODERN)
        self.app.processEvents()
        main = w.desk.panels["main"]
        main.grab()
        return main

    def test_menus_and_two_real_format_round_trips(self):
        main = self.open()
        for engine, module in presets.ENGINES.items():
            name = next(iter(module.EXAMPLES))
            menu = QMenu(self.w)
            _view(main, menu)
            modes = menu.actions()[3].menu()
            sub = next(item.menu() for item in modes.actions() if item.text() == engine)
            sub.actions()[0].trigger()
            self.assertTrue(main.expanded)
            self.assertEqual(modern_vis.mode(main), engine)
            self.assertEqual(main.preset_view.key, (engine, name))
            custom = self.root / ("Viz & " + name + presets.EXT[engine])
            with patch(
                "modern_presets.QFileDialog.getSaveFileName", return_value=(str(custom), "")
            ):
                presets.export(main, engine, name)
            self.assertEqual(custom.read_bytes(), module.EXAMPLES[name])
            with patch(
                "modern_presets.QFileDialog.getOpenFileName", return_value=(str(custom), "")
            ):
                presets.open_preset(main, engine)
            self.assertEqual(main.preset_view.key, (engine, str(custom)))
            self.assertIn(str(custom), self.w.s["modern_recent"])
            self.assertIn(custom.stem, presets.caption(main))
            old = main.preset_view
            invalid = custom.with_name("unsupported" + custom.suffix)
            invalid.write_bytes(b"invalid")
            with patch.object(self.w, "error") as warning:
                self.assertFalse(presets.activate(main, engine, str(invalid)))
                warning.assert_called_once()
            self.assertIs(main.preset_view, old)
            self.assertNotIn(str(invalid), self.w.s["modern_recent"])
            presets.forget(main, engine)
            main.grab()
            self.assertEqual(main.preset_view.key, (engine, name))
            self.assertTrue(custom.exists())

    def test_switching_inline_fullscreen_and_lcd_keeps_the_same_deck(self):
        w = self.w
        main = self.open()
        w.start(0)
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        for engine, module in presets.ENGINES.items():
            names = list(module.EXAMPLES)
            presets.activate(main, engine, names[0])
            self.assertEqual(w.engine.visual_mode, "preset")
            wait_for(lambda: getattr(main, "preset_wave", None) and max(w.scope.data) > 0)
            self.assertTrue(deck.wave_probe)
            self.assertTrue(deck.analyzer.props.post_messages)
            self.assertEqual(len(main.preset_wave), 2)
            self.assertGreater(len(main.preset_wave[0]), 0)
            main.grab()
            self.assertFalse(main.preset_view.frame.isNull())
            modern_vis.step(main, 1)
            self.assertEqual(presets.current(main, engine), names[1])
            modern_vis.fullscreen(main)
            popup = main.visual_window
            # On X11 the fullscreen state can arrive after the initial map.
            wait_for(lambda popup=popup: popup.isVisible() and popup.isFullScreen())
            QTest.keyClick(popup, Qt.Key.Key_Left)
            self.assertEqual(presets.current(main, engine), names[0])
            QTest.keyClick(popup, Qt.Key.Key_R)
            self.assertTrue(main.random_vis.isActive())
            self.assertNotEqual(presets.current(main, engine), names[0])
            QTest.keyClick(popup, Qt.Key.Key_R)
            self.assertIsNone(main.random_vis)
            QTest.keyClick(popup, Qt.Key.Key_Escape)
            wait_for(lambda popup=popup: popup.isVisible() and not popup.isFullScreen())
            self.assertIs(main.visual_window, popup)
            w.toggle()
            wait_for(lambda: w.engine.state == "Paused")
            popup.grab()
            view = main.preset_view
            frozen, last = view.renderer.source, view.last
            QTest.qWait(120)
            popup.grab()
            # A compositor may deliver the post-fullscreen size after pause.
            # The output can resize, but no new audio or feedback may advance.
            self.assertIs(view, main.preset_view)
            self.assertIs(frozen, view.renderer.source)
            self.assertEqual(last, view.last)
            cached = view.frame
            popup.grab()
            self.assertIs(cached, view.frame)
            w.toggle()
            wait_for(lambda: w.engine.state == "Playing")
            popup.close()
            main.toggle_drawer()
            # The compositor can withhold the player's surface until after
            # the full-screen window is unmapped. Verify analysis resumes.
            wait_for(w.player_visible)
            self.assertEqual(w.engine.visual_mode, "spectrum")
            self.assertIsNone(deck.wave_probe)
            self.assertIs(w.engine.current, deck)
        modern_vis.select(main, "Spectrum")
        self.assertIsNone(main.preset_view)

    def test_hidden_and_video_stop_preset_audio_but_leave_the_lcd_available(self):
        w = self.w
        main = self.open()
        w.start(0)
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        presets.activate(main, "MilkDrop", "Orchid")
        wait_for(lambda: w.engine.visual_mode == "preset")
        modern_vis.show_video(main, True)
        self.assertEqual(w.engine.visual_mode, "spectrum")
        modern_vis.detach(main)
        wait_for(lambda: w.engine.visual_mode == "preset")
        modern_vis.step(main, 1)
        self.assertTrue(main.video_page)
        self.assertNotEqual(presets.current(main, "MilkDrop"), "Orchid")
        main.visual_window.close()
        self.assertEqual(w.engine.visual_mode, "spectrum")
        modern_vis.show_video(main, False)
        self.assertEqual(w.engine.visual_mode, "preset")
        w.hide()
        wait_for(lambda: w.engine.visual_mode is None)
        self.assertIsNone(deck.wave_probe)
        w.show()
        wait_for(lambda: w.engine.visual_mode == "preset")
        self.assertIs(w.engine.current, deck)
        modern_vis.select(main, "Waveform")
        self.assertEqual(w.engine.visual_mode, "waveform")
        self.assertFalse(deck.analyzer.props.post_messages)

    def test_last_preset_survives_restart_and_missing_file_uses_a_builtin(self):
        main = self.open()
        source = self.root / "manual.milk"
        source.write_bytes(milk.EXAMPLES["Orchid"])
        self.assertTrue(presets.activate(main, "MilkDrop", str(source)))
        w = self.reopen()
        panel = w.desk.panels["main"]
        panel.grab()
        self.assertEqual(panel.preset_view.key, ("MilkDrop", str(source)))
        source.unlink()
        w = self.reopen()
        panel = w.desk.panels["main"]
        panel.grab()
        self.assertEqual(panel.preset_view.key, ("MilkDrop", next(iter(milk.PRESETS))))
        self.assertEqual(w.s["modern_milk"], "")
