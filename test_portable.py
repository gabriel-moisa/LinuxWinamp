"""Physical-folder fixtures for one-way device transfers. No removable media required."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PyQt6.QtCore import Qt

import portable as p
from test_linxamp import WindowCase, wait_for


class TestTransfers(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.device = self.root / "player"
        self.device.mkdir()
        self.expected = p.identity(self.device)
        self.one = self.root / "Șapte.mp3"
        self.one.write_bytes(b"synthetic" * p.BLOCK)
        self.two = self.root / "#two.ogg"
        self.two.write_bytes(b"some other data")
        self.sources = [str(self.one), str(self.two)]

    def plan(self):
        return p.preview(
            self.device, self.expected, self.sources, {"Test": [*self.sources, self.sources[0]]}
        )

    def test_device_substitution_before_write_reattach_verify_and_preview_again(self):
        plan = self.plan()
        self.assertEqual(len(plan.items), 3)
        self.assertFalse(list(self.device.iterdir()))
        away = self.root / "unplugged"
        self.device.rename(away)
        self.device.mkdir()
        with self.assertRaisesRegex(p.DeviceError, p.OFFLINE):
            p.transfer(plan)
        self.assertFalse(list(self.device.iterdir()))
        self.device.rmdir()
        away.rename(self.device)
        written = p.transfer(plan)
        self.assertEqual([x.status for x in written.items], [p.COPIED] * 3)
        self.assertEqual((self.device / self.one.name).read_bytes(), self.one.read_bytes())
        self.assertEqual(
            (self.device / "Test.m3u8").read_text().splitlines(),
            ["#EXTM3U", "Șapte.mp3", "_#two.ogg", "Șapte.mp3"],
        )
        same = self.plan()
        self.assertEqual(same.pending, 0)
        self.assertEqual([x.status for x in same.items], [p.EXISTING] * 3)
        keep = p.preview(
            self.device, self.expected, [str(self.one)], managed=[x.name for x in written.items]
        )
        self.assertEqual([x.status for x in keep.items], [p.EXISTING, p.KEEP, p.KEEP])
        self.assertEqual(len(list(self.device.iterdir())), 3)

    def test_unplug_while_writing_keeps_both_folders_empty(self):
        away = self.root / "away"

        def disconnect(index, count):
            self.device.rename(away)
            self.device.mkdir()

        result = p.transfer(self.plan(), progress=disconnect)
        self.assertEqual([x.status for x in result.items], [p.OFFLINE] * 3)
        self.assertEqual(list(self.device.iterdir()), [])
        self.assertEqual(list(away.iterdir()), [])

    def test_cancel_during_copy_and_retry_after_preview(self):
        progress = []
        result = p.transfer(
            self.plan(), progress=lambda i, n: progress.append(n), cancelled=lambda: bool(progress)
        )
        self.assertEqual(progress, [p.BLOCK])
        self.assertEqual([x.status for x in result.items], [p.CANCELLED] * 3)
        self.assertEqual(list(self.device.iterdir()), [])
        self.assertEqual(p.transfer(self.plan()).items[0].status, p.COPIED)

    def test_case_collisions_and_sources_changed_after_preview(self):
        existing = self.device / self.one.name.upper()
        existing.write_bytes(b"different")
        plan = self.plan()
        self.assertEqual(plan.items[0].status, p.CONFLICT)
        self.assertEqual(plan.items[-1].status, "Playlist incomplete")
        self.two.write_bytes(b"replacement")
        result = p.transfer(plan)
        self.assertEqual(result.items[1].status, "Source changed")
        self.assertEqual(list(self.device.iterdir()), [existing])
        self.assertEqual(existing.read_bytes(), b"different")
        other = self.root / "duplicate"
        other.mkdir()
        duplicate = other / self.two.name
        duplicate.write_bytes(self.two.read_bytes())
        collisions = p.preview(self.device, self.expected, [str(self.two), str(duplicate)])
        self.assertEqual([x.status for x in collisions.items], [p.CONFLICT] * 2)

    def test_symlink_and_late_conflicts_never_replace_files(self):
        plan = self.plan()
        (self.device / self.one.name).symlink_to(self.two)
        (self.device / "_#two.ogg").write_bytes(b"new")
        copied = p.transfer(plan)
        self.assertEqual(
            [x.status for x in copied.items], [p.CONFLICT, p.CONFLICT, "Playlist incomplete"]
        )
        self.assertEqual((self.device / "_#two.ogg").read_bytes(), b"new")
        self.assertEqual(self.plan().items[0].status, p.CONFLICT)

    def test_modified_device_file_cannot_join_new_playlist(self):
        already = self.device / self.one.name
        already.write_bytes(self.one.read_bytes())
        plan = self.plan()
        self.assertEqual(plan.items[0].status, p.EXISTING)
        already.write_bytes(b"edited on the device")
        result = p.transfer(plan)
        self.assertEqual(result.items[0].status, p.CONFLICT)
        self.assertEqual(result.items[-1].status, "Playlist incomplete")
        self.assertFalse((self.device / "Test.m3u8").exists())

    def test_read_only_offline_stream_and_low_space(self):
        self.device.chmod(0o555)
        try:
            self.assertEqual(self.plan().items[0].status, p.READ_ONLY)
        finally:
            self.device.chmod(0o755)
        plan = self.plan()
        with patch.object(p.Destination, "space", return_value=(2, True)):
            self.assertEqual(self.plan().items[0].status, p.FULL)
            self.assertEqual(p.transfer(plan).items[0].status, p.FULL)
        skipped = p.preview(self.device, self.expected, ["https://example.test/x", "/missing/no"])
        self.assertEqual([x.status for x in skipped.items], ["Streams", "Missing"])
        self.assertFalse(list(self.device.iterdir()))


class TestPortableDialog(WindowCase):
    def test_review_only_applies_to_the_original_selection(self):
        path = self.root / "player"
        path.mkdir()
        manager = self.w.portable
        manager.add(path)
        dialog = manager.show()
        dialog.review.click()
        session = manager.sessions[dialog.path]
        wait_for(lambda: session.job is None)
        self.assertTrue(dialog.copy.isEnabled())
        self.w.queue.append(str(self.root / "new.wav"))
        dialog.copy.click()
        self.assertIsNone(session.job)
        self.assertFalse(dialog.copy.isEnabled())
        self.assertFalse(list(path.iterdir()))

    def test_two_destinations_saved_playlists_exclusions_and_second_run(self):
        manager = self.w.portable
        track = self.root / "one.mp3"
        track.write_bytes(b"fake")
        self.w.s["playlists"] = {"copy": [str(track)], "exclude": ["/missing/no"]}
        for name in ("A", "B"):
            (self.root / name).mkdir()
            manager.add(self.root / name)
        dialog = manager.show([str(track)])
        dialog.review.click()
        wait_for(lambda: manager.sessions[dialog.path].job is None)
        first = manager.sessions[dialog.path]
        self.assertEqual(first.plan.pending, track.stat().st_size)
        dialog.copy.click()
        wait_for(lambda: first.job is None)
        self.assertEqual(first.plan.items[0].status, p.COPIED)
        dialog.folders.setCurrentIndex(1)
        dialog.policy.setCurrentIndex(1)
        dialog.change_policy()
        dialog.lists.item(1).setCheckState(Qt.CheckState.Checked)
        dialog.current.setChecked(False)
        dialog.change_policy()
        dialog.review.click()
        second = manager.sessions[dialog.path]
        wait_for(lambda: second.job is None)
        self.assertEqual([item.name for item in second.plan.items], [track.name, "copy.m3u8"])
        dialog.copy.click()
        wait_for(lambda: second.job is None)
        dialog.review.click()
        wait_for(lambda: second.job is None)
        self.assertEqual(second.plan.pending, 0)
        self.assertFalse(dialog.copy.isEnabled())
        self.assertEqual(len(list((self.root / "A").iterdir())), 1)
        self.assertEqual(len(list((self.root / "B").iterdir())), 2)
        new = self.reopen().portable.sessions
        self.assertEqual(new[str(self.root / "B")].profile["names"], ["exclude"])
        self.assertTrue(new[str(self.root / "B")].profile["all"])
