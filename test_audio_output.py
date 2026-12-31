"""Audio routing unit checks. Live device tests run separately via test-pipewire.sh."""

import os
import unittest
from unittest.mock import Mock, patch

from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

import audio_output
from linxamp import application
from media import DEMO, Engine, Gst
from state import defaults


class TestOutput(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        cls.app = QApplication.instance() or application()

    def test_test_sink_ignores_saved_device_and_never_opens_pulse(self):
        for key in ("LINXAMP_TEST_SINK", "LINUXWINAMP_TEST_SINK", "UNDA_TEST_SINK"):
            with (
                self.subTest(key=key),
                patch.dict(
                    os.environ,
                    {
                        "LINXAMP_TEST_SINK": "",
                        "LINUXWINAMP_TEST_SINK": "",
                        "UNDA_TEST_SINK": "",
                        key: "1",
                    },
                ),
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
