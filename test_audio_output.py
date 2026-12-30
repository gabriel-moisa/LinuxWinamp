"""Audio routing unit checks plus private PipeWire-Pulse integration tests."""

import os
import subprocess
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

import audio_output
from linuxwinamp import application
from media import DEMO, Engine, Gst
from state import defaults


class TestOutput(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or application()

    def test_test_sink_ignores_saved_device_and_never_opens_pulse(self):
        for key in ("LINUXWINAMP_TEST_SINK", "UNDA_TEST_SINK"):
            with (
                self.subTest(key=key),
                patch.dict(os.environ, {"LINUXWINAMP_TEST_SINK": "", key: "1"}),
                patch.object(Gst.DeviceProviderFactory, "get_by_name") as provider,
            ):
                settings = {**defaults(), "audio_output": "private"}
                engine = Engine(settings)
                try:
                    self.assertFalse(engine.output_devices())
                    self.assertFalse(engine.set_output("other"))
                    engine.start(DEMO)
                    self.assertIsNotNone(engine.current.audio.get_by_name("test-output"))
                    self.assertEqual(settings["audio_output"], "private")
                    provider.assert_not_called()
                finally:
                    engine.stop()

    def test_unavailable_or_duplicate_names(self):
        def device(name, label, cls="Audio/Sink"):
            obj = Mock()
            obj.get_device_class.return_value = cls
            obj.get_display_name.return_value = label
            obj.create_element.return_value.props.device = name
            return obj

        provider = Mock()
        provider.get_devices.return_value = [
            device("mic", "Microphone", "Audio/Source"),
            device("usb1", "USB"),
            device("usb2", "USB"),
            device("line", "Analog"),
            device("", "Empty"),
        ]
        with (
            patch("audio_output.testing", return_value=False),
            patch.object(Gst.DeviceProviderFactory, "get_by_name", return_value=provider) as find,
        ):
            engine = Engine(defaults())
            self.assertEqual(
                engine.output_devices(),
                {"line": "Analog", "usb1": "USB (usb1)", "usb2": "USB (usb2)"},
            )
            provider.start.assert_not_called()
            self.assertTrue(engine.set_output("usb2"))
            self.assertEqual(engine.s["audio_output"], "usb2")
            self.assertTrue(engine.set_output(""))
            provider.stop.assert_called_once()
            find.return_value = None
            self.assertEqual(engine.output_devices(), {})

    def test_absent_saved_target_notifies_once_and_returns_to_default(self):
        with patch("audio_output.testing", return_value=False):
            engine = Engine({**defaults(), "audio_output": "removed"})
            notices, changes = [], []
            engine.output_notice.connect(notices.append)
            engine.output_changed.connect(lambda: changes.append(engine.s["audio_output"]))
            with patch.object(engine.outputs, "devices", return_value={}):
                QTest.qWait(20)
                engine.restore_output()
                engine.check_output()
            self.assertEqual(changes, [""])
            self.assertEqual(notices, [audio_output.UNAVAILABLE])
            self.assertFalse(engine.output_timer.isActive())

    def test_shutdown_before_first_event_does_not_restore_or_clear_setting(self):
        with (
            patch("audio_output.testing", return_value=False),
            patch.object(Gst.DeviceProviderFactory, "get_by_name") as provider,
        ):
            engine = Engine({**defaults(), "audio_output": "usb"})
            engine.close_output()
            QTest.qWait(20)
            self.assertEqual(engine.s["audio_output"], "usb")
            self.assertEqual(engine.output_devices(), {})
            self.assertFalse(engine.output_timer.isActive())
            provider.assert_not_called()

    def test_sink_names_are_never_pipeline_source(self):
        with patch("audio_output.testing", return_value=False):
            self.assertEqual(audio_output.description(""), "autoaudiosink name=audio-output")
            self.assertEqual(
                audio_output.description("x ! fakesink"), "pulsesink name=audio-output"
            )
            audio = Mock()
            audio.get_by_name.return_value.get_factory.return_value.get_name.return_value = (
                "alsasink"
            )
            self.assertFalse(audio_output.route(audio, "usb"))
            self.assertTrue(audio_output.route(audio, ""))


@unittest.skipUnless(os.getenv("LINUXWINAMP_PRIVATE_OUTPUT") == "1", "run via test-pipewire.sh")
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
