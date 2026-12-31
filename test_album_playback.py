"""Measure the actual output frames and timing at gapless track boundaries."""

import math
import subprocess
import wave
from array import array
from unittest.mock import patch

from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QCheckBox, QComboBox, QFormLayout, QSpinBox

from album_playback import Album
from audio_preferences import audio_controls
from media import Deck, Gst
from test_linxamp import WindowCase, wait_for


def write_track(path, start, length, rate):
    pcm = array("h")
    for i in range(start, start + length):
        pcm.extend((round(9000 * math.sin(0.042 * i)), round(6000 * math.cos(0.084 * i))))
    with wave.open(str(path), "wb") as target:
        target.setparams((2, 2, rate, 0, "NONE", ""))
        target.writeframes(pcm.tobytes())
    return pcm


class Output:
    """Tap samples after the limiter and volume, with the sink's running clock."""

    def __init__(self):
        self.samples = array("f")
        self.timestamps = []
        self.segment = None

    def attach(self, deck):
        pad = deck.audio.get_by_name("test-output").get_static_pad("sink")
        pad.add_probe(Gst.PadProbeType.EVENT_DOWNSTREAM, self.event)
        pad.add_probe(Gst.PadProbeType.BUFFER, self.buffer)

    def event(self, pad, info):
        event = info.get_event()
        if event.type == Gst.EventType.SEGMENT:
            self.segment = event.parse_segment().copy()
        return Gst.PadProbeReturn.OK

    def buffer(self, pad, info):
        buf = info.get_buffer()
        pts = self.segment.to_running_time(Gst.Format.TIME, buf.pts)
        self.timestamps.append((pts, len(self.samples) // 2))
        self.samples.frombytes(buf.extract_dup(0, buf.get_size()))
        return Gst.PadProbeReturn.OK


class TestAlbum(WindowCase):
    def setUp(self):
        super().setUp()
        w = self.w
        self.errors = []
        w.error = self.errors.append
        w.s.update(volume=100, enabled=False, gapless=True, fade=0, repeat="None")
        self.output = Output()
        self.decks = []
        create = Deck.__init__

        def tapped(deck, *args, **kwargs):
            create(deck, *args, **kwargs)
            self.decks.append(deck)
            self.output.attach(deck)

        hook = patch.object(Deck, "__init__", tapped)
        hook.start()
        self.addCleanup(hook.stop)

    def tracks(self, flac=False, rate=48000):
        lengths = [rate * ms // 1000 for ms in (890, 750, 900)]
        expected = array("h")
        paths = []
        for i, length in enumerate(lengths):
            path = self.root / f"part {i}.wav"
            expected.extend(write_track(path, len(expected) // 2, length, rate))
            if flac:
                target = path.with_suffix(".flac")
                subprocess.run(
                    ["ffmpeg", "-loglevel", "error", "-i", path, target],
                    check=True,
                    timeout=10,
                )
                path = target
            paths.append(str(path))
        self.w.queue[:] = paths
        self.w.index = 0
        return expected

    def verify_album(self, *, flac, rate=48000):
        w = self.w
        expected = self.tracks(flac=flac, rate=rate)
        advances = []
        w.engine.advanced.connect(
            lambda i: advances.append((i, w.engine.current.src, w.engine.duration, w.engine.state))
        )
        w.start(0)
        wait_for(lambda: w.engine.state == "Stopped", timeout=6000)
        self.assertEqual(self.errors, [])
        self.assertEqual(len(self.decks), 1)
        self.assertEqual(
            advances, [(1, w.queue[1], 0.75, "Playing"), (2, w.queue[2], 0.9, "Playing")]
        )
        self.assertEqual(w.s["history"][:3], list(reversed(w.queue)))
        self.assertEqual(w.index, 2)
        samples = self.output.samples
        self.assertEqual(len(samples), len(expected))
        self.assertEqual(array("h", (round(v * 32768) for v in samples)), expected)
        for ns, frame in self.output.timestamps:
            self.assertAlmostEqual(ns * rate / Gst.SECOND, frame, delta=0.001)

    def test_wav_contiguous_samples_and_running_clock(self):
        self.verify_album(flac=False)

    def test_flac_contiguous_samples_and_running_clock(self):
        self.verify_album(flac=True)

    def test_cd_sample_rate_preserves_every_stereo_frame(self):
        self.verify_album(flac=True, rate=44100)

    def test_short_tracks_replenish_a_bounded_lookahead(self):
        w = self.w
        expected = array("h")
        paths = []
        for i in range(10):
            path = self.root / f"clip{i}.wav"
            expected.extend(write_track(path, len(expected) // 2, 13231 + i * 30, 44100))
            paths.append(str(path))
        w.queue[:] = paths
        w.start(0)
        self.assertLessEqual(len(w.engine.current.album.lengths), 8)
        wait_for(lambda: w.engine.state == "Stopped", timeout=7000)
        self.assertEqual(self.errors, [])
        self.assertEqual(w.index, 9)
        self.assertEqual(len(self.decks), 1)
        self.assertEqual(array("h", (round(v * 32768) for v in self.output.samples)), expected)

    def test_preferences_cancel_and_save_do_not_restart_playback(self):
        w = self.w
        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current

        def edit(dialog, layout):
            dialog.findChild(QCheckBox, "mono").setChecked(True)
            dialog.findChild(QCheckBox, "gapless").setChecked(False)
            output = dialog.findChild(QComboBox, "outputBuffer")
            output.setCurrentIndex(output.findData(100))
            return save

        with patch.object(w, "accept_dialog", side_effect=edit):
            save = False
            w.preferences()
            self.assertFalse(deck.mono)
            self.assertTrue(w.s["gapless"])
            self.assertEqual(w.s["output_buffer"], 0)
            save = True
            w.preferences()
        self.assertTrue(deck.mono)
        self.assertIs(w.engine.current, deck)
        self.assertEqual(w.engine.state, "Playing")
        w = self.reopen()
        self.assertTrue(w.s["mono"])
        self.assertFalse(w.s["gapless"])
        self.assertEqual(w.s["output_buffer"], 100)

    def preloaded(self):
        self.w.start(0)
        engine = self.w.engine
        deck = engine.current
        self.assertIsNotNone(deck.album)
        wait_for(lambda: deck.album.armed and engine.position > 0.08)
        return deck

    def test_stop_after_rejects_an_already_queued_uri(self):
        expected = self.tracks()
        self.preloaded()
        self.w.engine.stop_after = True
        wait_for(lambda: self.w.engine.state == "Stopped")
        self.assertEqual(self.errors, [])
        self.assertEqual(self.w.index, 0)
        self.assertEqual(len(self.decks), 1)
        self.assertEqual(
            array("h", (round(v * 32768) for v in self.output.samples)), expected[:85440]
        )

    def test_reorder_after_preload_keeps_the_edited_order(self):
        w = self.w
        self.tracks()
        old = self.preloaded()
        w.reorder([0, 2, 1], queue=True)
        wait_for(lambda: w.index == 1)
        self.assertIsNot(old, w.engine.current)
        self.assertEqual(w.engine.current.src, str(self.root / "part 2.wav"))
        self.assertEqual(self.errors, [])

    def test_gain_switch_at_the_first_frame_and_repeated_uri(self):
        w = self.w
        expected = self.tracks()
        w.s.update(replaygain="Track", rg_untagged=0)
        w.info(w.queue[1])["replaygain"] = {"replaygain-track-gain": -6}
        w.queue[2] = w.queue[0]
        w.start(0)
        wait_for(lambda: w.engine.state == "Stopped", timeout=6000)
        self.assertEqual(self.errors, [])
        self.assertEqual(len(self.decks), 1)
        signals = self.output.samples
        start, end = 42720 * 2, (42720 + 36000) * 2
        self.assertEqual(len(signals), end + start)
        for i in (0, start - 1, start, end - 1, end, len(signals) - 1):
            gain = 10 ** (-6 / 20) if start <= i < end else 1
            sample = expected[i - end if i >= end else i]
            self.assertAlmostEqual(signals[i] * 32768, sample * gain, delta=0.1)

    def test_request_after_preload_wins_and_returns_to_skipped_track(self):
        w = self.w
        self.tracks()
        self.preloaded()
        w.requests.toggle([2])
        wait_for(lambda: w.index == 2)
        self.assertEqual(w.engine.current.src, w.queue[2])
        wait_for(lambda: w.index == 1)
        self.assertEqual(w.engine.current.src, w.queue[1])
        self.assertEqual(self.errors, [])

    def test_pause_seek_and_next_during_preload(self):
        w = self.w
        self.tracks()
        engine = w.engine
        self.preloaded()
        w.toggle()
        engine.seek(0.26)
        engine.seek(0.31)
        wait_for(lambda: not engine.seek_pending)
        self.assertEqual(engine.state, "Paused")
        self.assertEqual(engine.current.src, w.queue[0])
        self.assertAlmostEqual(engine.position, 0.31, delta=0.03)
        self.assertEqual(engine.current.pipe.props.current_uri, (self.root / "part 0.wav").as_uri())
        w.toggle()
        wait_for(lambda: engine.position > 0.43)
        self.assertEqual(w.index, 0)
        w.step(1)
        wait_for(lambda: engine.current.album.armed)
        self.assertEqual(w.index, 1)
        w.step(1)
        wait_for(lambda: engine.position > 0.08)
        self.assertEqual(w.index, 2)
        self.assertEqual(engine.current.src, w.queue[2])
        engine.stop()
        QTest.qWait(120)
        self.assertEqual(engine.state, "Stopped")
        self.assertEqual(self.errors, [])

    def test_failed_seek_reopen_releases_the_old_output(self):
        self.tracks()
        engine = self.w.engine
        self.preloaded()
        with patch.object(engine, "load_deck", side_effect=OSError("Missing output")):
            engine.seek(0.42)
        self.assertIsNone(engine.current)
        self.assertEqual(engine.state, "Stopped")
        self.assertEqual(self.errors, ["Missing output"])

    def test_exclusions(self):
        self.tracks()
        w = self.w
        self.assertIsNotNone(Album.prepare(w))
        for key, value in (("shuffle", True), ("repeat", "Track"), ("fade", 1), ("gapless", False)):
            with self.subTest(key=key):
                previous = w.s[key]
                w.s[key] = value
                self.assertIsNone(Album.prepare(w))
                w.s[key] = previous
        w.requests.toggle([2])
        self.assertIsNone(Album.prepare(w))
        w.requests.clear()
        w.queue[1] = "https://example.invalid/stream.flac"
        self.assertIsNone(Album.prepare(w))

    def test_live_mono_is_the_stereo_average(self):
        expected = self.tracks()
        w = self.w
        deck = self.preloaded()
        w.option("mono", True)
        wait_for(lambda: w.engine.position > 0.48)
        w.option("mono", False)
        wait_for(lambda: w.index == 1)
        self.assertIs(w.engine.current, deck)
        samples = self.output.samples
        mono_frames = 0
        for i in range(0, 85440, 2):
            left, right = samples[i], samples[i + 1]
            if left == right:
                self.assertAlmostEqual(left * 65536, expected[i] + expected[i + 1], delta=0.1)
                mono_frames += 1
            else:
                self.assertEqual(round(left * 32768), expected[i])
                self.assertEqual(round(right * 32768), expected[i + 1])
        self.assertGreater(mono_frames, 5000)
        self.assertLess(mono_frames, 36000)
        self.assertNotEqual(samples[83000], samples[83001])
        self.assertEqual(self.errors, [])

    def test_controls_preserve_gapless_while_crossfade_takes_priority(self):
        form, fade = QFormLayout(), QSpinBox()
        read = audio_controls(self.w, form, fade)
        gapless, mono, output = (form.itemAt(i).widget() for i in (0, 1, 3))
        self.assertIsInstance(gapless, QCheckBox)
        self.assertIsInstance(mono, QCheckBox)
        self.assertIsInstance(output, QComboBox)
        fade.setValue(2)
        self.assertFalse(gapless.isEnabled())
        mono.setChecked(True)
        output.setCurrentIndex(output.findData(100))
        self.assertEqual(read(), {"gapless": True, "mono": True, "output_buffer": 100})
        self.assertFalse(self.w.s["mono"])
        fade.setValue(0)
        self.assertTrue(gapless.isEnabled())
