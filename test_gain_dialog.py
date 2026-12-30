"""Exercise approval, cancellation and cache refresh through the actual dialog."""

import shutil
import threading
import unittest
from unittest.mock import patch

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtTest import QTest

from gain_dialog import GainDialog
from test_gain_scan import encode, tone
from test_linuxwinamp import WindowCase, wait_for


@unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg required for synthetic tones")
class TestGainDialog(WindowCase):
    def open(self, paths, album=True):
        dialog = GainDialog(self.w, paths, album=album)
        dialog.open()
        wait_for(lambda: dialog.job is None, 10000)
        return dialog

    def test_select_by_filename_or_album_and_write_approved_subset(self):
        a = encode(self.root / "one.mp3")
        b = encode(self.root / "two.flac", level=8192, disc=2)
        c = self.root / "preview.wav"
        tone(c)
        before = b.read_bytes()
        dialog = self.open([a, b, c])
        self.assertFalse(dialog.save.isEnabled())
        table = dialog.table
        cell = table.visualRect(dialog.model.index(0, 0))
        QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, pos=cell.center())
        self.assertTrue(dialog.save.isEnabled())
        self.assertEqual(dialog.model.checked, {0})
        QTest.mouseClick(table.viewport(), Qt.MouseButton.LeftButton, pos=cell.center())
        self.assertEqual(dialog.model.checked, set())
        dialog.check_album(True)
        self.assertEqual(dialog.model.checked, {0, 1})
        dialog.check_album(False)
        self.assertFalse(dialog.save.isEnabled())
        dialog.model.check(True)
        self.assertEqual(dialog.model.checked, {0, 1})
        other = table.visualRect(dialog.model.index(1, 0))
        QTest.mouseClick(
            table.viewport(),
            Qt.MouseButton.LeftButton,
            pos=QPoint(other.x() + 8, other.center().y()),
        )
        self.assertEqual(dialog.model.checked, {0})
        self.assertIn(b.name, dialog.details.full)
        self.assertEqual(dialog.details.toolTip(), str(b))
        with patch.object(self.w, "files_updated", wraps=self.w.files_updated) as update:
            dialog.save.click()
            wait_for(lambda: dialog.job is None, 10000)
            self.assertEqual(set(update.call_args.args[0]), {str(a)})
        self.assertEqual(dialog.model.results[str(a)].status, "saved")
        self.assertIn("replaygain-album-gain", self.w.lookup[str(a)]["replaygain"])
        self.assertEqual(b.read_bytes(), before)
        self.assertFalse(dialog.save.isVisible())
        dialog.reject()

    def test_declining_review_and_unsupported_files_do_not_save(self):
        a = encode(self.root / "one.mp3")
        before = a.read_bytes()
        dialog = self.open([a], album=False)
        self.assertEqual(dialog.model.headers[-2], "Track peak")
        dialog.model.check(True)
        QTest.keyClick(dialog, Qt.Key.Key_Escape)
        self.assertEqual(a.read_bytes(), before)
        dialog = self.open([self.root / "absent.mp3"])
        dialog.model.check(True)
        self.assertFalse(dialog.save.isEnabled())
        self.assertEqual(
            dialog.model.index(0, len(dialog.model.headers) - 1).data(), self.w.t("File not found")
        )
        dialog.reject()

    def test_closing_while_scanning_cancels_worker_and_waits_for_cleanup(self):
        started = threading.Event()

        def run(sources, *, cancelled, **kwargs):
            started.set()
            for _ in range(500):
                if cancelled():
                    return []
                threading.Event().wait(0.005)
            return []

        with patch("gain_scan.scan", side_effect=run):
            dialog = GainDialog(self.w, [self.root / "unused.mp3"])
            dialog.open()
            wait_for(started.is_set)
            worker = dialog.job
            self.assertIn(worker, self.w.workers)
            dialog.close()
            wait_for(lambda: dialog.job is None)
            self.assertFalse(dialog.isVisible())
            self.assertNotIn(worker, self.w.workers)
