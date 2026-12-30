"""MilkDrop output pixels, sample coverage and paused resize behavior."""

import math
import unittest

from PyQt6.QtCore import QSize, Qt

from modern_milk import H, Renderer, W, parse

QUIET = ([], [])
BANDS = [0.35] * 48


def renderer(settings):
    return Renderer(parse(("[preset00]\n" + settings).encode()))


class TestMilkQuality(unittest.TestCase):
    def test_ring_and_mesh_use_physical_aspect_in_landscape_and_portrait(self):
        for width, height in ((1920, 1200), (331, 747), (3840, 2160), (5120, 1440)):
            with self.subTest(width=width, height=height):
                obj = renderer("nWaveMode=0\nper_pixel_1=rot=ang*.001;")
                self.assertTrue(obj.resize(width, height).isNull())
                frame = obj.render(QUIET, BANDS, 0.04)
                self.assertEqual(frame.size(), QSize(width, height))
                self.assertEqual(obj.env["pixelsx"], width)
                self.assertEqual(obj.env["pixelsy"], height)
                self.assertAlmostEqual(obj.env["aspectx"] / obj.env["aspecty"], width / height)
                x, y = width // 2, height // 2
                radius = 0.23 * min(width, height)
                right = max(range(x, width), key=lambda i: frame.pixelColor(i, y).red())
                bottom = max(range(y, height), key=lambda i: frame.pixelColor(x, i).red())
                self.assertAlmostEqual(right - x, radius, delta=2)
                self.assertAlmostEqual(bottom - y, radius, delta=2)
                obj.render(QUIET, BANDS, 0.04)
                self.assertAlmostEqual(obj.vertex["rad"], 1.0)
                self.assertAlmostEqual(obj.vertex["ang"], math.atan2(height, width), delta=0.002)

    def test_resize_preserves_feedback_registers_and_exact_paused_frame(self):
        obj = renderer(
            "nWaveMode=0\nfDecay=.95\nper_frame_init_1=q1=1;\n"
            "per_frame_1=q1=q1+1;wave_a=equal(frame,0);"
        )
        first = obj.render(QUIET, BANDS, 0.04)
        self.assertEqual(first.size(), QSize(W, H))
        state = obj.env.copy(), obj.avg.copy(), obj.frame_no, obj.time
        for width, height in ((1920, 1200), (310, 700), (257, 99)):
            frame = obj.resize(width, height)
            self.assertEqual(frame.size(), QSize(width, height))
            self.assertIs(obj.resize(width, height), frame)
            self.assertEqual((obj.env, obj.avg, obj.frame_no, obj.time), state)
        self.assertIs(obj.resize(W, H), first)
        obj.resize(1920, 1200)
        second = obj.render(QUIET, BANDS, 0.04)
        self.assertEqual(obj.env["wave_a"], 0)
        self.assertGreater(max(second.pixelColor(i, 600).red() for i in range(1920)), 30)
        self.assertEqual(obj.env["q1"], 3)
        self.assertEqual(obj.frame_no, 2)

    def test_full_capture_preserves_odd_samples_and_short_buffers_interpolate(self):
        wave = [0] * 512
        wave[255] = 16384
        obj = renderer("nWaveMode=4\nfDecay=0")
        obj.resize(1533, 900)
        frame = obj.render((wave, wave), BANDS, 0.04)
        # Sample 255 falls between the old 256 nearest-neighbor lookups.
        self.assertGreater(max(frame.pixelColor(x, 615).red() for x in range(760, 771)), 120)
        ramp = [-16384, 16384]
        frame = obj.render((ramp, ramp), BANDS, 0.04)
        self.assertGreater(frame.pixelColor(766, 450).red(), 100)
        self.assertEqual(frame.pixelColor(766, 270).red(), 0)

    def test_odd_feedback_mesh_covers_last_row_and_column(self):
        obj = renderer("nWaveMode=0\nfWaveAlpha=0\nfDecay=1\nper_pixel_1=zoom=1;")
        obj.resize(1003, 689)
        first = obj.render(QUIET, BANDS, 0.04)
        first.fill(Qt.GlobalColor.white)
        second = obj.render(QUIET, BANDS, 0.04)
        for x, y in ((0, 0), (1002, 0), (0, 688), (1002, 688), (501, 344)):
            self.assertEqual(second.pixelColor(x, y).red(), 255)
