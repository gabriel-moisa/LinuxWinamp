"""Live device changes, run only by test-pipewire.sh in a private sound session."""

import os
import subprocess
import time
import unittest
from pathlib import Path

from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

import audio_output
from media import DEMO, Engine, Gst
from state import defaults


@unittest.skipUnless(os.getenv("LINXAMP_PRIVATE_OUTPUT") == "1", "run via test-pipewire.sh")
class TestLiveOutput(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if (
            os.getenv("PULSE_SERVER") != "unix:/run/test/pulse/native"
            or os.getenv("XDG_RUNTIME_DIR") != "/run/test"
            or Path("/dev/snd").exists()
            or audio_output.testing()
        ):
            raise RuntimeError("Private PipeWire session required")
        cls.app = QApplication.instance() or QApplication(["output-test"])

    @staticmethod
    def pulse(*args):
        return subprocess.check_output(["pactl", *args], text=True, timeout=3).strip()

    def wait(self, predicate):
        end = time.monotonic() + 4
        while time.monotonic() < end:
            QTest.qWait(30)
            self.assertEqual(self.errors, [])
            if predicate():
                return
        self.fail((self.engine.state, self.inputs(), self.errors, self.notices))

    def inputs(self):
        sinks = {
            row.split()[0]: row.split()[1]
            for row in self.pulse("list", "short", "sinks").splitlines()
        }
        return [
            sinks.get(row.split()[1])
            for row in self.pulse("list", "short", "sink-inputs").splitlines()
        ]

    def setUp(self):
        self.assertEqual(self.pulse("get-default-sink"), "Silent")
        self.module = self.pulse(
            "load-module", "module-null-sink", "sink_name=Second", "rate=48000", "channels=2"
        )
        self.addCleanup(self.unplug)
        self.settings = {**defaults(), "volume": 43, "balance": -27}
        self.open_engine()
        self.wait(lambda: {"Silent", "Second"} <= self.engine.output_devices().keys())

    def unplug(self):
        if self.module:
            self.pulse("unload-module", self.module)
            self.module = None

    def open_engine(self):
        self.engine = Engine(self.settings)
        self.notices, self.errors = [], []
        self.engine.output_notice.connect(self.notices.append)
        self.engine.error.connect(self.errors.append)
        self.addCleanup(self.engine.stop)
        self.addCleanup(self.engine.close_output)

    def test_output_buffer_on_auto_and_explicit_device(self):
        for device, milliseconds in (("", 50), ("Second", 500)):
            with self.subTest(device=device):
                self.settings["output_buffer"] = milliseconds
                self.assertTrue(self.engine.set_output(device))
                self.engine.start(DEMO)
                self.wait(
                    lambda device=device: (
                        self.engine.position > 0.1 and self.inputs() == [device or "Silent"]
                    )
                )
                sink = audio_output.pulse_sink(self.engine.current.audio)
                self.assertEqual(sink.props.buffer_time, milliseconds * 1000)
                self.assertEqual(sink.props.latency_time, min(10000, milliseconds * 100))
                self.engine.stop()

    def test_switch_while_playing_and_paused_then_unplug(self):
        engine = self.engine
        engine.start(DEMO)
        self.wait(lambda: engine.position > 0.1 and self.inputs() == ["Silent"])
        deck = engine.current
        start = engine.position
        self.assertTrue(engine.set_output("Second"))
        self.wait(lambda: self.inputs() == ["Second"] and engine.position > start)
        self.assertEqual(self.pulse("get-default-sink"), "Silent")
        engine.set_state("Paused")
        self.wait(lambda: deck.pipe.get_state(0).state == Gst.State.PAUSED)
        QTest.qWait(240)
        paused = engine.position
        self.assertTrue(engine.set_output(""))
        self.wait(lambda: self.inputs() == ["Silent"])
        self.assertTrue(engine.set_output("Second"))
        self.wait(lambda: self.inputs() == ["Second"])
        self.unplug()
        self.wait(lambda: self.notices and self.inputs() == ["Silent"])
        self.assertEqual(self.notices, [audio_output.UNAVAILABLE])
        self.assertEqual(self.settings["audio_output"], "")
        self.assertIs(engine.current, deck)
        self.assertEqual(engine.state, "Paused")
        self.assertAlmostEqual(engine.position, paused, delta=0.1)
        self.assertAlmostEqual(deck.master.props.amplification, 0.43, places=5)
        self.assertAlmostEqual(deck.audio.get_by_name("pan").props.panorama, -0.27, places=5)
        engine.set_state("Playing")
        self.wait(lambda: engine.position > paused + 0.2)

    def test_selection_persists_and_follows_both_decks(self):
        self.assertTrue(self.engine.set_output("Second"))
        self.assertIsNotNone(self.engine.outputs.provider)
        self.engine.close_output()
        self.assertFalse(self.engine.output_timer.isActive())
        self.assertIsNone(self.engine.outputs.provider)
        self.assertEqual(self.settings["audio_output"], "Second")
        self.open_engine()
        engine = self.engine
        engine.start(DEMO)
        self.wait(lambda: engine.position > 0.1 and self.inputs() == ["Second"])
        engine.start(DEMO, fade=5)
        self.wait(lambda: self.inputs() == ["Second", "Second"])
        self.assertTrue(engine.set_output(""))
        self.wait(lambda: self.inputs() == ["Silent", "Silent"])
        self.assertTrue(engine.set_output("Second"))
        self.wait(lambda: self.inputs() == ["Second", "Second"])
        self.unplug()
        self.wait(lambda: self.inputs() == ["Silent", "Silent"] and self.notices)
        self.assertIsNotNone(engine.outgoing)
        self.assertEqual(engine.state, "Playing")
        self.assertEqual(self.pulse("get-default-sink"), "Silent")
        self.assertEqual(self.notices, [audio_output.UNAVAILABLE])
