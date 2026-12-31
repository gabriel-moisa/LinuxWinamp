"""Small original presets covering the supported numeric layer formats."""

import math
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PyQt6.QtCore import QSize

import modern_avs as avs
import modern_milk as milk
import modern_presets as presets

WAVE = tuple([int(12500 * math.sin(i / 12 + phase)) for i in range(512)] for phase in (0, 0.5))
BANDS = [0.26] * 25 + [0.8] * 23
CLEAR = (25, 1, 0xFFFFFF, 0, 0, 0)
EMPTY = ([], [])


def custom(text):
    return milk.Renderer(milk.parse(("[preset00]\nfWaveAlpha=0\n" + text).encode()))


def chain(*records):
    return avs.Renderer(avs._parse(avs._example(*records)))


class TestMilkLayers(unittest.TestCase):
    def test_two_instances_stay_independent_of_global_registers(self):
        obj = custom("""
per_frame_1=q1=.25;t1=7;
shapecode_0_enabled=1
shapecode_0_sides=8
shapecode_0_rad=.34
shapecode_0_num_inst=2
shapecode_0_g=0
shapecode_0_b=0
shapecode_0_a2=.05
shape_0_init1=t1=.125;
shape_0_per_frame1=x=q1+instance*.5;q1=0;y=t1*4;
""")
        obj.resize(600, 300)
        frame = obj.render(EMPTY, [], 0.04)
        self.assertEqual(frame.pixelColor(300, 150).red(), 0)
        for x in (150, 450):
            self.assertGreater(frame.pixelColor(x, 150).red(), 235)
            self.assertLess(frame.pixelColor(x, 150).blue(), 25)
            self.assertLess(frame.pixelColor(x + 43, 150).red(), 100)
        self.assertEqual(obj.env["q1"], 0.25)
        self.assertEqual(obj.layers[0].env["t1"], 0.125)
        self.assertEqual(obj.resize(300, 600).size(), QSize(300, 600))

    def test_stereo_channels_per_point_color_and_spectrum(self):
        values = """wavecode_3_enabled=1
wavecode_3_samples=3
wavecode_3_bUseDots=1
wavecode_3_bDrawThick=1
wave_3_per_frame1=t1=.25;
wave_3_per_point1=x=t1+sample*.5;y=.5+value1*.25-value2*.25;
wave_3_per_point2=r=1-sample;g=0;b=sample;t2=t1;
"""
        obj = custom(values)
        obj.resize(240, 120)
        frame = obj.render(([16384], [-16384]), BANDS, 0.04)
        self.assertGreater(frame.pixelColor(60, 30).red(), 100)
        self.assertGreater(frame.pixelColor(180, 30).blue(), 100)
        self.assertEqual(frame.pixelColor(60, 60).red(), 0)
        self.assertNotIn("t2", obj.layers[0].env)
        spectral = custom(values + "wavecode_3_bSpectrum=1\n")
        spectral.render(EMPTY, BANDS, 0.04)
        self.assertAlmostEqual(spectral.layers[0].point_env["value1"], 0.8)

    def test_progress_during_timed_browsing_freezes_on_pause(self):
        obj = custom("per_frame_1=q1=progress;")
        display = presets.Display("MilkDrop", "timed", obj)
        engine = SimpleNamespace(state="Playing", visual_mode="preset")
        w = SimpleNamespace(engine=engine, scope=SimpleNamespace(data=BANDS))
        panel = SimpleNamespace(
            w=w, preset_wave=WAVE, random_vis=SimpleNamespace(interval=lambda: 15000)
        )
        with patch("modern_presets.monotonic", side_effect=[100, 100.04, 130]):
            display.image(panel, 400, 200)
            display.image(panel, 400, 200)
            progress = obj.env["q1"]
            self.assertGreater(progress, 0)
            engine.state = "Paused"
            display.image(panel, 400, 200)
            self.assertEqual(obj.env["q1"], progress)

    def test_reject_unsafe_broken_and_excessive_layers_before_render(self):
        wave = "wavecode_0_enabled=1\nwavecode_0_samples=256\n"
        shape = "shapecode_2_enabled=1\nshapecode_2_sides=6\n"
        for text in (
            wave + "wave_0_per_point1=x=unavailable(1);",
            wave + "wave_0_per_point1=x=math.sin(y);",
            wave + "wave_0_per_point1=" + "x=x+1;" * 60,
            wave + "wavecode_0_samples=100000",
            wave + "wavecode_0_smoothing=nan",
            "wavecode_5_enabled=1",
            shape + "shapecode_2_textured=1",
            shape + "shape_2_per_frame1=textured=1;",
            shape + "shapecode_2_num_inst=64",
            shape + "shapecode_2_sides=101",
            shape + "shape_2_per_point1=x=1;",
        ):
            with self.subTest(case=text[:100]), self.assertRaises(ValueError):
                custom(text)
        off = custom("wavecode_3_enabled=0\nwave_3_per_point1=x=unsupported(1);")
        self.assertFalse(off.layers)


class TestAVSLayers(unittest.TestCase):
    def test_five_color_effects_are_reactive_and_history_is_bounded(self):
        for kind in (1, 19):
            with self.subTest(kind=kind):
                effect = (kind, -15, 0x16339A, 0x12AABC, 0xFFAA44, 0xFFBB55, 0xFF3377, 15, 32)
                active = chain(effect)
                quiet = chain(effect)
                self.assertNotEqual(active.render(WAVE, BANDS, 0.04), quiet.render(EMPTY, [], 0.04))
                for _ in range(35):
                    active.render(WAVE, BANDS, 0.04)
                self.assertEqual(len(active.states[0]["history"]), 32)

    def test_interleave_mask_and_bass_pulse(self):
        obj = chain(CLEAR, (23, 1, 0, 1, 0xFF0000, 0, 0, 1, 0, 4, 8))
        first = obj.render(EMPTY, [], 0.04)
        self.assertEqual(first.pixelColor(20, 0).green(), 0)
        self.assertEqual(first.pixelColor(20, 1).green(), 255)
        beat = obj.render(WAVE, BANDS, 0.04)
        self.assertEqual(beat.pixelColor(20, 1).green(), 0)
        self.assertEqual(beat.pixelColor(20, 4).green(), 255)

    def test_static_and_moving_grain_and_invalid_sizes(self):
        for static in (0, 1):
            obj = chain(CLEAR, (24, 1, 0, 0, 100, static))
            frame = obj.render(EMPTY, [], 0.04)
            self.assertNotEqual(frame, chain(CLEAR).render(EMPTY, [], 0.04))
            self.assertEqual(frame == obj.render(EMPTY, [], 0.04), bool(static))
        for bad in ((24, 1, 0, 0, 101), (23, 1, 1000000), (19,) + (1,) * 10):
            with self.subTest(effect=bad), self.assertRaises(ValueError):
                chain(bad)
