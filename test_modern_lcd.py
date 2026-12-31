"""Integration checks for the Modern analyzer and stereo display."""

from array import array
from unittest.mock import patch

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

import modern_lcd
from languages import LANGS
from media import DEMO, Deck
from skin import MODERN
from state import valid_layout
from test_linxamp import WindowCase, wait_for


class TestModernLCD(WindowCase):
    def open(self, width=354, expanded=False):
        w = self.w
        w.s.update(skin_scale=125, modern_width=width, modern_visual=expanded, skin_panels=[])
        w.queue[:] = [DEMO]
        w.refresh()
        w.set_skin(MODERN)
        self.app.processEvents()
        main = w.desk.panels["main"]
        main.grab()
        return main

    def click(self, main, key, button=Qt.MouseButton.LeftButton):
        main.grab()
        point = main.controls[key][0].center()
        self.assertEqual(main.hit(point), key)
        QTest.mouseClick(main, button, pos=point * main.scale)
        self.app.processEvents()

    def test_cycle_during_playback_and_release_probe_on_disable(self):
        w = self.w
        main = self.open()
        self.assertEqual(modern_lcd.mode(main), "spectrum")
        w.start(0)
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        for mode in ("waveform", "vu", "off", "spectrum"):
            self.click(main, "LCD")
            self.assertEqual(modern_lcd.mode(main), mode)
            self.assertIs(deck, w.engine.current)
            self.assertEqual(w.engine.stereo_meter, mode == "vu")
            self.assertEqual(bool(deck.wave_probe), mode in ("waveform", "vu"))
            self.assertEqual(deck.analyzer.props.post_messages, mode == "spectrum")
            if mode == "vu":
                wait_for(lambda: min(w.scope.levels) > 0)
                w.option("balance", 100)
                wait_for(lambda: w.scope.levels[0] == 0 and w.scope.levels[1] > 0)
                w.option("mute", True)
                wait_for(lambda: w.scope.levels == (0, 0))
            if mode == "off":
                self.assertIsNone(w.engine.visual_mode)
        w.engine.stop()
        self.assertEqual(w.scope.held_levels, (0, 0))

    def test_stereo_channels_do_not_cancel_and_peaks_decay(self):
        s = self.w.scope
        samples = memoryview(array("f", [-0.75, 0.75, 0, 0, 0.2, -0.2]))
        s.stereo(*Deck.stereo_peaks(samples))
        self.assertEqual(s.levels, (0.75, 0.75))
        s.stereo(0, 1)
        self.assertGreater(s.held_levels[0], 0)
        self.assertLess(s.held_levels[0], 0.75)
        self.assertEqual(s.held_levels[1], 1)
        self.assertEqual(Deck.stereo_peaks([-2, 0, 1, -0.25]), (1, 0.25))

    def test_right_click_choices_and_persistence(self):
        w = self.w
        main = self.open(expanded=True)
        with patch.object(w, "exec_menu") as show:
            self.click(main, "LCD", Qt.MouseButton.RightButton)
            actions = {a.text(): a for a in show.call_args.args[0].actions()}
            self.assertTrue(actions["Spectrum Analyzer"].isChecked())
            actions["VU Meter"].trigger()
            options = {a.text(): a for a in actions["Spectrum Analyzer Options"].menu().actions()}
            options["Show Peaks"].trigger()
            options["Thin"].trigger()
            self.assertTrue(w.engine.stereo_meter)
            self.assertEqual(w.engine.visual_mode, "spectrum")
            saved = valid_layout(w.s)
            self.assertEqual(saved["modern_lcd"], "vu")
            self.assertFalse(saved["modern_peaks"])
            self.assertTrue(saved["modern_thin"])
            self.assertEqual(valid_layout({"modern_lcd": "broken"})["modern_lcd"], "sync")
            for lang in LANGS:
                w.s["lang"] = lang
                self.assertIn("→", main.describe_control("LCD"))
                self.assertTrue(main.describe_control("Beat"))
            w.s["lang"] = "en"
        self.click(main, "LCD")
        self.assertFalse(w.engine.stereo_meter)
        self.assertEqual(w.engine.visual_mode, "spectrum")
        main.toggle_drawer()
        self.assertIsNone(w.engine.visual_mode)

    def test_wide_beat_threshold_and_live_waveform_share_one_probe(self):
        w = self.w
        main = self.open(529)
        self.assertNotIn("Beat", main.controls)
        w.desk.change("modern_width", 530)
        main.grab()
        self.assertLess(main.fields["beat"].right(), main.fields["spectrum"].left())
        self.assertTrue(w.engine.stereo_meter)
        self.click(main, "LCD")
        w.start(0)
        wait_for(lambda: min(w.scope.levels) > 0 and len(w.scope.wave))
        deck = w.engine.current
        probe = deck.wave_probe
        self.click(main, "Beat")
        self.assertFalse(w.engine.stereo_meter)
        self.assertEqual(probe, deck.wave_probe)
        self.click(main, "Beat")
        self.assertTrue(w.engine.stereo_meter)
        self.assertEqual(probe, deck.wave_probe)
        w.desk.change("modern_width", 354)
        main.grab()
        self.assertNotIn("Beat", main.fields)
        self.assertFalse(w.engine.stereo_meter)
        self.assertEqual(w.engine.visual_mode, "waveform")

    def test_stereo_display_suspends_while_hidden_and_resumes_on_restore(self):
        w = self.w
        main = self.open()
        modern_lcd.select(main, "vu")
        w.start(0)
        wait_for(lambda: w.engine.stereo_meter and max(w.scope.levels) > 0)
        deck = w.engine.current
        w.hide()
        wait_for(lambda: not w.engine.stereo_meter)
        self.assertIsNone(deck.wave_probe)
        w.show()
        wait_for(lambda: deck.wave_probe and w.engine.stereo_meter)
        self.assertIs(w.engine.current, deck)

    def test_live_decay_settings_and_scope_styles_survive_restart(self):
        main = self.open()
        w = self.w

        def entries(menu):
            return {a.text(): a for a in menu.actions() if not a.isSeparator()}

        with patch.object(w, "exec_menu") as show:
            self.click(main, "LCD", Qt.MouseButton.RightButton)
            actions = entries(show.call_args.args[0])
            bands = entries(actions["Spectrum Analyzer Options"].menu())
            vu = entries(actions["VU Meter Options"].menu())
            scope = entries(actions["Oscilloscope Options"].menu())
            for options, label, default, chosen in (
                (bands, "Peak falloff speed", "Moderate", "Slow"),
                (bands, "Analyzer falloff speed", "Fast", "Slower"),
                (vu, "Peak falloff speed", "Moderate", "Faster"),
            ):
                speeds = entries(options[label].menu())
                self.assertEqual(len(speeds), 5)
                self.assertTrue(speeds[default].isChecked())
                speeds[chosen].trigger()
            vu["Show VU Peaks"].trigger()
            vu["Smooth VU Peak Falloff"].trigger()
            scope["Solid"].trigger()
            for lang in LANGS:
                w.s["lang"] = lang
                modern_lcd.menu(main)
                self.assertEqual(len(modern_lcd._OPTIONS[lang].split("|")), 17)
            w.s["lang"] = "en"
        w = self.reopen()
        for key, value in {
            "modern_analyzer_falloff": 0,
            "modern_peak_falloff": 1,
            "modern_vu_falloff": 4,
            "modern_scope_style": "solid",
            "modern_vu_peaks": False,
            "modern_vu_smooth": False,
        }.items():
            self.assertEqual(w.s[key], value)
        defaults = valid_layout({})
        for key in ("modern_analyzer_falloff", "modern_peak_falloff", "modern_vu_falloff"):
            for invalid in (-1, 5, "1", True):
                self.assertEqual(valid_layout({key: invalid})[key], defaults[key])
        self.assertEqual(
            valid_layout({"modern_scope_style": "broken"})["modern_scope_style"], "lines"
        )

    def test_five_falloff_speeds_are_independent_and_smoothing_accelerates(self):
        self.open()
        w, scope = self.w, self.w.scope
        peaks, bands, stereo = [], [], []
        for speed in range(5):
            w.s.update(
                modern_analyzer_falloff=speed,
                modern_peak_falloff=speed,
                modern_vu_falloff=speed,
                modern_vu_smooth=False,
            )
            scope.clear()
            scope.receive([0] * 257, [])
            scope.receive([], [])
            bands.append(scope.data[0])
            scope.data = [0] * 48
            scope.held_bands = [1] * 48
            scope.receive([], [])
            peaks.append(scope.held_bands[0])
            scope.stereo(1, 1)
            scope.stereo(0, 1)
            stereo.append(scope.held_levels[0])
            self.assertEqual(scope.held_levels[1], 1)
        for levels in (peaks, bands, stereo):
            self.assertEqual(sorted(set(levels), reverse=True), levels)
        w.s["modern_vu_smooth"] = True
        scope.stereo(1, 1)
        scope.stereo(0, 1)
        first = scope.held_levels[0]
        self.assertGreater(first, stereo[-1])
        scope.stereo(0, 1)
        self.assertGreater(first - scope.held_levels[0], 1 - first)
        scope.clear()
        self.assertEqual(scope.vu_speed, [0, 0])
        w.set_skin("")
        scope.receive([0] * 257, [])
        scope.receive([], [])
        self.assertAlmostEqual(scope.data[0], 0.93)

    def test_dots_lines_fill_and_separate_vu_peaks_change_rendering(self):
        main = self.open()
        w = self.w
        modern_lcd.select(main, "waveform")
        scope = w.scope
        scope.live = True
        scope.wave = array("h", [16000, 6000, 25000, -12000, -24500, -4000] * 12)
        images = []
        for style in ("dots", "lines", "solid"):
            w.s["modern_scope_style"] = style
            current = main.grab().toImage().copy(main.fields["spectrum"])
            self.assertNotIn(current, images)
            images.append(current)
        w.s.update(modern_lcd="vu", modern_peaks=False, modern_vu_peaks=True)
        scope.levels = (0.2, 0.5)
        scope.held_levels = (0.7, 0.9)
        peaks = main.grab().toImage().copy(main.fields["spectrum"])
        w.s["modern_vu_peaks"] = False
        self.assertNotEqual(peaks, main.grab().toImage().copy(main.fields["spectrum"]))

    def test_ctrl_alt_shift_click_mirrors_the_vu_without_switching_modes(self):
        main = self.open()
        modern_lcd.select(main, "vu")
        self.w.scope.live = True
        self.w.scope.levels = (0.25, 0.5)
        # Mouse release leaves the pointer on the display. Compare both
        # channel layouts with the same hover outline.
        main.hover_control("LCD")
        image = main.grab().toImage().copy(main.fields["spectrum"])
        key = Qt.KeyboardModifier
        modifiers = key.ControlModifier | key.AltModifier | key.ShiftModifier
        position = main.controls["LCD"][0].center() * main.scale
        for reverse in (True, False):
            QTest.mouseClick(main, Qt.MouseButton.LeftButton, modifiers, position)
            self.assertEqual(modern_lcd.mode(main), "vu")
            current = main.grab().toImage().copy(main.fields["spectrum"])
            self.assertEqual(current != image, reverse)
