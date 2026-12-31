"""First-run consent, settings, and GIO choices without changing the host's defaults."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

from PyQt6.QtCore import QPoint, Qt, QTimer
from PyQt6.QtGui import QPalette
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QPushButton

import file_associations as files
import install_deps
import launcher
from association_dialog import CHECKED, UNCHECKED, AssociationDialog, show_associations
from dialogs import PlayerDialog
from languages import LANGS
from state import validate
from test_linxamp import WindowCase


class DesktopDefaults(unittest.TestCase):
    def test_formats_cover_media_but_never_files_folders_or_protocols_in_general(self):
        types = [mime for group in files.GROUPS.values() for _, types in group for mime in types]
        self.assertCountEqual(types, launcher.MIME_TYPES)
        self.assertFalse(any(mime.startswith("x-scheme-handler/") for mime in types))
        self.assertTrue({"application/octet-stream", "inode/directory"}.isdisjoint(types))
        self.assertNotIn("MimeType=", launcher.desktop_entry("/usr/bin/linxamp"))
        self.assertFalse(validate({"association_prompt_seen": "yes"})["association_prompt_seen"])
        self.assertFalse(validate({"lang": "en"})["association_prompt_seen"])

    def test_only_exact_old_installer_entries_are_upgradeable(self):
        source = Path("/example/My Player/linxamp.py")
        legacy = source.with_name("linuxwinamp.py")
        old = (
            launcher.desktop_entry(str(legacy))
            .replace("LinxAmp", "LinuxWinamp")
            .replace("Icon=linxamp-bolt", "Icon=linuxwinamp-bolt")
            .replace("StartupWMClass=linxamp", "StartupWMClass=linuxwinamp")
        )
        with_types = old.replace(
            "Keywords=", "MimeType=" + ";".join(launcher.MIME_TYPES) + ";\nKeywords="
        )
        with tempfile.TemporaryDirectory() as home:
            entry = Path(home) / "linuxwinamp.desktop"
            for entry_text in (old, with_types):
                for prefix in ("", "LinuxWinamp;"):
                    entry.write_text(entry_text.replace("Keywords=", "Keywords=" + prefix))
                    install_deps.check_menu(entry, source)
            for hidden in (False, True):
                entry.write_text(launcher.desktop_entry(str(source), legacy=hidden))
                install_deps.check_menu(entry, source)
            entry.write_text(old + "# personal menu\n")
            with self.assertRaises(SystemExit):
                install_deps.check_menu(entry, source)

    def test_default_changes_are_limited_verified_and_independent(self):
        app = Mock()
        app.get_id.return_value = files.DESKTOP_ID
        app.set_as_default_for_type.side_effect = [True, False, files.GLib.Error("read-only"), True]
        with (
            patch.object(files, "installed_app", return_value=app),
            patch.object(files, "current_app", side_effect=[app, None]),
        ):
            self.assertEqual(files.apply_defaults([]), ())
            bad = files.apply_defaults(
                [
                    "audio/mpeg",
                    "audio/mpeg",
                    "audio/flac",
                    "text/plain",
                    "video/mp4",
                    "audio/x-scpls",
                ]
            )
            self.assertEqual(bad, ("audio/flac", "text/plain", "video/mp4", "audio/x-scpls"))
        self.assertEqual(
            app.set_as_default_for_type.call_args_list,
            [call("audio/mpeg"), call("audio/flac"), call("video/mp4"), call("audio/x-scpls")],
        )

    def test_preview_and_missing_desktop_entry_do_not_register_defaults(self):
        with patch.object(files, "GioUnix") as gio:
            gio.DesktopAppInfo.new.side_effect = TypeError("constructor returned NULL")
            with patch.object(launcher, "PREVIEW", True):
                self.assertEqual(files.apply_defaults(["audio/mpeg"]), ("audio/mpeg",))
                gio.DesktopAppInfo.new.assert_not_called()
            self.assertIsNone(files.installed_app())
            self.assertEqual(files.apply_defaults(["audio/flac"]), ("audio/flac",))


class AssociationChoices(WindowCase):
    def setUp(self):
        super().setUp()
        app = Mock()
        app.get_display_name.return_value = "Another player"
        for name, result in [("installed_app", app), ("current_app", app), ("apply_defaults", ())]:
            mock = patch.object(files, name, return_value=result)
            setattr(self, name, mock.start())
            self.addCleanup(mock.stop)

    def test_common_music_suggested_on_first_launch_and_escape_skips_across_restarts(self):
        d = show_associations(self.w)
        self.assertTrue(d.isVisible())
        self.assertTrue(d.apply.isEnabled())
        self.assertEqual(d.count.text(), "11 / 37")
        selected = {row.text(0) for row, _ in d.rows if row.checkState(0) == CHECKED}
        self.assertEqual(
            selected,
            {
                "MP3",
                "FLAC",
                "WAV",
                "M4A · ALAC",
                "AAC",
                "Ogg · OGA · Opus · Speex",
                "WMA",
                "MP2",
                "AIFF · AIF",
                "WavPack · WV",
                "Monkey’s Audio · APE",
            },
        )
        self.assertEqual(d.tree.topLevelItem(0).checkState(0), Qt.CheckState.PartiallyChecked)
        for group in (1, 2):
            self.assertEqual(d.tree.topLevelItem(group).checkState(0), UNCHECKED)
        self.assertEqual(d.rows[0][0].text(1), "Another player")
        self.assertIsNone(show_associations(self.w))
        d.select_types(CHECKED)
        QTest.keyClick(d, Qt.Key.Key_Escape)
        self.assertFalse(d.isVisible())
        self.reopen()
        self.assertTrue(self.w.s["association_prompt_seen"])
        self.assertIsNone(show_associations(self.w))
        self.apply_defaults.assert_not_called()

    def test_common_audio_replaces_video_and_playlists_and_honors_exclusions(self):
        d = show_associations(self.w)
        d.select_types(CHECKED)
        button = next(
            b for b in d.findChildren(QPushButton) if b.text() == self.w.t("Common audio")
        )
        button.click()
        self.assertEqual(d.count.text(), "11 / 37")
        self.assertEqual(d.tree.topLevelItem(1).checkState(0), UNCHECKED)
        self.assertEqual(d.tree.topLevelItem(2).checkState(0), UNCHECKED)
        wav = next(row for row, _ in d.rows if row.text(0) == "WAV")
        wav.setCheckState(0, UNCHECKED)
        self.assertEqual(d.count.text(), "10 / 37")
        self.apply_defaults.assert_not_called()
        written = []
        self.apply_defaults.side_effect = lambda values: written.extend(values)
        d.apply.click()
        self.assertCountEqual(written, files.COMMON_AUDIO - {"audio/vnd.wave", "audio/x-wav"})
        self.assertIn("audio/mp4", written)
        self.assertIn("audio/ogg", written)
        for category in ("Video", "Playlists"):
            for _, types in files.GROUPS[category]:
                self.assertTrue(files.COMMON_AUDIO.isdisjoint(types))

    def test_click_target_covers_box_gap_name_and_cell_but_not_current_app(self):
        d = show_associations(self.w)
        tree = d.tree
        mp3 = tree.topLevelItem(0).child(0)
        flac = tree.topLevelItem(0).child(1)
        left = Qt.MouseButton.LeftButton
        for direction in (Qt.LayoutDirection.LeftToRight, Qt.LayoutDirection.RightToLeft):
            tree.setLayoutDirection(direction)
            QTest.qWait(20)
            rect = tree.visualRect(tree.indexFromItem(mp3))
            y = rect.center().y()
            sign = -1 if tree.isRightToLeft() else 1
            start = rect.right() if tree.isRightToLeft() else rect.left()
            for dx in (-3, 8, 21, 40, 100, rect.width() - 5):
                point = QPoint(start + sign * dx, y)
                previous = mp3.checkState(0)
                QTest.mouseClick(tree.viewport(), left, pos=point)
                self.assertNotEqual(mp3.checkState(0), previous, (direction, dx))
            self.assertEqual(mp3.checkState(0), CHECKED)
            app = tree.visualRect(tree.indexFromItem(mp3, 1)).center()
            QTest.mouseClick(tree.viewport(), left, pos=app)
            QTest.mouseClick(tree.viewport(), Qt.MouseButton.RightButton, pos=rect.center())
            QTest.mousePress(tree.viewport(), left, pos=rect.center())
            QTest.mouseRelease(
                tree.viewport(), left, pos=tree.visualRect(tree.indexFromItem(flac)).center()
            )
            self.assertEqual(mp3.checkState(0), CHECKED)
            self.assertEqual(flac.checkState(0), CHECKED)
        self.apply_defaults.assert_not_called()
        d.reject()

    def test_click_group_name_checks_children_arrow_only_collapses(self):
        d = show_associations(self.w)
        tree = d.tree
        audio = tree.topLevelItem(0)
        QTest.qWait(20)
        rect = tree.visualRect(tree.indexFromItem(audio))
        name = QPoint(rect.left() + 36, rect.center().y())
        arrow = QPoint(rect.left() - tree.indentation() // 2, rect.center().y())
        QTest.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, pos=name)
        self.assertEqual(audio.checkState(0), CHECKED)
        self.assertEqual(d.count.text(), "21 / 37")
        QTest.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, pos=arrow)
        self.assertFalse(audio.isExpanded())
        self.assertEqual(d.count.text(), "21 / 37")
        QTest.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, pos=name)
        self.assertEqual(audio.checkState(0), UNCHECKED)
        self.assertFalse(d.apply.isEnabled())
        self.apply_defaults.assert_not_called()
        d.reject()

    def test_tree_follows_live_theme_changes_without_changing_selection(self):
        d = show_associations(self.w)
        colors = []
        for theme in ("Light", "Dark", "Light"):
            self.w.s["theme"] = theme
            self.w.apply_theme()
            QTest.qWait(20)
            palette = d.tree.palette()
            background = palette.color(QPalette.ColorRole.Base)
            foreground = palette.color(QPalette.ColorRole.Text)
            colors.append(background.name())
            self.assertGreater(abs(foreground.lightness() - background.lightness()), 100)
            self.assertEqual(d.count.text(), "11 / 37")
        self.assertNotEqual(colors[0], colors[1])
        self.assertEqual(colors[0], colors[2])
        self.apply_defaults.assert_not_called()
        d.reject()

    def test_close_skip_and_enter_do_not_change_any_defaults(self):
        for action in ("close", "skip", "enter"):
            self.w.s["association_prompt_seen"] = False
            d = show_associations(self.w)
            self.assertTrue(d.apply.isEnabled())
            if action == "close":
                d.close()
            elif action == "skip":
                next(b for b in d.findChildren(QPushButton) if b.text() == self.w.t("Skip")).click()
            else:
                QTest.keyClick(d.tree, Qt.Key.Key_Return)
            self.assertFalse(d.isVisible())
        self.apply_defaults.assert_not_called()

    def test_groups_and_individual_types_only_commit_after_explicit_confirmation(self):
        d = show_associations(self.w)
        d.select_types(CHECKED)
        self.assertTrue(all(row.checkState(0) == CHECKED for row, _ in d.rows))
        d.select_types(UNCHECKED)
        self.assertFalse(d.apply.isEnabled())
        playlists = d.tree.topLevelItem(1)
        playlists.setCheckState(0, CHECKED)
        self.assertEqual(playlists.child(0).checkState(0), CHECKED)
        playlists.setCheckState(0, UNCHECKED)
        mp3 = d.tree.topLevelItem(0).child(0)
        self.assertEqual(mp3.text(0), "MP3")
        d.tree.setCurrentItem(mp3)
        QTest.keyClick(d.tree, Qt.Key.Key_Space)
        self.assertEqual(mp3.parent().checkState(0), Qt.CheckState.PartiallyChecked)
        playlists.child(0).setCheckState(0, CHECKED)
        self.apply_defaults.assert_not_called()
        written = []
        self.apply_defaults.side_effect = lambda values: written.extend(values)
        d.apply.click()
        self.assertEqual(
            written,
            [
                "audio/mpeg",
                "audio/x-mpegurl",
                "application/x-mpegurl",
                "application/vnd.apple.mpegurl",
            ],
        )
        self.assertFalse(d.isVisible())
        self.reopen()
        self.assertIsNone(show_associations(self.w))
        self.apply_defaults.assert_called_once()

    def test_failed_rows_can_be_reviewed_and_retried(self):
        d = show_associations(self.w)
        d.select_types(UNCHECKED)
        for row, _ in d.rows[:2]:
            row.setCheckState(0, CHECKED)
        self.apply_defaults.return_value = ("audio/flac",)
        with patch("association_dialog.QMessageBox.warning") as warning:
            d.apply.click()
        self.assertIn("FLAC", warning.call_args.args[2])
        self.assertTrue(d.isVisible())
        self.assertEqual(d.rows[0][0].checkState(0), UNCHECKED)
        self.assertEqual(d.rows[1][0].checkState(0), CHECKED)
        d.reject()

    def test_settings_can_reopen_picker_and_cancel_without_changing_defaults(self):
        window = self.w
        window.s["association_prompt_seen"] = True
        seen = []

        def inspect():
            settings = window.findChild(PlayerDialog, "preferences")
            try:
                button = next(
                    b
                    for b in settings.findChildren(QPushButton)
                    if b.text() == window.t("Choose file types…")
                )
                button.click()
                child = settings.findChild(AssociationDialog)
                seen.append(child.isVisible() and not child.apply.isEnabled())
                next(
                    b
                    for b in child.findChildren(QPushButton)
                    if b.text() == window.t("Common audio")
                ).click()
                seen.append(child.count.text() == "11 / 37" and child.apply.isEnabled())
                child.reject()
            finally:
                settings.reject()

        QTimer.singleShot(30, inspect)
        window.preferences()
        self.assertEqual(seen, [True, True])
        self.apply_defaults.assert_not_called()

    def test_preview_and_uninstalled_launch_do_not_consume_first_offer(self):
        with patch.object(launcher, "PREVIEW", True):
            self.assertIsNone(show_associations(self.w))
            self.installed_app.assert_not_called()
        self.installed_app.return_value = None
        self.assertIsNone(show_associations(self.w))
        self.assertFalse(self.w.s["association_prompt_seen"])
        self.apply_defaults.assert_not_called()

    def test_dialog_controls_fit_short_displays_in_every_language(self):
        from PyQt6.QtCore import QRect

        for code in LANGS:
            with (
                self.subTest(code=code),
                patch.object(PlayerDialog, "work_area", return_value=QRect(0, 0, 800, 480)),
            ):
                self.w.s["lang"] = code
                self.w.s["association_prompt_seen"] = False
                d = show_associations(self.w)
                QTest.qWait(8)
                self.assertLessEqual(d.height(), 430)
                self.assertTrue(d.tree.verticalScrollBar().maximum() > 0)
                self.assertTrue(d.apply.isVisible())
                d.reject()
        self.apply_defaults.assert_not_called()
