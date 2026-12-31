"""External cues and full-screen controls under a private Qt session."""

from unittest.mock import Mock, patch

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage
from PyQt6.QtTest import QTest

from media import DEMO
from test_linxamp import WindowCase, wait_for
from video_tools import Captions, IdleLock


class TestVideoTools(WindowCase):
    def setUp(self):
        super().setUp()
        self.frame = QImage(160, 90, QImage.Format.Format_RGB32)
        self.frame.fill(Qt.GlobalColor.black)

    def test_srt_vtt_overlap_delays_and_invalid_input(self):
        path = self.root / "film.srt"
        path.write_text(
            "\ufeff1\n00:00:00,000 --> 00:00:03,000\n<b>Cluj</b>\n\n"
            "2\n00:00:01,000 --> 00:00:02,000\nBucurești\n\n"
            "3\n00:00:03,000 --> 00:00:01,000\nbad\n\n"
            "4\nmalformed\nignored"
        )
        track = Captions(path)
        self.assertEqual(track.at(1.5), "Cluj\nBucurești")
        self.assertEqual(track.at(2), "Cluj")
        self.assertFalse(track.at(3))
        track.offset = 200
        self.assertFalse(track.at(0.1))
        self.assertEqual(track.at(0.2), "Cluj")
        path.write_text("WEBVTT\n\n00:00.500 --> 00:03.200 align:center\nFish &amp; Chips\n")
        self.assertEqual(Captions(path).at(1), "Fish & Chips")
        for value in (b"\xff", b"Not a cue", b"1" * 4194305):
            path.write_bytes(value)
            with self.assertRaises(ValueError):
                Captions(path)

    def test_load_remove_paused_frame_and_stale_dialog(self):
        w = self.w
        w.play_rows([DEMO], 0)
        wait_for(lambda: w.engine.state == "Playing")
        w.toggle()
        w.show_frame(self.frame)
        path = self.root / "text.srt"
        path.write_text("00:00:00,000 --> 00:03:00,000\nSample caption")
        control = w.video_controls
        empty = w.video.grab().toImage()
        with patch("video_tools.QFileDialog.getOpenFileName", return_value=(str(path), "")):
            control.load(Mock())
            self.assertIsNone(control.captions)
            control.load(w.engine.current)
        self.assertEqual(control.text, "Sample caption")
        self.assertNotEqual(w.video.grab().toImage(), empty)
        control.clear()
        self.assertEqual(w.video.grab().toImage(), empty)
        self.assertEqual(w.engine.state, "Paused")

    def test_auto_open_keep_open_close_and_tray_are_independent(self):
        w = self.w
        w.s.update(video_auto=False, video_keep=True, video_stop=True)
        w.play_rows([DEMO], 0)
        wait_for(lambda: w.engine.state == "Playing")
        w.show_frame(self.frame)
        self.assertFalse(w.video.isVisible())
        self.assertFalse(w.engine.video_visible)
        w.toggle_video()
        self.assertTrue(w.video.isVisible())
        with patch.object(w, "has_tray", return_value=True):
            w.minimize()
            self.assertEqual(w.engine.state, "Playing")
            w.reveal()
        self.assertTrue(w.video.isVisible())
        w.engine.stop()
        self.assertTrue(w.video.isVisible())
        self.assertTrue(w.video.frame.isNull())
        w.play_rows([DEMO], 0)
        wait_for(lambda: w.engine.state == "Playing")
        w.show_frame(self.frame)
        w.toggle_video()
        self.assertEqual(w.engine.state, "Stopped")
        self.assertFalse(w.video.isVisible())

    def test_visible_fullscreen_controls_and_inhibitor(self):
        w = self.w
        w.play_rows([DEMO], 0)
        wait_for(lambda: w.engine.state == "Playing")
        w.show_frame(self.frame)
        controls = w.video_controls
        self.assertTrue(controls.lock.active)
        w.fullscreen_video()
        self.app.processEvents()
        self.assertTrue(controls.bar.isVisible())
        controls.volume.setValue(39)
        self.assertEqual(w.s["volume"], 39)
        controls.play.click()
        self.assertEqual(w.engine.state, "Paused")
        self.assertFalse(controls.lock.active)
        with patch.object(controls.bar, "underMouse", return_value=False):
            controls.fade()
        self.assertFalse(controls.bar.isVisible())
        QTest.keyClick(w.video, Qt.Key.Key_Escape)
        self.assertFalse(w.video.isFullScreen())
        w.toggle()
        self.assertTrue(controls.lock.active)
        w.video.hide()
        self.assertFalse(controls.lock.active)

    def test_delayed_portal_response_released_after_pause(self):
        with patch("video_tools.dbus.SessionBus") as bus:
            lock = IdleLock()
            service = bus.return_value.get_object.return_value
            lock.change(True)
            lock.change(True)
            service.Inhibit.assert_called_once()
            register = service.Inhibit.call_args.kwargs["reply_handler"]
            lock.change(False)
            register("/test/request")
            service.Close.assert_called_once()
            self.assertIsNone(lock.handle)
