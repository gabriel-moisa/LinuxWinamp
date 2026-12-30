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
from test_linuxwinamp import WindowCase, wait_for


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
            actions["Show Peaks"].trigger()
            actions["Thin Bands"].trigger()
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
