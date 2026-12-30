"""Binary fixtures are built here from numeric AVS records, without plug-ins."""

import math
import os
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PyQt6.QtCore import QSize
from PyQt6.QtGui import QImage

import modern_avs

HEADER = b"Nullsoft AVS Preset 0.2\x1a"
WAVE = [int(20000 * math.sin(i / 7)) for i in range(512)]
BANDS = [(i % 7 + 1) / 10 for i in range(48)]


def record(number, *fields):
    payload = struct.pack("<" + "i" * len(fields), *fields)
    return struct.pack("<iI", number, len(payload)) + payload


def plugin(name, payload):
    return struct.pack("<I32sI", 16384, name, len(payload)) + payload


class TestAVSPresets(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "Mișcare.avs"

    def read(self, raw):
        self.path.write_bytes(raw)
        return modern_avs.load(self.path)

    def test_examples_are_binary_round_trips_with_independent_feedback(self):
        self.assertEqual(modern_avs.PRESETS.keys(), modern_avs.EXAMPLES.keys())
        self.assertGreaterEqual(len(modern_avs.PRESETS), 6)
        for name, raw in modern_avs.EXAMPLES.items():
            with self.subTest(preset=name):
                self.assertTrue(raw.startswith(HEADER))
                preset = self.read(raw)
                self.assertEqual(preset, modern_avs.PRESETS[name])
                one, two = modern_avs.Renderer(preset), modern_avs.Renderer(preset)
                for _ in range(8):
                    active = one.render((WAVE, WAVE[::-1]), BANDS, 0.04)
                    quiet = two.render([], [], 0.04)
                self.assertEqual(active.size(), QSize(384, 192))
                self.assertNotEqual(active, quiet)
                saved = active.copy()
                self.assertEqual(active, one.render([], [], 0))
                one.render(WAVE, [], 0.04)
                self.assertEqual(saved, active)

    def test_full_size_presets_retain_feedback_and_timing_after_a_paused_resize(self):
        for name, preset in modern_avs.PRESETS.items():
            with self.subTest(preset=name):
                renderer = modern_avs.Renderer(preset)
                renderer.resize(1920, 1200)
                for _ in range(2):
                    full = renderer.render((WAVE, WAVE[::-1]), BANDS, 0.04)
                    self.assertEqual(full.size(), QSize(1920, 1200))
                small = renderer.resize(351, 157)
                self.assertEqual(small.size(), QSize(351, 157))
                self.assertEqual(renderer.render([], [], 0), small)
                self.assertEqual(renderer.resize(1920, 1200), full)
                self.assertEqual(renderer.frames, 2)
                self.assertNotEqual(renderer.render([], [], 0.04), full)

    def test_strokes_rasterize_at_target_resolution(self):
        preset = self.read(HEADER + b"\x01" + record(0, 34, 1, 0xFF0000))
        renderer = modern_avs.Renderer(preset)
        renderer.resize(1920, 1200)
        frame = renderer.render([0] * 512, [], 0.04)
        self.assertGreater(frame.pixelColor(960, 600).red(), 230)
        self.assertEqual(frame.pixelColor(960, 603).red(), 0)

    def test_additive_trace_does_not_double_brightness_at_sample_joins(self):
        preset = self.read(HEADER + b"\x01" + record(40, -2147418111) + record(0, 34, 1, 0x007788))
        renderer = modern_avs.Renderer(preset)
        renderer.resize(1920, 1200)
        frame = renderer.render([0] * 512, [], 0.04)
        values = [frame.pixelColor(x, 600).blue() for x in range(10, 1910)]
        self.assertLessEqual(max(values) - min(values), 2)

    def test_mirror_preserves_source_and_odd_center_on_both_axes(self):
        for w, h in ((10, 8), (9, 7), (1, 3), (3, 1)):
            original = QImage(w, h, QImage.Format.Format_RGB32)
            for y in range(h):
                for x in range(w):
                    original.setPixel(x, y, 0xFF000000 | (x * 20 << 8) | y * 20)
            for bit in (1, 2, 4, 8):
                with self.subTest(size=(w, h), bit=bit):
                    frame = original.copy()
                    modern_avs._mirror(frame, bit, {}, 1)
                    for y in range(h):
                        for x in range(w):
                            sx, sy = x, y
                            if bit == 4:
                                sx = min(x, w - x - 1)
                            elif bit == 8:
                                sx = max(x, w - x - 1)
                            elif bit == 1:
                                sy = min(y, h - y - 1)
                            else:
                                sy = max(y, h - y - 1)
                            self.assertEqual(frame.pixel(x, y), original.pixel(sx, sy))

    def test_real_legacy_fields_stereo_and_channel_mix(self):
        # A Simple line scope centered vertically, with one red palette entry.
        for channel, y in ((0, 120), (1, 72), (2, 96)):
            raw = b"Nullsoft AVS Preset 0.1\x1a\x01" + record(0, 34 + channel * 4, 1, 0xFF0000)
            preset = self.read(raw)
            self.assertTrue(preset.clear)
            result = modern_avs.Renderer(preset).render(([16384] * 512, [-16384] * 512), [], 0.04)
            self.assertGreater(result.pixelColor(130, y).red(), 100)
            self.assertEqual(result.pixelColor(130, y + 4).red(), 0)
            self.assertEqual(result.pixelColor(130, y).blue(), 0)

    def test_clear_first_frame_and_fade_are_ordered_per_channel(self):
        # A historical APE alias with a numeric payload is a native effect.
        clear = plugin(b"Winamp ClearScreen APE v1", struct.pack("<5I", 1, 0xEE1100, 0, 0, 1))
        comment = struct.pack("<iII", 21, 8, 4) + b"\x80hi\0"
        renderer = modern_avs.Renderer(
            self.read(HEADER + b"\0" + comment + clear + record(3, 8, 0x0F100F))
        )
        a = renderer.render([], [], 0.04)
        b = renderer.render([], [], 0.04)
        self.assertEqual(a.pixelColor(0, 0).name(), "#e61008")
        self.assertEqual(b.pixelColor(0, 0).name(), "#de100f")

    def test_script_effects_external_modules_and_unknown_ids_fail_together(self):
        marker = self.path.with_suffix(".marker")
        ignored = f"open({str(marker)!r},'w')".encode()
        raw = HEADER + b"\0" + record(0, 42, 1, 0x00FFFF) + record(36) + record(43) + record(-2)
        raw += plugin(b"anything.ape", ignored) + record(991)
        with self.assertRaisesRegex(
            ValueError, "SuperScope.*Dynamic Movement.*nested Effect List.*anything.ape.*#991"
        ):
            self.read(raw)
        self.assertFalse(marker.exists())

    def test_truncated_oversized_and_invalid_parameters_never_reach_render(self):
        for raw in (
            b"",
            b"not an AVS file",
            HEADER,
            HEADER + b"\0",
            HEADER + b"\x80",
            HEADER + b"\0" + record(21, 0),
            HEADER + b"\0" + record(0, 42, 2, 1),
            HEADER + b"\0" + record(0, 42, -1),
            HEADER + b"\0" + record(0, 42, 17, *([1] * 17)),
            HEADER + b"\0" + record(0, 42, 1, 1)[:-1],
            HEADER + b"\0" + plugin(b"bad", b"data")[:12],
            HEADER + b"\0" + struct.pack("<II", 6, 0xFFFFFFFF),
            HEADER + b"\0" + record(6, 5),
            HEADER + b"\0" + record(39, 1, 1, 0, 0, 0, 577),
            HEADER + b"\0" + record(17, 1, 0xFFFFFF, 2, 2, 2, 5),
            HEADER + b"\0" + record(27, 1, 1, 1, 0, 0x7F800000),
            HEADER + b"\0" + record(40, -2147418108),
            HEADER + b"\0" + record(37, 1) * 33,
            HEADER + b"\0" + record(3, -1),
        ):
            with self.subTest(raw=raw[:64]), self.assertRaises(ValueError):
                self.read(raw)

    def test_oversize_directory_and_fifo_are_rejected_before_open(self):
        with self.path.open("wb") as file:
            file.truncate(1024 * 1024 + 1)
        pipe = self.path.with_suffix(".fifo")
        os.mkfifo(pipe)
        with patch("builtins.open", side_effect=AssertionError("unexpected file open")):
            for path in (self.path, pipe, self.path.parent):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    modern_avs.load(path)

    def test_older_payloads_omit_optional_fields_and_support_all_native_filters(self):
        extra = [
            record(0, 11, 1, 0xFF0000),
            record(0, 72, 1, 0xFF0000),
            record(5, 0x102030, 0, 1),
            record(6, 3),
            record(17, 1, 0x00FFFF),
            record(26, 1, 8, 1, 1, 2),
            record(27, 1, 0xFFFFFF),
            record(30, 1, 42),
            record(37, 1),
            record(39, 1, 0xFF00FF),
            record(44, 0),
            record(44, 1),
        ]
        for value in extra:
            with self.subTest(effect=value[:4]):
                renderer = modern_avs.Renderer(
                    self.read(HEADER + b"\0" + record(14, 40, 1, 0x00FFAA) + value)
                )
                for _ in range(3):
                    self.assertFalse(renderer.render(WAVE, (BANDS, BANDS[::-1]), 0.04).isNull())
