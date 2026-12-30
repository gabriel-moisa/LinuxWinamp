"""User decisions, playback and metadata refresh on isolated copies of the demo."""

import threading
from pathlib import Path
from unittest.mock import patch

from PyQt6.QtCore import QPoint, QRect, Qt
from PyQt6.QtGui import QImage
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QMenu

import batch_tags
import modern_menus
import tag_editor
from media import DEMO, metadata
from skin import MODERN
from tag_dialog import BatchTagDialog, CoverChoice
from test_linuxwinamp import WindowCase, wait_for


class TestTagDialog(WindowCase):
    def setUp(self):
        super().setUp()
        self.a, self.b = self.root / "First.mp3", self.root / "Second.mp3"
        for path in (self.a, self.b):
            path.write_bytes(Path(DEMO).read_bytes())
            tag_editor.write_tags(
                path, {"genre": "Jazz", "title": path.stem}, tag_editor.signature(path)
            )
        self.sources = [str(self.a), str(self.b), str(self.a)]
        self.w.queue[:] = self.sources
        self.w.refresh()
        self.png = self.root / "cover art.png"
        image = QImage(12, 12, QImage.Format.Format_RGB32)
        image.fill(0xFF5588DD)
        self.assertTrue(image.save(str(self.png)))

    def open(self, sources=None):
        dialog = BatchTagDialog(self.w, sources or self.sources)
        dialog.show()
        wait_for(lambda: dialog.job is None)
        return dialog

    def choose(self, picker, path):
        with patch(
            "tag_dialog.QFileDialog.getOpenFileName", return_value=(str(path), "")
        ) as select:
            picker.choose.click()
        self.assertEqual(select.call_args.args[2], str(self.root / "Music"))

    def test_change_only_checked_fields_and_keep_playing(self):
        w = self.w
        w.library_paths.add(str(self.b))
        w.start(0)
        wait_for(lambda: w.engine.position > 0)
        deck = w.engine.current
        dialog = self.open()
        self.assertEqual(len(dialog.rows), 2)
        self.assertFalse(dialog.next.isEnabled())
        self.assertEqual(dialog.fields["title"][1].placeholderText(), w.t("Mixed values"))
        self.assertEqual(dialog.fields["genre"][1].text(), "Jazz")
        dialog.fields["genre"][0].click()
        dialog.fields["genre"][1].clear()
        dialog.fields["artist"][0].click()
        dialog.fields["artist"][1].setText("Ștefan")
        self.choose(dialog.cover, self.png)
        dialog.next.click()
        self.assertIn("Jazz", dialog.details.toPlainText())
        self.assertIn(w.t("Remove tag"), dialog.details.toPlainText())
        self.assertEqual(metadata(str(self.a))["genre"], "Jazz")
        dialog.next.click()
        wait_for(lambda: dialog.results is not None)
        self.assertEqual([r.status for r in dialog.results], ["saved", "saved"])
        for src in self.sources:
            self.assertEqual(w.info(src)["title"], Path(src).stem)
            self.assertEqual(w.info(src)["artist"], "Ștefan")
            self.assertFalse(w.info(src).get("genre"))
            self.assertEqual(tag_editor.read_front(src), self.png.read_bytes())
        self.assertIn("updated", w.s["statistics"][str(self.b)])
        self.assertEqual(w.queue, self.sources)
        self.assertIs(w.engine.current, deck)
        self.assertEqual(w.engine.state, "Playing")
        wait_for(lambda: not w.art.art.isNull() and w.art.art.width() == 12)
        self.assertEqual(w.art.art.toImage().pixelColor(0, 0).name(), "#5588dd")
        self.assertFalse(dialog.next.isVisible())
        dialog.cancel.click()

    def test_reject_bad_image_reset_back_and_cancel_do_not_write(self):
        before = self.a.read_bytes(), self.b.read_bytes()
        dialog = self.open()
        with patch("tag_dialog.QMessageBox.warning") as warn:
            self.choose(dialog.cover, self.a)
            warn.assert_called_once()
        self.assertIsNone(dialog.cover.artwork)
        self.choose(dialog.cover, self.png)
        dialog.next.click()
        self.assertTrue(dialog.back.isVisible())
        dialog.back.click()
        dialog.cover.reset.click()
        self.assertFalse(dialog.next.isEnabled())
        dialog.fields["title"][0].click()
        dialog.next.click()
        QTest.keyClick(dialog, Qt.Key.Key_Escape)
        self.assertFalse(dialog.isVisible())
        self.assertEqual((self.a.read_bytes(), self.b.read_bytes()), before)

    def test_modified_file_needs_new_preview_and_only_failures_retry(self):
        dialog = self.open()
        dialog.fields["genre"][0].click()
        dialog.fields["genre"][1].setText("Soul")
        dialog.next.click()
        tag_editor.write_tags(self.b, {"genre": "Funk"}, tag_editor.signature(self.b))
        dialog.next.click()
        wait_for(lambda: dialog.job is None)
        self.assertEqual([r.status for r in dialog.results], ["saved", "failed"])
        self.assertEqual(dialog.table.model().index(1, 1).data(), self.w.t("File changed"))
        original = tag_editor.signature(self.a)
        self.assertTrue(dialog.next.isEnabled())
        dialog.next.click()
        wait_for(lambda: dialog.job is None)
        self.assertEqual([row.src for row in dialog.rows], [str(self.b)])
        self.assertIn("Funk", dialog.details.toPlainText())
        self.assertEqual(metadata(str(self.b))["genre"], "Funk")
        dialog.next.click()
        wait_for(lambda: dialog.job is None)
        self.assertEqual(metadata(str(self.b))["genre"], "Soul")
        self.assertEqual(tag_editor.signature(self.a), original)

    def test_single_file_picker_cancel_save_reopen_remove(self):
        w = self.w
        src = str(self.a)

        def pick(dialog, layout):
            choice = dialog.findChild(CoverChoice)
            self.choose(choice, self.png)
            self.assertFalse(choice.image.pixmap().isNull())
            return confirm

        for confirm in (False, True):
            with patch.object(w, "accept_dialog", side_effect=pick):
                w.edit_tags(src)
            wait_for(lambda: not w.tag_jobs)
            self.assertEqual(tag_editor.read_front(src), self.png.read_bytes() if confirm else b"")

        def remove(dialog, layout):
            choice = dialog.findChild(CoverChoice)
            self.assertTrue(choice.remove.isEnabled())
            choice.remove.click()
            return True

        with patch.object(w, "accept_dialog", side_effect=remove):
            w.edit_tags(src)
        wait_for(lambda: not w.tag_jobs)
        self.assertEqual(tag_editor.read_front(src), b"")
        self.assertEqual(metadata(src)["title"], "First")

    def test_context_menus_and_keyboard_follow_the_selected_rows(self):
        w = self.w
        w.select_rows([0, 1])

        def menu_action(menu):
            actions = {
                entry[0]: entry[1] for entry in menu.call_args.args[0] if isinstance(entry, tuple)
            }
            actions["Edit selected files"]()

        with patch.object(w, "edit_files") as edit, patch.object(w, "menu") as menu:
            w.tag_selected()
            edit.assert_called_once_with(self.sources[:2])
            w.context_menu(QPoint(2, 2))
            menu_action(menu)
            self.assertEqual(edit.call_count, 2)
            for style in (MODERN, self.classic_skin()):
                w.set_skin(style)
                panel = w.desk.panels["playlist"]
                panel.select([0, 1])
                panel.command("Alt+3")
                edit.assert_called_with(self.sources[:2])
                panel.row_menu(1)
                menu_action(menu)
                edit.assert_called_with(self.sources[:2])
            self.assertEqual(edit.call_count, 6)

    def test_cancelling_scan_does_not_open_a_partial_editor(self):
        gate = threading.Event()

        def paused(*args, **kwargs):
            gate.wait(2)
            return []

        with patch.object(batch_tags, "preview", side_effect=paused):
            dialog = BatchTagDialog(self.w, self.sources)
            dialog.show()
            dialog.reject()
            gate.set()
            wait_for(lambda: dialog.job is None)
            self.assertFalse(dialog.isVisible())
            self.assertFalse(dialog.rows)
            dialog.deleteLater()

    def test_modern_file_menu_and_short_editor(self):
        w = self.w
        w.s.update(skin_scale=130, skin_panels=["playlist"])
        w.set_skin(MODERN)
        panel = w.desk.panels["playlist"]
        panel.select([0, 1])
        menu = QMenu(w)
        with patch.object(w, "edit_files") as edit:
            modern_menus._file(panel, menu)
            action = next(
                a for a in menu.actions() if a.text().startswith(w.t("Edit selected files"))
            )
            action.trigger()
            edit.assert_called_once_with(self.sources[:2])
        with patch.object(BatchTagDialog, "work_area", return_value=QRect(0, 0, 800, 540)):
            dialog = self.open()
        self.assertGreaterEqual(dialog.next.height(), dialog.cancel.height() - 2)
        for field in ("tracknumber", "discnumber"):
            check, entry = dialog.fields[field]
            check.click()
            dialog.editor.reveal_field(None, entry)
            viewport = dialog.editor.viewport()
            top = entry.mapTo(viewport, QPoint()).y()
            self.assertGreaterEqual(top, 0)
            self.assertLessEqual(top + entry.height(), viewport.height())
        self.assertTrue(dialog.rect().contains(dialog.next.geometry()))

    def test_cancel_during_write_finishes_only_the_current_file(self):
        dialog = self.open()
        check, entry = dialog.fields["genre"]
        check.click()
        entry.setText("Classical")
        dialog.next.click()
        started = threading.Event()
        release = threading.Event()
        write = tag_editor.write_tags

        def delayed(*args):
            started.set()
            release.wait(3)
            write(*args)

        with patch.object(tag_editor, "write_tags", side_effect=delayed):
            dialog.next.click()
            wait_for(started.is_set)
            dialog.cancel.click()
            release.set()
            wait_for(lambda: dialog.results is not None)
        self.assertEqual([r.status for r in dialog.results], ["saved", "cancelled"])
        self.assertEqual(self.w.info(str(self.a))["genre"], "Classical")
        self.assertEqual(metadata(str(self.b))["genre"], "Jazz")
        self.assertIn(self.w.t("Cancelled"), dialog.status.text())
        self.assertFalse(dialog.next.isVisible())
