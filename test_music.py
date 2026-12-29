"""Music folder defaults, playlist copies and their interaction with the saved profile."""

import errno
import json
import os
import shutil
from contextlib import chdir
from pathlib import Path
from unittest.mock import patch

from PyQt6.QtWidgets import QFileDialog

from eq_dialog import EqualizerDialog
from media import DEMO
from playlists import music_location, normalize, playlist_stem, read_playlist, write_playlist_copy
from state import PlaylistCopies, StateStore, stage_playlists
from test_linuxwinamp import WindowCase, wait_for
from watch_dialog import WatchDialog


class TestMusicFolder(WindowCase):
    def setUp(self):
        super().setUp()
        self.music = self.root / "Music"
        self.assertEqual(Path.home(), self.root)

    def test_file_library_playlist_audio_and_preset_pickers_start_in_music(self):
        w = self.w
        eq, watch = EqualizerDialog(w), WatchDialog(w)
        self.assertFalse(self.music.exists())
        for method, empty, actions in (
            ("getOpenFileNames", ([], ""), (w.files, w.choose_playlists, eq.load_presets)),
            ("getExistingDirectory", "", (w.folder, watch.pick)),
            ("getOpenFileName", ("", ""), (w.open_list,)),
        ):
            for action in actions:
                with (
                    self.subTest(action=action),
                    patch.object(QFileDialog, method, return_value=empty) as picker,
                ):
                    action()
                    self.assertEqual(picker.call_args.args[2], str(self.music))
        self.assertTrue(self.music.is_dir())
        with patch.object(QFileDialog, "getExistingDirectory", return_value="") as picker:
            watch.pick("/volume/Archive")
            self.assertEqual(picker.call_args.args[2], "/volume/Archive")
        with patch.object(QFileDialog, "getOpenFileName", return_value=("", "")) as picker:
            w.locate_file("/volume/Album/O melodie.flac")
            self.assertEqual(picker.call_args.args[2], str(self.music / "O melodie.flac"))
        with patch.object(QFileDialog, "getSaveFileName", return_value=("", "")) as picker:
            for action, name in (
                (w.export, "LinuxWinamp"),
                (lambda: w.convert("/volume/Album/Titlu.1.mp3"), "Titlu.1"),
                (eq.export_current, eq.preset.currentText() + ".eqf"),
            ):
                action()
                self.assertEqual(picker.call_args.args[2], str(self.music / name))
            w.name_playlist("Și / Jazz", [DEMO])
            w.export()
            self.assertEqual(picker.call_args.args[2], str(self.music / "Și - Jazz"))
            w.set_skin(self.classic_skin())
            w.export(queue=True)
            self.assertEqual(picker.call_args.args[2], str(self.music / "LinuxWinamp"))

    def test_music_library_shortcut_keeps_the_queue_and_skips_playlists(self):
        w = self.w
        album = self.music / "Album"
        album.mkdir(parents=True)
        track = album / "Song.mp3"
        shutil.copyfile(DEMO, track)
        (self.music / "Radio.m3u8").write_text("#EXTM3U\nhttps://example.org/live\n")
        original = w.s["library"].copy()
        before = (w.queue.copy(), w.index, w.view, w.serial)
        with patch.object(w, "exec_menu") as show:
            w.add_menu()
        menu = show.call_args.args[0]
        library = next(a.menu() for a in menu.actions() if a.text() == w.t("Add to library"))
        action = next(a for a in library.actions() if a.text() == "~/Music")
        for _ in range(2):
            action.trigger()
            wait_for(lambda: not w.workers)
            self.assertEqual(w.s["library"], [*original, str(track)])
            self.assertEqual((w.queue, w.index, w.view, w.serial), before)
            self.assertEqual(w.s["playlists"], {})

    def test_bare_filename_lookup_keeps_explicit_paths_and_playlist_bases(self):
        self.music.mkdir()
        elsewhere = self.root / "Other"
        elsewhere.mkdir()
        song = self.music / "Track.mp3"
        song.touch()
        playlist = self.music / "Selection.m3u8"
        playlist.write_text("#EXTM3U\n./Track.mp3\n")
        with chdir(elsewhere):
            self.assertEqual(normalize(song.name), str(song))
            self.assertEqual(normalize("./Track.mp3"), str(elsewhere / song.name))
            self.assertEqual(normalize(song.name, elsewhere), str(elsewhere / song.name))
            self.assertEqual(normalize("Folder/Track.mp3"), str(elsewhere / "Folder/Track.mp3"))
            stage_playlists([playlist.name])
            self.assertEqual(self.w.import_playlists(), ["Selection"])
            self.assertEqual(self.w.s["playlists"]["Selection"], [str(song)])
            Path(song.name).touch()
            self.assertEqual(normalize(song.name), str(elsewhere / song.name))

    def test_named_playlist_copies_keep_order_duplicates_station_names_and_privacy(self):
        w = self.w
        local = self.music / "Șir / #1.flac"
        local.parent.mkdir(parents=True)
        local.touch()
        url = "https://example.org/station?a=one&b=two"
        w.s["station_names"][url] = "Radio de seară"
        rows = [str(local), url, str(local)]
        self.assertTrue(w.name_playlist("Seară", rows))
        w.save()
        path = self.music / "Seară.m3u8"
        names = {}
        self.assertEqual(list(read_playlist(path, station_names=names)), rows)
        self.assertEqual(names, {url: "Radio de seară"})
        self.assertIn("./Șir / #1.flac", path.read_text())
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        stamp = path.stat().st_mtime_ns
        w.s["volume"] = 37
        w.save()
        self.assertEqual(path.stat().st_mtime_ns, stamp)
        w = self.reopen()
        w.append_playlist("Seară", [url])
        w.save()
        self.assertEqual(list(read_playlist(path)), rows + [url])
        self.assertEqual(list(self.music.glob("*.m3u8")), [path])
        self.assertEqual(w.queue, [DEMO])

    def test_reimported_station_titles_refresh_only_affected_managed_copies(self):
        source = self.root / "Radio.m3u8"
        url = "https://example.org/live"

        def reimport(title):
            source.write_text(f"#EXTM3U\n#EXTINF:-1,{title}\n{url}\n")
            stage_playlists([source])
            self.assertEqual(self.w.import_playlists(), ["Radio"])
            self.w.save()

        reimport("First title")
        self.w.name_playlist("Favorites", [url, url])
        self.w.name_playlist("Other", ["https://example.org/other"])
        self.w.save()
        self.reopen()
        other = self.music / "Other.m3u8"
        original = other.stat()
        favorites = self.music / "Favorites.m3u8"
        favorites.write_text("Personal edit")
        reimport("New title")
        self.assertIn("#EXTINF:-1,New title", (self.music / "Radio.m3u8").read_text())
        self.assertEqual(favorites.read_text(), "Personal edit")
        updated = self.music / "Favorites (2).m3u8"
        self.assertEqual(updated.read_text().count("#EXTINF:-1,New title"), 2)
        self.assertTrue(os.path.samestat(original, other.stat()))

    def test_collision_symlink_manual_edit_rename_and_delete_leave_files_intact(self):
        w = self.w
        self.music.mkdir()
        original = self.music / "Mix.m3u8"
        original.write_text("Personal file")
        (self.music / "Mix (2).m3u8").symlink_to(original)
        (self.music / "Mix (3).m3u8").symlink_to(self.root / "missing")
        w.name_playlist("Mix")
        w.save()
        copy = self.music / "Mix (4).m3u8"
        self.assertEqual(copy.read_text(), "#EXTM3U\n")
        copy.write_text("Manual change")
        w.append_playlist("Mix", [DEMO, DEMO])
        w.save()
        moved = self.music / "Mix (5).m3u8"
        self.assertEqual(list(read_playlist(moved)), [DEMO, DEMO])
        w.name_playlist("Renamed", rename=True)
        w.save()
        w.delete_playlist("Renamed")
        w.save()
        self.assertEqual(list(read_playlist(self.music / "Renamed.m3u8")), [DEMO, DEMO])
        self.assertTrue(moved.is_file())
        self.assertEqual(copy.read_text(), "Manual change")
        self.assertEqual(original.read_text(), "Personal file")
        self.assertTrue((self.music / "Mix (2).m3u8").is_symlink())
        self.assertTrue((self.music / "Mix (3).m3u8").is_symlink())
        self.assertFalse((self.root / "missing").exists())

    def test_unsafe_and_long_names_never_escape_music(self):
        for name in ("../../outside", "/absolute", "a\\folder", "line\nbreak", "...", "🪕" * 300):
            with self.subTest(title=name[:35]):
                stem = playlist_stem(name)
                self.assertNotIn("/", stem)
                self.assertNotIn("\\", stem)
                self.assertNotIn("\n", stem)
                self.assertFalse(stem.startswith("."))
                self.assertLessEqual(len(stem.encode()), 200)
                self.assertTrue(self.w.name_playlist(name, [DEMO]))
        self.w.save()
        self.assertEqual(len(list(self.music.glob("*.m3u8"))), 6)
        self.assertEqual(music_location("../outside"), str(self.music))
        self.assertEqual(music_location("/tmp"), str(self.music))

    def test_blocked_music_path_keeps_the_private_playlist_and_avoids_scanning_home(self):
        w = self.w
        self.music.write_text("Occupied")
        self.assertEqual(music_location("Album"), str(self.root / "Album"))
        with patch.object(w, "error") as warning, patch.object(w, "add") as add:
            w.add_music()
            warning.assert_called_once()
            add.assert_not_called()
        messages = []
        w.state_writer.copy_failed.connect(messages.append)
        w.name_playlist("Safe", [DEMO])
        w.save()
        wait_for(lambda: messages)
        self.assertIn("~/Music", messages[0])
        self.assertEqual(StateStore(w.config).load()["playlists"], {"Safe": [DEMO]})
        self.assertEqual(self.music.read_text(), "Occupied")
        self.assertFalse((self.root / "Safe.m3u8").exists())
        self.music.unlink()
        w.append_playlist("Safe", [DEMO])
        w.save()
        self.assertEqual(list(read_playlist(self.music / "Safe.m3u8")), [DEMO, DEMO])

    def test_existing_profile_is_quiet_and_damaged_index_cannot_redirect_an_update(self):
        index = self.root / "playlist-files.json"
        current = {"Old": [DEMO]}
        copies = PlaylistCopies(self.root / "state.json", current)
        copies.write(current, {})
        self.assertFalse(self.music.exists())
        url = "https://example.org/live"
        legacy = {"Radio": [url]}
        PlaylistCopies(self.root / "state.json", legacy).write(legacy, {url: "New title"})
        self.assertFalse(self.music.exists())
        index.write_text(json.dumps({"Old": ["../../outside", 1, 2, 3, 4, 5]}))
        copies.write({"Old": [DEMO, DEMO]}, {})
        path = self.music / "Old.m3u8"
        self.assertEqual(list(read_playlist(path)), [DEMO, DEMO])
        index.write_text("corrupt")
        copies.write({"Old": [DEMO]}, {})
        self.assertEqual(list(read_playlist(path)), [DEMO, DEMO])
        self.assertEqual(list(read_playlist(self.music / "Old (2).m3u8")), [DEMO])

    def test_volume_without_hard_links_still_reserves_unused_filenames(self):
        self.music.mkdir()
        original = self.music / "Portable.m3u8"
        original.write_text("Personal file")
        with patch("playlists.os.link", side_effect=OSError(errno.EOPNOTSUPP, "no links")):
            saved = write_playlist_copy("Portable", [DEMO], {}, None)
        self.assertEqual(saved[0], 2)
        self.assertEqual(list(read_playlist(self.music / "Portable (2).m3u8")), [DEMO])
        self.assertEqual(original.read_text(), "Personal file")

    def test_failed_or_racing_copy_never_leaves_a_partial_playlist(self):
        self.music.mkdir()
        target = self.music / "Mix.m3u8"
        with self.assertRaises(ValueError):
            write_playlist_copy("Mix", [DEMO, "https://invalid\nstream"], {}, None)
        self.assertEqual(list(self.music.iterdir()), [])
        link = os.link

        def race(src, dest):
            if dest == target:
                target.write_text("Saved elsewhere")
            link(src, dest)

        with patch("playlists.os.link", side_effect=race):
            write_playlist_copy("Mix", [DEMO], {}, None)
        self.assertEqual(target.read_text(), "Saved elsewhere")
        self.assertEqual(list(read_playlist(self.music / "Mix (2).m3u8")), [DEMO])
        self.assertEqual(len(list(self.music.iterdir())), 2)
