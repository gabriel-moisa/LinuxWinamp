"""Only explicit imports grant permission to rename or remove a local skin."""

import os
import shutil
import zipfile
from pathlib import Path
from unittest.mock import patch

from PyQt6.QtCore import QRect
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QFileDialog, QInputDialog, QMessageBox

from skin import directory, installed, installed_groups
from skin_manager import SkinManager, copy_skin, details, managed, show_manager
from test_linuxwinamp import WindowCase, wait_for


class TestSkinManager(WindowCase):
    def setUp(self):
        super().setUp()
        env = patch.dict(os.environ, XDG_DATA_HOME=str(self.root / "private"))
        env.start()
        self.addCleanup(env.stop)
        self.source = Path(self.classic_skin())
        self.folder = self.root / "Skins"
        self.folder.mkdir()

    def test_change_folder_favorites_reload_and_missing_folder_on_restart(self):
        w = self.w
        original = directory()
        original.mkdir(parents=True)
        default = original / "Default.WSZ"
        shutil.copyfile(self.source, default)
        favorite = self.folder / "Zulu.WSZ"
        shutil.copyfile(self.source, favorite)
        (self.folder / "order.txt").write_text("missing.wsz\n../sample.wsz\nZulu.WSZ\n")
        dialog = show_manager(w)
        self.assertIs(show_manager(w), dialog)
        self.assertEqual(dialog.paths, [default])
        with patch.object(QFileDialog, "getExistingDirectory", return_value=str(self.folder)):
            dialog.choose()
        self.assertEqual(dialog.paths, [favorite])
        other = self.folder / "Other.wsz"
        shutil.copyfile(self.source, other)
        dialog.rescan()
        self.assertEqual(dialog.paths, [favorite, other])
        self.assertTrue(dialog.list.item(0).text().startswith("★"))
        self.assertEqual(directory(), original)
        self.assertTrue(default.exists())
        self.assertFalse(dialog.remove.isEnabled())
        self.assertFalse(dialog.rename.isEnabled())
        dialog.reject()
        moved = self.root / "moved"
        self.folder.rename(moved)
        w = self.reopen()
        self.assertEqual(w.s["skin_folder"], str(self.folder))
        self.assertEqual(installed(w.s), [default])
        dialog = show_manager(w)
        self.assertIn("Folder unavailable", dialog.folder.full)
        moved.rename(self.folder)
        dialog.rescan()
        self.assertEqual(dialog.paths, [favorite, other])
        dialog.change_folder("")
        self.assertEqual(dialog.paths, [default])
        self.assertTrue(favorite.exists())
        dialog.reject()

    def test_preview_renders_without_switching_and_metadata_is_plain_text(self):
        w = self.w
        with zipfile.ZipFile(self.source, "a") as archive:
            archive.writestr(
                "Skin/SkinInfo.XML",
                "<skininfo><author>M&amp;M</author>"
                "<description>&lt;b&gt;Știri&lt;/b&gt;</description></skininfo>",
            )
            archive.writestr("readme.txt", "Author: lower priority")
        w.start(0)
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        w.s["skin_shaded"] = ["main"]
        dialog = show_manager(w)
        dialog.change_folder(self.root)
        self.assertEqual(dialog.current(), self.source)
        self.assertIn("M&M", dialog.info.toPlainText())
        self.assertIn("<b>Știri</b>", dialog.info.toPlainText())
        self.assertFalse(dialog.preview.pixmap().isNull())
        image = dialog.preview.pixmap().toImage()
        self.assertEqual(image.pixelColor(0, 0).alpha(), 0)
        self.assertGreater(image.pixelColor(25, 25).alpha(), 0)
        self.assertEqual(dialog.preview.panel.logical_height, 116)
        self.assertFalse(dialog.preview.panel.shaded)
        self.assertIsNone(w.desk)
        self.assertEqual(w.s["skin"], "")
        self.assertEqual(w.s["skin_shaded"], ["main"])
        self.assertIs(w.engine.current, deck)
        dialog.use.click()
        self.assertEqual(w.s["skin"], str(self.source))
        self.assertIs(w.engine.current, deck)
        dialog = show_manager(w)
        dialog.change_folder("")
        self.assertFalse(dialog.rename.isEnabled())
        self.assertFalse(dialog.remove.isEnabled())
        with self.assertRaises(ValueError):
            dialog.drop(self.source, "")
        self.assertTrue(self.source.exists())
        dialog.reject()

    def test_legacy_readme_bounded_and_untrusted_xml_ignored(self):
        with zipfile.ZipFile(self.source, "a") as archive:
            archive.writestr("skininfo.xml", '<!DOCTYPE x [<!ENTITY z "bad">]><author>&z;</author>')
            archive.writestr("skin.txt", "Author: oversized" + "x" * 65536)
            archive.writestr("README.TXT", b"Author: Andr\xe9\r\nDescription=Classic green")
        self.assertEqual(details(self.source), ("André", "Classic green"))

    def test_import_never_overwrites_rename_follows_favorite_and_preserves_playback(self):
        w = self.w
        original = self.source.read_bytes()
        occupied = self.folder / self.source.name
        occupied.write_bytes(b"Unrelated")
        dialog = show_manager(w)
        dialog.change_folder(self.folder)
        self.assertFalse(dialog.use.isEnabled())
        with patch.object(QFileDialog, "getOpenFileName", return_value=(str(self.source), "")):
            dialog.import_copy()
        copy = self.folder / "sample (2).wsz"
        self.assertEqual(dialog.current(), copy)
        self.assertEqual(copy.read_bytes(), original)
        self.assertFalse(copy.samefile(self.source))
        self.assertEqual(copy.stat().st_mode & 0o777, 0o600)
        self.assertTrue(managed(w.s, copy))
        self.assertTrue(dialog.rename.isEnabled())
        order = self.folder / "order.txt"
        order.write_text(copy.name + "\n")
        w.start(0)
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        dialog.use.click()
        dialog = show_manager(w)
        with patch.object(QInputDialog, "getText", return_value=("sample", True)):
            dialog.rename_copy()
        self.assertIn("Name already in use", dialog.status.text())
        self.assertEqual(occupied.read_bytes(), b"Unrelated")
        self.assertTrue(copy.exists())
        with patch.object(QInputDialog, "getText", return_value=("Metal & Sea.WSZ", True)):
            dialog.rename_copy()
        new = self.folder / "Metal & Sea.wsz"
        self.assertEqual(dialog.current(), new)
        self.assertEqual(w.s["skin"], str(new))
        self.assertIs(w.engine.current, deck)
        self.assertFalse(copy.exists())
        self.assertNotIn(str(copy), w.s["skin_copies"])
        self.assertEqual(order.read_text(), copy.name + "\n")
        self.assertEqual(installed_groups(w.s), ([new], [occupied]))
        self.assertEqual(self.source.read_bytes(), original)
        dialog.reject()
        w = self.reopen()
        self.assertTrue(managed(w.s, new))
        self.assertEqual(installed_groups(w.s), ([new], [occupied]))

    def test_remove_confirmation_and_switch_before_unlink(self):
        w = self.w
        copy = copy_skin(w.s, self.source)
        w.start(0)
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        w.set_skin(str(copy))
        dialog = show_manager(w)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.No):
            dialog.remove.click()
        self.assertTrue(copy.exists())
        self.assertEqual(w.s["skin"], str(copy))
        with patch.object(w, "set_skin"), self.assertRaises(ValueError):
            dialog.drop(copy, "")
        self.assertTrue(copy.exists())
        self.assertTrue(managed(w.s, copy))
        switch = w.set_skin

        def verify(path):
            self.assertTrue(copy.exists())
            self.assertEqual(path, "")
            switch(path)

        with (
            patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes),
            patch.object(w, "set_skin", side_effect=verify) as setter,
        ):
            dialog.remove.click()
        setter.assert_called_once_with("")
        self.assertFalse(copy.exists())
        self.assertIsNone(w.desk)
        self.assertTrue(self.source.exists())
        self.assertIs(w.engine.current, deck)
        self.assertFalse(w.s["skin_copies"])
        dialog.reject()

    def test_import_from_inside_folder_keeps_original_and_dangling_symlink(self):
        w = self.w
        w.s["skin_folder"] = str(self.root)
        occupied = self.root / "sample (2).wsz"
        occupied.symlink_to(self.root / "absent")
        copy = copy_skin(w.s, self.source)
        self.assertEqual(copy.name, "sample (3).wsz")
        self.assertFalse(managed(w.s, self.source))
        self.assertFalse(managed(w.s, occupied))
        self.assertTrue(occupied.is_symlink())
        self.assertFalse(copy.samefile(self.source))
        self.assertTrue(managed(w.s, copy))

    def test_file_swapped_during_publication_does_not_grant_removal_rights(self):
        w = self.w

        def substitute(staged, destination):
            destination.write_bytes(b"external")

        with (
            patch("skin_manager.publish_copy", side_effect=substitute),
            self.assertRaises(ValueError),
        ):
            copy_skin(w.s, self.source)
        external = directory(w.s) / self.source.name
        self.assertEqual(external.read_bytes(), b"external")
        self.assertFalse(managed(w.s, external))

    def test_swapped_edited_linked_and_external_files_stay_untouched(self):
        w = self.w
        for kind in ("symlink", "edited", "replaced", "hardlink"):
            with self.subTest(kind=kind):
                path = copy_skin(w.s, self.source)
                dialog = show_manager(w)
                dialog.rescan(path)
                self.assertTrue(dialog.remove.isEnabled())

                def replace(*args, kind=kind, path=path):
                    if kind == "edited":
                        path.write_bytes(b"Manual")
                    elif kind == "hardlink":
                        os.link(path, self.folder / path.name)
                    else:
                        path.unlink()
                        if kind == "symlink":
                            path.symlink_to(self.source)
                        else:
                            shutil.copyfile(self.source, path)
                    return QMessageBox.StandardButton.Yes

                with patch.object(QMessageBox, "question", side_effect=replace):
                    dialog.remove.click()
                self.assertTrue(path.exists())
                self.assertFalse(managed(w.s, path))
                self.assertTrue(self.source.exists())
                self.assertIn("File changed", dialog.status.text())
                dialog.reject()

    def test_reject_invalid_names_incomplete_and_oversized_skins(self):
        w = self.w
        for name in ("", " ", ".hidden", "../escape", "folder/name", "a\\b", "a\nb", "a" * 300):
            with self.subTest(name=name), self.assertRaises(ValueError):
                copy_skin(w.s, self.source, name)
        for size in (2, 8_000_001):
            with self.source.open("wb") as stream:
                stream.truncate(size)
            with self.assertRaises(ValueError):
                copy_skin(w.s, self.source)
        self.assertFalse(w.s["skin_copies"])
        self.assertFalse(installed(w.s))

    def test_small_screen_scrolls_fields_and_keeps_actions_in_view(self):
        w = self.w
        w.s["lang"] = "ro"
        w.s["skin_folder"] = str(self.root)
        bounds = QRect(0, 0, 400, 400)
        with patch.object(SkinManager, "work_area", return_value=bounds):
            dialog = show_manager(w)
            QTest.qWait(20)
            self.assertLessEqual(dialog.width(), bounds.width())
            self.assertLessEqual(dialog.height(), bounds.height())
            self.assertGreater(dialog.form.verticalScrollBar().maximum(), 0)
            self.assertTrue(dialog.use.isVisibleTo(dialog))
            dialog.form.ensureWidgetVisible(dialog.preview)
            self.assertFalse(dialog.preview.pixmap().isNull())
            dialog.reject()
