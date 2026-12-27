"""Integration checks with an isolated state directory and a silent audio sink."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PyQt6.QtCore import QPoint, Qt, QTimer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QComboBox

from media import DEMO, expand, export_list
from unda import LANGS, PRESETS, Window, application


def wait_for(predicate, timeout=3000):
    for _ in range(timeout // 20):
        if predicate():
            return
        QTest.qWait(20)
    raise AssertionError("Timed out waiting for " + str(predicate))


class TestUnda(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        os.environ["UNDA_TEST_SINK"] = "1"
        cls.app = application()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        env = patch.dict(os.environ, XDG_CONFIG_HOME=temp.name)
        env.start()
        self.addCleanup(env.stop)
        self.w = Window()
        self.w.show()
        QTest.qWait(50)

    def tearDown(self):
        self.w.shutdown()
        self.w.hide()
        self.w.deleteLater()
        QTest.qWait(30)

    def test_menus_and_settings(self):
        w = self.w
        seen = []

        def close_menu():
            popup = self.app.activePopupWidget()
            if popup:
                seen.extend(action.text() for action in popup.actions())
                popup.close()

        QTimer.singleShot(60, close_menu)
        QTest.keyClick(w, Qt.Key.Key_F, Qt.KeyboardModifier.AltModifier)
        self.assertIn("Quit\tCtrl+Q", seen)

        def apply_settings():
            dialog = self.app.activeModalWidget()
            language, theme = dialog.findChildren(QComboBox)
            language.setCurrentIndex(language.findData("ro"))
            theme.setCurrentIndex(theme.findData("Light"))
            dialog.accept()

        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        QTimer.singleShot(80, apply_settings)
        w.preferences()
        self.assertEqual(w.s["lang"], "ro")
        self.assertEqual(w.s["theme"], "Light")
        self.assertEqual(w.tray_play.text(), "Pauză")
        self.assertEqual(w.engine.state, "Playing")
        w.shutdown()
        other = Window()
        self.assertEqual(other.s["lang"], "ro")
        self.assertEqual(other.engine.state, "Stopped")
        other.shutdown()
        other.deleteLater()

    def test_large_queue_filter_and_sort(self):
        w = self.w
        original = w.info()
        for i in range(10000):
            src = f"/sample/{i}.mp3"
            w.queue.append(src)
            w.lookup[src] = {**original, "title": f"Song {i:05d}"}
        w.refresh()
        model = w.table.model()
        self.assertEqual(model.rowCount(), 10001)
        self.assertEqual(model.index(10000, 1).data(), "Song 09999")
        w.search.setText("Song 0999")
        self.assertEqual(model.rowCount(), 10)
        self.assertEqual(model.index(9, 1).data(), "Song 09999")
        w.select_rows([10000])
        self.assertEqual(w.selected(), [10000])
        w.sort(1)
        w.sort(1)
        self.assertEqual(model.index(0, 1).data(), "Song 09999")
        self.assertEqual(w.src, DEMO)
        w.search.clear()
        self.assertEqual(model.rowCount(), 10001)
        self.assertIsNotNone(model.index(w.index, 0).data(Qt.ItemDataRole.DecorationRole))

    def test_hotkeys_and_seek(self):
        w = self.w
        self.assertEqual(w.s["lang"], "en")
        self.assertEqual(w.engine.state, "Stopped")
        w.find()
        QTest.keyClicks(w.search, "zxcvb j srl")
        self.assertEqual(w.search.text(), "zxcvb j srl")
        self.assertEqual(w.engine.state, "Stopped")
        QTest.keyClick(w.search, Qt.Key.Key_Escape)
        QTest.keyClick(w, Qt.Key.Key_Space)
        wait_for(lambda: w.engine.position > 0.15)
        self.assertTrue(any(w.scope.data))
        QTest.keyClick(w, Qt.Key.Key_C)
        self.assertEqual(w.engine.state, "Paused")
        QTest.mouseClick(w.seek, Qt.MouseButton.LeftButton, pos=QPoint(w.seek.width() // 2, 10))
        self.assertAlmostEqual(w.engine.position, 18, delta=0.5)
        QTest.keyClick(w, Qt.Key.Key_Right)
        self.assertAlmostEqual(w.engine.position, 23, delta=0.5)
        w.tray_play.trigger()
        self.assertEqual(w.engine.state, "Playing")
        QTest.keyClick(w, Qt.Key.Key_V)
        self.assertEqual(w.engine.state, "Stopped")

    def test_language_and_theme(self):
        w = self.w
        for code in LANGS:
            w.s.update(lang=code, theme="Light" if code == "ro" else "Dark")
            w.build()
            QTest.qWait(15)
            self.assertEqual(w.isRightToLeft(), code == "ar")
            self.assertEqual(w.tabs["Library"].text().strip(), w.t("Library"))
            self.assertLess(w.grab().toImage().pixelColor(10, 25).alpha(), 255)
        w.s.update(lang="ro")
        w.save()
        self.assertIn('"ro"', w.config.read_text())

    def test_playlist_and_scanner(self):
        w = self.w
        src = self.root / "Clujean ă.mp3"
        src.write_bytes(Path(DEMO).read_bytes())
        items = [DEMO, str(src), "https://example.org/radio"]
        for fmt in ["m3u8", "pls", "m3u"]:
            file = self.root / ("items." + fmt)
            export_list(str(file), items)
            self.assertEqual(list(expand([str(file)])), items)
        w.add([str(file)])
        wait_for(lambda: not w.workers)
        self.assertEqual(w.queue, [DEMO] + items)
        w.start(2)
        w.move([2], -1)
        self.assertEqual(w.index, 1)
        self.assertEqual(w.src, str(src))
        w.favorite(w.src)
        self.assertIn(w.src, w.s["favorites"])
        w.remove([0])
        self.assertEqual(w.src, str(src))
        w.remove([0])
        self.assertEqual(w.engine.state, "Stopped")
        w.remove(range(len(w.queue)))
        self.assertFalse(w.src)

    def test_equalizer_and_crossfade(self):
        w = self.w
        w.queue.append(DEMO)
        w.option("fade", 1)
        w.play()
        wait_for(lambda: w.engine.duration > 0)

        def select():
            dlg = self.app.activeModalWidget()
            combo = dlg.findChild(QComboBox)
            combo.setCurrentText("Rock")
            combo.activated.emit(combo.currentIndex())
            dlg.accept()

        QTimer.singleShot(100, select)
        w.eq_dialog()
        self.assertEqual(w.s["eq"], PRESETS["Rock"])
        self.assertEqual(w.engine.current.bands[0].props.gain, 5)
        w.engine.seek(w.engine.duration - 0.7)
        wait_for(lambda: w.index == 1)
        self.assertIsNotNone(w.engine.outgoing)
        wait_for(lambda: w.engine.outgoing is None)
        w.engine.seek(w.engine.duration - 0.3)
        wait_for(lambda: w.engine.state == "Stopped")

    def test_video(self):
        path = str(self.root / "video.mp4")
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=size=160x90:rate=20",
                "-t",
                "0.7",
                "-c:v",
                "mpeg4",
                path,
            ],
            check=True,
        )
        self.w.add([path], True)
        wait_for(lambda: self.w.video_seen)
        self.assertEqual(self.w.video.frame.width(), 160)
        wait_for(lambda: self.w.engine.state == "Stopped")
        self.assertFalse(self.w.video.isVisible())

    def test_windows_shortcuts_and_stop_after(self):
        w = self.w
        w.queue.append(DEMO)
        w.switch("Library")
        QTest.keyClick(w, Qt.Key.Key_J)
        self.assertEqual(w.view, "Queue")
        self.assertTrue(w.search.hasFocus())
        QTest.keyClicks(w.search, "circuit")
        QTest.keyClick(w.search, Qt.Key.Key_Return)
        wait_for(lambda: w.engine.duration > 0)
        with patch("unda.QInputDialog.getText", return_value=("0:12", True)):
            QTest.keyClick(w, Qt.Key.Key_J, Qt.KeyboardModifier.ControlModifier)
        self.assertAlmostEqual(w.engine.position, 12, delta=0.3)
        QTest.keyClick(w, Qt.Key.Key_T, Qt.KeyboardModifier.ControlModifier)
        self.assertTrue(w.elapsed.text().startswith("−"))
        QTest.keyClick(w, Qt.Key.Key_V, Qt.KeyboardModifier.ShiftModifier)
        self.assertTrue(w.stop_after)
        w.engine.seek(w.engine.duration - 0.25)
        wait_for(lambda: w.engine.state == "Stopped")
        self.assertEqual(w.index, 0)
        self.assertFalse(w.stop_after)

    def test_open_enqueue_and_reorder(self):
        w = self.w
        src = self.root / "Copy.mp3"
        src.write_bytes(Path(DEMO).read_bytes())
        playlist = self.root / "saved.m3u8"
        playlist.write_text("C:" + chr(92) + "Music" + chr(92) + "Copy.mp3")
        w.open_items([str(playlist)])
        wait_for(lambda: w.engine.duration > 0)
        self.assertEqual(w.queue, [str(src)])
        w.option("enqueue", True)
        w.open_items([DEMO, DEMO])
        wait_for(lambda: not w.workers)
        self.assertEqual(w.queue, [str(src), DEMO, DEMO])
        w.select_rows([1, 2])
        w.drop_rows(0)
        self.assertEqual(w.index, 2)
        self.assertEqual(w.src, str(src))
        w.toggle_compact()
        self.assertTrue(w.bottom.isHidden())
        w.toggle_compact()
        self.assertFalse(w.bottom.isHidden())

    def test_tags_conversion(self):
        w = self.w
        copy = self.root / "local.mp3"
        copy.write_bytes(Path(DEMO).read_bytes())
        from PyQt6.QtWidgets import QLineEdit

        def edit(dialog, layout):
            dialog.findChildren(QLineEdit)[0].setText("Un titlu nou")
            return True

        with patch.object(w, "accept_dialog", side_effect=edit):
            w.edit_tags(str(copy))
        self.assertEqual(w.info(str(copy))["title"], "Un titlu nou")
        target = str(self.root / "track.flac")
        with patch("unda.QFileDialog.getSaveFileName", return_value=(target, "FLAC (*.flac)")):
            w.convert(str(copy))
        wait_for(lambda: target in w.queue, 8000)
        self.assertAlmostEqual(w.info(target)["length"], 36, delta=0.1)

    def test_http_stream(self):
        import threading
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class LocalDemo(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "audio/mpeg")
                self.end_headers()
                try:
                    self.wfile.write(Path(DEMO).read_bytes())
                except ConnectionError:
                    pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), LocalDemo)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.w.add([f"http://127.0.0.1:{server.server_port}/listen"], True)
        wait_for(lambda: self.w.engine.position > 0.2)
        self.assertEqual(self.w.info()["fmt"], "RADIO")


if __name__ == "__main__":
    unittest.main()
