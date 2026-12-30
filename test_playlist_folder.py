"""Folder preview and import use private playlists and a silent audio sink."""

import os
from threading import Event, current_thread, main_thread
from unittest.mock import patch

from PyQt6.QtCore import QRect, Qt
from PyQt6.QtTest import QTest

import playlist_folder
from media import DEMO
from modern_menus import open_menu
from playlist_folder import FolderPreview, scan
from skin import MODERN
from state import StateStore
from test_linuxwinamp import WindowCase, wait_for

STATION = "https://radio.example.invalid/live"
ACTION = "Import playlist folder"


class TestPlaylistFolder(WindowCase):
    def setUp(self):
        super().setUp()
        self.folder = self.root / "Music" / "Colecție"
        self.folder.mkdir(parents=True)

    def write(self, name, text):
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def choose(self):
        with patch(
            "linuxwinamp.QFileDialog.getExistingDirectory", return_value=str(self.folder)
        ) as picker:
            dialog = self.w.choose_playlist_folder()
        picker.assert_called_once_with(self.w, self.w.t(ACTION), str(self.root / "Music"))
        return dialog

    def preview(self):
        dialog = self.choose()
        wait_for(lambda: not self.w.workers)
        return dialog

    def assert_unstaged(self):
        self.assertEqual(self.w.s["playlists"], {})
        self.assertEqual(self.w.s["station_names"], {})
        self.assertFalse(list(self.w.config.parent.glob("import-*.json")))

    def test_formats_order_and_skipped_files(self):
        self.write("b/Mix.PLs", f"Title1=Radio\nFile1={STATION}\n")
        self.write("A/d/playlist.b4s", '<entry Playstring="song.ogg"/>')
        self.write("A/Mix.m3u8", "#EXTM3U\nsong.ogg\nsong.ogg\n")
        self.write("z.ASX", '<ASX><Entry><Ref href="song.ogg"/></Entry></ASX>')
        self.write("B.wpl", '<smil><media src="song.ogg"/></smil>')
        self.write("a.m3u", "song.ogg\n")
        self.write("A.XSPF", "<track><location>song.ogg</location></track>")
        self.write("ignore.mp3", "")
        self.write("empty.m3u", "#EXTM3U\n")
        self.write("empty.pls", "[playlist]\n")
        self.write(os.fsdecode(b"bad-\xff.m3u"), "song.ogg\n")
        self.write("broken.xspf", "<playlist><track><location>song.ogg</location></track>")
        blocked = self.write("blocked.m3u", "song.ogg\n")
        (self.folder / "A" / "loop").symlink_to(self.folder, target_is_directory=True)
        (self.folder / "link.m3u").symlink_to(blocked)
        os.mkfifo(self.folder / "pipe.m3u8")
        read = playlist_folder.read_playlist

        def guarded(path, **kwargs):
            if path == blocked:
                raise PermissionError
            return read(path, **kwargs)

        with patch("playlist_folder.read_playlist", guarded):
            files, skipped = scan(self.folder, lambda: False)
        self.assertEqual(skipped, 7)
        self.assertEqual(
            [str(path) for path, _, _ in files],
            ["a.m3u", "A.XSPF", "B.wpl", "z.ASX", "A/Mix.m3u8", "A/d/playlist.b4s", "b/Mix.PLs"],
        )
        self.assertEqual(files[4][1], [str(self.folder / "A" / "song.ogg")] * 2)
        self.assertEqual(files[-1][2], {STATION: "Radio"})
        self.assert_unstaged()

    def test_import_only_checked_snapshots_preserving_playback_and_source(self):
        w = self.w
        first = self.write("Mix.m3u", f"{DEMO}\n{DEMO}\n")
        self.write("b/mix.PLS", f"File1={STATION}\nTitle1=Radio Cluj\n")
        self.write("c/Other.m3u8", f"#EXTINF:-1,Other\n{STATION}\n")
        self.write("broken.xspf", "<")
        w.play()
        wait_for(lambda: w.engine.position > 0.1)
        deck = w.engine.current
        dialog = self.preview()
        self.assert_unstaged()
        self.assertTrue(dialog.confirm.isEnabled())
        self.assertIn("Tracks 2", dialog.entries.index(0).data())
        self.assertIn("b/mix.PLS", dialog.entries.index(1).data())
        self.assertIn("Skipped 1", dialog.status.text())
        dialog.none.click()
        self.assertFalse(dialog.confirm.isEnabled())
        dialog.all.click()
        dialog.list.setCurrentIndex(dialog.entries.index(2))
        QTest.keyClick(dialog.list, Qt.Key.Key_Space)
        self.assertEqual(dialog.entries.checked, {0, 1})
        self.assertIn("2 / 3", dialog.status.text())
        first.write_text("changed.mp3\n")
        dialog.confirm.click()
        wait_for(lambda: w.import_job is None)
        self.assertEqual(w.s["playlists"], {"Mix": [DEMO, DEMO], "mix (2)": [STATION]})
        self.assertEqual(w.s["station_names"], {STATION: "Radio Cluj"})
        self.assertEqual(first.read_text(), "changed.mp3\n")
        self.assertEqual(w.queue, [DEMO])
        self.assertEqual(w.s["library"], [DEMO])
        self.assertIs(w.engine.current, deck)
        self.assertEqual(w.engine.state, "Playing")
        w.save()
        self.assertEqual(StateStore(w.config).load()["playlists"], w.s["playlists"])
        self.assertFalse(list(w.config.parent.glob("import-*.json")))

    def test_cancel_during_parse_and_after_preview_never_stages(self):
        self.write("Radio.m3u8", f"#EXTINF:-1,Radio\n{STATION}\n")
        release, started = Event(), Event()
        threads = []

        def slow(*args, **kwargs):
            threads.append(current_thread())
            started.set()
            release.wait(3)
            yield STATION
            raise AssertionError("Cancellation ignored")

        with patch("playlist_folder.read_playlist", slow):
            try:
                dialog = self.choose()
                wait_for(started.is_set)
                self.assertIsNot(threads[0], main_thread())
                self.assertFalse(dialog.confirm.isEnabled())
                QTest.keyClick(dialog, Qt.Key.Key_Escape)
                self.assertTrue(dialog.closed)
            finally:
                release.set()
            wait_for(lambda: not self.w.workers)
        self.assert_unstaged()
        dialog = self.preview()
        self.assertTrue(dialog.confirm.isEnabled())
        dialog.reject()
        self.assert_unstaged()

    def test_empty_folder_after_skips_is_not_approvable(self):
        self.write("broken.asx", "<ref")
        self.write("empty.m3u8", "#EXTM3U")
        self.w.s["lang"] = "ro"
        bounds = QRect(0, 0, 400, 400)
        with patch.object(FolderPreview, "work_area", return_value=bounds):
            dialog = self.preview()
        self.assertIn(self.w.t("No readable playlists found"), dialog.status.text())
        self.assertIn(self.w.t("Skipped") + " 2", dialog.status.text())
        self.assertFalse(dialog.confirm.isEnabled())
        self.assertLessEqual(dialog.width(), bounds.width())
        self.assertLessEqual(dialog.height(), bounds.height())
        dialog.reject()
        self.assert_unstaged()

    def test_stage_failure_reports_error_and_leaves_playlists_untouched(self):
        self.write("Mix.m3u", "song.flac\n")
        dialog = self.preview()
        with (
            patch("state.stage_incoming", side_effect=OSError("disk full")),
            patch.object(self.w, "error") as error,
        ):
            dialog.confirm.click()
            wait_for(lambda: self.w.import_job is None)
        error.assert_called_once_with("disk full")
        self.assert_unstaged()

    def test_normal_classic_and_modern_actions_open_the_directory_picker(self):
        w = self.w

        def check(show):
            with patch.object(w, "exec_menu") as execution:
                show()
            menu = execution.call_args.args[0]
            actions = {action.text(): action for action in menu.actions()}
            self.assertIn("Import playlists", actions)
            with patch("linuxwinamp.QFileDialog.getExistingDirectory", return_value="") as picker:
                actions[ACTION].trigger()
                picker.assert_called_once()
            self.assertFalse(w.workers)

        check(w.add_menu)
        check(w.list_menu)
        w.set_skin(self.classic_skin())
        check(w.desk.panels["playlist"].list_menu)
        w.set_skin(MODERN)
        self.app.processEvents()
        panel = w.desk.panels["main"]
        panel.grab()
        check(lambda: open_menu(panel, keyboard=True))
        self.assert_unstaged()
